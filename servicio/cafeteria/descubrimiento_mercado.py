"""Descubrimiento de competidores y otras tiendas con datos abiertos (RF-076, RF-077, SDD-14).

Busca negocios por categoría y zona en OpenStreetMap (Overpass, datos abiertos ODbL) sin límite de país ni región: la zona es
cualquier nombre de lugar (barrio, comuna, ciudad, región o país). Registra cada negocio como competidor y, si publica sitio web,
una fuente `web_publica` PENDIENTE de aprobación por otra persona (misma gobernanza que el resto). Solo negocios con nombre
comercial: no se leen ni guardan personas, teléfonos ni correos.
"""
from __future__ import annotations

import json
import logging
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from typing import Any, Callable

from ..core.permisos import Actor
from .inteligencia_mercado import InteligenciaMercado
from .operacion import TransicionInvalida

_log = logging.getLogger(__name__)


def normalizar_texto(texto: str) -> str:
    """Minúsculas sin tildes ni signos: «Cafetería» → «cafeteria», para claves y deduplicación."""
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def normalizar_categoria(categoria: str) -> str:
    """Clave de categoría OSM: «cafetería» / «Cafetería» → «cafeteria»."""
    return normalizar_texto(categoria).replace(" ", "_")

# Servidores públicos de Overpass (OpenStreetMap), en orden: si uno está saturado (429, 502, 503, 504) o no responde, se prueba el siguiente.
OVERPASS_URLS = (
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
)
ESTADOS_TRANSITORIOS = (429, 502, 503, 504)
# Una carta de cafetería trae 100 a 250 líneas con precio (probado en Chillán); con la cuota por defecto de 100 el almacenamiento fallaba entero.
CUOTA_CARTA = 400
# Redes sociales y agregadores: su robots.txt prohíbe la lectura automática y no son carta web. Se descubren pero no se registran como fuente web.
DOMINIOS_NO_WEB = ("facebook.com", "instagram.com", "tiktok.com", "twitter.com", "x.com", "linktr.ee", "wa.me", "whatsapp.com",
                   "google.com", "goo.gl", "maps.app.goo.gl", "youtube.com", "pedidosya.cl", "ubereats.com", "rappi.cl", "tripadvisor.cl")


def es_sitio_propio(url: str) -> bool:
    host = (urllib.parse.urlparse(url or "").hostname or "").lower()
    return bool(host) and not any(host == d or host.endswith("." + d) for d in DOMINIOS_NO_WEB)
TIMEOUT_POR_SERVIDOR = 12.0   # un servidor lento no debe frenar al siguiente (visto: 3 × 30 s en Railway)
PRESUPUESTO_CONSULTA = 40.0   # tope total por categoría entre todos los servidores
MAX_BYTES = 2 * 1024 * 1024
LIMITE_MAXIMO = 200
USER_AGENT = "FadwaMarketDiscovery/1.0 (+https://cafeteriafadwa.com; open-data-only)"

# categoría de Fadwa -> filtros OSM. Cualquier otra categoría se interpreta como clave=valor, p. ej. `shop=bakery`.
CATEGORIAS_OSM = {
    "cafeteria": ["amenity=cafe"],
    "restaurante": ["amenity=restaurant"],
    "comida_rapida": ["amenity=fast_food"],
    "panaderia": ["shop=bakery"],
    "pasteleria": ["shop=pastry"],
    "heladeria": ["amenity=ice_cream"],
    "bar": ["amenity=bar", "amenity=pub"],
    "supermercado": ["shop=supermarket"],
    "minimarket": ["shop=convenience"],
    "tienda_cafe": ["shop=coffee"],
}


def _filtros(categoria: str) -> list[str]:
    cat = normalizar_categoria(categoria)
    if cat in CATEGORIAS_OSM:
        return CATEGORIAS_OSM[cat]
    crudo = (categoria or "").strip()
    if "=" in crudo and all(p.replace("_", "").replace(":", "").isalnum() for p in crudo.split("=", 1)):
        return [crudo]
    raise TransicionInvalida(
        "categoría desconocida: usa " + ", ".join(sorted(CATEGORIAS_OSM)) + " o un filtro OSM clave=valor"
    )


def construir_consulta(zona: str, categoria: str, limite: int) -> str:
    """Consulta Overpass QL para negocios de la categoría dentro del área con ese nombre."""
    z = (zona or "").strip()
    if not z or len(z) > 80 or any(c in z for c in '"\\\n;'):
        raise TransicionInvalida("zona inválida: indica un nombre de lugar (barrio, ciudad, región o país)")
    partes = "".join(f'nwr["{f.split("=")[0]}"="{f.split("=")[1]}"]["name"](area.a);' for f in _filtros(categoria))
    return f'[out:json][timeout:25];area["name"="{z}"]->.a;({partes});out tags center {int(limite)};'


def handle_instagram(crudo: Any) -> str | None:
    """`@cuenta`, `instagram.com/cuenta/` o `cuenta` → `cuenta` (solo letras, números, punto y guion bajo; 30 máx.)."""
    t = str(crudo or "").strip().split("?")[0].rstrip("/")
    t = re.sub(r"^https?://(www\.)?instagram\.com/", "", t, flags=re.I).lstrip("@")
    return t.lower() if re.fullmatch(r"[A-Za-z0-9._]{2,30}", t) and t.lower() not in {"p", "reel", "explore", "accounts"} else None


def parsear_overpass(payload: Any) -> list[dict[str, Any]]:
    """Extrae solo datos comerciales: nombre, sitio web, categoría, comuna y perfil público."""
    negocios: list[dict[str, Any]] = []
    if not isinstance(payload, dict):
        return negocios
    for el in payload.get("elements") or []:
        tags = el.get("tags") or {}
        nombre = str(tags.get("name") or "").strip()
        if not nombre or not el.get("id"):
            continue
        web = str(tags.get("website") or tags.get("contact:website") or "").strip()
        if web and not web.lower().startswith(("http://", "https://")):
            web = "https://" + web
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        partes_dir = [
            tags.get("addr:street"), tags.get("addr:housenumber"),
            tags.get("addr:city") or tags.get("addr:suburb"),
        ]
        direccion = ", ".join(str(p).strip() for p in partes_dir if p)
        horarios = str(tags.get("opening_hours") or "").strip()[:200] or None
        negocios.append({
            "osm_id": f"{el.get('type', 'n')[0]}{el['id']}",
            "nombre": nombre[:120],
            "sitio_web": web[:300] or None,
            "ciudad": str(tags.get("addr:city") or "").strip()[:80] or None,
            "direccion": direccion[:200] or None,
            "latitud": float(lat) if lat is not None else None,
            "longitud": float(lon) if lon is not None else None,
            "horarios": horarios,
            "instagram": handle_instagram(tags.get("contact:instagram") or tags.get("instagram")),
        })
    return negocios


def _consultar(url: str, consulta: str) -> tuple[int, Any]:
    cuerpo = urllib.parse.urlencode({"data": consulta}).encode()
    req = urllib.request.Request(url, data=cuerpo, method="POST",
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_POR_SERVIDOR) as resp:
            raw = resp.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise TransicionInvalida("la respuesta del descubrimiento supera el máximo permitido")
            return resp.status, json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as err:
        return int(err.code), None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        agotado = isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)
        raise TransicionInvalida("tiempo de espera agotado consultando el descubrimiento abierto" if agotado
                                 else f"no se pudo consultar el descubrimiento abierto: {type(exc).__name__}") from exc


def _fetch_overpass(consulta: str) -> tuple[int, Any]:
    """Prueba cada servidor en orden. Devuelve el primer resultado utilizable; si todos están saturados, el último estado transitorio
    (el descubrimiento queda diferido). Un error que no es de saturación (p. ej. consulta inválida, 400) no se reintenta."""
    ultimo: tuple[int, Any] = (503, None)
    falla: TransicionInvalida | None = None
    inicio = time.monotonic()
    for url in OVERPASS_URLS:
        if time.monotonic() - inicio > PRESUPUESTO_CONSULTA:
            break  # sin presupuesto: queda diferido y se reintenta en la próxima franja
        try:
            estado, payload = _consultar(url, consulta)
        except TransicionInvalida as exc:
            falla = exc
            continue
        if estado in ESTADOS_TRANSITORIOS:
            ultimo = (estado, None)
            continue
        return estado, payload
    if falla is not None and ultimo == (503, None):
        raise falla
    return ultimo


def descubrir_competidores(
    mi: InteligenciaMercado, actor: Actor, empresa_id: str, zona: str, categoria: str, *,
    limite: int = 50, fetcher: Callable[[str], tuple[int, Any]] | None = None,
) -> dict:
    """Descubre negocios en la zona y los registra como competidores (y su sitio web como fuente por aprobar)."""
    actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
    lim = max(1, min(int(limite), LIMITE_MAXIMO))
    consulta = construir_consulta(zona, categoria, lim)
    estado, payload = (fetcher or _fetch_overpass)(consulta)
    if estado in ESTADOS_TRANSITORIOS:
        return {"estado": "diferida", "http_status": estado, "encontrados": 0, "competidores_nuevos": 0,
                "duplicados": 0, "fuentes_pendientes": 0}
    if estado >= 400:
        raise TransicionInvalida(f"el descubrimiento abierto respondió HTTP {estado}")
    negocios = parsear_overpass(payload)
    categoria_norm = normalizar_categoria(categoria)
    nuevos = duplicados = fuentes = 0
    vigencia = date.today() + timedelta(days=365)
    for n in negocios:
        zona_n = n["ciudad"] or zona
        # Deduplicación sin tildes: «Café Sur» ≡ «Cafe Sur» en la misma zona.
        existe = False
        for nom, zon in mi.c.execute(
            "SELECT nombre, zona FROM mi_competidores WHERE empresa_id = %s", (empresa_id,),
        ).fetchall():
            if normalizar_texto(nom) == normalizar_texto(n["nombre"]) and normalizar_texto(zon) == normalizar_texto(zona_n):
                existe = True
                break
        if existe:
            duplicados += 1
            continue
        comp = mi.registrar_competidor(
            actor, empresa_id, n["nombre"], categoria_norm, zona_n,
            url_publica=n["sitio_web"], cuenta_profesional=n.get("instagram"), clave=f"desc-{n['osm_id']}",
        )
        nuevos += 1
        _guardar_perfil(mi, empresa_id, comp["competidor_id"], n)
        if n["sitio_web"] and n["sitio_web"].lower().startswith("https://") and es_sitio_propio(n["sitio_web"]):
            try:
                mi.registrar_fuente(
                    actor, empresa_id, comp["competidor_id"], n["sitio_web"], "web_publica",
                    "Inteligencia de negocio", "Sitio comercial público; robots.txt respetado; aprobación humana pendiente",
                    uso_comercial=True, vigencia_hasta=vigencia, cuota_diaria_items=CUOTA_CARTA, clave=f"desc-f-{n['osm_id']}",
                )
                fuentes += 1
            except TransicionInvalida:
                pass
    return {"estado": "ejecutada", "http_status": estado, "zona": zona, "categoria": categoria_norm,
            "encontrados": len(negocios), "competidores_nuevos": nuevos, "duplicados": duplicados,
            "fuentes_pendientes": fuentes}


def _guardar_perfil(mi: InteligenciaMercado, empresa_id: str, competidor_id: str, n: dict) -> None:
    """Perfil público OSINT (dirección, coords, horarios). Ignora si la tabla aún no existe."""
    if not any(n.get(k) for k in ("direccion", "latitud", "longitud", "horarios")):
        return
    try:
        mi.c.execute(
            "INSERT INTO mi_competidor_perfil "
            "(empresa_id, competidor_id, direccion, latitud, longitud, horarios, fuente_perfil, actualizado_en) "
            "VALUES (%s, %s, %s, %s, %s, %s, 'openstreetmap', clock_timestamp()) "
            "ON CONFLICT (empresa_id, competidor_id) DO UPDATE SET "
            "direccion = COALESCE(EXCLUDED.direccion, mi_competidor_perfil.direccion), "
            "latitud = COALESCE(EXCLUDED.latitud, mi_competidor_perfil.latitud), "
            "longitud = COALESCE(EXCLUDED.longitud, mi_competidor_perfil.longitud), "
            "horarios = COALESCE(EXCLUDED.horarios, mi_competidor_perfil.horarios), "
            "actualizado_en = clock_timestamp()",
            (empresa_id, competidor_id, n.get("direccion"), n.get("latitud"), n.get("longitud"), n.get("horarios")),
        )
    except Exception:  # noqa: BLE001
        _log.warning("no se pudo guardar el perfil público del competidor %s", competidor_id, exc_info=True)
