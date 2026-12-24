"""Mantenedor de inventario: carga insumos y recetas desde un archivo preparado por la persona (planilla revisada).

Los DATOS no viven en el repositorio: llegan en la solicitud, desde un archivo local de la cafetería. Este módulo solo aplica reglas.
Principios: lo ambiguo no se adivina (se informa y se deja fuera), es idempotente, y una receta cambia creando una versión nueva
del producto (RF-010: las versiones son inmutables), con el mismo precio y estación, vigente donde ya lo era la anterior.
"""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field

UNIDADES = {"g", "ml", "u", "porcion"}
MAXIMO = 3000


class InsumoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str = Field(min_length=1, max_length=120)
    unidad: str
    costo_referencia_clp: Decimal | None = Field(default=None, ge=0)


class LineaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    insumo: str = Field(min_length=1, max_length=120)
    cantidad: Decimal = Field(gt=0)


class RecetaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    producto: str = Field(min_length=1, max_length=160)
    variante: str | None = Field(default=None, max_length=80)   # nombre del tamaño («Grande»): la receta es la de ese tamaño y no la base
    lineas: list[LineaIn] = Field(min_length=1, max_length=60)


class InventarioIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    insumos: list[InsumoIn] = Field(default_factory=list, max_length=MAXIMO)
    recetas: list[RecetaIn] = Field(default_factory=list, max_length=MAXIMO)


def _clave(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto.casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def id_insumo(nombre: str) -> str:
    return "ins-" + _clave(nombre).replace(" ", "-")[:80]


def importar_inventario(n, actor, conexion, empresa_id: str, sucursal_id: str, datos: InventarioIn) -> dict:
    informe = {"insumos": {"creados": 0, "actualizados": 0, "sin_cambio": 0, "rechazados": []},
               "recetas": {"creadas": 0, "sin_cambio": 0, "rechazadas": []}}
    with conexion.transaction():
        ids: dict[str, str] = {}      # clave de nombre -> id
        for i in datos.insumos:
            if i.unidad not in UNIDADES:
                informe["insumos"]["rechazados"].append({"insumo": i.nombre, "motivo": f"unidad «{i.unidad}» no válida (usa g, ml, u o porcion)"})
                continue
            clave = _clave(i.nombre)
            if clave in ids:
                informe["insumos"]["rechazados"].append({"insumo": i.nombre, "motivo": "repetido en el archivo"})
                continue
            iid = id_insumo(i.nombre)
            ids[clave] = iid
            previo = conexion.execute("SELECT nombre, unidad, costo_referencia_clp FROM insumos WHERE empresa_id = %s AND id = %s", (empresa_id, iid)).fetchone()
            if previo is None:
                conexion.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, %s, %s)",
                                 (empresa_id, iid, i.nombre.strip(), i.unidad, i.costo_referencia_clp))
                informe["insumos"]["creados"] += 1
            elif previo[1] != i.unidad:
                # Cambiar la unidad de un insumo que ya existe alteraría el significado de su stock y sus recetas: lo decide una persona.
                informe["insumos"]["rechazados"].append({"insumo": i.nombre, "motivo": f"ya existe con unidad {previo[1]}; no se cambia a {i.unidad}"})
            elif (previo[0], previo[2]) == (i.nombre.strip(), i.costo_referencia_clp):
                informe["insumos"]["sin_cambio"] += 1
            else:
                conexion.execute("UPDATE insumos SET nombre = %s, costo_referencia_clp = %s WHERE empresa_id = %s AND id = %s",
                                 (i.nombre.strip(), i.costo_referencia_clp, empresa_id, iid))
                informe["insumos"]["actualizados"] += 1
        for fila in conexion.execute("SELECT id, nombre FROM insumos WHERE empresa_id = %s", (empresa_id,)).fetchall():
            ids.setdefault(_clave(fila[1]), fila[0])
        productos: dict[str, list[str]] = {}
        for pid, nombre in conexion.execute("SELECT id, nombre FROM productos_venta WHERE empresa_id = %s", (empresa_id,)).fetchall():
            productos.setdefault(_clave(nombre), []).append(pid)
        for r in datos.recetas:
            candidatos = productos.get(_clave(r.producto), [])
            if len(candidatos) != 1:
                informe["recetas"]["rechazadas"].append({"producto": r.producto, "motivo": "no está en la carta" if not candidatos else "nombre ambiguo en la carta"})
                continue
            pid = candidatos[0]
            receta: dict[str, Decimal] = {}
            falta = [l.insumo for l in r.lineas if _clave(l.insumo) not in ids]
            if falta:
                informe["recetas"]["rechazadas"].append({"producto": r.producto, "motivo": "insumos que no existen: " + ", ".join(falta[:5])})
                continue
            for l in r.lineas:
                receta[ids[_clave(l.insumo)]] = receta.get(ids[_clave(l.insumo)], Decimal(0)) + l.cantidad
            if r.variante:
                # Receta de un tamaño: no crea versión del producto, define la receta propia de esa variante.
                vid = conexion.execute(
                    "SELECT id FROM producto_variantes WHERE empresa_id = %s AND producto_id = %s AND activo AND lower(name) = lower(%s)",
                    (empresa_id, pid, r.variante.strip())).fetchone()
                if vid is None:
                    informe["recetas"]["rechazadas"].append({"producto": r.producto, "motivo": f"el producto no tiene un tamaño llamado «{r.variante}»"})
                    continue
                res = n.definir_receta_variante(actor, empresa_id, pid, vid[0], receta)
                informe["recetas"]["sin_cambio" if res["sin_cambio"] else "creadas"] += 1
                continue
            vig = conexion.execute("SELECT version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = %s", (empresa_id, sucursal_id, pid)).fetchone()
            if vig is None:
                informe["recetas"]["rechazadas"].append({"producto": r.producto, "motivo": "no está vigente en este local"})
                continue
            actual = {i: c for i, c in conexion.execute("SELECT insumo_id, cantidad FROM receta_lineas WHERE empresa_id = %s AND producto_id = %s AND version = %s", (empresa_id, pid, vig[0])).fetchall()}
            if {k: Decimal(v) for k, v in actual.items()} == receta:
                informe["recetas"]["sin_cambio"] += 1
                continue
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, pid))
            precio, estacion = conexion.execute("SELECT precio_clp, estacion FROM producto_versiones WHERE empresa_id = %s AND producto_id = %s AND version = %s", (empresa_id, pid, vig[0])).fetchone()
            nueva = conexion.execute("SELECT COALESCE(max(version), 0) + 1 FROM producto_versiones WHERE empresa_id = %s AND producto_id = %s", (empresa_id, pid)).fetchone()[0]
            conexion.execute("INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) VALUES (%s, %s, %s, %s, %s, %s)",
                             (empresa_id, pid, nueva, precio, estacion, actor.usuario_id))
            for iid, cantidad in receta.items():
                conexion.execute("INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) VALUES (%s, %s, %s, %s, %s)", (empresa_id, pid, nueva, iid, cantidad))
            conexion.execute("UPDATE carta_sucursal SET version = %s WHERE empresa_id = %s AND producto_id = %s AND version = %s", (nueva, empresa_id, pid, vig[0]))
            n._auditar(actor, empresa_id, sucursal_id, "importar_receta", "producto", pid, datos={"version": nueva, "lineas": len(receta)})
            informe["recetas"]["creadas"] += 1
        n._auditar(actor, empresa_id, sucursal_id, "importar_inventario", "inventario", sucursal_id,
                   datos={"insumos": {k: v for k, v in informe["insumos"].items() if not isinstance(v, list)}, "recetas": {k: v for k, v in informe["recetas"].items() if not isinstance(v, list)}})
    return informe
