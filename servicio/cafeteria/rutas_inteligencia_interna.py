"""API de inteligencia comercial interna y estadísticas D-14 (RF-075, RF-053, SDD-12), prefijo `/cafeteria/inteligencia`."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response

from ..rutas import comun
from .exportaciones import respuesta_tabla
from .inteligencia_interna import InteligenciaInterna
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/inteligencia")


@router.get("/sucursales/{sucursal_id}/comercial")
def reporte_comercial(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    canal: str | None = Query(default=None, pattern="^(pos|qr_publico|virtual|credito)$"),
    hora: int | None = Query(default=None, ge=0, le=23),
    estacion: str | None = Query(default=None, pattern="^(barra|cocina|vitrina)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaInterna) as (intel, actor, empresa):
        return intel.reporte_comercial(actor, empresa, sucursal_id, desde=desde, hasta=hasta, canal=canal, hora=hora, estacion=estacion)


@router.get("/sucursales/{sucursal_id}/estadisticas")
def estadisticas_d14(
    sucursal_id: str,
    agrupar_por: str = Query(default="dia", pattern="^(dia|semana|mes|hora|tipo)$"),
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaInterna) as (intel, actor, empresa):
        return intel.estadisticas_d14(actor, empresa, sucursal_id, agrupar_por=agrupar_por, desde=desde, hasta=hasta)


@router.get("/sucursales/{sucursal_id}/resumen-diario")
def resumen_diario(
    sucursal_id: str,
    fecha: date | None = Query(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaInterna) as (intel, actor, empresa):
        return intel.resumen_diario(actor, empresa, sucursal_id, fecha=fecha)


@router.get("/sucursales/{sucursal_id}/exportar.csv")
def exportar_csv(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    canal: str | None = Query(default=None, pattern="^(pos|qr_publico|virtual|credito)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> Response:
    with _nucleo(sesion, conexion, InteligenciaInterna) as (intel, actor, empresa):
        contenido = intel.exportar_csv(actor, empresa, sucursal_id, desde=desde, hasta=hasta, canal=canal)
    nombre = f"inteligencia_{sucursal_id}.csv".replace("/", "-")
    return Response(
        content=contenido,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/sucursales/{sucursal_id}/exportar.xlsx")
def exportar_xlsx(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    canal: str | None = Query(default=None, pattern="^(pos|qr_publico|virtual|credito)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> Response:
    from .documentos_pdf import cargar_identidad, formato_pesos

    with _nucleo(sesion, conexion, InteligenciaInterna) as (intel, actor, empresa):
        encabezado, filas = intel.filas_exportacion(actor, empresa, sucursal_id, desde=desde, hasta=hasta, canal=canal)
        try:
            identidad = cargar_identidad(
                conexion, empresa, sucursal_id,
                usuario=getattr(sesion, "nombre", None) or actor.usuario_id,
            )
        except LookupError:
            identidad = None
    ventas = sum((f[7] or 0) for f in filas if isinstance(f[7], (int, float)))
    periodo = None
    if desde or hasta:
        periodo = f"{desde or '…'} a {hasta or '…'}"
        if canal:
            periodo += f" · canal {canal}"
    elif canal:
        periodo = f"Canal: {canal}"
    return respuesta_tabla(
        f"inteligencia_{sucursal_id}", encabezado, filas, "xlsx",
        titulo="Ventas y márgenes", hoja="Ventas y márgenes",
        identidad=identidad, periodo=periodo,
        glosa=[("Productos", str(len(filas))), ("Ventas netas", formato_pesos(ventas)),
               ("Canal", canal or "todos")],
        orientacion="landscape",
        mensaje_vacio="Sin ventas en el período consultado",
    )


@router.get("/sucursales/{sucursal_id}/exportar.pdf")
def exportar_pdf(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    canal: str | None = Query(default=None, pattern="^(pos|qr_publico|virtual|credito)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> Response:
    from .documentos_pdf import cargar_identidad, formato_pesos

    with _nucleo(sesion, conexion, InteligenciaInterna) as (intel, actor, empresa):
        encabezado, filas = intel.filas_exportacion(actor, empresa, sucursal_id, desde=desde, hasta=hasta, canal=canal)
        try:
            identidad = cargar_identidad(
                conexion, empresa, sucursal_id,
                usuario=getattr(sesion, "nombre", None) or actor.usuario_id,
            )
        except LookupError:
            identidad = None
    ventas = sum((f[7] or 0) for f in filas if isinstance(f[7], (int, float)))
    periodo = None
    if desde or hasta:
        periodo = f"{desde or '…'} a {hasta or '…'}"
        if canal:
            periodo += f" · canal {canal}"
    elif canal:
        periodo = f"Canal: {canal}"
    return respuesta_tabla(
        f"inteligencia_{sucursal_id}", encabezado, filas, "pdf",
        titulo="Ventas y márgenes", hoja="Ventas y márgenes",
        identidad=identidad, periodo=periodo,
        glosa=[("Productos", str(len(filas))), ("Ventas netas", formato_pesos(ventas)),
               ("Canal", canal or "todos")],
        orientacion="landscape",
        mensaje_vacio="Sin ventas en el período consultado",
    )

