"""API de plantilla del atril QR: GET/PUT /carta/plantilla-atril y POST generar-arte."""
from __future__ import annotations

import os

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from ..rutas import comun
from .arte_atril import ArteAtril, CupoAgotado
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


@router.post("/plantilla-atril/generar-arte")
def generar_arte_atril(
    datos: dict = Body(...),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Genera arte editorial (Gemini si hay clave; si no, SVG vectorial Fadwa). Tope 20/día por local."""
    sucursal_id = str(datos.get("sucursal_id") or "").strip()
    if not sucursal_id:
        raise HTTPException(status_code=422, detail="sucursal_id es obligatorio")
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        try:
            return ArteAtril(conexion).generar(
                actor,
                empresa,
                sucursal_id,
                prompt=str(datos.get("prompt") or ""),
                estilo=str(datos.get("estilo") or "acuarela"),
                cara=str(datos.get("cara") or "frente"),
            )
        except CupoAgotado as error:
            raise HTTPException(status_code=429, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
