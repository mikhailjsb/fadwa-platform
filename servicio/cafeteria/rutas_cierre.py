"""Cierre de caja estructurado: ítems configurables, montos del cierre, voucher, evidencia, personas del turno, propinas del mes y plantillas
de impresión (specs/cierre-caja-getnet-fundacion-propinas.md)."""
from __future__ import annotations

import csv
import io
from contextlib import contextmanager

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from ..rutas import comun
from .caja import DatoInvalido
from .cierre_estructurado import CierreEstructurado, MAXIMO_EVIDENCIA
from .rutas import _nucleo
from .exportaciones import escritor_csv

router = APIRouter(prefix="/cafeteria/cierre")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Concepto(_Estricto):
    nombre: str = Field(min_length=1, max_length=60)
    grupo: str | None = None
    naturaleza: str | None = None
    rol: str | None = None
    con_cantidad: bool | None = None
    orden: int | None = Field(default=None, ge=0, le=1000)
    activo: bool | None = None


class Partidas(_Estricto):
    partidas: list[dict] = Field(min_length=1, max_length=40)
    nota: str | None = Field(default=None, max_length=500)
    origen: str = "manual"


class Titular(_Estricto):
    nombre: str = Field(min_length=1, max_length=80)
    tipo: str | None = None
    afecta_iva: bool | None = None
    documento: str | None = Field(default=None, max_length=200)
    activo: bool | None = None


class AsignarTitular(_Estricto):
    titular_id: str = Field(min_length=2, max_length=40)


class Personas(_Estricto):
    usuario_ids: list[str] = Field(max_length=30)


@contextmanager
def _cierre(sesion, conexion):
    try:
        with _nucleo(sesion, conexion, CierreEstructurado) as contexto:
            yield contexto
    except DatoInvalido as error:
        raise HTTPException(status_code=422, detail=str(error))


@router.get("/{sucursal_id}/conceptos")
def conceptos(sucursal_id: str, todos: bool = False, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    """Los ítems del cierre de la empresa (crédito, débito, propinas, Fundación…)."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.conceptos(actor, empresa, sucursal_id, incluir_inactivos=todos)


@router.put("/conceptos/{concepto_id}")
def definir_concepto(concepto_id: str, datos: Concepto, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Crea o cambia un ítem del cierre. Gerencia y Administración."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.definir_concepto(actor, empresa, concepto_id, datos.nombre, grupo=datos.grupo, naturaleza=datos.naturaleza, rol=datos.rol,
                                  con_cantidad=datos.con_cantidad, orden=datos.orden, activo=datos.activo)


@router.get("/{sucursal_id}/titulares")
def titulares(sucursal_id: str, todos: bool = False, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Los titulares de venta (Fadwa, la Fundación…) y a quién pertenece cada producto."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return {"titulares": c.titulares(actor, empresa, sucursal_id, incluir_inactivos=todos), "productos": c.productos_con_titular(actor, empresa, sucursal_id)}


@router.put("/titulares/{titular_id}")
def definir_titular(titular_id: str, datos: Titular, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Crea o cambia un titular de venta: nombre, si es propio o de un tercero, IVA y documento. Gerencia y Administración."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.definir_titular(actor, empresa, titular_id, datos.nombre, tipo=datos.tipo, afecta_iva=datos.afecta_iva, documento=datos.documento, activo=datos.activo)


@router.put("/productos/{producto_id}/titular")
def asignar_titular(producto_id: str, datos: AsignarTitular, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.asignar_titular(actor, empresa, producto_id, datos.titular_id)


@router.get("/{sucursal_id}/terceros")
def liquidacion(sucursal_id: str, titular_id: str = Query(min_length=2, max_length=40), mes: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
                formato: str = Query(default="json", pattern="^(json|csv)$"), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)):
    """Liquidación del mes de un tercero (la Fundación): lo recaudado por producto y por día, para rendirle."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        datos = c.liquidacion_mes(actor, empresa, sucursal_id, mes, titular_id)
    if formato == "json":
        return datos
    salida = io.StringIO()
    w = escritor_csv(salida)
    w.writerow([f"Liquidación {datos['titular']['nombre']}", mes])
    w.writerow(["Producto", "Unidades", "Monto recaudado (CLP)"])
    for p in datos["productos"]:
        w.writerow([p["nombre"], p["unidades"], p["monto_clp"]])
    w.writerow(["Total", datos["unidades"], datos["total_clp"]])
    if "neto_clp" in datos:
        w.writerow(["Neto", "", datos["neto_clp"]]); w.writerow(["IVA", "", datos["iva_clp"]])
    return Response("﻿" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="liquidacion-{titular_id}-{mes}.csv"', "Cache-Control": "no-store"})


@router.get("/{sucursal_id}/personal")
def personal(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.personal(actor, empresa, sucursal_id)


@router.get("/turnos/{turno_id}")
def estado(turno_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """El cierre del turno por bloques: efectivo, tarjeta (voucher), transferencias, Fundación, propinas, personas y validaciones."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.estado(actor, empresa, turno_id)


@router.put("/turnos/{turno_id}/partidas")
def partidas(turno_id: str, datos: Partidas, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Anota o corrige montos del cierre. Corregir un monto ya anotado exige `nota` (queda el historial)."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.registrar_partidas(actor, empresa, turno_id, datos.partidas, nota=datos.nota, origen=datos.origen)


@router.put("/turnos/{turno_id}/personas")
def personas(turno_id: str, datos: Personas, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.definir_personas(actor, empresa, turno_id, datos.usuario_ids)


@router.post("/turnos/{turno_id}/evidencias")
async def subir_evidencia(turno_id: str, archivo: UploadFile = File(...), tipo: str = Form(...), nota: str | None = Form(default=None),
                          sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Guarda el voucher o el comprobante tal como llega (foto o PDF, hasta 10 MB). No se modifica nunca."""
    contenido = await archivo.read(MAXIMO_EVIDENCIA + 1)
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.subir_evidencia(actor, empresa, turno_id, tipo, archivo.filename or "voucher", archivo.content_type or "", contenido, nota)


@router.post("/turnos/{turno_id}/leer-voucher")
async def leer_voucher(turno_id: str, archivo: UploadFile = File(...), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Guarda el voucher de Getnet tal cual y lo lee con el proveedor de visión: devuelve montos SUGERIDOS (no entran al cierre hasta confirmarlos)."""
    contenido = await archivo.read(MAXIMO_EVIDENCIA + 1)
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.leer_voucher(actor, empresa, turno_id, archivo.filename or "voucher", archivo.content_type or "", contenido)


@router.get("/lectura-voucher")
def estado_lectura(sesion=Depends(comun.requerir_sesion)) -> dict:
    """¿Está activa la lectura automática del voucher? (depende del proveedor de visión configurado)"""
    from .. import vision
    return vision.estado()


@router.get("/turnos/{turno_id}/evidencias/{evidencia_id}")
def ver_evidencia(turno_id: str, evidencia_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> Response:
    with _cierre(sesion, conexion) as (c, actor, empresa):
        e = c.evidencia(actor, empresa, turno_id, evidencia_id)
    return Response(e["contenido"], media_type=e["mime"], headers={
        "Content-Disposition": 'inline; filename="evidencia"', "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "ETag": e["sha256"]})


@router.get("/{sucursal_id}/propinas")
def propinas(sucursal_id: str, mes: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), formato: str = Query(default="json", pattern="^(json|csv)$"),
             sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)):
    """Propinas del mes: lo contado por turno repartido entre las personas de ese turno."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        datos = c.propinas_mes(actor, empresa, sucursal_id, mes)
    if formato == "json":
        return datos
    salida = io.StringIO()
    w = escritor_csv(salida)
    w.writerow(["Persona", "Turnos", "Propinas del mes (CLP)"])
    for p in datos["personas"]:
        w.writerow([p["nombre"], p["turnos"], p["total_clp"]])
    if datos["sin_asignar_clp"]:
        w.writerow(["Sin personas asignadas al turno", "", datos["sin_asignar_clp"]])
    w.writerow(["Total", "", datos["total_clp"]])
    return Response("﻿" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="propinas-{mes}.csv"', "Cache-Control": "no-store"})


@router.get("/{sucursal_id}/plantillas/{tipo}")
def plantilla(sucursal_id: str, tipo: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.plantilla(actor, empresa, tipo, sucursal_id)


@router.put("/plantillas/{tipo}")
def definir_plantilla(tipo: str, datos: dict, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Papel, copias, textos y secciones del documento. Gerencia y Administración."""
    with _cierre(sesion, conexion) as (c, actor, empresa):
        return c.definir_plantilla(actor, empresa, tipo, datos)
