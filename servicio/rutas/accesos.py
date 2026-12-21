"""Administración de accesos a la cafetería (roles por local). Solo administración de plataforma; ver servicio/accesos.py."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .. import accesos, roles, seguridad
from . import comun

router = APIRouter()


class AccesoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usuario_id: str = Field(min_length=1, max_length=64)
    rol: str = Field(min_length=1, max_length=32)
    sucursal_id: str | None = Field(default=None, max_length=64)


def _gestionar(conexion, sesion, rol_objetivo: str, usuario_id: str, accion: str) -> None:
    comun.exigir_admin_plataforma(sesion)
    if sesion.usuario_id == usuario_id and sesion.rol != roles.SUPER_ADMIN:
        raise seguridad.ErrorPermiso("no puedes cambiar tus propios accesos")
    if sesion.rol != roles.SUPER_ADMIN and not roles.puede_gestionar(sesion.rol, rol_objetivo):
        seguridad.auditar(conexion, sesion.nombre, "accesos-jerarquia", usuario_id, f"{accion} denegado sobre rol {rol_objetivo}")
        conexion.commit()
        raise seguridad.ErrorPermiso("no puedes administrar una cuenta de rango igual o superior al tuyo")


@router.get("/accesos")
def ver_accesos(sesion: seguridad.SesionActiva = Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    comun.exigir_admin_plataforma(sesion)
    return accesos.listar(conexion, sesion.empresa_id)


def _aplicar(cuerpo: AccesoIn, sesion, conexion, operacion, accion: str) -> dict:
    try:
        rol_cuenta = accesos._usuario(conexion, sesion.empresa_id, cuerpo.usuario_id)[2]
        _gestionar(conexion, sesion, rol_cuenta, cuerpo.usuario_id, accion)
        hecho, _ = operacion(conexion, sesion.empresa_id, cuerpo.usuario_id, cuerpo.rol, cuerpo.sucursal_id)
    except accesos.NoEncontrado as e:
        raise HTTPException(status_code=404, detail=str(e))
    except accesos.AccesoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))
    destino = f"{cuerpo.usuario_id}/{cuerpo.rol}/{cuerpo.sucursal_id or 'todos'}"
    if hecho:
        seguridad.auditar(conexion, sesion.nombre, f"acceso-{accion}", destino, "ok")
    conexion.commit()
    return {"usuario_id": cuerpo.usuario_id, "rol": cuerpo.rol, "sucursal_id": cuerpo.sucursal_id, "cambio": hecho,
            "exige_segundo_factor": cuerpo.rol in accesos.ROLES_CON_DOBLE_FACTOR}


@router.post("/accesos")
def conceder_acceso(cuerpo: AccesoIn, sesion: seguridad.SesionActiva = Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    comun.exigir_admin_plataforma(sesion)
    return _aplicar(cuerpo, sesion, conexion, accesos.conceder, "concedido")


@router.post("/accesos/retirar")
def retirar_acceso(cuerpo: AccesoIn, sesion: seguridad.SesionActiva = Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    comun.exigir_admin_plataforma(sesion)
    return _aplicar(cuerpo, sesion, conexion, accesos.revocar, "retirado")
