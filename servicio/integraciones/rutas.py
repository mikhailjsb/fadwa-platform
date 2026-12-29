"""Rutas HTTP de integraciones seguras, webhooks y API pública de eventos."""
from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ..core.permisos import Denegado, NoEncontrado, SegundoFactorRequerido, cargar_actor, exigir_segundo_factor
from ..rutas import comun
from . import cliente_seguro as seg
from . import conectores as conn

_log = logging.getLogger("servicio.integraciones")

router = APIRouter(prefix="/integraciones")
router_publico = APIRouter(prefix="/publico")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CredencialesBody(_Estricto):
    api_key: str | None = Field(default=None, max_length=500)
    api_secret: str | None = Field(default=None, max_length=500)
    webhook_secret: str | None = Field(default=None, max_length=500)
    client_id: str | None = Field(default=None, max_length=200)
    client_secret: str | None = Field(default=None, max_length=500)
    comercio_id: str | None = Field(default=None, max_length=120)
    access_token: str | None = Field(default=None, max_length=500)


class ConfigBody(_Estricto):
    modo: str | None = Field(default=None, pattern="^(simulado|sandbox|produccion)$")
    endpoint_url: str | None = Field(default=None, max_length=500)
    activo: bool | None = None
    credenciales: CredencialesBody | None = None


class GetnetIntentBody(_Estricto):
    monto_clp: int = Field(gt=0, le=100_000_000)
    referencia: str | None = Field(default=None, max_length=80)
    descripcion: str | None = Field(default=None, max_length=200)


class ItemBoleta(_Estricto):
    nombre: str = Field(min_length=1, max_length=80)
    cantidad: float = Field(gt=0, le=10_000)
    precio_unitario_clp: int = Field(ge=0, le=100_000_000)


class BoletaBody(_Estricto):
    items: list[ItemBoleta] = Field(min_length=1, max_length=100)
    folio: int | None = Field(default=None, ge=1)
    rut_emisor: str | None = Field(default=None, max_length=12)
    referencia_venta: str | None = Field(default=None, max_length=80)


class NuboxBody(_Estricto):
    tipo: str = Field(default="venta", pattern="^(venta|compra)$")
    monto_clp: int = Field(gt=0, le=1_000_000_000)
    glosa: str | None = Field(default=None, max_length=200)
    fecha: str | None = Field(default=None, max_length=10)
    referencia: str | None = Field(default=None, max_length=80)
    cuenta_debe: str | None = Field(default=None, max_length=20)
    cuenta_haber: str | None = Field(default=None, max_length=20)


class ProcesarBody(_Estricto):
    limite: int = Field(default=20, ge=1, le=100)


# --- Rate limit acumulativo para mutaciones admin ---
class _FrenoAdmin:
    def __init__(self, maximo: int = 60, ventana_s: float = 60.0) -> None:
        self.maximo = maximo
        self.ventana_s = ventana_s
        self._eventos: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def permitir(self, clave: str) -> bool:
        ahora = time.monotonic()
        with self._lock:
            cola = self._eventos[clave]
            while cola and ahora - cola[0] >= self.ventana_s:
                cola.popleft()
            if len(cola) >= self.maximo:
                return False
            cola.append(ahora)
            return True


_freno = _FrenoAdmin()


def _exigir_cuota(request: Request, sesion) -> None:
    clave = f"{sesion.usuario_id}:{request.client.host if request.client else 'na'}"
    if not _freno.permitir(clave):
        raise HTTPException(status_code=429, detail="límite de tasa acumulativo")


@contextmanager
def _nucleo(sesion, conexion):
    conexion.commit()
    conexion.autocommit = True
    actor = cargar_actor(conexion, sesion.usuario_id)
    try:
        exigir_segundo_factor(conexion, actor)
    except SegundoFactorRequerido as error:
        raise HTTPException(
            status_code=403,
            detail={"codigo": "segundo_factor_requerido", "detalle": str(error)},
        )
    try:
        yield actor, sesion.empresa_id
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")
    except Denegado as error:
        raise HTTPException(status_code=403, detail=str(error))
    except conn.ErrorIntegracion as error:
        raise HTTPException(status_code=error.estado, detail=str(error))
    except seg.UrlInsegura as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/estado")
def estado(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.estado_conectores(conexion, actor, empresa)


@router.put("/config/{proveedor}")
def config(
    proveedor: str,
    datos: ConfigBody,
    request: Request,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    payload = datos.model_dump(exclude_none=True)
    if "credenciales" in payload and payload["credenciales"] is not None:
        payload["credenciales"] = {k: v for k, v in payload["credenciales"].items() if v not in (None, "")}
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.configurar(conexion, actor, empresa, proveedor, payload)


@router.post("/probar/{proveedor}")
def probar(
    proveedor: str,
    request: Request,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.probar(conexion, actor, empresa, proveedor)


@router.get("/outbox")
def outbox_listar(
    estado: str | None = Query(default=None),
    proveedor: str | None = Query(default=None),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=20, ge=1, le=100),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.listar_outbox(
            conexion, actor, empresa,
            estado=estado, proveedor=proveedor, pagina=pagina, por_pagina=por_pagina,
        )


@router.post("/outbox/procesar")
def outbox_procesar(
    request: Request,
    datos: ProcesarBody | None = None,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    limite = (datos.limite if datos else 20)
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.procesar_outbox(conexion, actor, empresa, limite=limite)


@router.post("/outbox/{outbox_id}/reintentar")
def outbox_reintentar(
    outbox_id: int,
    request: Request,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.reintentar_outbox(conexion, actor, empresa, outbox_id)


@router.post("/getnet/intent")
def getnet_intent(
    datos: GetnetIntentBody,
    request: Request,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.intent_getnet(conexion, actor, empresa, datos.model_dump(), idempotency_key=clave)


@router.post("/webhooks/getnet")
async def webhook_getnet(request: Request, conexion=Depends(comun.conexion)) -> Response:
    raw = await request.body()
    firma = request.headers.get("x-getnet-signature") or request.headers.get("x-signature") or ""
    timestamp = request.headers.get("x-getnet-timestamp") or request.headers.get("x-timestamp") or ""
    nonce = request.headers.get("x-getnet-nonce") or request.headers.get("x-nonce") or ""
    empresa_hdr = request.headers.get("x-empresa-id")
    ip = request.client.host if request.client else None

    # Resolver secreto: empresa concreta o primera config getnet activa.
    secreto = ""
    empresa_id = empresa_hdr
    if empresa_id:
        fila = conn._fila_config(conexion, empresa_id, "getnet")
        if fila and fila.get("credenciales_cifradas"):
            creds = seg.descifrar_credenciales(fila["credenciales_cifradas"])
            secreto = creds.get("webhook_secret") or creds.get("api_secret") or ""
    if not secreto:
        # Entorno de prueba / simulado: aceptar secreto de entorno.
        import os
        secreto = (os.environ.get("GETNET_WEBHOOK_SECRET") or "").strip()
    if not secreto:
        raise HTTPException(status_code=401, detail="webhook no configurado")

    try:
        seg.verificar_webhook_hmac(
            raw,
            firma=firma,
            timestamp=timestamp,
            secreto=secreto,
            nonce=nonce,
            proveedor="getnet",
            conexion=conexion,
            empresa_id=empresa_id,
            ip_origen=ip,
        )
    except seg.FirmaWebhookInvalida as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except seg.NonceReplay as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    try:
        import json
        payload = json.loads(raw.decode("utf-8") or "{}")
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    resultado = conn.reconciliar_webhook_getnet(conexion, empresa_id, payload)
    return JSONResponse({"ok": True, **resultado})


@router.post("/sii/emitir-boleta")
def emitir_boleta(
    datos: BoletaBody,
    request: Request,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.boleta_dte(
            conexion, actor, empresa,
            datos.model_dump(),
            idempotency_key=clave,
        )


@router.post("/nubox/sincronizar-comprobante")
def nubox_sync(
    datos: NuboxBody,
    request: Request,
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    _exigir_cuota(request, sesion)
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (actor, empresa):
        return conn.sincronizar_nubox(
            conexion, actor, empresa,
            datos.model_dump(),
            idempotency_key=clave,
        )


@router_publico.get("/eventos")
def eventos_publicos(
    request: Request,
    response: Response,
    conexion=Depends(comun.conexion),
    if_none_match: str | None = Header(default=None, alias="If-None-Match"),
) -> Response:
    """Eventos vigentes próximos para la landing (cacheable, con rate limit)."""
    # Rate limit de lectura pública reutilizando el limitador de app si existe.
    lim = getattr(request.app.state, "limite_publico", None)
    ip = request.client.host if request.client else "0.0.0.0"
    if lim is not None:
        permitido, espera = lim.permitir_lectura(ip, conexion=conexion)
        if not permitido:
            raise HTTPException(
                status_code=429,
                detail={"codigo": "limite_tasa", "detalle": "demasiadas lecturas"},
                headers={"Retry-After": str(espera or 1)},
            )
    empresa = getattr(getattr(request.app.state, "aplicacion", None), "nucleo", None)
    empresa_id = getattr(getattr(empresa, "empresa", None), "id", None)
    resultado = conn.eventos_publicos(conexion, empresa_id)
    etag = resultado["etag"]
    if if_none_match and if_none_match.strip() == etag:
        return Response(status_code=304, headers={
            "ETag": etag,
            "Cache-Control": "public, max-age=120",
        })
    return JSONResponse(
        resultado["cuerpo"],
        headers={
            "ETag": etag,
            "Cache-Control": "public, max-age=120",
        },
    )
