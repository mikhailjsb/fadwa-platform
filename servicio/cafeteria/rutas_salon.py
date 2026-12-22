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

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, model_validator

from ..rutas import comun
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/salon")

FORMAS = ("cuadrada", "redonda", "rectangular")
TIPOS = ("meson", "vitrina", "caja", "refrigerador", "lavafondo", "horno", "cafetera", "estante", "bano", "zona_espera", "puerta", "otro")
COLUMNAS = ("mesa_id", "nombre", "pos_x", "pos_y", "ancho_cm", "alto_cm", "forma", "rotacion", "asientos", "activa")


class Elemento(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: Literal[TIPOS]  # type: ignore[valid-type]
    nombre: StrictStr = Field(min_length=1, max_length=60)
    x: StrictInt = Field(ge=0, le=5000)
    y: StrictInt = Field(ge=0, le=5000)
    ancho: StrictInt = Field(ge=10, le=2000)
    alto: StrictInt = Field(ge=10, le=2000)


class PlanoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ancho_cm: StrictInt = Field(ge=200, le=5000)
    alto_cm: StrictInt = Field(ge=200, le=5000)
    elementos: list[Elemento] = Field(default_factory=list, max_length=80)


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


class DistribucionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: StrictStr = Field(min_length=1, max_length=60)


def _auditar(conexion, empresa, sucursal, actor, accion, entidad, entidad_id, datos):
    conexion.execute(
        "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
        (empresa, sucursal, actor.usuario_id, accion, entidad, entidad_id, "", json.dumps(datos, ensure_ascii=False, default=str)))


def _mesas(conexion, empresa, sucursal) -> list[dict]:
    filas = conexion.execute(
        "SELECT m.id, m.nombre, m.pos_x, m.pos_y, m.ancho_cm, m.alto_cm, m.forma, m.rotacion, m.asientos, m.activa, c.id, c.total_clp - c.pagado_clp FROM mesas m "
        "LEFT JOIN cuentas c ON c.empresa_id = m.empresa_id AND c.sucursal_id = m.sucursal_id AND c.mesa_id = m.id AND c.estado = 'abierta' "
        "WHERE m.empresa_id = %s AND m.sucursal_id = %s ORDER BY m.nombre", (empresa, sucursal)).fetchall()
    return [dict(zip(COLUMNAS + ("cuenta_id", "saldo_clp"), f)) for f in filas]


def _plano(conexion, empresa, sucursal):
    f = conexion.execute("SELECT ancho_cm, alto_cm, elementos FROM planos_salon WHERE empresa_id = %s AND sucursal_id = %s", (empresa, sucursal)).fetchone()
    return None if f is None else {"ancho_cm": f[0], "alto_cm": f[1], "elementos": f[2]}


def _con_cuenta_abierta(conexion, empresa, sucursal, mesa_id) -> bool:
    return conexion.execute("SELECT 1 FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND estado = 'abierta'", (empresa, sucursal, mesa_id)).fetchone() is not None


def _dentro(plano, x, y, ancho, alto) -> bool:
    return plano is None or (x + ancho <= plano["ancho_cm"] + 1 and y + alto <= plano["alto_cm"] + 1)


@router.get("")
def ver_salon(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)
        dist = conexion.execute("SELECT id, nombre, creado_en FROM distribuciones_salon WHERE empresa_id = %s AND sucursal_id = %s ORDER BY nombre", (empresa, sucursal_id)).fetchall()
        return {"plano": _plano(conexion, empresa, sucursal_id), "mesas": _mesas(conexion, empresa, sucursal_id),
                "distribuciones": [{"id": i, "nombre": n, "creado_en": c.isoformat()} for i, n, c in dist]}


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
            for c in datos.mesas:
                if c.mesa_id not in actuales:
                    raise HTTPException(status_code=404, detail=f"la mesa {c.mesa_id} no existe en este local")
                m = actuales[c.mesa_id]
                nuevo = {k: getattr(c, k) if getattr(c, k) is not None else m[k] for k in ("nombre", "ancho_cm", "alto_cm", "forma", "rotacion", "asientos", "activa")}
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
            ids = [f[0] for f in conexion.execute("SELECT id FROM mesas WHERE empresa_id = %s AND sucursal_id = %s", (empresa, sucursal_id)).fetchall()]
            numero = max([int(m.group(1)) for i in ids if (m := re.fullmatch(r"M(\d+)", i))] + [0]) + 1
            mesa_id, nombre = f"M{numero}", datos.nombre or f"Mesa {numero}"
            conexion.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, forma, asientos) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (empresa, sucursal_id, mesa_id, nombre, datos.pos_x, datos.pos_y, datos.ancho_cm, datos.alto_cm, datos.forma, datos.asientos))
            _auditar(conexion, empresa, sucursal_id, actor, "agregar_mesa", "mesa", mesa_id, {"nombre": nombre, "pos": [datos.pos_x, datos.pos_y]})
        return next(m for m in _mesas(conexion, empresa, sucursal_id) if m["mesa_id"] == mesa_id)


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
                    "UPDATE mesas SET nombre = %s, pos_x = %s, pos_y = %s, ancho_cm = %s, alto_cm = %s, forma = %s, rotacion = %s, asientos = %s, activa = %s "
                    "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (g["nombre"], g["pos_x"], g["pos_y"], g["ancho_cm"], g["alto_cm"], g["forma"], g["rotacion"], g["asientos"], activa, empresa, sucursal_id, g["mesa_id"]))
                aplicadas += 1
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
