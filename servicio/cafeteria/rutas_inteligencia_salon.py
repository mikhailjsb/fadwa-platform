"""API de Inteligencia de Salón (#223), prefijo `/cafeteria/inteligencia`."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ..rutas import comun
from .exportaciones import respuesta_tabla
from .inteligencia_salon import InteligenciaSalon
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/inteligencia")


@router.get("/sucursales/{sucursal_id}/salon")
def reporte_salon(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    zona: str | None = Query(default=None, max_length=60),
    turno: str | None = Query(default=None, pattern="^(manana|tarde|noche|todo)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaSalon) as (intel, actor, empresa):
        return intel.reporte(
            actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
        )


@router.get("/sucursales/{sucursal_id}/salon/exportar.csv")
def exportar_salon_csv(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    zona: str | None = Query(default=None, max_length=60),
    turno: str | None = Query(default=None, pattern="^(manana|tarde|noche|todo)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
):
    with _nucleo(sesion, conexion, InteligenciaSalon) as (intel, actor, empresa):
        encabezado, filas = intel.filas_exportacion(
            actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
        )
    return respuesta_tabla(f"inteligencia_salon_{sucursal_id}", encabezado, filas, "csv", titulo="Inteligencia de Salón")


@router.get("/sucursales/{sucursal_id}/salon/exportar.xlsx")
def exportar_salon_xlsx(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    zona: str | None = Query(default=None, max_length=60),
    turno: str | None = Query(default=None, pattern="^(manana|tarde|noche|todo)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
):
    with _nucleo(sesion, conexion, InteligenciaSalon) as (intel, actor, empresa):
        encabezado, filas = intel.filas_exportacion(
            actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
        )
    return respuesta_tabla(f"inteligencia_salon_{sucursal_id}", encabezado, filas, "xlsx", titulo="Inteligencia de Salón")
