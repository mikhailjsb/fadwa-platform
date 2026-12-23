"""API de identificación unificada de clientes y vínculo a cuentas (`/cafeteria/clientes`)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..rutas import comun
from .clientes import Clientes
from .operacion import Nucleo
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClienteNuevo(_Estricto):
    nombre: str = Field(min_length=2, max_length=120)
    telefono: str | None = Field(default=None, max_length=40)
    correo: str | None = Field(default=None, max_length=120)
    rut: str | None = Field(default=None, max_length=20)
    run: str | None = Field(default=None, max_length=20)
    notas_preferencias: str | None = Field(default=None, max_length=500)
    consentimiento_whatsapp: StrictBool = False
    inscribir_club: StrictBool = True


class VincularCuenta(_Estricto):
    cliente_id: str | None = Field(default=None, max_length=80)
    socio_id: str | None = Field(default=None, max_length=80)
    telefono: str | None = Field(default=None, max_length=40)
    desvincular: StrictBool = False


class CanjeCuenta(_Estricto):
    codigo: str | None = Field(default=None, max_length=40)
    puntos: int | None = Field(default=None, ge=1, le=1_000_000)
    tipo: str | None = Field(default=None, max_length=20)


class ConsentimientoWhatsapp(_Estricto):
    consentimiento_whatsapp: StrictBool


@router.get("/clientes")
def buscar_clientes(
    q: str = Query(default="", max_length=120),
    limite: int = Query(default=20, ge=1, le=40),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, Clientes) as (svc, actor, empresa):
        if q.strip():
            return svc.buscar(actor, empresa, q, limite=limite)
        return svc.directorio(actor, empresa, limite=min(limite, 100))


@router.get("/clientes/{cliente_id}")
def obtener_cliente(cliente_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, Clientes) as (svc, actor, empresa):
        return svc.obtener(actor, empresa, cliente_id)


@router.post("/clientes")
def alta_cliente(
    datos: ClienteNuevo,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, Clientes) as (svc, actor, empresa):
        return svc.alta_rapida(
            actor, empresa, datos.nombre,
            telefono=datos.telefono, correo=datos.correo, rut=datos.rut, run=datos.run,
            notas_preferencias=datos.notas_preferencias,
            consentimiento_whatsapp=bool(datos.consentimiento_whatsapp),
            inscribir_club=bool(datos.inscribir_club), clave=clave,
        )


@router.post("/cuentas/{cuenta_id}/cliente")
def vincular_cliente_cuenta(
    cuenta_id: str,
    datos: VincularCuenta,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, Clientes) as (svc, actor, empresa):
        return svc.vincular_cuenta(
            actor, empresa, cuenta_id,
            cliente_id=datos.cliente_id, socio_id=datos.socio_id,
            telefono=datos.telefono, desvincular=bool(datos.desvincular), clave=clave,
        )


@router.post("/cuentas/{cuenta_id}/canje-fidelizacion")
def canje_fidelizacion_cuenta(
    cuenta_id: str,
    datos: CanjeCuenta,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    puntos_pesos = None
    if (datos.tipo or "").lower() == "pesos" or (datos.puntos and not datos.codigo):
        puntos_pesos = datos.puntos
    with _nucleo(sesion, conexion, Nucleo) as (n, actor, empresa):
        return n.canjear_fidelizacion_cuenta(
            actor, empresa, cuenta_id, datos.codigo,
            puntos_pesos=puntos_pesos, clave=clave,
        )


@router.post("/clientes/{cliente_id}/consentimiento-whatsapp")
def consentimiento_whatsapp(
    cliente_id: str,
    datos: ConsentimientoWhatsapp,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, Clientes) as (svc, actor, empresa):
        return svc.configurar_consentimiento_whatsapp(
            actor, empresa, cliente_id, bool(datos.consentimiento_whatsapp),
        )
