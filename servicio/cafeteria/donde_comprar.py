"""Dónde comprar un insumo: proveedor interno, canales locales (Chillán) y acción.

Nivel 1 — proveedor interno (precios_compra / cotizaciones).
Nivel 2 — precios_mercado + Overpass/OSM (supermercados/mayoristas en Chillán) +
          enlaces comerciales de búsqueda (sin inventar precios).
Nivel 3 — preparar borradores de orden (acción; lo ejecuta InteligenciaAbastecimiento).

Caché en memoria con TTL y rate-limit simple. Fetcher mockeable en tests.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Callable
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, NoEncontrado
from .descubrimiento_mercado import normalizar_texto
from .geo_competencia import FADWA_CHILLAN, OVERPASS_URLS, USER_AGENT, haversine_m
from .operacion import Nucleo, TransicionInvalida

_log = logging.getLogger(__name__)
ZONA = ZoneInfo("America/Santiago")

# Arturo Prat 430, Chillán
LAT_FADWA = float(FADWA_CHILLAN["latitud"])
LON_FADWA = float(FADWA_CHILLAN["longitud"])
RADIO_COMPRA_M = 2500
TIMEOUT_OVERPASS = 12.0
TTL_CACHE_OSM_S = 3600
MAX_CONSULTAS_OSM_POR_MINUTO = 8

Fetcher = Callable[[str], tuple[int, bytes]]

_cache_osm: dict[str, tuple[float, list[dict]]] = {}
_cache_lock = threading.Lock()
_rate_osm: list[float] = []


def _q(valor: Decimal, places: str = "0.01") -> Decimal:
    return valor.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _fmt_clp(valor) -> str:
    n = int(Decimal(str(valor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return f"{n:,}".replace(",", ".")


def construir_consulta_tiendas_chillan(
    lat: float = LAT_FADWA, lon: float = LON_FADWA, radio_m: int = RADIO_COMPRA_M,
) -> str:
    r = max(100, min(int(radio_m), 5000))
    return (
        f"[out:json][timeout:25];"
        f"("
        f'node["shop"~"supermarket|wholesale|convenience|greengrocer|health_food"]'
        f"(around:{r},{lat},{lon});"
        f'way["shop"~"supermarket|wholesale|convenience|greengrocer|health_food"]'
        f"(around:{r},{lat},{lon});"
        f'node["wholesale"](around:{r},{lat},{lon});'
        f'way["wholesale"](around:{r},{lat},{lon});'
        f");out tags center;"
    )


def parsear_tiendas_overpass(
    payload: Any, lat0: float = LAT_FADWA, lon0: float = LON_FADWA,
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    salida: list[dict] = []
    vistos: set[str] = set()
    for el in payload.get("elements") or []:
        tags = el.get("tags") or {}
        nombre = (tags.get("name") or "").strip()
        if not nombre:
            continue
        lat = el.get("lat")
        lon = el.get("lon")
        if lat is None or lon is None:
            c = el.get("center") or {}
            lat, lon = c.get("lat"), c.get("lon")
        if lat is None or lon is None:
            continue
        clave = f"{nombre.casefold()}|{round(float(lat), 5)}|{round(float(lon), 5)}"
        if clave in vistos:
            continue
        vistos.add(clave)
        dist = haversine_m(lat0, lon0, float(lat), float(lon))
        dir_parts = [
            tags.get("addr:street"),
            tags.get("addr:housenumber"),
            tags.get("addr:city") or tags.get("addr:suburb"),
        ]
        direccion = ", ".join(p for p in dir_parts if p) or tags.get("addr:full")
        shop = tags.get("shop") or tags.get("wholesale") or "tienda"
        osm_id = f"{el.get('type', 'node')}/{el.get('id')}"
        salida.append({
            "nivel": 2,
            "fuente": "openstreetmap",
            "nombre": nombre[:120],
            "tipo": str(shop)[:40],
            "direccion": (direccion or "")[:200] or None,
            "distancia_m": int(round(dist)),
            "latitud": float(lat),
            "longitud": float(lon),
            "enlace": f"https://www.openstreetmap.org/{osm_id}",
            "fecha": None,
            "precio_clp": None,
        })
    salida.sort(key=lambda x: (x["distancia_m"], x["nombre"].casefold()))
    return salida


def _rate_ok() -> bool:
    ahora = time.monotonic()
    with _cache_lock:
        vivos = [t for t in _rate_osm if ahora - t < 60.0]
        _rate_osm[:] = vivos
        if len(vivos) >= MAX_CONSULTAS_OSM_POR_MINUTO:
            return False
        _rate_osm.append(ahora)
        return True


def consultar_tiendas_chillan(
    *, radio_m: int = RADIO_COMPRA_M, fetcher: Fetcher | None = None, forzar: bool = False,
) -> list[dict[str, Any]]:
    """Lista supermercados/mayoristas cerca de Fadwa. Caché 1 h; rate-limit en vivo."""
    clave = f"tiendas:{LAT_FADWA:.5f}:{LON_FADWA:.5f}:{radio_m}"
    ahora = time.monotonic()
    if not forzar:
        with _cache_lock:
            hit = _cache_osm.get(clave)
            if hit and ahora - hit[0] < TTL_CACHE_OSM_S:
                return list(hit[1])

    consulta = construir_consulta_tiendas_chillan(radio_m=radio_m)
    if fetcher is not None:
        status, cuerpo = fetcher(consulta)
        if status != 200:
            raise TransicionInvalida(f"Overpass respondió {status}")
        hallados = parsear_tiendas_overpass(json.loads(cuerpo.decode("utf-8")))
    else:
        if not _rate_ok():
            with _cache_lock:
                hit = _cache_osm.get(clave)
                if hit:
                    return list(hit[1])
            raise TransicionInvalida(
                "Demasiadas consultas a OpenStreetMap en este minuto. Reintenta en unos segundos."
            )
        hallados = _fetch_overpass_live(consulta)

    with _cache_lock:
        _cache_osm[clave] = (time.monotonic(), list(hallados))
    return hallados


def _fetch_overpass_live(consulta: str) -> list[dict]:
    body = urllib.parse.urlencode({"data": consulta}).encode("utf-8")
    ultimo: Exception | None = None
    for url in OVERPASS_URLS:
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_OVERPASS) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            return parsear_tiendas_overpass(payload)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
            ultimo = e
            _log.warning("Overpass tiendas falló en %s: %s", url, e)
    raise TransicionInvalida(
        f"No se pudo consultar OpenStreetMap ({ultimo})" if ultimo else "OpenStreetMap no disponible"
    )


def enlaces_comerciales(nombre_insumo: str) -> list[dict]:
    """Enlaces de búsqueda (sin precio inventado) para el nombre exacto del insumo."""
    q = (nombre_insumo or "").strip()
    if not q:
        return []
    enc = urllib.parse.quote_plus(q)
    ahora = datetime.now(ZONA).date().isoformat()
    return [
        {
            "nivel": 2, "fuente": "busqueda_comercial", "nombre": "Jumbo",
            "enlace": f"https://www.jumbo.cl/busqueda?ft={enc}", "fecha": ahora, "precio_clp": None,
        },
        {
            "nivel": 2, "fuente": "busqueda_comercial", "nombre": "Líder",
            "enlace": f"https://www.lider.cl/supermercado/search?Ntt={enc}", "fecha": ahora, "precio_clp": None,
        },
        {
            "nivel": 2, "fuente": "busqueda_comercial", "nombre": "Mayorista 10",
            "enlace": f"https://www.mayorista10.cl/search?q={enc}", "fecha": ahora, "precio_clp": None,
        },
        {
            "nivel": 2, "fuente": "busqueda_comercial", "nombre": "Alvi",
            "enlace": f"https://www.alvi.cl/search?q={enc}", "fecha": ahora, "precio_clp": None,
        },
        {
            "nivel": 2, "fuente": "busqueda_comercial", "nombre": "Mercado Libre Chile",
            "enlace": f"https://listado.mercadolibre.cl/{enc}", "fecha": ahora, "precio_clp": None,
        },
    ]


def limpiar_cache_osm() -> None:
    with _cache_lock:
        _cache_osm.clear()
        _rate_osm.clear()


class DondeComprar(Nucleo):
    """Arma el bloque `donde_comprar` en 3 niveles para un insumo."""

    def _verificar_sucursal(self, empresa_id: str, sucursal_id: str) -> None:
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

    def precios_mercado_locales(
        self, empresa_id: str, insumo_id: str, *, localidad: str = "Chillán",
    ) -> list[dict]:
        # Una consulta por localidad para TODOS los insumos (antes una por insumo: la predicción pedía 40).
        cache = self.__dict__.setdefault("_c_precios_mercado", {})
        clave = (empresa_id, localidad.lower())
        if clave not in cache:
            por: dict[str, list] = {}
            for fila in self.c.execute(
                    "SELECT DISTINCT ON (insumo_id, comercio) insumo_id, comercio, producto, precio_clp, fecha_consulta, fuente, contenido "
                    "FROM precios_mercado WHERE empresa_id = %s AND lower(localidad) = lower(%s) "
                    "ORDER BY insumo_id, comercio, fecha_consulta DESC, creado_en DESC", (empresa_id, localidad)).fetchall():
                por.setdefault(fila[0], []).append(fila[1:])
            cache[clave] = por
        filas = cache[clave].get(insumo_id, [])
        out = []
        for comercio, producto, precio, fecha, fuente, contenido in filas:
            out.append({
                "nivel": 2,
                "fuente": fuente or "precios_mercado",
                "nombre": comercio,
                "producto": producto,
                "precio_clp": float(precio),
                "contenido": float(contenido) if contenido is not None else None,
                "fecha": fecha.isoformat() if fecha else None,
                "enlace": None,
            })
        return out

    def armar(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        insumo_id: str,
        nombre: str | None = None,
        ranking: dict | None = None,
        incluir_osm: bool = False,
        fetcher: Fetcher | None = None,
    ) -> dict:
        """Respuesta estructurada con niveles 1–3 (el 3 indica la acción disponible)."""
        from .inteligencia_abastecimiento import exigir_lectura_abastecimiento
        exigir_lectura_abastecimiento(actor, empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        fila = self.c.execute(
            "SELECT id, nombre, unidad, costo_referencia_clp FROM insumos "
            "WHERE empresa_id = %s AND id = %s",
            (empresa_id, insumo_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        _iid, nom, unidad, costo_ref = fila
        nombre = nombre or nom

        from .inteligencia_abastecimiento import InteligenciaAbastecimiento
        ia = InteligenciaAbastecimiento(self.c)
        ranking = ranking if ranking is not None else ia.ranking_proveedores(empresa_id, insumo_id)

        nivel1: list[dict] = []
        mejor = ranking.get("mejor_proveedor")
        comps = ranking.get("comparativa") or []
        if mejor and comps:
            segundo = comps[1] if len(comps) > 1 else None
            ahorro_vs_segundo = None
            if segundo and segundo.get("precio_unitario_clp") is not None:
                delta = Decimal(str(segundo["precio_unitario_clp"])) - Decimal(
                    str(comps[0]["precio_unitario_clp"])
                )
                if delta > 0:
                    ahorro_vs_segundo = float(_q(delta, "0.01"))
            nivel1.append({
                "nivel": 1,
                "fuente": comps[0].get("origen") or "proveedor_interno",
                "proveedor_id": mejor.get("proveedor_id"),
                "nombre": mejor.get("proveedor"),
                "precio_unitario_clp": ranking.get("mejor_precio_unitario_clp"),
                "fecha": ranking.get("fecha_ultimo_precio"),
                "enlace": None,
                "ahorro_vs_segundo_clp": ahorro_vs_segundo,
                "etiqueta": ranking.get("etiqueta_mejor"),
                "comparativa": comps,
            })

        nivel2 = self.precios_mercado_locales(empresa_id, insumo_id)
        nivel2.extend(enlaces_comerciales(nombre))
        osm: list[dict] = []
        osm_error = None
        if incluir_osm or not mejor:
            try:
                osm = consultar_tiendas_chillan(fetcher=fetcher)
                nivel2.extend(osm[:12])
            except TransicionInvalida as e:
                osm_error = str(e)

        ref_interna = None
        if costo_ref is not None and not mejor:
            ref_interna = {
                "nivel": 1,
                "fuente": "referencia_interna",
                "nombre": "Costo de referencia interno",
                "precio_unitario_clp": float(costo_ref),
                "fecha": None,
                "enlace": None,
                "nota": "Referencia interna; no es un proveedor.",
            }

        nivel3 = {
            "nivel": 3,
            "fuente": "accion",
            "puede_preparar_orden": bool(mejor),
            "puede_registrar_proveedor": not bool(mejor),
            "accion": (
                "preparar_orden" if mejor else "registrar_proveedor_o_buscar_local"
            ),
            "fecha": datetime.now(ZONA).date().isoformat(),
            "enlace": None,
        }

        return {
            "insumo_id": insumo_id,
            "nombre": nombre,
            "unidad": unidad,
            "tiene_proveedor_interno": bool(mejor),
            "nivel1_proveedor_interno": nivel1,
            "referencia_interna": ref_interna,
            "nivel2_canales_externos": nivel2,
            "tiendas_chillan_osm": osm,
            "osm_error": osm_error,
            "nivel3_accion": nivel3,
            "ancla": {
                "nombre": FADWA_CHILLAN["nombre"],
                "direccion": FADWA_CHILLAN["direccion"],
                "latitud": LAT_FADWA,
                "longitud": LON_FADWA,
            },
        }

    def buscar(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        q: str,
        incluir_osm: bool = True,
        fetcher: Fetcher | None = None,
    ) -> dict:
        """Endpoint `donde-comprar?q=...`: resuelve insumo por id o nombre y arma niveles."""
        from .inteligencia_abastecimiento import exigir_lectura_abastecimiento
        exigir_lectura_abastecimiento(actor, empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        q = (q or "").strip()
        if not q:
            raise TransicionInvalida("indica el nombre o identificador del insumo (q)")
        fila = self.c.execute(
            "SELECT id, nombre FROM insumos WHERE empresa_id = %s AND id = %s",
            (empresa_id, q),
        ).fetchone()
        if fila is None:
            nq = normalizar_texto(q)
            candidatos = self.c.execute(
                "SELECT id, nombre FROM insumos WHERE empresa_id = %s AND COALESCE(activo, true)",
                (empresa_id,),
            ).fetchall()
            for iid, nom in candidatos:
                if normalizar_texto(nom) == nq:
                    fila = (iid, nom)
                    break
            if fila is None:
                # Prefijo / contiene
                for iid, nom in candidatos:
                    if nq and nq in normalizar_texto(nom):
                        fila = (iid, nom)
                        break
        if fila is None:
            # Sin insumo en catálogo: igual devolvemos enlaces comerciales + OSM.
            osm = []
            osm_error = None
            if incluir_osm:
                try:
                    osm = consultar_tiendas_chillan(fetcher=fetcher)
                except TransicionInvalida as e:
                    osm_error = str(e)
            return {
                "insumo_id": None,
                "nombre": q,
                "unidad": None,
                "tiene_proveedor_interno": False,
                "nivel1_proveedor_interno": [],
                "referencia_interna": None,
                "nivel2_canales_externos": enlaces_comerciales(q) + osm[:12],
                "tiendas_chillan_osm": osm,
                "osm_error": osm_error,
                "nivel3_accion": {
                    "nivel": 3, "fuente": "accion",
                    "puede_preparar_orden": False,
                    "puede_registrar_proveedor": True,
                    "accion": "registrar_proveedor_o_buscar_local",
                    "fecha": datetime.now(ZONA).date().isoformat(),
                    "enlace": None,
                },
                "ancla": {
                    "nombre": FADWA_CHILLAN["nombre"],
                    "direccion": FADWA_CHILLAN["direccion"],
                    "latitud": LAT_FADWA,
                    "longitud": LON_FADWA,
                },
            }
        return self.armar(
            actor, empresa_id, sucursal_id,
            insumo_id=fila[0], nombre=fila[1],
            incluir_osm=incluir_osm, fetcher=fetcher,
        )
