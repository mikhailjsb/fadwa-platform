"""API de observabilidad y bloqueo IP del canal público (`/api/seguridad`)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from ..cafeteria.operacion import TransicionInvalida
from ..cafeteria.rutas import _nucleo
from ..core.permisos import Denegado, NoEncontrado
from ..rutas import comun
from . import observabilidad_seguridad as obs

# Ruta del servicio: /seguridad/*. El front la expone como /api/seguridad/* vía rewrite.
router = APIRouter(prefix="/seguridad")


@router.get("/observabilidad")
def observabilidad(
    horas: int = Query(default=24, ge=1, le=168),
    tipo: str | None = Query(default=None, max_length=60),
    severidad: str | None = Query(default=None, max_length=20),
    buscar: str | None = Query(default=None, max_length=120),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    try:
        with _nucleo(sesion, conexion) as (n, actor, empresa):
            return obs.observabilidad(
                n.c, actor, empresa,
                horas=horas, tipo=tipo, severidad=severidad,
                buscar=buscar, pagina=pagina, por_pagina=por_pagina,
            )
    except Denegado as error:
        raise HTTPException(status_code=403, detail=str(error))
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")


@router.post("/ips-bloqueadas")
def bloquear_ip(
    datos: dict = Body(...),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    try:
        with _nucleo(sesion, conexion) as (n, actor, empresa):
            return obs.bloquear(
                n.c, actor, empresa,
                ip=str(datos.get("ip") or ""),
                motivo=str(datos.get("motivo") or "bloqueo manual"),
                minutos=datos.get("minutos"),
            )
    except TransicionInvalida as error:
        raise HTTPException(status_code=422, detail=str(error))
    except Denegado as error:
        raise HTTPException(status_code=403, detail=str(error))
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")


@router.delete("/ips-bloqueadas/{ip}")
def desbloquear_ip(
    ip: str,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    try:
        with _nucleo(sesion, conexion) as (n, actor, empresa):
            return obs.desbloquear(n.c, actor, empresa, ip)
    except Denegado as error:
        raise HTTPException(status_code=403, detail=str(error))
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")
