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
