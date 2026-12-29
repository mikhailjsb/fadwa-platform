"""Formato de números y moneda de la empresa: lo lee cualquier sesión (la pantalla lo necesita para mostrar montos) y lo cambia quien configura."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException

from .. import formato_numerico, seguridad
from ..rutas import comun
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/formato")


@router.get("")
def ver_formato(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Formato vigente (separadores, moneda y formato de los archivos descargables). Sin configurar, rige el chileno."""
    return formato_numerico.cargar(conexion, sesion.empresa_id).como_dict()


@router.put("")
def cambiar_formato(datos: dict = Body(...), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Cambia el formato. Exige `configurar_estructura` (administración y gerencia) y queda auditado. Los montos guardados no cambian: solo cómo se ven."""
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, None)
        try:
            formato = formato_numerico.guardar(conexion, empresa, datos, actor.usuario_id)
        except formato_numerico.FormatoInvalido as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        seguridad.auditar(conexion, sesion.nombre, "formato_numerico", "/cafeteria/formato", "ok")
        return formato.como_dict()
