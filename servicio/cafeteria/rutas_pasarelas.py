"""API de pasarelas de pago (#222), prefijo `/cafeteria/pasarelas`.

Solo administración / gerencia (y finanzas en lectura). Caja no configura.
GET nunca devuelve secretos en texto plano.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, ConfigDict, Field

from ..rutas import comun
from .pasarelas import PROVEEDORES, Pasarelas
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/pasarelas")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CredencialesBody(_Estricto):
    comercio_id: str | None = Field(default=None, max_length=120)
    api_key: str | None = Field(default=None, max_length=500)
    api_secret: str | None = Field(default=None, max_length=500)
    commerce_code: str | None = Field(default=None, max_length=120)
    public_key: str | None = Field(default=None, max_length=500)
    access_token: str | None = Field(default=None, max_length=500)
    receiver_id: str | None = Field(default=None, max_length=120)
    secret: str | None = Field(default=None, max_length=500)


class ConfigurarBody(_Estricto):
    activa: bool | None = None
    entorno: str | None = Field(default=None, pattern="^(sandbox|produccion)$")
    prioridad: int | None = Field(default=None, ge=1, le=999)
    comercio_id: str | None = Field(default=None, max_length=120)
    credenciales: CredencialesBody | None = None


class PoliticaBody(_Estricto):
    pago_online_obligatorio: bool


def _base_publica(request: Request) -> str:
    config = getattr(request.app.state, "configuracion", None)
    front = (getattr(config, "front_url", None) or "").rstrip("/")
    # Preferir URL pública del propio backend si se conoce por headers.
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    if host:
        return f"{proto}://{host}"
    return front or str(request.base_url).rstrip("/")


@router.get("")
def listar(request: Request, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, Pasarelas) as (a, actor, empresa):
        return a.listar(actor, empresa, base_url=_base_publica(request))


@router.post("/politica")
def politica(datos: PoliticaBody, idempotency_key: str | None = Header(default=None),
             sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, Pasarelas) as (a, actor, empresa):
        return a.actualizar_politica(actor, empresa, datos.pago_online_obligatorio, clave=clave)


@router.post("/{proveedor}")
def configurar(proveedor: str, datos: ConfigurarBody, request: Request,
               idempotency_key: str | None = Header(default=None),
               sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    if proveedor not in PROVEEDORES:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="pasarela no encontrada")
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    payload = datos.model_dump(exclude_none=True)
    if "credenciales" in payload and payload["credenciales"] is not None:
        payload["credenciales"] = {k: v for k, v in payload["credenciales"].items() if v not in (None, "")}
    with _nucleo(sesion, conexion, Pasarelas) as (a, actor, empresa):
        return a.configurar(actor, empresa, proveedor, payload, clave=clave, base_url=_base_publica(request))


@router.post("/{proveedor}/probar")
def probar(proveedor: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    if proveedor not in PROVEEDORES:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="pasarela no encontrada")
    with _nucleo(sesion, conexion, Pasarelas) as (a, actor, empresa):
        return a.probar(actor, empresa, proveedor)
