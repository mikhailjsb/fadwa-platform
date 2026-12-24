"""Recolector OSINT de fuentes públicas abiertas (prensa, RSS, OpenGraph).

Sin inventar datos: si una fuente bloquea, se omite y se registra.
Timeouts cortos + circuit-breaker por dominio. No scrapea redes privadas ni login walls.
"""
from __future__ import annotations

import logging
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from html import unescape
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from ..core.permisos import Actor
from .actividad_competencia import ActividadCompetencia
from .operacion import _id

_log = logging.getLogger("servicio.osint_recolector")
ZONA = ZoneInfo("America/Santiago")

USER_AGENT = "FadwaOsintPublic/1.0 (+https://cafeteriafadwa.com; public-sources-only)"
TIMEOUT_S = 6.0
MAX_BYTES = 512 * 1024
CIRCUIT_FALLOS = 2
CIRCUIT_COOLDOWN_S = 900

# Circuit-breaker en memoria por host (proceso).
_circuit: dict[str, dict[str, Any]] = {}

Fetcher = Callable[[str], tuple[int, str | None, dict[str, str]]]


FUENTES_RSS = (
    {
        "id": "google_news_fadwa",
        "etiqueta": "Google News · Cafetería Fadwa Chillán",
        "alcance": "audiencia_fadwa",
        "canal": "rss",
        "url": (
            "https://news.google.com/rss/search?q="
            + quote_plus("Cafetería Fadwa Chillán OR \"Cafe Fadwa\" Chillán")
            + "&hl=es-419&gl=CL&ceid=CL:es-419"
        ),
    },
    {
        "id": "google_news_cafes_chillan",
        "etiqueta": "Google News · cafeterías Chillán",
        "alcance": "competencia",
        "canal": "rss",
        "url": (
            "https://news.google.com/rss/search?q="
            + quote_plus("cafetería OR café Chillán -Fadwa")
            + "&hl=es-419&gl=CL&ceid=CL:es-419"
        ),
    },
    {
        "id": "la_discusion",
        "etiqueta": "La Discusión (RSS)",
        # Alcance se decide por ítem (Fadwa / rubro / descarte); jamás por defecto.
        "alcance": "mixto",
        "canal": "rss",
        "url": "https://www.ladiscusion.cl/feed/",
    },
)

# Páginas públicas con OpenGraph / metadatos (sin login).
FUENTES_OG = (
    {
        "id": "fadwa_web",
        "etiqueta": "Sitio Cafetería Fadwa",
        "alcance": "audiencia_fadwa",
        "canal": "web_publica",
        "url": "https://cafeteriafadwa.com/",
        "competidor_nombre": None,
    },
)


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().rstrip(".")


def _circuit_abierto(host: str) -> bool:
    est = _circuit.get(host) or {}
    hasta = est.get("cooldown_hasta") or 0
    return time.monotonic() < hasta and int(est.get("fallos") or 0) >= CIRCUIT_FALLOS


def _circuit_ok(host: str) -> None:
    _circuit[host] = {"fallos": 0, "cooldown_hasta": 0}


def _circuit_fallo(host: str) -> None:
    est = _circuit.get(host) or {"fallos": 0}
    fallos = int(est.get("fallos") or 0) + 1
    _circuit[host] = {
        "fallos": fallos,
        "cooldown_hasta": time.monotonic() + CIRCUIT_COOLDOWN_S if fallos >= CIRCUIT_FALLOS else 0,
    }


def fetch_publico(url: str) -> tuple[int, str | None, dict[str, str]]:
    """GET HTTPS público. Devuelve (status, cuerpo_texto|None, cabeceras)."""
    host = _host(url)
    if not host or _circuit_abierto(host):
        return 0, None, {"x-circuit": "open"}
    req = Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/html, */*"},
        method="GET",
    )
    try:
        with urlopen(req, timeout=TIMEOUT_S) as resp:
            raw = resp.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                _circuit_fallo(host)
                return int(resp.status), None, dict(resp.headers.items())
            texto = raw.decode("utf-8", "replace")
            _circuit_ok(host)
            return int(resp.status), texto, {k.lower(): v for k, v in resp.headers.items()}
    except HTTPError as err:
        _circuit_fallo(host)
        return int(err.code), None, {}
    except (URLError, TimeoutError, OSError) as exc:
        _log.info("osint fuente %s omitida: %s", host, type(exc).__name__)
        _circuit_fallo(host)
        return 0, None, {}


_TAG = re.compile(r"<[^>]+>")
_META_OG = re.compile(
    r'<meta[^>]+property=["\']og:(title|description|url)["\'][^>]+content=["\']([^"\']+)["\']',
    re.I,
)
_META_OG_ALT = re.compile(
    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:(title|description|url)["\']',
    re.I,
)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def _texto_plano(html: str, limite: int = 500) -> str:
    t = unescape(_TAG.sub(" ", html or ""))
    return " ".join(t.split())[:limite]


def parsear_rss(xml_texto: str, *, max_items: int = 12) -> list[dict[str, Any]]:
    """Extrae ítems RSS/Atom. Sin inventar: solo lo que venga en el feed."""
    if not xml_texto or "<" not in xml_texto:
        return []
    try:
        root = ET.fromstring(xml_texto)
    except ET.ParseError:
        return []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    items: list[dict[str, Any]] = []
    # RSS 2.0
    for item in root.findall(".//item"):
        titulo = (item.findtext("title") or "").strip()
        enlace = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not titulo and not desc:
            continue
        items.append({
            "titulo": _texto_plano(titulo, 150),
            "enlace": enlace[:300] or None,
            "texto": _texto_plano(desc or titulo, 800),
            "publicado_en": pub or None,
        })
        if len(items) >= max_items:
            return items
    # Atom
    for entry in root.findall(".//atom:entry", ns) or root.findall(".//{http://www.w3.org/2005/Atom}entry"):
        titulo = (entry.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
        enlace_el = entry.find("{http://www.w3.org/2005/Atom}link")
        enlace = (enlace_el.get("href") if enlace_el is not None else "") or ""
        summary = (
            entry.findtext("{http://www.w3.org/2005/Atom}summary")
            or entry.findtext("{http://www.w3.org/2005/Atom}content")
            or ""
        ).strip()
        if not titulo and not summary:
            continue
        items.append({
            "titulo": _texto_plano(titulo, 150),
            "enlace": enlace[:300] or None,
            "texto": _texto_plano(summary or titulo, 800),
            "publicado_en": None,
        })
        if len(items) >= max_items:
            break
    return items


def parsear_opengraph(html: str, url: str) -> dict[str, str] | None:
    if not html:
        return None
    meta: dict[str, str] = {}
    for m in _META_OG.finditer(html):
        meta[m.group(1).lower()] = unescape(m.group(2)).strip()
    for m in _META_OG_ALT.finditer(html):
        meta[m.group(2).lower()] = unescape(m.group(1)).strip()
    if "title" not in meta:
        tm = _TITLE.search(html)
        if tm:
            meta["title"] = _texto_plano(tm.group(1), 150)
    if not meta.get("title") and not meta.get("description"):
        return None
    return {
        "titulo": (meta.get("title") or "")[:150],
        "texto": (meta.get("description") or meta.get("title") or "")[:800],
        "enlace": (meta.get("url") or url)[:300],
    }


_FADWA = re.compile(r"\bfadwa\b|cafeteriafadwa", re.I)
_RUBRO_CAFE = re.compile(
    r"cafeter[ií]as?|caf[eé]s?\b|coffee|tostadur[ií]a|pasteler[ií]a|"
    r"reposter[ií]a|helader[ií]a|brunch|barista|espresso|gastronom",
    re.I,
)


def menciona_fadwa(texto: str) -> bool:
    """True solo si aparece Fadwa de forma explícita (no noticias genéricas de Chillán)."""
    return bool(_FADWA.search(texto or ""))


def menciona_rubro_cafe(texto: str) -> bool:
    """True si el texto habla del rubro cafetería/gastronomía relevante."""
    return bool(_RUBRO_CAFE.search(texto or ""))


def _relevante_local(texto: str) -> bool:
    """Ítem retenible de un feed general: mención Fadwa o rubro café/gastronomía.

    Policial, hospital, juzgado, deportes o política sin esos anclajes → False.
    """
    return menciona_fadwa(texto) or menciona_rubro_cafe(texto)


def clasificar_alcance_item(
    titulo: str,
    texto: str,
    enlace: str | None = None,
    *,
    competidor_id: str | None = None,
    competidor_mencionado: str | None = None,
) -> tuple[str | None, str | None]:
    """Devuelve (alcance, competidor_id) o (None, None) si el ítem debe descartarse.

    - audiencia_fadwa: solo con mención explícita de Fadwa / cafeteriafadwa.
    - competencia: competidor real o rubro cafetería/gastronomía.
    - Nunca etiquetar noticia policial/hospital/juzgado genérica como audiencia Fadwa.
    """
    blob = f"{titulo or ''} {texto or ''} {enlace or ''}"
    if menciona_fadwa(blob):
        return "audiencia_fadwa", None
    cid = competidor_id or competidor_mencionado
    if cid:
        return "competencia", cid
    if menciona_rubro_cafe(blob):
        return "competencia", None
    return None, None


def _competidor_por_nombre(ac: ActividadCompetencia, empresa_id: str, nombre: str | None) -> str | None:
    if not nombre:
        return None
    fila = ac.c.execute(
        "SELECT id FROM mi_competidores WHERE empresa_id = %s AND lower(nombre) = lower(%s) LIMIT 1",
        (empresa_id, nombre.strip()),
    ).fetchone()
    return fila[0] if fila else None


def _competidores_menciones(ac: ActividadCompetencia, empresa_id: str, texto: str) -> str | None:
    """Si el texto nombra un competidor registrado, asocia la señal a ese competidor."""
    nombres = ac.c.execute(
        "SELECT id, nombre FROM mi_competidores WHERE empresa_id = %s",
        (empresa_id,),
    ).fetchall()
    plano = (texto or "").casefold()
    for cid, nombre in nombres:
        if nombre and len(nombre) >= 4 and nombre.casefold() in plano:
            return cid
    return None


def recolectar_fuente(
    fuente: dict[str, Any],
    *,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Consulta una fuente pública. No escribe en BD."""
    llamar = fetcher or fetch_publico
    url = fuente["url"]
    host = _host(url)
    if _circuit_abierto(host) and fetcher is None:
        return {
            "fuente_id": fuente["id"],
            "etiqueta": fuente["etiqueta"],
            "estado": "omitida",
            "motivo": "circuit-breaker abierto",
            "items": [],
        }
    status, cuerpo, _cab = llamar(url)
    if status == 0 or cuerpo is None:
        return {
            "fuente_id": fuente["id"],
            "etiqueta": fuente["etiqueta"],
            "estado": "omitida",
            "motivo": f"sin respuesta HTTP ({status or 'red'})",
            "items": [],
        }
    if status >= 400:
        return {
            "fuente_id": fuente["id"],
            "etiqueta": fuente["etiqueta"],
            "estado": "omitida",
            "motivo": f"HTTP {status}",
            "items": [],
        }
    canal = fuente.get("canal") or "rss"
    items: list[dict[str, Any]] = []
    if canal == "rss":
        raw_items = parsear_rss(cuerpo)
        # Feeds generales (p. ej. La Discusión) y búsqueda de mercado: filtrar basura.
        filtrar = fuente.get("alcance") in ("mixto", "competencia") or fuente["id"] == "la_discusion"
        for it in raw_items:
            blob = f"{it.get('titulo') or ''} {it.get('texto') or ''} {it.get('enlace') or ''}"
            if filtrar and not _relevante_local(blob):
                continue
            if fuente.get("alcance") == "audiencia_fadwa" and not menciona_fadwa(blob):
                # Google News «Fadwa»: sin mención explícita no entra como audiencia.
                continue
            items.append(it)
    else:
        og = parsear_opengraph(cuerpo, url)
        if og:
            items.append(og)
    return {
        "fuente_id": fuente["id"],
        "etiqueta": fuente["etiqueta"],
        "estado": "ok",
        "motivo": None,
        "items": items,
        "http_status": status,
    }


def escanear_osint_publico(
    ac: ActividadCompetencia,
    actor: Actor,
    empresa_id: str,
    *,
    fetcher: Fetcher | None = None,
    max_workers: int = 6,
    incluir_og: bool = True,
) -> dict[str, Any]:
    """Escanea fuentes públicas, clasifica alcance y persiste señales/alertas nuevas."""
    actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
    fuentes = list(FUENTES_RSS)
    if incluir_og:
        fuentes.extend(FUENTES_OG)
    # Sitios web públicos de competidores (máx. 8) con OpenGraph.
    try:
        webs = ac.c.execute(
            "SELECT c.id, c.nombre, COALESCE(p.sitio_web, c.url_publica) AS sitio "
            "FROM mi_competidores c "
            "LEFT JOIN mi_competidor_perfil p ON p.empresa_id = c.empresa_id AND p.competidor_id = c.id "
            "WHERE c.empresa_id = %s "
            "AND COALESCE(p.sitio_web, c.url_publica) LIKE 'https://%' "
            "ORDER BY c.nombre LIMIT 8",
            (empresa_id,),
        ).fetchall()
        for cid, nombre, sitio in webs:
            if not sitio or "captura.local" in sitio:
                continue
            fuentes.append({
                "id": f"og-{cid}",
                "etiqueta": f"Web · {nombre}",
                "alcance": "competencia",
                "canal": "web_publica",
                "url": sitio,
                "competidor_id": cid,
            })
    except Exception:  # noqa: BLE001
        _log.debug("no se listaron webs de competidores para OSINT", exc_info=True)

    resultados: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(fuentes) or 1))) as pool:
        futures = {pool.submit(recolectar_fuente, f, fetcher=fetcher): f for f in fuentes}
        for fut in as_completed(futures):
            try:
                resultados.append(fut.result())
            except Exception as exc:  # noqa: BLE001
                f = futures[fut]
                resultados.append({
                    "fuente_id": f["id"], "etiqueta": f["etiqueta"],
                    "estado": "omitida", "motivo": type(exc).__name__, "items": [],
                })

    senales = 0
    alertas = 0
    fuentes_ok: list[str] = []
    fuentes_omitidas: list[dict[str, str]] = []
    mapa_fuente = {f["id"]: f for f in fuentes}

    for res in resultados:
        fmeta = mapa_fuente.get(res["fuente_id"]) or {}
        if res.get("estado") != "ok":
            fuentes_omitidas.append({
                "fuente": res.get("etiqueta") or res.get("fuente_id"),
                "motivo": res.get("motivo") or "omitida",
            })
            continue
        fuentes_ok.append(res.get("etiqueta") or res["fuente_id"])
        canal = fmeta.get("canal") or "rss"
        cid_fijo = fmeta.get("competidor_id")
        for it in res.get("items") or []:
            texto = (it.get("texto") or it.get("titulo") or "").strip()
            if len(texto) < 3:
                continue
            titulo = (it.get("titulo") or "")[:150]
            enlace = it.get("enlace")
            mencionado = None
            if not cid_fijo:
                mencionado = _competidores_menciones(
                    ac, empresa_id, f"{titulo} {texto} {enlace or ''}",
                )
            alcance_item, cid = clasificar_alcance_item(
                titulo, texto, enlace,
                competidor_id=cid_fijo,
                competidor_mencionado=mencionado,
            )
            if alcance_item is None:
                continue
            if alcance_item == "audiencia_fadwa":
                cid = None
            # Deduplicar por enlace o hash de título+texto corto
            try:
                if enlace:
                    existe = ac.c.execute(
                        "SELECT 1 FROM mi_osint_senales WHERE empresa_id = %s AND enlace = %s LIMIT 1",
                        (empresa_id, enlace[:300]),
                    ).fetchone()
                    if existe:
                        continue
                else:
                    existe = ac.c.execute(
                        "SELECT 1 FROM mi_osint_senales WHERE empresa_id = %s AND titulo = %s "
                        "AND left(texto, 120) = left(%s, 120) AND capturado_en > now() - interval '14 days' LIMIT 1",
                        (empresa_id, titulo, texto),
                    ).fetchone()
                    if existe:
                        continue
            except Exception:  # noqa: BLE001
                pass
            try:
                out = ac.registrar_senal_osint(
                    actor, empresa_id,
                    competidor_id=cid,
                    texto=texto,
                    canal=canal,
                    titulo=titulo,
                    enlace=enlace,
                    alcance=alcance_item,
                    datos={"fuente_osint": res["fuente_id"], "recolector": "osint_publico"},
                )
                senales += 1
                if out.get("alerta_id"):
                    alertas += 1
            except Exception:  # noqa: BLE001 — una señal mala no tumba el lote
                _log.warning("no se pudo registrar señal OSINT de %s", res.get("fuente_id"), exc_info=True)

    return {
        "job_tipo": "osint",
        "fuentes_consultadas": len(fuentes),
        "fuentes_ok": fuentes_ok,
        "fuentes_omitidas": fuentes_omitidas,
        "senales_creadas": senales,
        "alertas_creadas": alertas,
        "modifica_precios": False,
        "nota": (
            "Solo fuentes públicas (RSS/prensa/OpenGraph). "
            "Las redes que bloquean scraping se omiten sin inventar datos."
        ),
    }
