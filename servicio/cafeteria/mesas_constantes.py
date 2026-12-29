"""Límites y orden natural de mesas (seguro por diseño).

Tope acumulado por sucursal alineado con `AsegurarMesas.cantidad <= 100`.
El orden natural evita el lexicográfico (`Mesa 10` antes que `Mesa 3`).
"""
from __future__ import annotations

from fastapi import HTTPException

# Tope acumulado de filas en `mesas` por (empresa, sucursal).
MAX_MESAS_POR_SUCURSAL = 100

# Fragmento SQL (alias `m`) para ORDER BY numérico natural:
# 1) mesas con número en nombre o id `M(\d+)` primero, por ese entero;
# 2) el resto al final, por nombre.
ORDEN_NATURAL_MESAS_SQL = (
    "CASE WHEN COALESCE("
    "(regexp_match(m.nombre, '([0-9]+)'))[1], "
    "(regexp_match(m.id, '^M([0-9]+)$'))[1]"
    ") IS NULL THEN 1 ELSE 0 END, "
    "COALESCE("
    "(regexp_match(m.nombre, '([0-9]+)'))[1]::bigint, "
    "(regexp_match(m.id, '^M([0-9]+)$'))[1]::bigint"
    ") NULLS LAST, "
    "m.nombre"
)


def clave_nombre_mesa(nombre: str) -> str:
    """Clave de unicidad: recorta, colapsa espacios y no distingue mayúsculas."""
    return " ".join((nombre or "").split()).casefold()


def nombre_mesa_ocupado(conexion, empresa: str, sucursal: str, nombre: str, excepto_id: str | None = None) -> bool:
    clave = clave_nombre_mesa(nombre)
    if not clave:
        return False
    fila = conexion.execute(
        "SELECT 1 FROM mesas WHERE empresa_id = %s AND sucursal_id = %s "
        "AND lower(regexp_replace(btrim(nombre), '\\s+', ' ', 'g')) = %s "
        "AND (%s::text IS NULL OR id <> %s) LIMIT 1",
        (empresa, sucursal, clave, excepto_id, excepto_id),
    ).fetchone()
    return fila is not None


def exigir_nombre_mesa_libre(
    conexion, empresa: str, sucursal: str, nombre: str, excepto_id: str | None = None
) -> str:
    limpio = " ".join((nombre or "").split())
    if not limpio:
        raise HTTPException(status_code=422, detail="la mesa necesita un nombre")
    if nombre_mesa_ocupado(conexion, empresa, sucursal, limpio, excepto_id):
        raise HTTPException(status_code=409, detail=f"Ya hay una mesa llamada «{limpio}» en este local.")
    return limpio[:40]


def exigir_nombres_mesa_unicos(nombres_por_id: dict[str, str]) -> None:
    """Rechaza un lote si dos mesas quedarían con el mismo nombre (permite intercambiar en un solo guardado)."""
    vistos: dict[str, str] = {}
    for mesa_id, nombre in nombres_por_id.items():
        limpio = " ".join((nombre or "").split())
        if not limpio:
            raise HTTPException(status_code=422, detail="la mesa necesita un nombre")
        clave = clave_nombre_mesa(limpio)
        previa = vistos.get(clave)
        if previa is not None:
            raise HTTPException(status_code=409, detail=f"Ya hay una mesa llamada «{limpio}» en este local.")
        vistos[clave] = mesa_id


def nombre_mesa_disponible(conexion, empresa: str, sucursal: str, preferido: str) -> str:
    """Devuelve `preferido` si está libre; si no, el siguiente «Mesa N» o «preferido · k»."""
    base = " ".join((preferido or "").split())[:40] or "Mesa"
    if not nombre_mesa_ocupado(conexion, empresa, sucursal, base):
        return base
    usados = {
        clave_nombre_mesa(n)
        for (_, n) in conexion.execute(
            "SELECT id, nombre FROM mesas WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa, sucursal),
        ).fetchall()
    }
    for i in range(1, MAX_MESAS_POR_SUCURSAL + 20):
        candidato = f"Mesa {i}"
        if clave_nombre_mesa(candidato) not in usados:
            return candidato
    k = 2
    while True:
        candidato = f"{base} · {k}"[:40]
        if clave_nombre_mesa(candidato) not in usados:
            return candidato
        k += 1


def siguiente_nombre_mesa(conexion, empresa: str, sucursal: str) -> str:
    """Nombre de la mesa que se SUMA al salón: el primer «Mesa N» libre, en orden (Mesa 1, 2, 3…).

    No depende del id interno (M26): ese solo es una llave. Cuenta también las mesas guardadas (inactivas), para no repetir.
    «Agregar» suma una mesa más al espacio; «crear» (`asegurar`) deja Mesa 1…N de una vez."""
    return nombre_mesa_disponible(conexion, empresa, sucursal, "Mesa 1")


def reservar_nombres_temporales(conexion, empresa: str, sucursal: str, mesa_ids: list[str]) -> None:
    """Pasa los nombres a un valor temporal único para poder intercambiar o renumerar sin chocar el índice único."""
    for mesa_id in mesa_ids:
        conexion.execute(
            "UPDATE mesas SET nombre = %s WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
            (f"__tmp_{mesa_id}", empresa, sucursal, mesa_id),
        )


def reparar_nombres_duplicados(conexion, empresa: str, sucursal: str) -> int:
    """Deja un solo dueño por nombre. Conserva la mesa activa y ubicada; renombra el resto. No borra mesas ni cuentas."""
    filas = conexion.execute(
        "SELECT id, nombre, activa, pos_x FROM mesas WHERE empresa_id = %s AND sucursal_id = %s",
        (empresa, sucursal),
    ).fetchall()

    def orden(fila):
        mesa_id, _, activa, pos_x = fila
        numero = int(mesa_id[1:]) if mesa_id.startswith("M") and mesa_id[1:].isdigit() else 10**9
        return (0 if activa else 1, 0 if pos_x is not None else 1, numero, mesa_id)

    vistos: set[str] = set()
    renombradas = 0
    for mesa_id, nombre, *_ in sorted(filas, key=orden):
        clave = clave_nombre_mesa(nombre)
        if clave and clave not in vistos:
            vistos.add(clave)
            continue
        conexion.execute(
            "UPDATE mesas SET nombre = %s WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
            (f"__tmp_{mesa_id}", empresa, sucursal, mesa_id),
        )
        nuevo = nombre_mesa_disponible(conexion, empresa, sucursal, nombre or f"Mesa {mesa_id}")
        conexion.execute(
            "UPDATE mesas SET nombre = %s WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
            (nuevo, empresa, sucursal, mesa_id),
        )
        vistos.add(clave_nombre_mesa(nuevo))
        renombradas += 1
    return renombradas


def exigir_cupo_mesas(conexion, empresa: str, sucursal: str, nuevas: int) -> None:
    """Rechaza con 409 si `total actual + nuevas` supera el tope. Llamar tras el advisory lock."""
    if nuevas <= 0:
        return
    total = conexion.execute(
        "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = %s",
        (empresa, sucursal),
    ).fetchone()[0]
    if total + nuevas > MAX_MESAS_POR_SUCURSAL:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Este local ya tiene {total} mesa(s) y el máximo permitido es "
                f"{MAX_MESAS_POR_SUCURSAL}. No se agregó ninguna."
            ),
        )
