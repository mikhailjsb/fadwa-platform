"""Rubro de compra, paradas curadas en Chillán y ruta multi-parada (Google Maps).

Clasifica insumos por categoría de abastecimiento y asigna tiendas reales
(no OSM aleatorio). Ordena paradas por vecino más cercano desde Fadwa y
arma la URL de Directions con hasta 8 waypoints.
"""
from __future__ import annotations

import math
import urllib.parse
from typing import Any

from .descubrimiento_mercado import normalizar_texto
from .geo_competencia import FADWA_CHILLAN, haversine_m

LAT_FADWA = float(FADWA_CHILLAN["latitud"])
LON_FADWA = float(FADWA_CHILLAN["longitud"])
MAX_WAYPOINTS_GOOGLE = 8

RUBROS = (
    "especialidad_arabe",
    "frescos_vega",
    "supermercado",
    "empaques_aseo",
)

# Palabras clave normalizadas → rubro (orden: más específico primero).
_CLAVES_RUBRO: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "especialidad_arabe",
        (
            "tahini", "tahina", "halawa", "halva", "burma", "baklava", "baklawa",
            "aceituna", "aceitunas", "agua de rosas", "agua rosa", "cafe turco",
            "cafe arabe", "cardamomo", "zaatar", "za'atar", "sumac", "sumaq",
            "melaza", "granada", "hojas de parra", "hoja de parra", "pan pita",
            "pita", "pan arabe", "makdus", "makdous", "mlokhied", "mloukhiya",
            "maammoul", "maamoul", "mamoul", "gomitas narnia", "narnia",
            "labneh", "falafel", "hummus", "humus", "shawarma", "kebab",
            "kibbe", "kibbeh", "fattoush", "tabule", "tabbouleh", "muhammara",
            "sfeeha", "sfiha", "manakish", "manaeesh", "kunafa", "knufe",
            "date", "datil", "datiles", "almendra tostada arabe",
        ),
    ),
    (
        "frescos_vega",
        (
            "fruta", "verdura", "hierba", "menta", "limon", "limones", "tomate",
            "tomates", "pimenton", "cebolla", "cebollas", "palta", "perejil",
            "cilantro", "lechuga", "espinaca", "zanahoria", "pepino", "apio",
            "rucula", "albahaca", "jengibre fresco", "ajo fresco", "papa",
            "papas", "choclo", "maiz", "berenjena", "zapallo", "repollo",
            "coliflor", "brocoli", "frutilla", "frutillas", "arandano",
            "manzana", "platano", "naranja", "kiwi", "uva", "sandia",
        ),
    ),
    (
        "empaques_aseo",
        (
            "vaso", "vasos", "tapa", "tapas", "servilleta", "servilletas",
            "bolsa", "bolsas", "envase", "envases", "detergente", "detergentes",
            "cloro", "esponja", "papel higienico", "papel toalla", "film",
            "aluminio", "cubierto", "cubiertos", "sorbete", "bombilla",
            "bandeja", "bandejas", "caja delivery", "packaging",
        ),
    ),
    (
        "supermercado",
        (
            "leche", "crema", "mantequilla", "azucar", "harina", "huevo",
            "huevos", "bebida", "bebidas", "yogurt", "yogur", "queso",
            "aceite", "arroz", "sal", "pimienta", "canela", "vainilla",
            "chocolate", "cacao", "miel", "mermelada", "galleta", "galletas",
            "cereal", "avena", "pasta", "fideos", "salsa", "mayonesa",
            "ketchup", "mostaza", "vinagre", "jugo", "agua mineral",
            "gaseosa", "cafe molido", "te", "infusion", "napolitana",
        ),
    ),
)

# Tiendas curadas Chillán (coords aproximadas verificables; no OSM aleatorio).
TIENDAS_CURADAS: dict[str, list[dict[str, Any]]] = {
    "especialidad_arabe": [
        {
            "id": "esp-arabe-centro",
            "nombre": "Proveedor Especialidad Árabe",
            "rubro": "especialidad_arabe",
            "lat": -36.6065,
            "lon": -72.1038,
            "direccion": "Centro Chillán",
            "es_proveedor_registrado": False,
        },
    ],
    "frescos_vega": [
        {
            "id": "vega-chillan",
            "nombre": "Vega de Chillán",
            "rubro": "frescos_vega",
            "lat": -36.6089,
            "lon": -72.1032,
            "direccion": "Vega Municipal, Chillán",
            "es_proveedor_registrado": False,
        },
        {
            "id": "verduleria-prat",
            "nombre": "Verdulería Prat",
            "rubro": "frescos_vega",
            "lat": -36.6112,
            "lon": -72.0985,
            "direccion": "Arturo Prat, Chillán",
            "es_proveedor_registrado": False,
        },
    ],
    "supermercado": [
        {
            "id": "cugat-libertad",
            "nombre": "Cugat",
            "rubro": "supermercado",
            "lat": -36.6068,
            "lon": -72.1021,
            "direccion": "Libertad, Chillán",
            "es_proveedor_registrado": False,
        },
        {
            "id": "tottus-chillan",
            "nombre": "Tottus",
            "rubro": "supermercado",
            "lat": -36.6015,
            "lon": -72.1088,
            "direccion": "Mall Arauco Chillán",
            "es_proveedor_registrado": False,
        },
        {
            "id": "lider-chillan",
            "nombre": "Lider",
            "rubro": "supermercado",
            "lat": -36.6158,
            "lon": -72.0902,
            "direccion": "Av. Argentina, Chillán",
            "es_proveedor_registrado": False,
        },
        {
            "id": "jumbo-chillan",
            "nombre": "Jumbo",
            "rubro": "supermercado",
            "lat": -36.5998,
            "lon": -72.1115,
            "direccion": "Mall Plaza Vivo Chillán",
            "es_proveedor_registrado": False,
        },
        {
            "id": "santa-isabel",
            "nombre": "Santa Isabel",
            "rubro": "supermercado",
            "lat": -36.6072,
            "lon": -72.0955,
            "direccion": "Centro Chillán",
            "es_proveedor_registrado": False,
        },
        {
            "id": "acuenta-chillan",
            "nombre": "Acuenta",
            "rubro": "supermercado",
            "lat": -36.6185,
            "lon": -72.0880,
            "direccion": "Chillán",
            "es_proveedor_registrado": False,
        },
    ],
    "empaques_aseo": [
        {
            "id": "dist-envases",
            "nombre": "Distribuidora de Envases",
            "rubro": "empaques_aseo",
            "lat": -36.6201,
            "lon": -72.1055,
            "direccion": "Sector industrial Chillán",
            "es_proveedor_registrado": False,
        },
    ],
}

# Tope de supermercados grandes (no minimarkets).
MAX_SUPERMERCADOS = 4

ETIQUETA_RUBRO = {
    "especialidad_arabe": "Especialidad árabe",
    "frescos_vega": "Frescos / Vega",
    "supermercado": "Supermercado",
    "empaques_aseo": "Empaques y aseo",
}


def clasificar_rubro_compra(nombre: str | None) -> str:
    """Asigna rubro_compra según el nombre del insumo/producto."""
    n = normalizar_texto(nombre or "")
    if not n:
        return "supermercado"
    for rubro, claves in _CLAVES_RUBRO:
        for clave in claves:
            if clave in n:
                return rubro
    return "supermercado"


def tiendas_para_rubro(rubro: str, *, lat0: float = LAT_FADWA, lon0: float = LON_FADWA) -> list[dict]:
    """Tiendas curadas del rubro, ordenadas por distancia, con tope en supermercado."""
    base = list(TIENDAS_CURADAS.get(rubro) or TIENDAS_CURADAS["supermercado"])
    out = []
    for t in base:
        dist = haversine_m(lat0, lon0, float(t["lat"]), float(t["lon"]))
        out.append({**t, "distancia_m": int(round(dist))})
    out.sort(key=lambda x: (x["distancia_m"], x["nombre"].casefold()))
    if rubro == "supermercado":
        return out[:MAX_SUPERMERCADOS]
    return out


def mejor_tienda_rubro(rubro: str, *, lat0: float = LAT_FADWA, lon0: float = LON_FADWA) -> dict | None:
    tiendas = tiendas_para_rubro(rubro, lat0=lat0, lon0=lon0)
    return tiendas[0] if tiendas else None


def asignar_parada_item(
    item: dict,
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
) -> dict:
    """Prioridad 1: proveedor registrado; 2: tienda curada del rubro."""
    rubro = item.get("rubro_compra") or clasificar_rubro_compra(item.get("nombre"))
    mp = item.get("mejor_proveedor")
    if mp and mp.get("proveedor_id"):
        # Proveedor registrado sin coords propias → ancla cerca de Fadwa con etiqueta.
        return {
            "parada_id": f"prov-{mp['proveedor_id']}",
            "nombre": mp.get("proveedor") or "Proveedor registrado",
            "rubro": rubro,
            "lat": lat0 + 0.0015,
            "lon": lon0 + 0.0012,
            "distancia_m": 180,
            "es_proveedor_registrado": True,
            "proveedor_id": mp["proveedor_id"],
        }
    tienda = mejor_tienda_rubro(rubro, lat0=lat0, lon0=lon0)
    if not tienda:
        return {
            "parada_id": "sin-parada",
            "nombre": "Sin parada asignada",
            "rubro": rubro,
            "lat": lat0,
            "lon": lon0,
            "distancia_m": 0,
            "es_proveedor_registrado": False,
        }
    return {
        "parada_id": tienda["id"],
        "nombre": tienda["nombre"],
        "rubro": rubro,
        "lat": tienda["lat"],
        "lon": tienda["lon"],
        "distancia_m": tienda["distancia_m"],
        "es_proveedor_registrado": False,
    }


def orden_vecino_mas_cercano(
    paradas: list[dict],
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
) -> list[dict]:
    """Nearest-neighbor desde el origen; muta solo el orden."""
    pendientes = list(paradas)
    ordenadas: list[dict] = []
    lat, lon = lat0, lon0
    while pendientes:
        i_best = 0
        d_best = math.inf
        for i, p in enumerate(pendientes):
            d = haversine_m(lat, lon, float(p["lat"]), float(p["lon"]))
            if d < d_best:
                d_best = d
                i_best = i
        elegida = pendientes.pop(i_best)
        elegida = {**elegida, "distancia_desde_anterior_m": int(round(d_best))}
        ordenadas.append(elegida)
        lat, lon = float(elegida["lat"]), float(elegida["lon"])
    return ordenadas


def url_google_maps_ruta(
    paradas: list[dict],
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
    max_waypoints: int = MAX_WAYPOINTS_GOOGLE,
) -> str | None:
    """URL Directions multi-parada (ida y vuelta a Fadwa), máx. 8 waypoints."""
    if not paradas:
        return None
    origen = f"{lat0},{lon0}"
    dest = origen
    wps = paradas[: max(0, int(max_waypoints))]
    waypoints = "|".join(f"{p['lat']},{p['lon']}" for p in wps)
    params = {
        "api": "1",
        "origin": origen,
        "destination": dest,
        "travelmode": "driving",
    }
    if waypoints:
        params["waypoints"] = waypoints
    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(params, safe=",|")


def construir_ruta_compra(
    items: list[dict],
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
) -> dict:
    """Agrupa ítems por parada, ordena NN y genera URL de Google Maps."""
    grupos: dict[str, dict] = {}
    for it in items:
        parada = it.get("parada") or asignar_parada_item(it, lat0=lat0, lon0=lon0)
        clave = parada["parada_id"]
        g = grupos.setdefault(clave, {
            "parada_id": clave,
            "nombre": parada["nombre"],
            "rubro": parada.get("rubro"),
            "lat": parada["lat"],
            "lon": parada["lon"],
            "distancia_m": parada.get("distancia_m"),
            "es_proveedor_registrado": bool(parada.get("es_proveedor_registrado")),
            "items": [],
            "subtotal_estimado": 0,
        })
        g["items"].append(it)
        costo = it.get("costo_reposicion_estimado_clp")
        if costo is not None:
            g["subtotal_estimado"] += int(costo)

    ordenadas = orden_vecino_mas_cercano(list(grupos.values()), lat0=lat0, lon0=lon0)
    for i, p in enumerate(ordenadas, start=1):
        p["orden"] = i
        p["insumos"] = len(p["items"])
        if p["subtotal_estimado"] == 0:
            p["subtotal_estimado"] = None
        p["etiqueta_rubro"] = ETIQUETA_RUBRO.get(p.get("rubro") or "", p.get("rubro"))

    return {
        "origen": {
            "nombre": FADWA_CHILLAN["nombre"],
            "lat": lat0,
            "lon": lon0,
            "direccion": FADWA_CHILLAN["direccion"],
        },
        "paradas": ordenadas,
        "total_paradas": len(ordenadas),
        "google_maps_url": url_google_maps_ruta(ordenadas, lat0=lat0, lon0=lon0),
    }
