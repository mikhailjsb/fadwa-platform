"""Plano del salón: ubicar las mesas, moverlas (eventos) y guardar distribuciones («Normal», «Evento») para volver a ellas con un clic.

Medidas en centímetros desde la esquina superior izquierda del local. Ver el plano lo puede quien ve el local; cambiarlo, quien configura su estructura.
Una mesa sin posición existe y se usa en la caja pero aún no está ubicada; una mesa inactiva queda guardada fuera del salón (su QR, cuentas e historial
no se tocan) y no se puede guardar mientras tenga una cuenta abierta. Todo cambio es atómico y queda auditado.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Literal

import psycopg

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, model_validator

from ..rutas import comun
from .mesas_constantes import (
    ORDEN_NATURAL_MESAS_SQL,
    exigir_cupo_mesas,
    exigir_nombre_mesa_libre,
    exigir_nombres_mesa_unicos,
    nombre_mesa_disponible,
    nombre_mesa_ocupado,
    siguiente_nombre_mesa,
    reparar_nombres_duplicados,
    reservar_nombres_temporales,
)
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/salon")

FORMAS = ("cuadrada", "redonda", "rectangular")
# Zonas (ambientes del local) y objetos fijos. `zona_espera` se conserva por compatibilidad; `zona` es el tipo genérico (Interior, Patio, Terraza…).
TIPOS_ZONA = ("zona_espera", "zona")
# Tipos nuevos (tradición/cultura, mesón L, etc.) + alias; los antiguos se conservan por planos ya guardados.
TIPOS_OBJETO = (
    "meson", "meson_l", "meson_barra", "barra",
    "vitrina", "vitrina_curva", "vitrina_dulces",
    "caja", "refrigerador", "lavafondo", "horno", "cafetera",
    "cafe_turco", "estacion_cafe_turco", "samovar_te",
    "vajillero", "vajillero_cultural", "estante", "estante_l",
    "bano", "bano_personal",
    "puerta", "puerta_acceso", "ventanal", "pared", "muro",
    "planta", "jardinera", "olivo_terracota",
    "alfombra", "alfombra_kilim", "banca_kilim", "mesa_baja_arabe",
    "rincon_cultural", "farol_arabe",
    "sofa", "sillon", "toldo", "quitasol", "carro_cafe", "atril", "otro",
)
TIPOS = TIPOS_ZONA + TIPOS_OBJETO
# Colores suaves Fadwa (menta/aqua, crema, dorado, terracota): ids estables en el JSON del plano.
COLORES_AMBIENTE = ("menta", "salvia", "arena", "crema", "lino", "teal_claro", "terracota_suave")
COLUMNAS = ("mesa_id", "nombre", "pos_x", "pos_y", "ancho_cm", "alto_cm", "forma", "rotacion", "asientos", "activa")
EXTRA = ("fusion_de", "fusionada_en", "por_limpiar")


class Elemento(BaseModel):
    """Pieza del plano: zona/ambiente u objeto fijo. Campos nuevos opcionales no rompen planos ya guardados."""
    model_config = ConfigDict(extra="forbid")
    tipo: Literal[TIPOS]  # type: ignore[valid-type]
    nombre: StrictStr = Field(min_length=1, max_length=60)
    x: StrictInt = Field(ge=0, le=5000)
    y: StrictInt = Field(ge=0, le=5000)
    ancho: StrictInt = Field(ge=10, le=2000)
    alto: StrictInt = Field(ge=10, le=2000)
    color: Literal[COLORES_AMBIENTE] | None = None  # type: ignore[valid-type]
    rotacion: StrictInt = Field(default=0, ge=0, le=359)


class PlanoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ancho_cm: StrictInt = Field(ge=200, le=5000)
    alto_cm: StrictInt = Field(ge=200, le=5000)
    elementos: list[Elemento] = Field(default_factory=list, max_length=120)


class MesaCambio(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesa_id: StrictStr = Field(min_length=1, max_length=40)
    nombre: StrictStr | None = Field(default=None, min_length=1, max_length=40)
    pos_x: StrictInt | None = Field(default=None, ge=0, le=5000)
    pos_y: StrictInt | None = Field(default=None, ge=0, le=5000)
    ancho_cm: StrictInt | None = Field(default=None, ge=30, le=400)
    alto_cm: StrictInt | None = Field(default=None, ge=30, le=400)
    forma: Literal[FORMAS] | None = None  # type: ignore[valid-type]
    rotacion: StrictInt | None = Field(default=None, ge=0, le=359)
    asientos: StrictInt | None = Field(default=None, ge=1, le=30)
    activa: StrictBool | None = None
    quitar_posicion: StrictBool = False

    @model_validator(mode="after")
    def _posicion_completa(self):
        if (self.pos_x is None) != (self.pos_y is None):
            raise ValueError("la posición necesita x e y")
        return self


class MesasIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesas: list[MesaCambio] = Field(min_length=1, max_length=200)


class MesaNueva(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: StrictStr | None = Field(default=None, min_length=1, max_length=40)
    pos_x: StrictInt = Field(ge=0, le=5000)
    pos_y: StrictInt = Field(ge=0, le=5000)
    ancho_cm: StrictInt = Field(default=80, ge=30, le=400)
    alto_cm: StrictInt = Field(default=80, ge=30, le=400)
    forma: Literal[FORMAS] = "cuadrada"  # type: ignore[valid-type]
    asientos: StrictInt = Field(default=2, ge=1, le=30)


class MesasAEliminar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesa_ids: list[StrictStr] = Field(min_length=1, max_length=40)


class MesasNuevas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesas: list[MesaNueva] = Field(min_length=1, max_length=40)


class FusionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesa_ids: list[StrictStr] = Field(min_length=2, max_length=12)
    nombre: StrictStr | None = Field(default=None, min_length=1, max_length=40)


class DistribucionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: StrictStr = Field(min_length=1, max_length=60)


def _auditar(conexion, empresa, sucursal, actor, accion, entidad, entidad_id, datos):
    conexion.execute(
        "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
        (empresa, sucursal, actor.usuario_id, accion, entidad, entidad_id, "", json.dumps(datos, ensure_ascii=False, default=str)))


def _mesas(conexion, empresa, sucursal) -> list[dict]:
    # DISTINCT ON: una mesa no se duplica aunque hubiera más de una cuenta abierta (dato sucio).
    filas = conexion.execute(
        "SELECT m.id, m.nombre, m.pos_x, m.pos_y, m.ancho_cm, m.alto_cm, m.forma, m.rotacion, m.asientos, m.activa, "
        "m.fusion_de, m.fusionada_en, m.por_limpiar, m.cuenta_id, m.saldo_clp FROM ("
        "SELECT DISTINCT ON (m.id) m.id, m.nombre, m.pos_x, m.pos_y, m.ancho_cm, m.alto_cm, m.forma, m.rotacion, m.asientos, m.activa, "
        "m.fusion_de, m.fusionada_en, m.por_limpiar, c.id AS cuenta_id, c.total_clp - c.pagado_clp AS saldo_clp FROM mesas m "
        "LEFT JOIN cuentas c ON c.empresa_id = m.empresa_id AND c.sucursal_id = m.sucursal_id AND c.mesa_id = m.id AND c.estado = 'abierta' "
        "WHERE m.empresa_id = %s AND m.sucursal_id = %s "
        "ORDER BY m.id, c.abierta_en DESC NULLS LAST"
        f") m ORDER BY {ORDEN_NATURAL_MESAS_SQL}",
        (empresa, sucursal)).fetchall()
    return [dict(zip(COLUMNAS + EXTRA + ("cuenta_id", "saldo_clp"), f)) for f in filas]


def _motivo_no_eliminable(conexion, empresa, sucursal, mesa: dict) -> str | None:
    """Por qué una mesa NO se puede eliminar (None = se puede intentar). Eliminar es para mesas creadas por error o ya sin uso:
    lo que tiene cuentas, QR en uso o historial se guarda fuera del salón, no se borra."""
    if _con_cuenta_abierta(conexion, empresa, sucursal, mesa["mesa_id"]):
        return "tiene una cuenta abierta: ciérrala o trasládala primero"
    if mesa.get("fusion_de"):
        return "es una mesa juntada: sepárala primero"
    if mesa.get("fusionada_en"):
        return "forma parte de una mesa juntada: sepárala primero"
    return None


def _eliminar_mesas(conexion, empresa, sucursal, actor, mesa_ids: list[str]) -> list[str]:
    """Elimina mesas sin uso, todo o nada. Lo que tenga historial (cuentas cobradas, QR usados, ciclo de mesa) responde 409 y se
    sugiere guardarlo fuera del salón: una clave foránea lo impide, y es la red de seguridad si se agregan más tablas con mesas."""
    ids = list(dict.fromkeys(mesa_ids))
    existentes = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal)}
    faltan = [i for i in ids if i not in existentes]
    if faltan:
        raise HTTPException(status_code=404, detail="Esa mesa ya no existe. Recarga el plano.")
    problemas = []
    for i in ids:
        motivo = _motivo_no_eliminable(conexion, empresa, sucursal, existentes[i])
        if motivo:
            problemas.append(f"{existentes[i]['nombre']}: {motivo}")
    if problemas:
        raise HTTPException(status_code=409, detail="No se eliminó nada. " + "; ".join(problemas) + ".")
    try:
        with conexion.transaction():
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa, sucursal))
            for i in ids:
                conexion.execute("DELETE FROM mesas_qr WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s", (empresa, sucursal, i))
                conexion.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = %s AND id = %s", (empresa, sucursal, i))
            _auditar(conexion, empresa, sucursal, actor, "eliminar_mesas", "mesas", sucursal,
                     {"eliminadas": ids, "nombres": [existentes[i]["nombre"] for i in ids]})
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(
            status_code=409,
            detail=("No se eliminó nada: alguna de esas mesas tiene historial (cuentas, QR usado o ciclo de mesa), que se conserva. "
                    "Quítala del plano y guárdala como inactiva.")) from None
    return ids


def _plano(conexion, empresa, sucursal):
    f = conexion.execute("SELECT ancho_cm, alto_cm, elementos FROM planos_salon WHERE empresa_id = %s AND sucursal_id = %s", (empresa, sucursal)).fetchone()
    return None if f is None else {"ancho_cm": f[0], "alto_cm": f[1], "elementos": f[2]}


def _con_cuenta_abierta(conexion, empresa, sucursal, mesa_id) -> bool:
    return conexion.execute("SELECT 1 FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND estado = 'abierta'", (empresa, sucursal, mesa_id)).fetchone() is not None


def _dentro(plano, x, y, ancho, alto) -> bool:
    return plano is None or (x + ancho <= plano["ancho_cm"] + 1 and y + alto <= plano["alto_cm"] + 1)


def _pendientes(conexion, empresa, sucursal) -> list[str]:
    """Mesas que ya existen pero no están en el plano, en orden (Mesa 1, 2, 3…): las guardadas (inactivas) y las activas sin ubicar.
    Las juntadas o que son parte de una junta no cuentan: vuelven al separarlas."""
    return [f[0] for f in conexion.execute(
        "SELECT m.id FROM mesas m WHERE m.empresa_id = %s AND m.sucursal_id = %s AND cardinality(m.fusion_de) = 0 AND m.fusionada_en IS NULL "
        "AND (NOT m.activa OR m.pos_x IS NULL OR m.pos_y IS NULL) "
        f"ORDER BY {ORDEN_NATURAL_MESAS_SQL}, m.id", (empresa, sucursal)).fetchall()]


def _sumar_pendiente(conexion, empresa, sucursal, mesa_id, pos_x, pos_y, ancho, alto) -> None:
    """Pone en el plano una mesa que estaba pendiente (conserva su nombre, forma y asientos)."""
    conexion.execute(
        "UPDATE mesas SET activa = true, pos_x = %s, pos_y = %s, ancho_cm = %s, alto_cm = %s "
        "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s", (pos_x, pos_y, ancho, alto, empresa, sucursal, mesa_id))


def _siguiente_id(conexion, empresa, sucursal) -> int:
    ids = [f[0] for f in conexion.execute("SELECT id FROM mesas WHERE empresa_id = %s AND sucursal_id = %s", (empresa, sucursal)).fetchall()]
    return max([int(m.group(1)) for i in ids if (m := re.fullmatch(r"M(\d+)", i))] + [0]) + 1


@router.get("")
def ver_salon(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    from .salon_vivo import SalonVivo

    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)
        dist = conexion.execute("SELECT id, nombre, creado_en FROM distribuciones_salon WHERE empresa_id = %s AND sucursal_id = %s ORDER BY nombre", (empresa, sucursal_id)).fetchall()
        mesas_base = _mesas(conexion, empresa, sucursal_id)
        mesas = vivo.enriquecer_mesas(actor, empresa, sucursal_id, mesas_base)
        return {
            "plano": _plano(conexion, empresa, sucursal_id),
            "mesas": mesas,
            "resumen": vivo.resumen_vivo(actor, empresa, sucursal_id, mesas),
            "distribuciones": [{"id": i, "nombre": n, "creado_en": c.isoformat()} for i, n, c in dist],
        }


@router.put("/plano")
def definir_plano(sucursal_id: str, datos: PlanoIn, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        with conexion.transaction():
            conexion.execute(
                "INSERT INTO planos_salon (empresa_id, sucursal_id, ancho_cm, alto_cm, elementos, actualizado_por) VALUES (%s, %s, %s, %s, %s::jsonb, %s) "
                "ON CONFLICT (empresa_id, sucursal_id) DO UPDATE SET ancho_cm = EXCLUDED.ancho_cm, alto_cm = EXCLUDED.alto_cm, elementos = EXCLUDED.elementos, "
                "actualizado_por = EXCLUDED.actualizado_por, actualizado_en = clock_timestamp()",
                (empresa, sucursal_id, datos.ancho_cm, datos.alto_cm, json.dumps([e.model_dump() for e in datos.elementos]), actor.usuario_id))
            _auditar(conexion, empresa, sucursal_id, actor, "definir_plano_salon", "plano", sucursal_id, {"ancho_cm": datos.ancho_cm, "alto_cm": datos.alto_cm, "elementos": len(datos.elementos)})
        return _plano(conexion, empresa, sucursal_id)


@router.put("/mesas")
def mover_mesas(sucursal_id: str, datos: MesasIn, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        plano = _plano(conexion, empresa, sucursal_id)
        actuales = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal_id)}
        if len({c.mesa_id for c in datos.mesas}) != len(datos.mesas):
            raise HTTPException(status_code=422, detail="una mesa aparece más de una vez")
        with conexion.transaction():
            nombres_finales = {mid: m["nombre"] for mid, m in actuales.items()}
            for c in datos.mesas:
                if c.mesa_id not in actuales:
                    raise HTTPException(status_code=404, detail=f"la mesa {c.mesa_id} no existe en este local")
                if c.nombre is not None:
                    nombres_finales[c.mesa_id] = " ".join(c.nombre.split())[:40]
            exigir_nombres_mesa_unicos(nombres_finales)
            cambiaron = [c.mesa_id for c in datos.mesas if nombres_finales[c.mesa_id] != actuales[c.mesa_id]["nombre"]]
            if cambiaron:
                reservar_nombres_temporales(conexion, empresa, sucursal_id, cambiaron)
            for c in datos.mesas:
                m = actuales[c.mesa_id]
                nuevo = {k: getattr(c, k) if getattr(c, k) is not None else m[k] for k in ("nombre", "ancho_cm", "alto_cm", "forma", "rotacion", "asientos", "activa")}
                nuevo["nombre"] = nombres_finales[c.mesa_id]
                x, y = (None, None) if c.quitar_posicion else ((c.pos_x, c.pos_y) if c.pos_x is not None else (m["pos_x"], m["pos_y"]))
                if x is not None and not _dentro(plano, x, y, nuevo["ancho_cm"], nuevo["alto_cm"]):
                    raise HTTPException(status_code=422, detail=f"la mesa «{nuevo['nombre']}» queda fuera del local")
                if nuevo["activa"] is False and m["activa"] and _con_cuenta_abierta(conexion, empresa, sucursal_id, c.mesa_id):
                    raise HTTPException(status_code=409, detail=f"«{m['nombre']}» tiene una cuenta abierta: ciérrala antes de guardar la mesa")
                conexion.execute(
                    "UPDATE mesas SET nombre = %s, pos_x = %s, pos_y = %s, ancho_cm = %s, alto_cm = %s, forma = %s, rotacion = %s, asientos = %s, activa = %s "
                    "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (nuevo["nombre"], x, y, nuevo["ancho_cm"], nuevo["alto_cm"], nuevo["forma"], nuevo["rotacion"], nuevo["asientos"], nuevo["activa"], empresa, sucursal_id, c.mesa_id))
            _auditar(conexion, empresa, sucursal_id, actor, "mover_mesas", "mesas", sucursal_id, {"mesas": [c.mesa_id for c in datos.mesas]})
        return {"actualizadas": len(datos.mesas), "mesas": _mesas(conexion, empresa, sucursal_id)}


@router.post("/mesas")
def agregar_mesa(sucursal_id: str, datos: MesaNueva, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        plano = _plano(conexion, empresa, sucursal_id)
        if not _dentro(plano, datos.pos_x, datos.pos_y, datos.ancho_cm, datos.alto_cm):
            raise HTTPException(status_code=422, detail="la mesa queda fuera del local")
        with conexion.transaction():
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa, sucursal_id))
            # AGREGAR suma al salón una mesa que ya existe y está pendiente (la siguiente en orden). Solo si no queda ninguna
            # se CREA una nueva: así no se multiplican mesas mientras hay otras sin ubicar.
            pendientes = [] if datos.nombre else _pendientes(conexion, empresa, sucursal_id)
            if pendientes:
                mesa_id = pendientes[0]
                _sumar_pendiente(conexion, empresa, sucursal_id, mesa_id, datos.pos_x, datos.pos_y, datos.ancho_cm, datos.alto_cm)
                _auditar(conexion, empresa, sucursal_id, actor, "sumar_mesa", "mesa", mesa_id, {"pos": [datos.pos_x, datos.pos_y]})
                origen = "pendiente"
            else:
                exigir_cupo_mesas(conexion, empresa, sucursal_id, 1)
                numero = _siguiente_id(conexion, empresa, sucursal_id)
                mesa_id = f"M{numero}"
                if datos.nombre:
                    nombre = exigir_nombre_mesa_libre(conexion, empresa, sucursal_id, datos.nombre)
                else:
                    nombre = siguiente_nombre_mesa(conexion, empresa, sucursal_id)
                conexion.execute(
                    "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, forma, asientos) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (empresa, sucursal_id, mesa_id, nombre, datos.pos_x, datos.pos_y, datos.ancho_cm, datos.alto_cm, datos.forma, datos.asientos))
                _auditar(conexion, empresa, sucursal_id, actor, "agregar_mesa", "mesa", mesa_id, {"nombre": nombre, "pos": [datos.pos_x, datos.pos_y]})
                origen = "nueva"
        return {**next(m for m in _mesas(conexion, empresa, sucursal_id) if m["mesa_id"] == mesa_id), "origen": origen}


@router.post("/mesas/lote")
def agregar_mesas(sucursal_id: str, datos: MesasNuevas, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Varias mesas nuevas de una vez (todo o nada), cada una con su posición."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        plano = _plano(conexion, empresa, sucursal_id)
        for d in datos.mesas:
            if not _dentro(plano, d.pos_x, d.pos_y, d.ancho_cm, d.alto_cm):
                raise HTTPException(status_code=422, detail="alguna mesa queda fuera del local")
        creadas, sumadas = [], []
        with conexion.transaction():
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa, sucursal_id))
            # Primero se suman las pendientes, en orden; solo las que faltan se crean.
            pendientes = _pendientes(conexion, empresa, sucursal_id)
            por_sumar = [d for d in datos.mesas if not d.nombre][:len(pendientes)]
            exigir_cupo_mesas(conexion, empresa, sucursal_id, len(datos.mesas) - len(por_sumar))
            numero = _siguiente_id(conexion, empresa, sucursal_id)
            for d in datos.mesas:
                if not d.nombre and pendientes:
                    mesa_id = pendientes.pop(0)
                    _sumar_pendiente(conexion, empresa, sucursal_id, mesa_id, d.pos_x, d.pos_y, d.ancho_cm, d.alto_cm)
                    sumadas.append(mesa_id)
                    creadas.append(mesa_id)
                    continue
                mesa_id = f"M{numero}"
                if d.nombre:
                    nombre = exigir_nombre_mesa_libre(conexion, empresa, sucursal_id, d.nombre)
                else:
                    nombre = siguiente_nombre_mesa(conexion, empresa, sucursal_id)
                conexion.execute(
                    "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, forma, asientos) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (empresa, sucursal_id, mesa_id, nombre, d.pos_x, d.pos_y, d.ancho_cm, d.alto_cm, d.forma, d.asientos))
                creadas.append(mesa_id)
                numero += 1
            _auditar(conexion, empresa, sucursal_id, actor, "agregar_mesas", "mesas", sucursal_id, {"creadas": [i for i in creadas if i not in sumadas], "sumadas": sumadas})
        todas = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal_id)}
        return {"creadas": [{**todas[i], "origen": "pendiente" if i in sumadas else "nueva"} for i in creadas]}


@router.post("/mesas/eliminar")
def eliminar_mesas(sucursal_id: str, datos: MesasAEliminar, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Elimina varias mesas sin uso de una vez (todo o nada). Para mesas creadas por error; las que tienen historial se guardan fuera del salón."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        ids = _eliminar_mesas(conexion, empresa, sucursal_id, actor, datos.mesa_ids)
        return {"eliminadas": ids, "mesas": _mesas(conexion, empresa, sucursal_id)}


@router.delete("/mesas/{mesa_id}")
def eliminar_mesa(sucursal_id: str, mesa_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Elimina una mesa sin uso. Con cuenta abierta, juntada o con historial responde 409 y explica qué hacer."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        ids = _eliminar_mesas(conexion, empresa, sucursal_id, actor, [mesa_id])
        return {"eliminadas": ids, "mesas": _mesas(conexion, empresa, sucursal_id)}


@router.post("/mesas/fusionar")
def fusionar_mesas(sucursal_id: str, datos: FusionIn, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Junta 2 o más mesas en una: ocupa el rectángulo que cubre a todas y suma sus asientos. Las originales quedan guardadas y se pueden separar.
    No se juntan mesas con una cuenta abierta (juntar cuentas es otra operación)."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        if len(set(datos.mesa_ids)) != len(datos.mesa_ids):
            raise HTTPException(status_code=422, detail="una mesa aparece más de una vez")
        actuales = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal_id)}
        elegidas = []
        for i in datos.mesa_ids:
            m = actuales.get(i)
            if m is None:
                raise HTTPException(status_code=404, detail=f"la mesa {i} no existe en este local")
            if not m["activa"] or m["pos_x"] is None:
                raise HTTPException(status_code=422, detail=f"«{m['nombre']}» no está en el salón")
            elegidas.append(m)
        with conexion.transaction():
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa, sucursal_id))
            exigir_cupo_mesas(conexion, empresa, sucursal_id, 1)
            for m in elegidas:
                if _con_cuenta_abierta(conexion, empresa, sucursal_id, m["mesa_id"]):
                    raise HTTPException(status_code=409, detail=f"«{m['nombre']}» tiene una cuenta abierta: ciérrala antes de juntar las mesas")
            cajas = []
            for m in elegidas:
                g = m["rotacion"] % 180
                w, h = (m["alto_cm"], m["ancho_cm"]) if g == 90 else (m["ancho_cm"], m["alto_cm"])
                cx, cy = m["pos_x"] + m["ancho_cm"] / 2, m["pos_y"] + m["alto_cm"] / 2
                cajas.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2) if g == 90 else (m["pos_x"], m["pos_y"], m["pos_x"] + w, m["pos_y"] + h))
            x0, y0 = int(min(c[0] for c in cajas)), int(min(c[1] for c in cajas))
            ancho, alto = int(max(c[2] for c in cajas)) - x0, int(max(c[3] for c in cajas)) - y0
            if ancho > 400 or alto > 400:
                raise HTTPException(status_code=422, detail="las mesas quedan muy separadas: acércalas antes de juntarlas (máximo 4 m)")
            numero = _siguiente_id(conexion, empresa, sucursal_id)
            nuevo_id = f"M{numero}"
            numeros = [m["nombre"][5:] for m in elegidas]
            preferido = (datos.nombre or ("Mesa " + " + ".join(numeros) if all(m["nombre"].startswith("Mesa ") for m in elegidas) else f"Mesas juntas {numero}"))[:40]
            nombre = nombre_mesa_disponible(conexion, empresa, sucursal_id, preferido)
            conexion.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, forma, rotacion, asientos, fusion_de) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'rectangular', 0, %s, %s)",
                (empresa, sucursal_id, nuevo_id, nombre, x0, y0, max(ancho, 30), max(alto, 30), min(sum(m["asientos"] for m in elegidas), 30), [m["mesa_id"] for m in elegidas]))
            conexion.execute("UPDATE mesas SET activa = false, fusionada_en = %s WHERE empresa_id = %s AND sucursal_id = %s AND id = ANY(%s)", (nuevo_id, empresa, sucursal_id, [m["mesa_id"] for m in elegidas]))
            _auditar(conexion, empresa, sucursal_id, actor, "fusionar_mesas", "mesa", nuevo_id, {"origen": [m["mesa_id"] for m in elegidas], "nombre": nombre})
        todas = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal_id)}
        return {"mesa": todas[nuevo_id], "mesas": list(todas.values())}


@router.post("/mesas/{mesa_id}/separar")
def separar_mesa(sucursal_id: str, mesa_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Deshace una unión: las mesas originales vuelven donde estaban y la mesa unida se guarda (no se borra: puede tener historial)."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        actuales = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal_id)}
        m = actuales.get(mesa_id)
        if m is None:
            raise HTTPException(status_code=404, detail="la mesa no existe en este local")
        if not m["fusion_de"] or not m["activa"]:
            raise HTTPException(status_code=422, detail="esa mesa no está formada por otras")
        with conexion.transaction():
            if _con_cuenta_abierta(conexion, empresa, sucursal_id, mesa_id):
                raise HTTPException(status_code=409, detail=f"«{m['nombre']}» tiene una cuenta abierta: ciérrala antes de separar las mesas")
            conexion.execute("UPDATE mesas SET activa = true, fusionada_en = NULL WHERE empresa_id = %s AND sucursal_id = %s AND id = ANY(%s) AND fusionada_en = %s", (empresa, sucursal_id, m["fusion_de"], mesa_id))
            conexion.execute("UPDATE mesas SET activa = false WHERE empresa_id = %s AND sucursal_id = %s AND id = %s", (empresa, sucursal_id, mesa_id))
            _auditar(conexion, empresa, sucursal_id, actor, "separar_mesas", "mesa", mesa_id, {"origen": m["fusion_de"]})
        return {"mesas": _mesas(conexion, empresa, sucursal_id)}


@router.post("/distribuciones")
def guardar_distribucion(sucursal_id: str, datos: DistribucionIn, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Guarda cómo está el salón ahora. Con un nombre que ya existe, lo reemplaza."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        nombre = datos.nombre.strip()
        if not nombre:
            raise HTTPException(status_code=422, detail="el nombre no puede estar vacío")
        foto = [{k: m[k] for k in COLUMNAS} for m in _mesas(conexion, empresa, sucursal_id)]
        with conexion.transaction():
            previa = conexion.execute("SELECT id FROM distribuciones_salon WHERE empresa_id = %s AND sucursal_id = %s AND nombre = %s", (empresa, sucursal_id, nombre)).fetchone()
            did = previa[0] if previa else "D" + uuid.uuid4().hex[:10]
            conexion.execute(
                "INSERT INTO distribuciones_salon (empresa_id, sucursal_id, id, nombre, mesas, creado_por) VALUES (%s, %s, %s, %s, %s::jsonb, %s) "
                "ON CONFLICT (empresa_id, sucursal_id, id) DO UPDATE SET mesas = EXCLUDED.mesas, creado_por = EXCLUDED.creado_por, creado_en = clock_timestamp()",
                (empresa, sucursal_id, did, nombre, json.dumps(foto), actor.usuario_id))
            _auditar(conexion, empresa, sucursal_id, actor, "guardar_distribucion", "distribucion", did, {"nombre": nombre, "mesas": len(foto), "reemplazo": bool(previa)})
        return {"id": did, "nombre": nombre, "mesas": len(foto), "reemplazo": bool(previa)}


@router.post("/distribuciones/{distribucion_id}/aplicar")
def aplicar_distribucion(sucursal_id: str, distribucion_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Pone cada mesa guardada donde estaba. Una mesa con cuenta abierta no se guarda fuera del salón: se informa y se deja donde está."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        fila = conexion.execute("SELECT nombre, mesas FROM distribuciones_salon WHERE empresa_id = %s AND sucursal_id = %s AND id = %s", (empresa, sucursal_id, distribucion_id)).fetchone()
        if fila is None:
            raise HTTPException(status_code=404, detail="distribución no encontrada")
        nombre, foto = fila
        existentes = {m["mesa_id"]: m for m in _mesas(conexion, empresa, sucursal_id)}
        aplicadas, omitidas = 0, []
        with conexion.transaction():
            ids_foto = [g["mesa_id"] for g in foto if g.get("mesa_id") in existentes]
            if ids_foto:
                reservar_nombres_temporales(conexion, empresa, sucursal_id, ids_foto)
            restauradas = []
            for g in foto:
                m = existentes.get(g["mesa_id"])
                if m is None:
                    omitidas.append({"mesa": g.get("nombre", g["mesa_id"]), "motivo": "ya no existe"})
                    continue
                activa = g["activa"]
                if not activa and m["activa"] and _con_cuenta_abierta(conexion, empresa, sucursal_id, g["mesa_id"]):
                    omitidas.append({"mesa": m["nombre"], "motivo": "tiene una cuenta abierta"})
                    activa = True
                conexion.execute(
                    "UPDATE mesas SET pos_x = %s, pos_y = %s, ancho_cm = %s, alto_cm = %s, forma = %s, rotacion = %s, asientos = %s, activa = %s "
                    "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (g["pos_x"], g["pos_y"], g["ancho_cm"], g["alto_cm"], g["forma"], g["rotacion"], g["asientos"], activa, empresa, sucursal_id, g["mesa_id"]))
                restauradas.append(g)
                aplicadas += 1
            for g in restauradas:
                preferido = " ".join(str(g.get("nombre") or "").split())[:40] or existentes[g["mesa_id"]]["nombre"]
                nombre_final = (
                    preferido
                    if not nombre_mesa_ocupado(conexion, empresa, sucursal_id, preferido, excepto_id=g["mesa_id"])
                    else nombre_mesa_disponible(conexion, empresa, sucursal_id, preferido)
                )
                conexion.execute(
                    "UPDATE mesas SET nombre = %s WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (nombre_final, empresa, sucursal_id, g["mesa_id"]),
                )
            reparar_nombres_duplicados(conexion, empresa, sucursal_id)
            # coherencia de las uniones: una mesa activa ya no está «dentro» de otra, y las originales de una unión activa quedan guardadas
            conexion.execute("UPDATE mesas SET fusionada_en = NULL WHERE empresa_id = %s AND sucursal_id = %s AND activa AND fusionada_en IS NOT NULL", (empresa, sucursal_id))
            conexion.execute("UPDATE mesas o SET activa = false, fusionada_en = u.id FROM mesas u WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.activa "
                             "AND o.empresa_id = u.empresa_id AND o.sucursal_id = u.sucursal_id AND o.id = ANY(u.fusion_de) AND o.activa", (empresa, sucursal_id))
            _auditar(conexion, empresa, sucursal_id, actor, "aplicar_distribucion", "distribucion", distribucion_id, {"nombre": nombre, "aplicadas": aplicadas, "omitidas": len(omitidas)})
        return {"nombre": nombre, "aplicadas": aplicadas, "omitidas": omitidas, "mesas": _mesas(conexion, empresa, sucursal_id)}


@router.delete("/distribuciones/{distribucion_id}")
def borrar_distribucion(sucursal_id: str, distribucion_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        with conexion.transaction():
            n = conexion.execute("DELETE FROM distribuciones_salon WHERE empresa_id = %s AND sucursal_id = %s AND id = %s RETURNING nombre", (empresa, sucursal_id, distribucion_id)).fetchone()
            if n is None:
                raise HTTPException(status_code=404, detail="distribución no encontrada")
            _auditar(conexion, empresa, sucursal_id, actor, "borrar_distribucion", "distribucion", distribucion_id, {"nombre": n[0]})
        return {"borrada": distribucion_id}


# --- Operación en vivo (#223): equipo, responsable, estado, comensales, Club ---

class AsignacionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario_id: StrictStr | None = Field(default=None, min_length=1, max_length=64)


class EstadoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    estado: Literal[
        "libre", "esperando_atencion", "en_preparacion", "lista_retiro", "servida",
        "cuenta_pedida", "por_limpiar"
    ]


class TrasladoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesa_destino_id: StrictStr = Field(min_length=1, max_length=40)


class UnirCuentasIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mesa_ids: list[StrictStr] = Field(min_length=2, max_length=12)
    mesa_destino_id: StrictStr = Field(min_length=1, max_length=40)


class HorarioDiaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    apertura: StrictStr = Field(default="08:00", min_length=4, max_length=5)
    cierre: StrictStr = Field(default="22:00", min_length=4, max_length=5)
    cerrado: StrictBool = False

    @model_validator(mode="after")
    def _hhmm_y_orden(self):
        if self.cerrado:
            return self
        patron = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
        if not patron.match(self.apertura) or not patron.match(self.cierre):
            raise ValueError("indica apertura y cierre en formato HH:MM (00:00–23:59)")
        if self.cierre <= self.apertura:
            raise ValueError("el cierre debe ser posterior a la apertura")
        return self


class ParametrosSalonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    horarios: list[HorarioDiaIn] | None = Field(default=None, min_length=7, max_length=7)
    permanencia_ambar_min: StrictInt | None = Field(default=None, ge=5, le=240)
    permanencia_alerta_min: StrictInt | None = Field(default=None, ge=10, le=480)
    espera_sin_pedido_min: StrictInt | None = Field(default=None, ge=1, le=120)
    cocina_min: StrictInt | None = Field(default=None, ge=1, le=180)


class ComensalesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    comensales: StrictInt = Field(ge=1, le=30)


class ClienteMesaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    socio_id: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    cliente_id: StrictStr | None = Field(default=None, min_length=1, max_length=64)
    telefono: StrictStr | None = Field(default=None, min_length=8, max_length=40)
    nombre: StrictStr | None = Field(default=None, min_length=2, max_length=120)
    run: StrictStr | None = Field(default=None, max_length=20)
    correo: StrictStr | None = Field(default=None, max_length=120)
    consentimiento_whatsapp: StrictBool | None = None
    inscribir_club: StrictBool | None = None
    preferencias: StrictStr | None = Field(default=None, max_length=240)


@router.get("/equipo")
def equipo_salon(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    from .salon_vivo import SalonVivo

    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return {"equipo": vivo.equipo_salon(actor, empresa, sucursal_id)}


@router.get("/socios")
def buscar_socios_salon(
    sucursal_id: str,
    q: str = "",
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Búsqueda de socios del Club para vincular en la ficha de mesa."""
    from .salon_vivo import SalonVivo

    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return {"socios": vivo.buscar_socios_club(actor, empresa, sucursal_id, q)}


@router.get("/socios/{socio_id}")
def ficha_socio_salon(
    sucursal_id: str,
    socio_id: str,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Ficha rápida del socio para el salón (saldo vigente, visitas, favoritos)."""
    from .salon_vivo import SalonVivo

    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.ficha_socio_salon(actor, empresa, sucursal_id, socio_id)


@router.get("/parametros")
def obtener_parametros_salon(
    sucursal_id: str,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.obtener_parametros(actor, empresa, sucursal_id)


@router.put("/parametros")
def actualizar_parametros_salon(
    sucursal_id: str,
    datos: ParametrosSalonIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        horarios = [h.model_dump() for h in datos.horarios] if datos.horarios is not None else None
        return vivo.actualizar_parametros(
            actor, empresa, sucursal_id,
            horarios=horarios,
            permanencia_ambar_min=datos.permanencia_ambar_min,
            permanencia_alerta_min=datos.permanencia_alerta_min,
            espera_sin_pedido_min=datos.espera_sin_pedido_min,
            cocina_min=datos.cocina_min,
            clave=clave,
        )


@router.post("/mesas/unir-cuentas")
def unir_cuentas_salon(
    sucursal_id: str,
    datos: UnirCuentasIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.unir_cuentas(
            actor, empresa, sucursal_id, datos.mesa_ids, datos.mesa_destino_id, clave=clave,
        )


@router.post("/mesas/{mesa_id}/responsable")
def asignar_responsable(
    sucursal_id: str,
    mesa_id: str,
    datos: AsignacionIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.asignar_responsable(actor, empresa, sucursal_id, mesa_id, datos.usuario_id, clave=clave)


@router.post("/mesas/{mesa_id}/estado")
def fijar_estado_mesa(
    sucursal_id: str,
    mesa_id: str,
    datos: EstadoIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.fijar_estado(actor, empresa, sucursal_id, mesa_id, datos.estado, clave=clave)


@router.post("/mesas/{mesa_id}/comensales")
def fijar_comensales(
    sucursal_id: str,
    mesa_id: str,
    datos: ComensalesIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.fijar_comensales(actor, empresa, sucursal_id, mesa_id, datos.comensales, clave=clave)


@router.post("/mesas/{mesa_id}/cliente")
def vincular_cliente_mesa(
    sucursal_id: str,
    mesa_id: str,
    datos: ClienteMesaIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.vincular_cliente(
            actor, empresa, sucursal_id, mesa_id,
            socio_id=datos.socio_id, cliente_id=datos.cliente_id,
            telefono=datos.telefono, nombre=datos.nombre,
            run=datos.run, correo=datos.correo,
            consentimiento_whatsapp=datos.consentimiento_whatsapp,
            inscribir_club=datos.inscribir_club,
            preferencias=datos.preferencias, clave=clave,
        )


@router.post("/mesas/{mesa_id}/cuenta-pedida")
def marcar_cuenta_pedida(
    sucursal_id: str,
    mesa_id: str,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.cuenta_pedida(actor, empresa, sucursal_id, mesa_id, clave=clave)


@router.post("/mesas/{mesa_id}/trasladar")
def trasladar_mesa_salon(
    sucursal_id: str,
    mesa_id: str,
    datos: TrasladoIn,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    from .salon_vivo import SalonVivo

    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, SalonVivo) as (vivo, actor, empresa):
        return vivo.trasladar_mesa(
            actor, empresa, sucursal_id, mesa_id, datos.mesa_destino_id, clave=clave,
        )
