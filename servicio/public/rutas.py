"""Rutas GET /api/v1/public/catalog|categories|availability y POST orders."""
from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request, Response

from .. import idempotencia
from ..cafeteria.operacion import TransicionInvalida
from ..core.permisos import NoEncontrado
from ..rutas import comun
from . import eventos_seguridad, limite, mesa_qr, pedidos, proyeccion
from .auth import exigir_bearer_publico
from .pedidos import PagoPendiente

def _limitador(request: Request) -> limite.LimitadorPublico:
    lim = getattr(request.app.state, "limite_publico", None)
    if lim is None:
        lim = limite.LimitadorPublico()
        request.app.state.limite_publico = lim
    return lim


def _monitor_abuso(request: Request) -> limite.MonitorAbusoPublico:
    mon = getattr(request.app.state, "monitor_abuso_publico", None)
    if mon is None:
        mon = limite.MonitorAbusoPublico()
        request.app.state.monitor_abuso_publico = mon
    return mon


def _ctx(request: Request) -> dict:
    return comun.contexto_cliente_publico(request)


def _ua(request: Request) -> str | None:
    return (request.headers.get("user-agent") or None)


def exigir_edge_shared(request: Request, conexion=Depends(comun.conexion)) -> None:
    """Si EDGE_SHARED_SECRET está definido, exige cabecera X-Fadwa-Edge coincidente."""
    secreto = (os.environ.get("EDGE_SHARED_SECRET") or "").strip()
    if not secreto:
        return
    recibido = (request.headers.get("x-fadwa-edge") or "").strip()
    ctx = _ctx(request)
    valido = bool(recibido) and len(recibido) == len(secreto) and hmac.compare_digest(recibido, secreto)
    if not valido:
        _monitor_abuso(request).registrar(
            ctx["ip"], "origen_invalido",
            ruta=request.url.path, conexion=conexion,
            pais=ctx.get("pais"), region=ctx.get("region"), ciudad=ctx.get("ciudad"),
            bloqueado=True, user_agent=_ua(request),
            detalle="cabecera de borde ausente o inválida",
        )
        raise HTTPException(
            status_code=403,
            detail={"codigo": "origen_invalido", "detalle": "origen no autorizado"},
        )


router = APIRouter(
    prefix="/api/v1/public",
    dependencies=[Depends(exigir_bearer_publico), Depends(exigir_edge_shared)],
)


def _limitar_lectura(request: Request, conexion=Depends(comun.conexion)) -> None:
    ctx = _ctx(request)
    ip = ctx["ip"]
    permitido, espera = _limitador(request).permitir_lectura(ip, conexion=conexion)
    if not permitido:
        _monitor_abuso(request).registrar(
            ip, "limite_tasa", ruta=request.url.path, conexion=conexion,
            pais=ctx.get("pais"), region=ctx.get("region"), ciudad=ctx.get("ciudad"),
            bloqueado=True, user_agent=_ua(request),
        )
        raise HTTPException(
            status_code=429,
            detail={"codigo": "limite_tasa", "detalle": "demasiadas solicitudes"},
            headers={"Retry-After": str(espera)},
        )


def _exigir_ip_no_bloqueada(request: Request, conexion=Depends(comun.conexion)) -> dict:
    ctx = _ctx(request)
    if eventos_seguridad.ip_esta_bloqueada(conexion, ctx["ip"]):
        _monitor_abuso(request).registrar(
            ctx["ip"], "ip_bloqueada", ruta=request.url.path, conexion=conexion,
            pais=ctx.get("pais"), region=ctx.get("region"), ciudad=ctx.get("ciudad"),
            bloqueado=True, user_agent=_ua(request),
        )
        raise HTTPException(
            status_code=403,
            detail={"codigo": "ip_bloqueada", "detalle": "acceso bloqueado temporalmente"},
        )
    return ctx


def _limitar_pedido(request: Request, conexion=Depends(comun.conexion)) -> None:
    ctx = _exigir_ip_no_bloqueada(request, conexion)
    ip = ctx["ip"]
    permitido, espera = _limitador(request).permitir_pedido(ip, conexion=conexion)
    if not permitido:
        _monitor_abuso(request).registrar(
            ip, "limite_tasa", ruta=request.url.path, conexion=conexion,
            pais=ctx.get("pais"), region=ctx.get("region"), ciudad=ctx.get("ciudad"),
            bloqueado=True, user_agent=_ua(request),
        )
        raise HTTPException(
            status_code=429,
            detail={"codigo": "limite_tasa", "detalle": "demasiadas solicitudes"},
            headers={"Retry-After": str(espera)},
        )


def _ambito(request: Request, conexion=None, branch: str | None = None) -> tuple[str, str]:
    config = request.app.state.configuracion
    empresa_id = (getattr(config, "empresa_id", None) or "").strip()
    if not empresa_id:
        raise HTTPException(status_code=503, detail="EMPRESA_ID no configurada para la API pública")
    if branch is not None:
        suc = branch.strip()
        if not suc or len(suc) > 80:
            raise HTTPException(status_code=422, detail="sucursal inválida")
        if conexion is not None:
            existe = conexion.execute(
                "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s AND pos_habilitado",
                (empresa_id, suc),
            ).fetchone()
            if existe is None:
                raise HTTPException(status_code=404, detail="sucursal no encontrada")
        return empresa_id, suc
    sucursal_id = (getattr(config, "public_sucursal_id", None) or "CENTRO").strip() or "CENTRO"
    return empresa_id, sucursal_id


@router.get("/catalog", dependencies=[Depends(_limitar_lectura)])
def catalog(
    request: Request,
    response: Response,
    branch: str | None = None,
    menu: str | None = None,
    conexion=Depends(comun.conexion),
    if_none_match: str | None = Header(default=None),
):
    empresa_id, sucursal_id = _ambito(request, conexion, branch)
    menu_norm = proyeccion.normalizar_menu(menu)
    revision = proyeccion.revision_vigente(conexion, empresa_id, sucursal_id)
    filas = proyeccion.leer_filas_carta(conexion, empresa_id, sucursal_id, revision, menu=menu_norm)
    variantes = proyeccion.leer_variantes(conexion, empresa_id, sucursal_id, revision)
    etag = f'"{proyeccion.etag_de_filas(revision, filas, variantes)}-{menu_norm}"'
    if proyeccion.coincide_etag(if_none_match, etag):
        return Response(status_code=304, headers={"ETag": etag})
    response.headers["ETag"] = etag
    return proyeccion.catalogo(filas, sucursal_id, revision, variantes, menu=menu_norm)


@router.get("/categories", dependencies=[Depends(_limitar_lectura)])
def categories(
    request: Request,
    branch: str | None = None,
    menu: str | None = None,
    conexion=Depends(comun.conexion),
) -> dict:
    empresa_id, sucursal_id = _ambito(request, conexion, branch)
    menu_norm = proyeccion.normalizar_menu(menu)
    revision = proyeccion.revision_vigente(conexion, empresa_id, sucursal_id)
    filas = proyeccion.leer_filas_carta(conexion, empresa_id, sucursal_id, revision, menu=menu_norm)
    return proyeccion.categorias(filas, menu=menu_norm)


@router.get("/availability", dependencies=[Depends(_limitar_lectura)])
def availability(request: Request, branch: str | None = None, conexion=Depends(comun.conexion)) -> dict:
    empresa_id, sucursal_id = _ambito(request, conexion, branch)
    revision = proyeccion.revision_vigente(conexion, empresa_id, sucursal_id)
    # Sin filtro de menú: cubre carta + interludio de la revisión publicada.
    return proyeccion.disponibilidad(conexion, empresa_id, sucursal_id, revision)


def _servicio_pedidos(conexion):
    conexion.commit()
    conexion.autocommit = True
    return pedidos.PedidosPublicos(conexion)


@router.post("/orders", status_code=202, dependencies=[Depends(_limitar_pedido)])
def crear_pedido(request: Request, datos: dict = Body(...), branch: str | None = None,
                 idempotency_key: str | None = Header(default=None),
                 conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    if len(clave) > 128:
        raise HTTPException(status_code=400, detail="Idempotency-Key demasiado larga")
    empresa_id, sucursal_id = _ambito(request, conexion, branch)
    ctx = _ctx(request)
    try:
        secreto = getattr(request.app.state.configuracion, "mesa_qr_secret", None)
        return _servicio_pedidos(conexion).recibir(
            empresa_id, sucursal_id, datos, clave, secreto, contexto=ctx,
        )
    except idempotencia.ConflictoIdempotencia as error:
        raise HTTPException(status_code=409, detail={"codigo": "clave_reutilizada", "detalle": str(error)})
    except mesa_qr.ErrorPublico as error:
        # geo_bloqueado y saturacion_sucursal ya se persisten en pedidos (con detalle/puntaje).
        if error.codigo not in ("geo_bloqueado", "saturacion_sucursal"):
            _monitor_abuso(request).registrar(
                ctx["ip"],
                error.codigo,
                sucursal=sucursal_id,
                ruta=request.url.path,
                conexion=conexion,
                pais=ctx.get("pais"),
                region=ctx.get("region"),
                ciudad=ctx.get("ciudad"),
                bloqueado=error.estado in (403, 429),
                user_agent=_ua(request),
                detalle=error.mensaje,
            )
        raise HTTPException(status_code=error.estado, detail={"codigo": error.codigo, "detalle": error.mensaje})
    except TransicionInvalida as error:
        raise HTTPException(status_code=422, detail={"codigo": "pedido_invalido", "detalle": str(error)})


@router.get("/orders/{token}", dependencies=[Depends(_limitar_lectura), Depends(_exigir_ip_no_bloqueada)])
def ver_pedido(token: str, request: Request, conexion=Depends(comun.conexion)) -> dict:
    empresa_id, _ = _ambito(request)
    try:
        return _servicio_pedidos(conexion).ver(empresa_id, token)
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")


@router.get("/orders/{token}/pickup-qr", dependencies=[Depends(_limitar_lectura), Depends(_exigir_ip_no_bloqueada)])
def qr_de_retiro(token: str, request: Request, conexion=Depends(comun.conexion)) -> Response:
    """QR (SVG) del código de retiro. Solo tras pago confirmado; con pago pendiente responde 409."""
    from ..totp_qr import uri_a_svg
    empresa_id, _ = _ambito(request)
    try:
        codigo = _servicio_pedidos(conexion).codigo_de(empresa_id, token)
    except PagoPendiente as error:
        raise HTTPException(
            status_code=409,
            detail={"codigo": "pago_pendiente", "detalle": error.mensaje},
        )
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")
    return Response(content=uri_a_svg(codigo), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})
