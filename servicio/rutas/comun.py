"""Dependencias y auxiliares compartidos de las rutas HTTP (ARC-A01).

Extraídos de las closures de `aplicacion.py`: las dependencias FastAPI
reciben `Request` y leen el estado de la app desde `request.app.state`, así
los módulos de rutas no necesitan capturar la fábrica.
"""
from __future__ import annotations

import logging
import os
import dataclasses
import re
from typing import Iterator

import psycopg
from fastapi import Depends, HTTPException, Request, Response

from .. import formato_numerico, roles, seguridad

NOMBRE_COOKIE_SESION = "sid"
# SEC-A05 (#330): transacción OAuth atada al navegador que inició el login.
NOMBRE_COOKIE_OAUTH_TX = "oauth_tx"
NOMBRE_COOKIE_MFA_TX = "mfa_tx"
DETALLE_SESION_EMPRESA_AJENA = "sesion_empresa_ajena"
_log = logging.getLogger("servicio.sesion")


def conexion(request: Request) -> Iterator[psycopg.Connection]:
    # Sin DATABASE_URL en el arranque no hay `app.state.database_url`: se
    # responde 503 «no configurado» (convención de puertos de AGENTS.md) en
    # vez de un 500 por AttributeError (visto en Vercel el 2026-10-30).
    database_url = getattr(request.app.state, "database_url", None)
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="base de datos no configurada: fija DATABASE_URL en el despliegue",
        )
    pool = getattr(request.app.state, "pool", None)
    if pool is not None:
        from .. import db_pool

        with pool.connection() as conn:
            try:
                yield conn
            finally:
                db_pool.preparar_devolucion(conn)
        return
    from ..medicion_db import CursorMedido

    with psycopg.connect(database_url, cursor_factory=CursorMedido) as conn:
        yield conn


# Dueño: lectura global (GET/HEAD) con el alcance de administración de negocio
# (sin administración de plataforma); escritura solo en su cuenta.
RUTAS_DUENO = tuple(re.compile(p) for p in (
    r"^/cuenta(/.*)?$",
))
# Rol de lectura de negocio: administración del negocio, no de plataforma.
# `administrador` incluye plataforma y abriría GET /accesos y el borrador de fidelización.
_ROL_LECTURA_DUENO = roles.ADMIN_HOTEL
_RUTAS_SIN_ELEVAR = re.compile(r"^/(sesion|cuenta)(/.*)?$")
# Rol aseo (legado, sin vertical hotel): solo sesión, cuenta y cambio de clave propia.
_WHITELIST_ASEO = tuple(re.compile(p) for p in (
    r"^/sesion$",
    r"^/cuenta(/.*)?$",
    r"^/usuarios/[^/]+/clave$",
))


def _exige_enrolado(rol: str) -> bool:
    """El súper administrador nunca opera sin segundo factor. El resto de los roles que lo exigen
    (administración y dueño) lo hacen con MFA_ESTRICTO=1: se activa cuando ya enrolaron su TOTP,
    para no dejar sin acceso a quien aún no lo hizo (#461)."""
    if rol == roles.SUPER_ADMIN:
        return True
    return os.environ.get("MFA_ESTRICTO") == "1" and roles.exige_doble_factor(rol)


def requerir_sesion(
    request: Request,
    response: Response,
    conn=Depends(conexion),
) -> seguridad.SesionActiva:
    sid = request.cookies.get(NOMBRE_COOKIE_SESION)
    if not sid:
        raise HTTPException(status_code=401, detail="sin sesión")
    sesion = seguridad.obtener_sesion_activa(conn, sid)
    if sesion is None:
        raise HTTPException(status_code=401, detail="sesión inválida o vencida")
    # SEC-A04 (#329): en V1 de empresa fija, el límite HTTP niega
    # explícitamente una sesión de otra empresa en lugar de confiar en
    # que la base no puede contenerla (auditoría 2026-11-03). Antes de
    # multiempresa el invariante vive aquí, no en cada consulta.
    # Si el sid quedó de otro núcleo (redeploy / titular↔sintético), se
    # limpia la cookie y se responde un detail ESPECÍFICO (no «sesión
    # inválida» genérico): el front y el log monitor deben poder decir
    # qué falló sin adivinar.
    nucleo_id = request.app.state.aplicacion.nucleo.empresa.id
    if sesion.empresa_id != nucleo_id:
        _log.warning(
            "sesion_empresa_ajena actor=%s sid_empresa=%s nucleo=%s path=%s method=%s",
            sesion.nombre,
            sesion.empresa_id,
            nucleo_id,
            request.url.path,
            request.method,
        )
        seguridad.auditar(
            conn,
            sesion.nombre,
            "sesion",
            request.url.path,
            f"empresa_ajena:{sesion.empresa_id}->{nucleo_id}",
        )
        conn.commit()
        if request.url.path.rstrip("/") == "/sesion" and request.method == "GET":
            # Las cabeceras del `response` inyectado se pierden al lanzar
            # HTTPException: el Set-Cookie de borrado debe viajar en la excepción.
            borrado = Response()
            borrar_cookie_sesion(borrado, request)
            raise HTTPException(
                status_code=401,
                detail=DETALLE_SESION_EMPRESA_AJENA,
                headers={"set-cookie": borrado.headers["set-cookie"]},
            )
        raise seguridad.ErrorPermiso("empresa ajena a la del servicio")
    request.state.actor, request.state.rol = sesion.nombre, sesion.rol  # para los logs (nunca la clave ni la cookie)
    formato_numerico.registrar(conn, sesion.empresa_id)  # formato de números de las exportaciones: se consulta solo si alguien lo pide
    if sesion.rol == roles.ASEO and not any(p.match(request.url.path) for p in _WHITELIST_ASEO):
        raise seguridad.ErrorPermiso("el rol aseo no tiene acceso a esta operación")
    if _exige_enrolado(sesion.rol) and not _RUTAS_SIN_ELEVAR.match(request.url.path):
        # #461: sin segundo factor activo, estos roles solo alcanzan su sesión y su cuenta (para enrolarlo).
        (con_totp,) = conn.execute("SELECT totp_activado FROM usuarios WHERE id = %s", (sesion.usuario_id,)).fetchone()
        if not con_totp:
            raise seguridad.ErrorPermiso("activa el segundo factor en /cuenta antes de operar")
    if sesion.rol == roles.DUENO:
        ruta = request.url.path
        if request.method in ("GET", "HEAD"):
            # Lectura global: se evalúa como administración de negocio, salvo su propia sesión y cuenta.
            if not _RUTAS_SIN_ELEVAR.match(ruta):
                return dataclasses.replace(sesion, rol=_ROL_LECTURA_DUENO)
        elif not any(p.match(ruta) for p in RUTAS_DUENO):
            raise seguridad.ErrorPermiso("el rol dueño es de lectura: solo puede escribir en su cuenta")
    return sesion


def _cookie_segura(request: Request) -> bool:
    config = request.app.state.configuracion
    return bool(config and config.cookie_segura)


def _cookie_samesite(request: Request) -> str:
    """SameSite de sid/oauth_tx/mfa_tx. Default lax (front hace proxy same-origin)."""
    config = request.app.state.configuracion
    if config is None:
        return "lax"
    return getattr(config, "cookie_samesite", None) or "lax"


def fijar_cookie_sesion(response: Response, request: Request, sid: str) -> None:
    """Cookie de sesión HttpOnly; SameSite=Lax por defecto (COOKIE_SAMESITE).
    Secure cuando COOKIE_SEGURA=1. SameSite=None solo si se configura explícitamente."""
    segura = _cookie_segura(request)
    response.set_cookie(
        NOMBRE_COOKIE_SESION,
        sid,
        httponly=True,
        secure=segura,
        samesite=_cookie_samesite(request),
        path="/",
    )


def borrar_cookie_sesion(response: Response, request: Request) -> None:
    # El borrado debe repetir los mismos atributos (Secure/SameSite) o el
    # navegador no elimina la cookie.
    segura = _cookie_segura(request)
    response.set_cookie(
        NOMBRE_COOKIE_SESION,
        "",
        max_age=0,
        httponly=True,
        secure=segura,
        samesite=_cookie_samesite(request),
        path="/",
    )


def borrar_cookie_oauth_tx(response: Response, request: Request) -> None:
    """SEC-A05 (#330): la transacción OAuth se consume con el callback;
    su cookie se elimina en los destinos (mismos atributos que al fijarla)."""
    segura = _cookie_segura(request)
    response.set_cookie(
        NOMBRE_COOKIE_OAUTH_TX,
        "",
        max_age=0,
        httponly=True,
        secure=segura,
        samesite=_cookie_samesite(request),
        path="/",
    )


def fijar_cookie_mfa_tx(response: Response, request: Request, tx: str, max_age: int) -> None:
    """C-03: transacción Google→TOTP pendiente (mismos atributos que oauth_tx)."""
    segura = _cookie_segura(request)
    response.set_cookie(
        NOMBRE_COOKIE_MFA_TX, tx, max_age=max_age, httponly=True, secure=segura,
        samesite=_cookie_samesite(request), path="/",
    )


def borrar_cookie_mfa_tx(response: Response, request: Request) -> None:
    segura = _cookie_segura(request)
    response.set_cookie(
        NOMBRE_COOKIE_MFA_TX, "", max_age=0, httponly=True, secure=segura,
        samesite=_cookie_samesite(request), path="/",
    )


def fijar_cookie_oauth_tx(response: Response, request: Request, tx: str, max_age: int) -> None:
    """SEC-A05: cookie de transacción OAuth con los mismos atributos que sid."""
    segura = _cookie_segura(request)
    response.set_cookie(
        NOMBRE_COOKIE_OAUTH_TX,
        tx,
        max_age=max_age,
        httponly=True,
        secure=segura,
        samesite=_cookie_samesite(request),
        path="/",
    )


def exigir_admin_hotel(sesion: seguridad.SesionActiva) -> None:
    """Operación de negocio (catálogo de roles: administración de negocio)."""
    if not roles.es_admin_hotel(sesion.rol):
        raise seguridad.ErrorPermiso("solo administración del negocio")


def exigir_admin_plataforma(sesion: seguridad.SesionActiva) -> None:
    """Usuarios, seguridad y ajustes del sistema (servicio/roles.py)."""
    if not roles.es_admin_plataforma(sesion.rol):
        raise seguridad.ErrorPermiso("solo administración de plataforma")


def exigir_rol(sesion: seguridad.SesionActiva, roles) -> None:
    if sesion.rol not in roles:
        raise seguridad.ErrorPermiso("rol no autorizado")


def clave_idempotencia_o_400(idempotency_key: str | None) -> str:
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="falta la cabecera Idempotency-Key")
    return idempotency_key


def _es_ip_valida(valor: str) -> bool:
    """True si `valor` es una dirección IPv4 o IPv6 parseable (sin puerto ni zona)."""
    import ipaddress
    try:
        ipaddress.ip_address(valor)
        return True
    except ValueError:
        return False


def ip_visible(request) -> str:
    """IP del visitante.

    Sin proxy de confianza (`RAILWAY_ENVIRONMENT` o `CONFIAR_PROXY=1`) se usa el
    par de la conexión TCP y se ignora `X-Forwarded-For`. Con proxy de confianza
    se toma el **último** salto de la cabecera (el que agrega el proxy al
    sobrescribir o añadir la IP real). Valores que no son una IP válida se
    descartan y se vuelve al par de la conexión.
    """
    peer = request.client.host if request.client else "desconocida"
    confiar = bool(os.environ.get("RAILWAY_ENVIRONMENT")) or os.environ.get("CONFIAR_PROXY") == "1"
    if not confiar:
        return peer
    partes = [p.strip() for p in (request.headers.get("x-forwarded-for") or "").split(",") if p.strip()]
    if not partes:
        return peer
    candidata = partes[-1][:64]
    return candidata if _es_ip_valida(candidata) else peer


def _cabecera(request, nombre: str) -> str:
    return (request.headers.get(nombre) or "").strip()


def _confiar_proxy() -> bool:
    return bool(os.environ.get("RAILWAY_ENVIRONMENT")) or os.environ.get("CONFIAR_PROXY") == "1"


def contexto_cliente_publico(request) -> dict:
    """IP y geo del cliente público con defensa en profundidad.

    Orden: 1) cabeceras firmadas por fadwa-landing (HMAC con PUBLIC_API_TOKEN),
    2) Cloudflare (`CF-Connecting-IP` + geo) si hay proxy de confianza,
    3) `ip_visible` como respaldo.
    """
    import hashlib
    import hmac
    import time

    ip_firmada = _cabecera(request, "x-fadwa-client-ip")
    pais = _cabecera(request, "x-fadwa-client-country") or None
    region = _cabecera(request, "x-fadwa-client-region") or None
    ciudad = _cabecera(request, "x-fadwa-client-city") or None
    ts = _cabecera(request, "x-fadwa-client-ts")
    sig = _cabecera(request, "x-fadwa-client-sig")
    token = ""
    config = getattr(getattr(request, "app", None), "state", None)
    if config is not None:
        cfg = getattr(config, "configuracion", None)
        if cfg is not None:
            token = (getattr(cfg, "public_api_token", None) or "").strip()
    if not token:
        token = (os.environ.get("PUBLIC_API_TOKEN") or "").strip()
    if token and ip_firmada and ts and sig:
        try:
            ts_int = int(ts)
        except ValueError:
            ts_int = None
        if ts_int is not None and abs(time.time() - ts_int) <= 300:
            esperado = hmac.new(
                token.encode("utf-8"),
                f"{ts}|{ip_firmada}|{pais or ''}|{region or ''}|{ciudad or ''}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if hmac.compare_digest(sig, esperado) and ip_firmada:
                return {
                    "ip": ip_firmada[:64],
                    "pais": (pais or None),
                    "region": (region or None),
                    "ciudad": (ciudad or None),
                    "fuente": "landing_firmado",
                }

    if _confiar_proxy():
        cf_ip = _cabecera(request, "cf-connecting-ip")
        if cf_ip and _es_ip_valida(cf_ip):
            return {
                "ip": cf_ip[:64],
                "pais": (_cabecera(request, "cf-ipcountry") or None),
                "region": (_cabecera(request, "cf-region") or None),
                "ciudad": (_cabecera(request, "cf-ipcity") or None),
                "fuente": "cloudflare",
            }

    return {
        "ip": ip_visible(request),
        "pais": None,
        "region": None,
        "ciudad": None,
        "fuente": "proxy",
    }


def texto_de(datos, clave: str, por_defecto: str = "") -> str:
    """Campo de texto de un cuerpo libre (`dict`): un número, una lista o un objeto responden 422, no rompen el servidor."""
    if not isinstance(datos, dict):
        raise HTTPException(status_code=422, detail="el cuerpo debe ser un objeto JSON")
    valor = datos.get(clave, por_defecto)
    if valor is None:
        return por_defecto
    if not isinstance(valor, str):
        raise HTTPException(status_code=422, detail=f"«{clave}» debe ser texto")
    return valor
