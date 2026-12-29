"""Núcleo de seguridad para integraciones externas.

Cifrado en reposo (Fernet/AES-GCM), anti-SSRF, circuit breaker, backoff con jitter
y verificación HMAC de webhooks. Nunca registra ni expone secretos en claro.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import random
import socket
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from cryptography.fernet import Fernet, InvalidToken

_log = logging.getLogger("servicio.integraciones")

MAX_RESPUESTA_BYTES = 2 * 1024 * 1024
CONNECT_TIMEOUT = 3.0
READ_TIMEOUT = 10.0
FALLOS_PARA_ABRIR = 5
CIRCUITO_COOLDOWN_S = 60
WEBHOOK_MAX_AGE_S = 300

# Dominios permitidos en modo producción (por proveedor).
ALLOWLIST_PRODUCCION: dict[str, frozenset[str]] = {
    "getnet": frozenset({
        "api.getnet.cl", "checkout.getnet.cl", "api.preproduction.getnet.cl",
        "api.preprod.getnet.cl", "sandbox.getnet.cl",
    }),
    "sii_dte": frozenset({
        "palena.sii.cl", "maullin.sii.cl", "www4.sii.cl", "www1.sii.cl", "api.sii.cl",
    }),
    "nubox": frozenset({
        "api.nubox.com", "nubox.com", "www.nubox.com", "api.nubox.cl",
    }),
    "google_oauth": frozenset({
        "oauth2.googleapis.com", "accounts.google.com", "www.googleapis.com",
        "openidconnect.googleapis.com",
    }),
    "eventos_web": frozenset(),
}


class UrlInsegura(ValueError):
    """La URL no pasa la política anti-SSRF o allowlist."""


class CircuitoAbierto(RuntimeError):
    """El circuit breaker está abierto: no se llama al proveedor."""


class FirmaWebhookInvalida(ValueError):
    """Firma HMAC ausente, inválida o timestamp fuera de ventana."""


class NonceReplay(ValueError):
    """Nonce de webhook ya visto (anti-replay)."""


def _entorno_prueba_o_demo() -> bool:
    if (os.environ.get("EMPRESA_ES_SINTETICA") or "").strip() == "1":
        return True
    app_env = (os.environ.get("APP_ENV") or os.environ.get("FADWA_ENV") or "").strip().lower()
    return app_env in ("test", "testing", "demo", "development", "dev")


def _material_maestro() -> str:
    crudo = (
        (os.environ.get("INTEGRACIONES_MASTER_KEY") or "").strip()
        or (os.environ.get("PASARELAS_SECRETO_MAESTRO") or "").strip()
        or (os.environ.get("JWT_SECRET") or "").strip()
    )
    if not crudo:
        if not _entorno_prueba_o_demo():
            raise RuntimeError(
                "Falta INTEGRACIONES_MASTER_KEY (o PASARELAS_SECRETO_MAESTRO / JWT_SECRET)"
            )
        crudo = "fadwa-integraciones-demo-no-usar-en-produccion"
    return crudo


def _clave_fernet() -> bytes:
    crudo = _material_maestro()
    try:
        if len(crudo) == 44:
            Fernet(crudo.encode("ascii"))
            return crudo.encode("ascii")
    except (ValueError, InvalidToken, Exception):
        pass
    digest = hashlib.sha256(crudo.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def cifrar_credenciales(credenciales: dict[str, Any] | str) -> str:
    """Cifra credenciales a texto Fernet (AES-128-CBC+HMAC = AEAD Fernet)."""
    if isinstance(credenciales, str):
        payload = credenciales.encode("utf-8")
    else:
        payload = json.dumps(credenciales, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return Fernet(_clave_fernet()).encrypt(payload).decode("ascii")


def descifrar_credenciales(blob: str | bytes | memoryview | None) -> dict[str, Any]:
    """Descifra; ante fallo o vacío retorna {} (nunca propaga el secreto a logs)."""
    if not blob:
        return {}
    try:
        raw = Fernet(_clave_fernet()).decrypt(bytes(blob) if not isinstance(blob, str) else blob.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {"valor": str(data)}
    except (InvalidToken, json.JSONDecodeError, TypeError, ValueError, UnicodeError):
        return {}


def huella_credenciales(credenciales: dict[str, Any] | str) -> str:
    """Huella SHA-256 truncada + últimos 4 chars visibles de un campo secreto representativo."""
    if isinstance(credenciales, dict):
        texto = json.dumps(credenciales, sort_keys=True, ensure_ascii=False)
        candidato = ""
        for k in ("api_secret", "api_key", "access_token", "secret", "webhook_secret", "client_secret"):
            if credenciales.get(k):
                candidato = str(credenciales[k])
                break
        if not candidato:
            candidato = texto
    else:
        texto = str(credenciales)
        candidato = texto
    digest = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]
    cola = "".join(ch for ch in candidato if ch.isalnum())[-4:] or "****"
    return f"{digest}:{cola}"


def enmascarar_huella(huella: str | None) -> str | None:
    """Vista UI: **** + últimos 4 de la huella almacenada."""
    if not huella:
        return None
    cola = huella.rsplit(":", 1)[-1][-4:] if ":" in huella else huella[-4:]
    return f"****{cola}"


def _host_bloqueado(host: str) -> bool:
    h = host.lower().rstrip(".")
    if h in ("localhost", "localhost.localdomain") or h.endswith(".local") or h.endswith(".internal"):
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return _ip_bloqueada(ip)


def _ip_bloqueada(ip: ipaddress._BaseAddress) -> bool:
    if ip.is_loopback or ip.is_link_local or ip.is_private or ip.is_reserved or ip.is_multicast:
        return True
    if ip.version == 4:
        # Metadata cloud y redes privadas explícitas (refuerzo).
        redes = (
            "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",
            "169.254.0.0/16", "0.0.0.0/8", "100.64.0.0/10",
        )
        return any(ip in ipaddress.ip_network(n) for n in redes)
    # IPv6: ::1, fc00::/7 (ULA), fe80::/10
    redes6 = ("::1/128", "fc00::/7", "fe80::/10", "ff00::/8")
    return any(ip in ipaddress.ip_network(n) for n in redes6)


def validar_url_externa(
    url: str,
    *,
    proveedor: str | None = None,
    modo: str = "simulado",
    resolver_dns: bool = True,
) -> str:
    """Solo https://; bloquea loopback/privadas/metadata; allowlist en producción."""
    limpia = (url or "").strip()
    parsed = urlparse(limpia)
    if parsed.scheme != "https":
        raise UrlInsegura("solo se permiten URLs https://")
    if not parsed.hostname:
        raise UrlInsegura("URL sin hostname")
    host = parsed.hostname.lower().rstrip(".")
    if _host_bloqueado(host):
        raise UrlInsegura("host local, privado o de enlace local bloqueado")
    try:
        ip = ipaddress.ip_address(host)
        if _ip_bloqueada(ip):
            raise UrlInsegura("dirección IP no pública bloqueada")
    except ValueError:
        if resolver_dns:
            try:
                infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
            except OSError:
                infos = []
            for info in infos:
                if _ip_bloqueada(ipaddress.ip_address(info[4][0])):
                    raise UrlInsegura("el dominio resuelve a una IP no pública")
    if (modo or "").lower() == "produccion" and proveedor:
        permitidos = ALLOWLIST_PRODUCCION.get(proveedor, frozenset())
        if permitidos and host not in permitidos and not any(host.endswith("." + d) for d in permitidos):
            raise UrlInsegura(f"host '{host}' fuera de la allowlist de {proveedor}")
    return limpia


def _backoff_segundos(intento: int) -> float:
    """Backoff exponencial con jitter: 0.5 * 2^n ± 20%, tope 30s."""
    base = min(30.0, 0.5 * (2 ** max(0, intento)))
    return base * (0.8 + random.random() * 0.4)


def circuito_debe_fallar_rapido(estado: str, abierto_hasta) -> bool:
    if estado != "abierto":
        return False
    if abierto_hasta is None:
        return True
    # abierto_hasta puede ser datetime o epoch.
    try:
        ts = abierto_hasta.timestamp() if hasattr(abierto_hasta, "timestamp") else float(abierto_hasta)
    except (TypeError, ValueError):
        return True
    return time.time() < ts


def circuito_tras_exito(estado_actual: str) -> dict[str, Any]:
    return {
        "circuito_estado": "cerrado",
        "fallos_consecutivos": 0,
        "circuito_abierto_hasta": None,
    }


def circuito_tras_fallo(fallos_previos: int, estado_actual: str = "cerrado") -> dict[str, Any]:
    fallos = int(fallos_previos or 0) + 1
    if fallos >= FALLOS_PARA_ABRIR:
        return {
            "circuito_estado": "abierto",
            "fallos_consecutivos": fallos,
            "circuito_abierto_hasta": time.time() + CIRCUITO_COOLDOWN_S,
        }
    return {
        "circuito_estado": estado_actual if estado_actual != "abierto" else "semi_abierto",
        "fallos_consecutivos": fallos,
        "circuito_abierto_hasta": None,
    }


def circuito_tras_cooldown(estado: str, abierto_hasta) -> str:
    """Tras cooldown, pasa de abierto → semi_abierto."""
    if estado == "abierto" and not circuito_debe_fallar_rapido(estado, abierto_hasta):
        return "semi_abierto"
    return estado


def solicitar_con_resiliencia(
    metodo: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: Any = None,
    contenido: bytes | None = None,
    idempotency_key: str | None = None,
    max_reintentos: int = 3,
    circuito: dict[str, Any] | None = None,
    cliente: httpx.Client | None = None,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Response:
    """HTTP con timeouts estrictos, tope de tamaño, Idempotency-Key, circuit breaker y backoff."""
    circ = dict(circuito or {})
    estado = circ.get("circuito_estado") or "cerrado"
    abierto_hasta = circ.get("circuito_abierto_hasta")
    estado = circuito_tras_cooldown(estado, abierto_hasta)
    if circuito_debe_fallar_rapido(estado, abierto_hasta):
        raise CircuitoAbierto("circuito abierto: proveedor temporalmente no disponible")

    hdrs = dict(headers or {})
    if idempotency_key:
        hdrs.setdefault("Idempotency-Key", idempotency_key)
    timeout = httpx.Timeout(CONNECT_TIMEOUT, read=READ_TIMEOUT)
    propio = cliente is None
    client = cliente or httpx.Client(timeout=timeout, transport=transport, follow_redirects=False)
    ultimo_error: Exception | None = None
    try:
        for intento in range(max_reintentos + 1):
            try:
                resp = client.request(
                    metodo.upper(), url,
                    headers=hdrs, json=json_body, content=contenido,
                )
                # Tope de tamaño: leer con límite.
                cuerpo = resp.read() if not resp.is_stream_consumed else resp.content
                if len(cuerpo) > MAX_RESPUESTA_BYTES:
                    raise RuntimeError("respuesta del proveedor supera 2 MB")
                # Reconstruir response usable (content ya cargado).
                if resp.status_code in (429, 502, 503, 504) and intento < max_reintentos:
                    time.sleep(_backoff_segundos(intento))
                    continue
                if resp.status_code >= 500:
                    circ.update(circuito_tras_fallo(circ.get("fallos_consecutivos", 0), estado))
                    if circuito is not None:
                        circuito.clear()
                        circuito.update(circ)
                    return resp
                circ.update(circuito_tras_exito(estado))
                if circuito is not None:
                    circuito.clear()
                    circuito.update(circ)
                return resp
            except (httpx.TransportError, httpx.TimeoutException, OSError) as exc:
                ultimo_error = exc
                if intento < max_reintentos:
                    time.sleep(_backoff_segundos(intento))
                    continue
                circ.update(circuito_tras_fallo(circ.get("fallos_consecutivos", 0), estado))
                if circuito is not None:
                    circuito.clear()
                    circuito.update(circ)
                raise
        assert ultimo_error is not None
        raise ultimo_error
    finally:
        if propio:
            client.close()


def verificar_webhook_hmac(
    raw_body: bytes,
    *,
    firma: str,
    timestamp: str | int | float,
    secreto: str,
    nonce: str,
    proveedor: str,
    conexion=None,
    empresa_id: str | None = None,
    ip_origen: str | None = None,
    ahora: float | None = None,
) -> None:
    """Verifica HMAC-SHA256 sobre `{timestamp}.{raw_body}`; anti-replay por timestamp y nonce.

    Inserta en integraciones_webhooks_log. Lanza FirmaWebhookInvalida (401) o NonceReplay (409).
    """
    ahora_ts = time.time() if ahora is None else float(ahora)
    try:
        ts = float(timestamp)
    except (TypeError, ValueError) as exc:
        raise FirmaWebhookInvalida("timestamp inválido") from exc
    if abs(ahora_ts - ts) > WEBHOOK_MAX_AGE_S:
        _registrar_webhook(
            conexion, empresa_id, proveedor, nonce, False, ip_origen, raw_body, 401,
        )
        raise FirmaWebhookInvalida("timestamp fuera de ventana (anti-replay)")

    # Mensaje canónico: f"{timestamp}.{raw_body}" (timestamp tal cual lo envió el proveedor).
    mensaje = f"{timestamp}.".encode("utf-8") + raw_body
    esperado = hmac.new(secreto.encode("utf-8"), mensaje, hashlib.sha256).hexdigest()
    recibida = (firma or "").strip()
    if recibida.lower().startswith("sha256="):
        recibida = recibida[7:]
    if not recibida or not hmac.compare_digest(esperado, recibida):
        _registrar_webhook(
            conexion, empresa_id, proveedor,
            nonce or f"invalid-{hashlib.sha256(raw_body).hexdigest()[:12]}",
            False, ip_origen, raw_body, 401,
        )
        raise FirmaWebhookInvalida("firma HMAC inválida")

    if not nonce:
        raise FirmaWebhookInvalida("nonce requerido")
    if conexion is not None:
        try:
            conexion.execute(
                "INSERT INTO integraciones_webhooks_log "
                "(empresa_id, proveedor, nonce, firma_valida, ip_origen, payload_hash, estado_http) "
                "VALUES (%s, %s, %s, TRUE, %s, %s, 200)",
                (
                    empresa_id, proveedor, nonce, ip_origen,
                    hashlib.sha256(raw_body).hexdigest(),
                ),
            )
        except Exception as exc:  # IntegrityError → replay
            nombre = type(exc).__name__
            if "Unique" in nombre or "Integrity" in nombre or "unique" in str(exc).lower():
                raise NonceReplay("nonce ya utilizado") from exc
            raise
    return None


def _registrar_webhook(conexion, empresa_id, proveedor, nonce, firma_valida, ip, raw_body, estado_http) -> None:
    if conexion is None or not nonce:
        return
    try:
        conexion.execute(
            "INSERT INTO integraciones_webhooks_log "
            "(empresa_id, proveedor, nonce, firma_valida, ip_origen, payload_hash, estado_http) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (proveedor, nonce) DO NOTHING",
            (
                empresa_id, proveedor, nonce, firma_valida, ip,
                hashlib.sha256(raw_body or b"").hexdigest(), estado_http,
            ),
        )
    except Exception:  # noqa: BLE001 — auditoría best-effort
        _log.debug("no se pudo registrar webhook log", exc_info=True)


def payload_hash(raw_body: bytes) -> str:
    return hashlib.sha256(raw_body or b"").hexdigest()
