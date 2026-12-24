"""API de Inteligencia de Salón (#223), prefijo `/cafeteria/inteligencia`."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ..rutas import comun
from .exportaciones import celda, respuesta_tabla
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
    from .documentos_pdf import cargar_identidad

    with _nucleo(sesion, conexion, InteligenciaSalon) as (intel, actor, empresa):
        encabezado, filas = intel.filas_exportacion(
            actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
        )
        try:
            identidad = cargar_identidad(
                conexion, empresa, sucursal_id,
                usuario=getattr(sesion, "nombre", None) or actor.usuario_id,
            )
        except LookupError:
            identidad = None
    periodo = None
    if desde or hasta:
        periodo = f"{desde or '…'} a {hasta or '…'}"
    return respuesta_tabla(
        f"inteligencia_salon_{sucursal_id}", encabezado, filas, "xlsx",
        titulo="Inteligencia de Salón", hoja="Inteligencia salón",
        identidad=identidad, periodo=periodo,
        mensaje_vacio="Sin visitas de salón en el período consultado",
    )


def _json_seguro(filas: list[dict]) -> list[dict]:
    """Aplica la misma neutralización de fórmulas que el CSV a textos exportables."""
    out = []
    for fila in filas:
        limpia = {}
        for k, v in fila.items():
            if isinstance(v, str):
                limpia[k] = celda(v)
            else:
                limpia[k] = v
        out.append(limpia)
    return out


@router.get("/sucursales/{sucursal_id}/salon/exportar-visitas.csv")
def exportar_visitas_csv(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    zona: str | None = Query(default=None, max_length=60),
    turno: str | None = Query(default=None, pattern="^(manana|tarde|noche|todo)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
):
    with _nucleo(sesion, conexion, InteligenciaSalon) as (intel, actor, empresa):
        encabezado, filas, _ = intel.exportar_visitas(
            actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
        )
    return respuesta_tabla(
        f"inteligencia_salon_visitas_{sucursal_id}", encabezado, filas, "csv",
        titulo="Visitas de salón",
    )


@router.get("/sucursales/{sucursal_id}/salon/exportar-visitas.json")
def exportar_visitas_json(
    sucursal_id: str,
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    zona: str | None = Query(default=None, max_length=60),
    turno: str | None = Query(default=None, pattern="^(manana|tarde|noche|todo)$"),
    nivel: str | None = Query(default=None, pattern="^(visita|linea)$"),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaSalon) as (intel, actor, empresa):
        cuerpo: dict = {"sucursal_id": sucursal_id, "nivel": nivel or "visita_y_linea"}
        if nivel in (None, "visita"):
            _, _, visitas = intel.exportar_visitas(
                actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
            )
            cuerpo["visitas"] = _json_seguro(visitas)
        if nivel in (None, "linea"):
            _, _, lineas = intel.exportar_lineas(
                actor, empresa, sucursal_id, desde=desde, hasta=hasta, zona=zona, turno=turno,
            )
            cuerpo["lineas"] = _json_seguro(lineas)
        return cuerpo
