"""Colector autorizado de inteligencia de mercado para fuentes comerciales (RF-077, RF-085, SDD-14).

Reglas estrictas de cumplimiento y seguridad:
- Solo sincroniza fuentes en estado `aprobada`, con `uso_comercial = true`, vigentes y con método `api_oficial`.
- `web_publica`: páginas comerciales abiertas (carta, promociones, catálogo) por HTTPS, respetando robots.txt; extrae
  líneas con precio y descarta todo dato de personas.
- `osintgram_experimental` solo corre con OSINTGRAM_EXPERIMENTAL_HABILITADO=1 y HIKERAPI_KEY, sobre fuentes aprobadas
  con licencia comercial, vía proveedor HTTPS (HikerAPI) y solo métricas agregadas de la publicación (texto, enlace,
  interacciones, fecha). Nunca ubicaciones, listas de personas ni seguimiento de individuos (RF-085 / CA-14.10).
- Protección SSRF: exige HTTPS, bloquea hosts locales/privados/link-local, acota tamaño (2 MB) y timeout (8 s).
- Normaliza respuestas JSON de APIs oficiales (p. ej. Meta/Instagram Graph API comercial `data[]` o catálogos públicos
  `categories[].items[]`) y delega siempre en `InteligenciaMercado.ejecutar_recoleccion` (cuotas, deduplicación SHA-256,
  manejo 429/401/403 y detección de prompt injection).
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import re
import socket
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta
from html import unescape
from typing import Any, Callable
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, NoEncontrado
from . import extractor_cafeteria
from .inteligencia_mercado import InteligenciaMercado
from .operacion import TransicionInvalida

_log = logging.getLogger(__name__)

MAX_BYTES = 2 * 1024 * 1024  # cartas con imágenes en línea pasan de 512 KB; sigue acotado
TIMEOUT_SEGUNDOS = 8.0
MAX_REDIRECTS = 5
USER_AGENT = "FadwaMarketCollector/1.0 (+https://cafeteriafadwa.com; commercial-api-only)"
TTL_CACHE_HORAS = 6
ZONA = ZoneInfo("America/Santiago")


_CABECERAS_SENSIBLES = frozenset({"authorization", "proxy-authorization", "cookie"})


def _origen_url(url: str) -> tuple[str, str, int]:
    parsed = urlparse(url)
    esquema = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    puerto = parsed.port or (443 if esquema == "https" else 80)
    return esquema, host, puerto


class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
    """Sigue redirecciones 3xx revalidando cada destino con la política anti-SSRF."""

    max_redirects = MAX_REDIRECTS

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if code not in (301, 302, 303, 307, 308):
            return None
        saltos = getattr(req, "_fadwa_redirects", 0) + 1
        if saltos > self.max_redirects:
            raise TransicionInvalida(f"demasiadas redirecciones (máximo {self.max_redirects})")
        destino = validar_url_publica_https(newurl)
        mismo_origen = _origen_url(req.full_url) == _origen_url(destino)
        cabeceras = {}
        for nombre, valor in req.header_items():
            if not mismo_origen and nombre.lower() in _CABECERAS_SENSIBLES:
                continue
            cabeceras[nombre] = valor
        nueva = urllib.request.Request(destino, headers=cabeceras, method=req.get_method())
        nueva._fadwa_redirects = saltos  # type: ignore[attr-defined]
        return nueva


def _opener_seguro() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_RedirectSeguro)


def validar_url_publica_https(url: str, *, resolver_dns: bool = True) -> str:
    """Valida que la URL sea HTTPS pública y no apunte a direcciones privadas o loopback (anti-SSRF).

    Con `resolver_dns=False` (solo cuando hay fetcher inyectado en pruebas, sin salida a red)
    se siguen bloqueando localhost e IP literales no globales; se omite getaddrinfo porque
    en sandboxes `example.com` puede resolver a rangos de benchmarking (p. ej. 198.18/15).
    En producción siempre se llama con DNS activo.
    """
    limpia = (url or "").strip()
    parsed = urlparse(limpia)
    if parsed.scheme != "https" or not parsed.hostname:
        raise TransicionInvalida("el colector oficial solo admite URLs https:// públicas")
    host = parsed.hostname.lower().rstrip(".")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise TransicionInvalida("host local o interno no permitido en el colector de mercado")
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise TransicionInvalida("dirección IP no pública bloqueada por política SSRF")
        return limpia
    except ValueError:
        pass
    if not resolver_dns:
        return limpia
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except OSError:
        # Si el DNS no resuelve en entorno sin red, se rechaza al intentar fetch
        return limpia
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise TransicionInvalida("el dominio resuelve a una IP no pública (bloqueado por política SSRF)")
    return limpia


def _entero_o_none(valor: Any) -> int | None:
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        n = int(valor)
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def _metricas_publicacion(entry: dict) -> dict[str, Any]:
    """Vistas, compartidos, guardados y duración de un reel/post oficial. Solo agregados; sin nombres de personas."""
    def primero(*claves):
        for k in claves:
            n = _entero_o_none(entry.get(k))
            if n is not None:
                return n
        return None
    tipo = str(entry.get("media_product_type") or entry.get("product_type") or entry.get("media_type") or "").upper()
    if tipo == "CLIPS":
        tipo = "REELS"
    colab = entry.get("collaborators") or entry.get("coauthor_producers") or entry.get("is_collab")
    return {
        "vistas": primero("views", "play_count", "ig_play_count", "view_count", "video_view_count", "plays"),
        "compartidos": primero("shares", "share_count"),
        "guardados": primero("saved", "saves", "save_count"),
        "duracion_s": primero("video_duration", "duration"),
        "es_reel": tipo in ("REELS", "REEL") or bool(entry.get("is_reel")),
        "es_colaboracion": bool(colab),
    }


def _leer_hiker(url: str, bearer: str | None, llamar: Callable[[str, str | None], tuple[int, Any]]) -> tuple[int, Any]:
    """La fuente de una cuenta guarda `.../v1/user/by/username?username=x`: se resuelve su id y se piden sus últimas publicaciones.
    Otras URLs (p. ej. un endpoint de medios ya armado) se leen tal cual. Un 401/403/429 del primer paso se devuelve sin insistir."""
    p = urlparse(url)
    if not p.path.rstrip("/").endswith("/v1/user/by/username"):
        return llamar(url, bearer)
    estado, perfil = llamar(url, bearer)
    if estado >= 400 or not isinstance(perfil, dict):
        return estado, perfil
    uid = perfil.get("pk") or perfil.get("id") or (perfil.get("user") or {}).get("pk")
    if not uid or not str(uid).isdigit():
        return 404, None
    return llamar(f"{p.scheme}://{p.netloc}/v1/user/medias/chunk?user_id={uid}", bearer)


def _medios_hiker(payload: Any) -> list[dict] | None:
    """Publicaciones de HikerAPI: lista plana, `[[medios], cursor]` o `{response: {items: [...]}}`; None si no es ese formato."""
    cand = payload
    if isinstance(cand, dict):
        resp = cand.get("response")
        cand = (resp.get("items") if isinstance(resp, dict) else None) or cand.get("items")
    elif isinstance(cand, list) and cand and isinstance(cand[0], list):
        cand = cand[0]
    if not isinstance(cand, list) or not cand or not all(isinstance(x, dict) for x in cand):
        return None
    if not any("caption_text" in x or "taken_at" in x or "product_type" in x for x in cand):
        return None
    return cand


def _fecha_hiker(valor: Any) -> str | None:
    if isinstance(valor, (int, float)) and not isinstance(valor, bool) and valor > 0:
        return datetime.fromtimestamp(float(valor), ZONA).isoformat()
    return str(valor) if isinstance(valor, str) and valor else None


def _items_hiker(url_base: str, medios: list[dict]) -> list[dict[str, Any]]:
    items = []
    for m in medios[:100]:
        cap = m.get("caption_text")
        if cap is None and isinstance(m.get("caption"), dict):
            cap = m["caption"].get("text")
        texto = str(cap or "").strip()
        codigo = str(m.get("code") or "").strip()
        reel = str(m.get("product_type") or "").lower() == "clips"
        enlace = f"https://www.instagram.com/{'reel' if reel else 'p'}/{codigo}/" if codigo else url_base
        if not texto and not codigo:
            continue
        likes, comments = _entero_o_none(m.get("like_count")) or 0, _entero_o_none(m.get("comment_count")) or 0
        items.append({
            "referencia_externa": str(m.get("pk") or m.get("id") or codigo)[:120],
            "enlace": enlace[:300],
            "texto": (texto or f"publicación comercial {codigo}")[:500],
            "interacciones_proxy": likes + comments,
            "fecha_publicacion": _fecha_hiker(m.get("taken_at")),
            **_metricas_publicacion(m),
        })
    return items


def parsear_payload_oficial(url_base: str, payload: Any) -> list[dict[str, Any]]:
    """Convierte respuestas JSON de APIs oficiales comerciales al formato de ítems de `ejecutar_recoleccion`."""
    items: list[dict[str, Any]] = []
    if isinstance(payload, str):
        return parsear_html_publico(url_base, payload)
    medios = _medios_hiker(payload)
    if medios is not None:
        return _items_hiker(url_base, medios)
    if not isinstance(payload, dict):
        return items

    # 1. Formato Meta / Instagram Graph API oficial (cuentas comerciales): {"data": [{id, caption, permalink, ...}]}
    if isinstance(payload.get("data"), list):
        for entry in payload["data"][:100]:
            if not isinstance(entry, dict):
                continue
            texto = (entry.get("caption") or entry.get("message") or entry.get("text") or "").strip()
            enlace = (entry.get("permalink") or entry.get("permalink_url") or url_base).strip()
            likes = int(entry.get("like_count") or 0)
            comments = int(entry.get("comments_count") or 0)
            if not texto and not entry.get("id"):
                continue
            items.append({
                "referencia_externa": str(entry.get("id") or "")[:120],
                "enlace": enlace[:300],
                "texto": (texto or f"publicación comercial {entry.get('id')}")[:500],
                "interacciones_proxy": max(0, likes + comments),
                "fecha_publicacion": entry.get("timestamp") or entry.get("created_time"),
                **_metricas_publicacion(entry),
            })
        return items

    # 2. Formato catálogo JSON comercial público: {"categories": [{"title": ..., "items": [{title, price, description}]}]}
    if isinstance(payload.get("categories"), list):
        for cat in payload["categories"]:
            if not isinstance(cat, dict):
                continue
            cat_title = str(cat.get("title") or cat.get("id") or "carta").strip()
            for prod in (cat.get("items") or [])[:100]:
                if not isinstance(prod, dict):
                    continue
                titulo = str(prod.get("title") or prod.get("name") or "").strip()
                if not titulo:
                    continue
                precio = prod.get("price")
                desc = str(prod.get("description") or "").strip()
                resumen = f"[{cat_title}] {titulo}"
                if isinstance(precio, int) and precio > 0:
                    resumen += f" · ${precio} CLP"
                if desc:
                    resumen += f" — {desc}"
                pid = str(prod.get("id") or titulo).strip()
                items.append({
                    "referencia_externa": pid[:120],
                    "enlace": f"{url_base.rstrip('/')}#{pid}"[:300],
                    "texto": resumen[:500],
                    "interacciones_proxy": 0,
                })
        return items

    # 3. Formato lista plana de ítems comerciales: {"items": [{enlace/url, texto/title, ...}]}
    if isinstance(payload.get("items"), list):
        for entry in payload["items"][:100]:
            if not isinstance(entry, dict):
                continue
            texto = str(entry.get("texto_minimo") or entry.get("texto") or entry.get("title") or "").strip()
            if not texto:
                continue
            items.append({
                "referencia_externa": str(entry.get("referencia_externa") or entry.get("id") or "")[:120],
                "enlace": str(entry.get("enlace") or entry.get("url") or url_base).strip()[:300],
                "texto": texto[:500],
                "interacciones_proxy": max(0, int(entry.get("interacciones_proxy") or entry.get("interaccion_proxy") or 0)),
            })
    return items


PRECIO_CLP = re.compile(r"\$\s?\d{1,3}(?:\.\d{3})+|\$\s?\d{3,6}")
BLOQUES_IGNORADOS = re.compile(r"<(script|style|noscript|svg|head)\b.*?</\1>", re.S | re.I)
ETIQUETA_CORTE = re.compile(r"</?(?:p|div|li|tr|td|h[1-6]|br|section|article|ul|ol|table)\b[^>]*>", re.I)
ETIQUETA = re.compile(r"<[^>]+>")


def robots_permite(texto_robots: str, url: str, agente: str = USER_AGENT) -> bool:
    """True si robots.txt permite consultar la URL con este agente. Un robots vacío permite todo."""
    rp = urllib.robotparser.RobotFileParser()
    rp.parse((texto_robots or "").splitlines())
    return rp.can_fetch(agente.split("/")[0], url)


def parsear_html_publico(url_base: str, html: str) -> list[dict[str, Any]]:
    """Extrae líneas de texto con precio de una página comercial abierta (carta, promoción, catálogo)."""
    limpio = BLOQUES_IGNORADOS.sub(" ", html or "")
    limpio = ETIQUETA_CORTE.sub("\n", limpio)
    limpio = unescape(ETIQUETA.sub(" ", limpio))
    vistos: set[str] = set()
    items: list[dict[str, Any]] = []
    for linea in limpio.splitlines():
        texto = " ".join(linea.split())
        if len(texto) < 4 or not PRECIO_CLP.search(texto) or texto in vistos:
            continue
        vistos.add(texto)
        items.append({
            "referencia_externa": f"web-{len(items) + 1}",
            "enlace": url_base[:300],
            "texto": texto[:500],
            "interacciones_proxy": 0,
        })
        if len(items) >= 100:
            break
    return items


def _fetch_https_texto(
    url: str,
    bearer: str | None = None,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
) -> tuple[int, Any, dict[str, str]]:
    """Descarga HTML público si robots.txt lo permite. Devuelve (status, texto|None, cabeceras)."""
    p = urlparse(url)
    ok, robots, _ = _leer_bytes(f"{p.scheme}://{p.netloc}/robots.txt")
    if ok == 200 and robots and not robots_permite(robots.decode("utf-8", "replace"), url):
        raise TransicionInvalida("robots.txt de la fuente no permite la consulta automática")
    estado, cuerpo, cab = _leer_bytes(url, etag=etag, last_modified=last_modified)
    if estado == 304:
        return 304, None, cab
    return estado, (cuerpo.decode("utf-8", "replace") if estado < 400 and cuerpo else None), cab


def _leer_bytes(
    url: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
) -> tuple[int, bytes, dict[str, str]]:
    url_segura = validar_url_publica_https(url)
    headers = {"Accept": "text/html,*/*", "User-Agent": USER_AGENT}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    req = urllib.request.Request(url_segura, headers=headers, method="GET")
    try:
        with _opener_seguro().open(req, timeout=TIMEOUT_SEGUNDOS) as resp:
            raw = resp.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise TransicionInvalida("la página de la fuente supera el máximo permitido (2 MB)")
            cab = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, raw, cab
    except TransicionInvalida:
        raise
    except urllib.error.HTTPError as err:
        cab = {k.lower(): v for k, v in (err.headers.items() if err.headers else [])}
        if int(err.code) == 304:
            return 304, b"", cab
        return int(err.code), b"", cab
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TransicionInvalida(f"no se pudo conectar con la fuente: {type(exc).__name__}") from exc


def _hash_contenido(cuerpo: str | bytes | None) -> str | None:
    if cuerpo is None:
        return None
    if isinstance(cuerpo, str):
        cuerpo = cuerpo.encode("utf-8", "replace")
    return hashlib.sha256(cuerpo).hexdigest()


def _leer_cache_fuente(mi: InteligenciaMercado, empresa_id: str, fuente_id: str) -> dict[str, Any]:
    try:
        fila = mi.c.execute(
            "SELECT cache_etag, cache_last_modified, cache_content_hash, cache_hasta "
            "FROM mi_fuentes WHERE empresa_id = %s AND id = %s",
            (empresa_id, fuente_id),
        ).fetchone()
    except Exception:  # noqa: BLE001 — columnas aún no migradas
        return {}
    if not fila:
        return {}
    return {
        "etag": fila[0],
        "last_modified": fila[1],
        "content_hash": fila[2],
        "cache_hasta": fila[3],
    }


def _guardar_cache_fuente(
    mi: InteligenciaMercado,
    empresa_id: str,
    fuente_id: str,
    *,
    etag: str | None,
    last_modified: str | None,
    content_hash: str | None,
    ttl_horas: int = TTL_CACHE_HORAS,
) -> None:
    hasta = datetime.now(ZONA) + timedelta(hours=max(1, ttl_horas))
    try:
        mi.c.execute(
            "UPDATE mi_fuentes SET cache_etag = COALESCE(%s, cache_etag), "
            "cache_last_modified = COALESCE(%s, cache_last_modified), "
            "cache_content_hash = COALESCE(%s, cache_content_hash), "
            "cache_hasta = %s, actualizado_en = clock_timestamp() "
            "WHERE empresa_id = %s AND id = %s",
            (etag, last_modified, content_hash, hasta, empresa_id, fuente_id),
        )
    except Exception:  # noqa: BLE001
        _log.debug("no se pudo guardar caché de fuente %s", fuente_id, exc_info=True)


def _fetch_https_json(url: str, bearer: str | None = None, cabecera: str = "Authorization") -> tuple[int, Any]:
    url_segura = validar_url_publica_https(url)
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if bearer:
        headers[cabecera] = f"Bearer {bearer}" if cabecera == "Authorization" else bearer
    req = urllib.request.Request(url_segura, headers=headers, method="GET")
    try:
        with _opener_seguro().open(req, timeout=TIMEOUT_SEGUNDOS) as resp:
            raw = resp.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise TransicionInvalida("la respuesta de la fuente comercial supera el máximo permitido (2 MB)")
            try:
                return resp.status, json.loads(raw.decode("utf-8"))
            except ValueError as exc:
                raise TransicionInvalida("la fuente api_oficial no devolvió JSON válido") from exc
    except TransicionInvalida:
        raise
    except urllib.error.HTTPError as err:
        return int(err.code), None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TransicionInvalida(f"no se pudo conectar con la fuente oficial: {type(exc).__name__}") from exc


def sincronizar_fuente_oficial(
    mi: InteligenciaMercado,
    actor: Actor,
    empresa_id: str,
    fuente_id: str,
    *,
    bearer: str | None = None,
    fetcher: Callable[[str, str | None], tuple[int, Any]] | None = None,
) -> dict:
    """Sincroniza una fuente `api_oficial`/`web_publica` aprobada (RF-077 / RF-085).

    Usa ETag / Last-Modified / content_hash + TTL para omitir re-parseo cuando la fuente no cambió.
    """
    actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
    fila = mi.c.execute(
        "SELECT url, metodo, estado, uso_comercial FROM mi_fuentes WHERE empresa_id = %s AND id = %s",
        (empresa_id, fuente_id),
    ).fetchone()
    if fila is None:
        raise NoEncontrado("recurso no encontrado")
    url, metodo, estado, uso_comercial = fila
    experimental = metodo == "osintgram_experimental"
    if experimental:
        if os.environ.get("OSINTGRAM_EXPERIMENTAL_HABILITADO") != "1":
            raise TransicionInvalida(
                "osintgram_experimental está bloqueado: requiere OSINTGRAM_EXPERIMENTAL_HABILITADO=1"
            )
        bearer = bearer or os.environ.get("HIKERAPI_KEY")
        if not bearer:
            raise TransicionInvalida("osintgram_experimental requiere HIKERAPI_KEY en el entorno")
    elif metodo not in ("api_oficial", "web_publica"):
        raise TransicionInvalida(f"la sincronización automática no aplica al método '{metodo}'")
    if estado != "aprobada" or not uso_comercial:
        raise TransicionInvalida("la fuente debe estar aprobada y contar con licencia de uso comercial")

    cache = _leer_cache_fuente(mi, empresa_id, fuente_id) if fetcher is None else {}
    ahora = datetime.now(ZONA)
    hasta = cache.get("cache_hasta")
    if hasta is not None and getattr(hasta, "tzinfo", None) is None:
        hasta = hasta.replace(tzinfo=ZONA)
    if fetcher is None and cache.get("content_hash") and hasta and hasta > ahora:
        # TTL vigente: no reconsultar la red.
        res = mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=[], http_status=304)
        return {
            **res,
            "adaptador_ejecutado": metodo,
            "items_recibidos": 0,
            "senales_creadas": 0,
            "desde_cache": True,
            "cache_motivo": "ttl",
        }

    # Producción: validación completa con DNS. Con fetcher de prueba (sin red): misma
    # política de esquema/host/IP literal, sin DNS (aislado; no es bypass de producción).
    url_segura = validar_url_publica_https(url, resolver_dns=fetcher is None)
    cabeceras: dict[str, str] = {}
    if fetcher is not None:
        status, payload = _leer_hiker(url_segura, bearer, fetcher) if experimental else fetcher(url_segura, bearer)
    elif metodo == "web_publica":
        status, payload, cabeceras = _fetch_https_texto(
            url_segura,
            bearer,
            etag=cache.get("etag"),
            last_modified=cache.get("last_modified"),
        )
    elif experimental:
        status, payload = _leer_hiker(url_segura, bearer, lambda u, b: _fetch_https_json(u, b, "x-access-key"))
    else:
        status, payload = _fetch_https_json(url_segura, bearer)

    if status == 304:
        _guardar_cache_fuente(
            mi, empresa_id, fuente_id,
            etag=cabeceras.get("etag") or cache.get("etag"),
            last_modified=cabeceras.get("last-modified") or cache.get("last_modified"),
            content_hash=cache.get("content_hash"),
        )
        res = mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=[], http_status=304)
        return {
            **res,
            "adaptador_ejecutado": metodo,
            "items_recibidos": 0,
            "senales_creadas": 0,
            "desde_cache": True,
            "cache_motivo": "not_modified",
        }

    if status in (401, 403, 429):
        return mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=[], http_status=status)
    if status >= 400:
        raise TransicionInvalida(f"la fuente oficial respondió HTTP {status}")

    content_hash = _hash_contenido(
        payload if isinstance(payload, (str, bytes))
        else json.dumps(payload, sort_keys=True, default=str)
    )
    if (
        fetcher is None
        and content_hash
        and cache.get("content_hash")
        and content_hash == cache["content_hash"]
    ):
        _guardar_cache_fuente(
            mi, empresa_id, fuente_id,
            etag=cabeceras.get("etag"),
            last_modified=cabeceras.get("last-modified"),
            content_hash=content_hash,
        )
        res = mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=[], http_status=status)
        return {
            **res,
            "adaptador_ejecutado": metodo,
            "items_recibidos": 0,
            "senales_creadas": 0,
            "desde_cache": True,
            "cache_motivo": "same_hash",
        }

    if metodo == "web_publica" and isinstance(payload, str):
        def _llamar_anidado(u: str, b: str | None) -> tuple[int, Any]:
            if fetcher is not None:
                return fetcher(u, b)
            st, cuerpo, _ = _fetch_https_texto(u, b)
            return st, cuerpo

        _nombrar_competidor(mi, empresa_id, fuente_id, url_segura, payload)
        guardar_contacto(mi, empresa_id, fuente_id, url_segura, payload)
        items = _items_cafeteria(
            url_segura, payload, _llamar_anidado, bearer, resolver_dns=fetcher is None,
        )
    else:
        items = parsear_payload_oficial(url_segura, payload)
    res = mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=items, http_status=status)
    senales = (
        _registrar_senales(
            mi, actor, empresa_id, res.get("observaciones", []), items,
            recoleccion_id=res.get("recoleccion_id"), fuente_id=fuente_id,
        ) if metodo == "web_publica" else 0
    )
    if fetcher is None:
        _guardar_cache_fuente(
            mi, empresa_id, fuente_id,
            etag=cabeceras.get("etag"),
            last_modified=cabeceras.get("last-modified"),
            content_hash=content_hash,
        )
    return {
        **res,
        "adaptador_ejecutado": metodo,
        "items_recibidos": len(items),
        "senales_creadas": senales,
        "desde_cache": False,
        "cache_motivo": None,
    }


def guardar_contacto(mi: InteligenciaMercado, empresa_id: str, fuente_id: str, url: str, html: str) -> bool:
    """Guarda el contacto comercial del negocio visto en su propia página (IN-04). Solo completa lo que falta o actualiza lo que viene de su
    sitio (no pisa dirección ni horario de OpenStreetMap); lo que parece personal no se guarda, solo se cuenta. Nunca impide la recolección."""
    datos = extractor_cafeteria.contacto_comercial(html)
    if not any(datos[k] for k in ("telefono", "email_comercial", "direccion", "horarios")) and not datos["descartados"]:
        return False
    parte = urlparse(url)
    sitio = f"{parte.scheme}://{parte.hostname}" if parte.hostname else None
    try:
        mi.c.execute(
            "INSERT INTO mi_competidor_perfil (empresa_id, competidor_id, direccion, horarios, telefono, email_comercial, sitio_web, "
            "contacto_fuente, contacto_capturado_en, contacto_descartado, fuente_perfil, actualizado_en) "
            "SELECT %s, f.competidor_id, %s, %s, %s, %s, %s, %s, clock_timestamp(), %s, 'sitio_web', clock_timestamp() "
            "FROM mi_fuentes f WHERE f.empresa_id = %s AND f.id = %s "
            "ON CONFLICT (empresa_id, competidor_id) DO UPDATE SET "
            "direccion = COALESCE(mi_competidor_perfil.direccion, EXCLUDED.direccion), "
            "horarios = COALESCE(mi_competidor_perfil.horarios, EXCLUDED.horarios), "
            "telefono = COALESCE(EXCLUDED.telefono, mi_competidor_perfil.telefono), "
            "email_comercial = COALESCE(EXCLUDED.email_comercial, mi_competidor_perfil.email_comercial), "
            "sitio_web = COALESCE(EXCLUDED.sitio_web, mi_competidor_perfil.sitio_web), "
            "contacto_fuente = EXCLUDED.contacto_fuente, contacto_capturado_en = clock_timestamp(), "
            "contacto_descartado = EXCLUDED.contacto_descartado, actualizado_en = clock_timestamp()",
            (empresa_id, datos["direccion"], datos["horarios"], datos["telefono"], datos["email_comercial"], sitio, url[:300],
             int(datos["descartados"]), empresa_id, fuente_id))
        return True
    except Exception:  # noqa: BLE001 — sin la columna o la tabla (ambiente sin migrar) la recolección sigue
        return False


def _nombrar_competidor(mi: InteligenciaMercado, empresa_id: str, fuente_id: str, url: str, html: str) -> None:
    """Un competidor registrado solo por su sitio se llama como su dominio; con la página en mano se le pone su nombre comercial.
    Solo cambia si el nombre sigue siendo el dominio (nunca pisa uno puesto por una persona)."""
    host = (urlparse(url).hostname or "").removeprefix("www.")
    nombre = extractor_cafeteria.nombre_comercial(html)
    if not host or not nombre or nombre.lower() == host.lower():
        return
    try:
        mi.c.execute(
            "UPDATE mi_competidores SET nombre = %s WHERE empresa_id = %s AND lower(nombre) = lower(%s) AND id = "
            "(SELECT competidor_id FROM mi_fuentes WHERE empresa_id = %s AND id = %s)",
            (nombre, empresa_id, host, empresa_id, fuente_id))
    except Exception:  # noqa: BLE001 — un nombre repetido (índice único) no debe impedir la recolección
        _log.warning("no se pudo actualizar el nombre comercial del competidor de la fuente %s", fuente_id, exc_info=True)
        return


def _items_cafeteria(url: str, html: str, llamar: Callable[[str, str | None], tuple[int, Any]], bearer: str | None,
                     *, resolver_dns: bool) -> list[dict[str, Any]]:
    """Extractor propio para cafeterías. Si la página principal da poco, sigue hasta 3 páginas de carta del mismo sitio
    (cada una con la misma política: HTTPS, anti-SSRF y robots.txt). Sin resultados, cae al extractor genérico."""
    items = extractor_cafeteria.extraer_items(html, url)
    paginas = [(url, html)]
    if len(items) < 5:
        for candidata in extractor_cafeteria.candidatas_carta(url, html):
            try:
                validar_url_publica_https(candidata, resolver_dns=resolver_dns)
                estado, cuerpo = llamar(candidata, bearer)
            except TransicionInvalida:
                continue  # robots, tamaño o conexión: se omite esa página y se sigue con las demás
            if estado < 400 and isinstance(cuerpo, str):
                paginas.append((candidata, cuerpo))
                items += extractor_cafeteria.extraer_items(cuerpo, candidata)
        vistos, unicos = set(), []
        for it in items:
            clave = (it["producto_canonico"], it["variante_tamano"], it["tipo_precio"], it["precio_clp"])
            if clave not in vistos:
                vistos.add(clave)
                unicos.append({**it, "referencia_externa": f"cafe-{len(unicos) + 1}"})
        items = unicos
    if not items:                                  # carta pintada con JavaScript: se busca el JSON público que consume (#266)
        for pagina_url, pagina_html in paginas:
            items = _items_desde_json_publico(pagina_url, pagina_html, llamar, bearer, resolver_dns=resolver_dns)
            if items:
                break
    if not items and resolver_dns:                 # solo en producción (con DNS real); las pruebas con fetcher no lanzan procesos
        items = _items_con_respaldo(paginas, resolver_dns=resolver_dns)
    return items or parsear_html_publico(url, html)


def _descargar_imagen(url: str) -> bytes | None:
    """Imagen pública del mismo sitio, con la misma política que cualquier lectura (HTTPS, anti-SSRF, robots.txt, tamaño)."""
    try:
        validar_url_publica_https(url)
        p = urlparse(url)
        ok, robots, _ = _leer_bytes(f"{p.scheme}://{p.netloc}/robots.txt")
        if ok == 200 and robots and not robots_permite(robots.decode("utf-8", "replace"), url):
            return None
        estado, cuerpo, _ = _leer_bytes(url)
        return cuerpo if estado < 400 and cuerpo else None
    except TransicionInvalida:
        return None


def _items_con_respaldo(paginas: list[tuple[str, str]], *, resolver_dns: bool) -> list[dict[str, Any]]:
    """Última instancia cuando el HTML no trae la carta: 1) navegador sin cabeza (JavaScript) y 2) OCR de las imágenes (#265, #266).
    Lo leído por OCR queda siempre con confianza baja, o sea en revisión humana."""
    from . import lectores_carta
    pagina_url, pagina_html = paginas[-1]
    for u, h in paginas[:3]:
        if lectores_carta.navegador_disponible():
            try:
                validar_url_publica_https(u, resolver_dns=resolver_dns)
            except TransicionInvalida:
                continue
            dom = lectores_carta.renderizar_html(u)
            if dom:
                items = extractor_cafeteria.extraer_items(dom, u)
                if items:
                    return items
                pagina_url, pagina_html = u, dom
    for u, h in [(pagina_url, pagina_html)] + paginas[:3]:
        items = lectores_carta.items_desde_imagenes(u, h, _descargar_imagen)
        if items:
            return items
    _log.warning("la fuente %s no entregó ítems ni con navegador ni con OCR", paginas[0][0])
    return []


_SCRIPT_SRC = re.compile(r"""<script[^>]+src=["']([^"']+\.js)(?:\?[^"']*)?["']""", re.I)


def _items_desde_json_publico(url: str, html: str, llamar: Callable[[str, str | None], tuple[int, Any]], bearer: str | None,
                              *, resolver_dns: bool) -> list[dict[str, Any]]:
    """Cartas que se pintan con JavaScript desde un JSON público (p. ej. `fetch('/api/menu')`), sin navegador (#266).
    Solo scripts y rutas del MISMO sitio, con la misma política que cualquier lectura (HTTPS, anti-SSRF, robots.txt),
    máximo 4 scripts y 3 rutas; las rutas privadas (admin, cuenta, pedido, pago) se descartan."""
    base = urlparse(url)
    mismos: list[str] = []
    for src in _SCRIPT_SRC.findall(html or ""):
        absoluto = urljoin(url, src)
        if urlparse(absoluto).netloc == base.netloc and absoluto not in mismos:
            mismos.append(absoluto)
    for script in mismos[:4]:
        try:
            validar_url_publica_https(script, resolver_dns=resolver_dns)
            estado, js = llamar(script, bearer)
        except TransicionInvalida:
            continue
        if estado >= 400 or not isinstance(js, str):
            continue
        for ruta in extractor_cafeteria.rutas_api_publicas(js):
            api = f"{base.scheme}://{base.netloc}{ruta}"
            try:
                validar_url_publica_https(api, resolver_dns=resolver_dns)
                estado, cuerpo = llamar(api, bearer)
                datos = json.loads(cuerpo) if isinstance(cuerpo, str) else cuerpo
            except (TransicionInvalida, ValueError):
                continue
            if estado < 400:
                items = extractor_cafeteria.extraer_json_menu(datos, api)
                if items:
                    return items
    return []


def _observacion_por_texto(mi: InteligenciaMercado, empresa_id: str, fuente_id: str, texto: str) -> str | None:
    from .inteligencia_mercado import _sha256
    fila = mi.c.execute(
        "SELECT id FROM mi_observaciones WHERE empresa_id = %s AND fuente_id = %s AND contenido_sha256 = %s",
        (empresa_id, fuente_id, _sha256((texto or "").strip())),
    ).fetchone()
    return fila[0] if fila else None


def _registrar_senales(mi: InteligenciaMercado, actor: Actor, empresa_id: str, obs_ids: list[str], items: list[dict],
                       *, recoleccion_id: str | None = None, fuente_id: str | None = None) -> int:
    """Convierte cada ítem leído en señal (si la observación es nueva) e historial inmutable.
    Un precio que vuelve a un valor ya visto se registra otra vez: la paridad usa la última lectura."""
    from .radar_comercial import RadarComercial

    if not fuente_id or not recoleccion_id:
        return 0
    fuente = mi.c.execute(
        "SELECT competidor_id FROM mi_fuentes WHERE empresa_id = %s AND id = %s",
        (empresa_id, fuente_id),
    ).fetchone()
    if fuente is None:
        return 0
    competidor_id = fuente[0]
    nuevas = set(obs_ids or [])
    radar = RadarComercial(mi.c)
    creadas = 0
    for it in items:
        if "precio_clp" not in it or not it.get("en_rubro", True):
            continue
        texto = it.get("texto") or extractor_cafeteria.texto_observacion(it)
        oid = _observacion_por_texto(mi, empresa_id, fuente_id, texto)
        if oid is None:
            continue
        sen = None
        if oid in nuevas:
            try:
                sen = mi.registrar_senal(actor, empresa_id, oid, extractor_cafeteria.a_senal(it))
                creadas += 1
            except TransicionInvalida:
                sen = None  # salida rechazada por el esquema cerrado: la observación queda, sin señal
        try:
            radar.registrar_precio_observado(
                empresa_id,
                competidor_id=competidor_id,
                fuente_id=fuente_id,
                recoleccion_id=recoleccion_id,
                observacion_id=oid,
                senal_id=(sen or {}).get("senal_id"),
                producto_nombre=it.get("producto_canonico") or it.get("producto_nombre") or "Producto",
                precio_clp=it["precio_clp"],
                tipo_precio=it.get("tipo_precio") or "regular",
                confianza=it.get("confianza") or 0.5,
                nombre_original=it.get("nombre_original"),
                variante_tamano=it.get("variante_tamano"),
                categoria=it.get("categoria") or "",
                enlace=it.get("enlace"),
            )
        except Exception:  # noqa: BLE001 — historial no debe tumbar la recolección
            _log.warning("no se pudo guardar el historial de precio de %s", it.get("producto_canonico"), exc_info=True)
    return creadas


def vista_previa_fuente(
    mi: InteligenciaMercado, actor: Actor, empresa_id: str, fuente_id: str,
    *, fetcher: Callable[[str, str | None], tuple[int, Any]] | None = None,
) -> dict:
    """Qué leería el colector de esta fuente, **sin guardar nada**. Es la revisión previa a aprobar (SDD-14: validar permisos y campos):
    misma política que la recolección (HTTPS, anti-SSRF, robots.txt, tamaño y tiempo acotados) y solo para quien puede aprobar.
    Un sitio que no se puede leer no es un error: se devuelve el motivo para que la persona decida."""
    actor.exigir("aprobar_fuente_mercado", empresa_id, None)
    fila = mi.c.execute("SELECT url, metodo, estado FROM mi_fuentes WHERE empresa_id = %s AND id = %s", (empresa_id, fuente_id)).fetchone()
    if fila is None:
        raise NoEncontrado("recurso no encontrado")
    url, metodo, estado = fila
    base = {"fuente_id": fuente_id, "url": url, "metodo": metodo, "estado": estado, "guardado": False}
    mi._auditar(actor, empresa_id, None, "vista_previa_fuente_mercado", "fuente_mercado", fuente_id)
    if estado not in ("pendiente", "aprobada"):
        return {**base, "leida": False, "motivo": f"la fuente está {estado}"}
    if metodo != "web_publica":
        return {**base, "leida": False, "motivo": "la vista previa solo existe para sitios web públicos"}
    try:
        url_segura = validar_url_publica_https(url, resolver_dns=fetcher is None)
        llamar = fetcher or _fetch_https_texto
        status, html = llamar(url_segura, None)
        if status in (401, 403, 429):
            return {**base, "leida": False, "motivo": f"el sitio respondió HTTP {status}: no permite la lectura automática y no se evade"}
        if status >= 400 or not isinstance(html, str):
            return {**base, "leida": False, "motivo": f"el sitio respondió HTTP {status}"}
        items = _items_cafeteria(url_segura, html, llamar, None, resolver_dns=fetcher is None)
        nombre = extractor_cafeteria.nombre_comercial(html)
    except TransicionInvalida as exc:
        return {**base, "leida": False, "motivo": str(exc)}
    de_cafeteria = [i for i in items if i.get("en_rubro")]
    comparables = [i for i in de_cafeteria if i.get("variante_tamano") and i.get("tipo_precio") == "regular"]
    ejemplos = sorted(de_cafeteria, key=lambda i: (-float(i.get("confianza", 0)), i.get("categoria", ""), i.get("producto_canonico", "")))[:8]
    util = len(de_cafeteria) >= 5
    return {
        **base, "leida": True, "nombre_comercial": nombre or None, "lineas_con_precio": len(items), "de_cafeteria": len(de_cafeteria),
        "comparables": len(comparables), "veredicto": "util" if util else "pocos_datos",
        "mensaje": (f"Leería {len(de_cafeteria)} precios de cafetería ({len(comparables)} comparables)." if util
                    else "Tiene pocos precios de cafetería legibles: aprobarla aportaría poco. Puede ser una carta en imagen o armada con JavaScript."),
        "ejemplos": [{"producto": i.get("producto_canonico"), "variante": i.get("variante_tamano"), "precio_clp": i.get("precio_clp"),
                      "tipo_precio": i.get("tipo_precio"), "categoria": i.get("categoria")} for i in ejemplos],
    }

