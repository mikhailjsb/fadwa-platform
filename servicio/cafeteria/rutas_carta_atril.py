"""API de plantilla del atril QR: GET/PUT /carta/plantilla-atril."""
from __future__ import annotations

import os

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from ..rutas import comun
from .plantilla_atril import PlantillaAtril
from .rutas import _nucleo

router = APIRouter(prefix="/carta")


def _env_reviews() -> str | None:
    return (os.environ.get("NEXT_PUBLIC_GOOGLE_REVIEWS_URL") or os.environ.get("GOOGLE_REVIEWS_URL") or "").strip() or None


@router.get("/plantilla-atril")
def obtener_plantilla_atril(
    sucursal_id: str = Query(..., min_length=1),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        return PlantillaAtril(conexion).obtener(actor, empresa, sucursal_id, env_reviews_url=_env_reviews())


@router.put("/plantilla-atril")
def guardar_plantilla_atril(
    datos: dict = Body(...),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    sucursal_id = str(datos.get("sucursal_id") or "").strip()
    if not sucursal_id:
        raise HTTPException(status_code=422, detail="sucursal_id es obligatorio")
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        try:
            return PlantillaAtril(conexion).guardar(actor, empresa, sucursal_id, datos)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
