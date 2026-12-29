"""Rubro de compra, paradas curadas en Chillán y ruta multi-parada (Google Maps).

Clasifica insumos por categoría de abastecimiento y asigna tiendas reales
verificadas o proveedores registrados con dirección. Nunca inventa coordenadas:
Google Maps recibe solo cadenas de dirección / nombre de tienda verificada.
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

# Origen/destino verificados: nunca lat/lon crudos (Google Maps los «snapea» mal).
DIRECCION_FADWA_MAPS = "Cafetería Fadwa, Arturo Prat 430, Chillán, Ñuble, Chile"
MOTIVO_SIN_DIRECCION = "Sin dirección de proveedor registrada"

RUBROS = (
    "pasteleria_produccion",
    "especialidad_arabe",
    "frescos_vega",
    "supermercado",
    "empaques_aseo",
)

# Palabras clave normalizadas → rubro (orden: más específico primero).
_CLAVES_RUBRO: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "pasteleria_produccion",
        (
            "alfajor", "alfajores", "bomba de trufa", "burma", "ceregli",
            "cheesecake", "cheese cake", "greibe", "kuchen", "mini kuchen",
            "panal de membrillo", "pan de semillas", "producto terminado",
            "torta", "tortas", "media luna", "medialuna",
            "croissant", "brownie", "muffin", "cupcake", "eclair",
        ),
    ),
    (
        "especialidad_arabe",
        (
            "tahini", "tahina", "halawa", "halva", "baklava", "baklawa",
            "aceituna", "aceitunas", "agua de rosas", "agua rosa",
            "esencia de agua de rosas", "esencia de rosas",
            "cafe turco", "cafe arabe", "cardamomo",
            "zatar", "zaatar", "za atar", "sumac", "sumaq",
            "sameh", "sahlep", "sahlab",
            "jabon de olivo", "jabon olivo", "jabon de oliva",
            "mermelada de rosas", "mermelada de rosa",
            "te dogus", "dogus", "maramie", "hierba maramie",
            "arroz basmati", "basmati",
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
            "fruta", "verdura", "hierbabuena", "hierba buena", "hierbas frescas",
            "menta", "limon", "limones", "tomate",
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
            "gaseosa", "cafe molido", "cafe", "te", "infusion", "napolitana",
        ),
    ),
)

# Tiendas curadas Chillán. Solo las verificadas entran en ruta (maps_query).
# Placeholders genéricos: en_ruta=False, sin lat/lon, fuera de waypoints.
TIENDAS_CURADAS: dict[str, list[dict[str, Any]]] = {
    "pasteleria_produccion": [
        {
            "id": "pasteleria-propia",
            "nombre": "Pastelería y producción propia",
            "rubro": "pasteleria_produccion",
            "lat": None,
            "lon": None,
            "direccion": None,
            "maps_query": None,
            "en_ruta": False,
            "motivo_sin_ruta": MOTIVO_SIN_DIRECCION,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": False,
        },
    ],
    "especialidad_arabe": [
        {
            "id": "esp-arabe-centro",
            "nombre": "Proveedor Especialidad Árabe",
            "rubro": "especialidad_arabe",
            "lat": None,
            "lon": None,
            "direccion": None,
            "maps_query": None,
            "en_ruta": False,
            "motivo_sin_ruta": MOTIVO_SIN_DIRECCION,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": False,
        },
    ],
    "frescos_vega": [
        {
            "id": "mercado-municipal",
            "nombre": "Mercado Municipal de Chillán",
            "rubro": "frescos_vega",
            "lat": None,
            "lon": None,
            "direccion": "Mercado Municipal de Chillán, Chillán, Chile",
            "maps_query": "Mercado Municipal de Chillán, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 1,
        },
    ],
    "supermercado": [
        {
            "id": "cugat-libertad",
            "nombre": "Cugat",
            "rubro": "supermercado",
            "lat": None,
            "lon": None,
            "direccion": "Supermercado Cugat, Chillán, Chile",
            "maps_query": "Supermercado Cugat, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 1,
        },
        {
            "id": "santa-isabel",
            "nombre": "Santa Isabel",
            "rubro": "supermercado",
            "lat": None,
            "lon": None,
            "direccion": "Supermercado Santa Isabel, Chillán, Chile",
            "maps_query": "Supermercado Santa Isabel, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 2,
        },
        {
            "id": "tottus-chillan",
            "nombre": "Tottus",
            "rubro": "supermercado",
            "lat": None,
            "lon": None,
            "direccion": "Supermercado Tottus, Chillán, Chile",
            "maps_query": "Supermercado Tottus, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 3,
        },
        {
            "id": "lider-chillan",
            "nombre": "Lider",
            "rubro": "supermercado",
            "lat": None,
            "lon": None,
            "direccion": "Supermercado Lider, Chillán, Chile",
            "maps_query": "Supermercado Lider, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 4,
        },
        {
            "id": "jumbo-chillan",
            "nombre": "Jumbo",
            "rubro": "supermercado",
            "lat": None,
            "lon": None,
            "direccion": "Supermercado Jumbo, Chillán, Chile",
            "maps_query": "Supermercado Jumbo, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 5,
        },
        {
            "id": "acuenta-chillan",
            "nombre": "Acuenta",
            "rubro": "supermercado",
            "lat": None,
            "lon": None,
            "direccion": "Supermercado Acuenta, Chillán, Chile",
            "maps_query": "Supermercado Acuenta, Chillán, Chile",
            "en_ruta": True,
            "motivo_sin_ruta": None,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": True,
            "orden_preferente": 6,
        },
    ],
    "empaques_aseo": [
        {
            "id": "dist-empaques",
            "nombre": "Distribuidora de Empaques",
            "rubro": "empaques_aseo",
            "lat": None,
            "lon": None,
            "direccion": None,
            "maps_query": None,
            "en_ruta": False,
            "motivo_sin_ruta": MOTIVO_SIN_DIRECCION,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": False,
        },
    ],
}

# Tope de supermercados grandes (no minimarkets).
MAX_SUPERMERCADOS = 4

ETIQUETA_RUBRO = {
    "pasteleria_produccion": "Pastelería y producción propia",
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


def direccion_para_maps(direccion: str | None) -> str | None:
    """Normaliza dirección de proveedor: añade ciudad/país si faltan."""
    d = (direccion or "").strip()
    if not d:
        return None
    low = d.casefold()
    if "chillán" not in low and "chillan" not in low:
        d = f"{d}, Chillán, Chile"
    elif "chile" not in low:
        d = f"{d}, Chile"
    return d


def _parada_base_tienda(tienda: dict) -> dict:
    en_ruta = bool(tienda.get("en_ruta")) and bool(tienda.get("maps_query"))
    return {
        "parada_id": tienda["id"],
        "nombre": tienda["nombre"],
        "rubro": tienda.get("rubro"),
        "lat": None,
        "lon": None,
        "distancia_m": None,
        "direccion": tienda.get("direccion"),
        "maps_query": tienda.get("maps_query") if en_ruta else None,
        "en_ruta": en_ruta,
        "motivo_sin_ruta": None if en_ruta else (tienda.get("motivo_sin_ruta") or MOTIVO_SIN_DIRECCION),
        "es_proveedor_registrado": bool(tienda.get("es_proveedor_registrado")),
        "es_tienda_verificada": bool(tienda.get("es_tienda_verificada")),
        "orden_preferente": tienda.get("orden_preferente"),
    }


def tiendas_para_rubro(rubro: str, *, lat0: float = LAT_FADWA, lon0: float = LON_FADWA) -> list[dict]:
    """Tiendas curadas del rubro (tope en supermercado). Sin coordenadas inventadas."""
    del lat0, lon0  # ancla reservada; no se usan coords sintéticas
    base = list(TIENDAS_CURADAS.get(rubro) or TIENDAS_CURADAS["supermercado"])
    out = [_parada_base_tienda(t) for t in base]
    out.sort(key=lambda x: (
        0 if x.get("en_ruta") else 1,
        x.get("orden_preferente") if x.get("orden_preferente") is not None else 99,
        x["nombre"].casefold(),
    ))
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
    """Prioridad 1: proveedor registrado; 2: tienda curada del rubro.

    En ruta solo si hay dirección real de proveedor o tienda verificada con maps_query.
    """
    del lat0, lon0
    rubro = item.get("rubro_compra") or clasificar_rubro_compra(item.get("nombre"))
    mp = item.get("mejor_proveedor")
    if mp and mp.get("proveedor_id"):
        maps_q = direccion_para_maps(mp.get("direccion"))
        if maps_q:
            return {
                "parada_id": f"prov-{mp['proveedor_id']}",
                "nombre": mp.get("proveedor") or "Proveedor registrado",
                "rubro": rubro,
                "lat": None,
                "lon": None,
                "distancia_m": None,
                "direccion": maps_q,
                "maps_query": maps_q,
                "en_ruta": True,
                "motivo_sin_ruta": None,
                "es_proveedor_registrado": True,
                "es_tienda_verificada": False,
                "proveedor_id": mp["proveedor_id"],
            }
        return {
            "parada_id": f"prov-{mp['proveedor_id']}",
            "nombre": mp.get("proveedor") or "Proveedor registrado",
            "rubro": rubro,
            "lat": None,
            "lon": None,
            "distancia_m": None,
            "direccion": None,
            "maps_query": None,
            "en_ruta": False,
            "motivo_sin_ruta": MOTIVO_SIN_DIRECCION,
            "es_proveedor_registrado": True,
            "es_tienda_verificada": False,
            "proveedor_id": mp["proveedor_id"],
        }
    tienda = mejor_tienda_rubro(rubro)
    if not tienda:
        return {
            "parada_id": "sin-parada",
            "nombre": "Sin parada asignada",
            "rubro": rubro,
            "lat": None,
            "lon": None,
            "distancia_m": None,
            "direccion": None,
            "maps_query": None,
            "en_ruta": False,
            "motivo_sin_ruta": MOTIVO_SIN_DIRECCION,
            "es_proveedor_registrado": False,
            "es_tienda_verificada": False,
        }
    return {**tienda, "parada_id": tienda["parada_id"]}


def orden_vecino_mas_cercano(
    paradas: list[dict],
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
) -> list[dict]:
    """Nearest-neighbor cuando hay coords reales; si no, orden preferente / estable."""
    con_coords = [
        p for p in paradas
        if p.get("lat") is not None and p.get("lon") is not None
    ]
    sin_coords = [
        p for p in paradas
        if p.get("lat") is None or p.get("lon") is None
    ]
    ordenadas: list[dict] = []
    if con_coords:
        pendientes = list(con_coords)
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
    # Sin coords: en ruta primero (orden_preferente), luego fuera de ruta.
    sin_coords_ord = sorted(
        sin_coords,
        key=lambda x: (
            0 if x.get("en_ruta") else 1,
            x.get("orden_preferente") if x.get("orden_preferente") is not None else 99,
            (x.get("nombre") or "").casefold(),
        ),
    )
    for p in sin_coords_ord:
        ordenadas.append({**p, "distancia_desde_anterior_m": None})
    return ordenadas


def _waypoint_texto(parada: dict) -> str | None:
    if not parada.get("en_ruta"):
        return None
    q = (parada.get("maps_query") or parada.get("direccion") or "").strip()
    return q or None


def url_google_maps_ruta(
    paradas: list[dict],
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
    max_waypoints: int = MAX_WAYPOINTS_GOOGLE,
    origen: str | None = None,
) -> str | None:
    """URL Directions multi-parada (ida y vuelta a Fadwa), máx. 8 waypoints.

    Origin/destination y waypoints son siempre texto de dirección/nombre verificado.
    Nunca se pasan lat/lon crudos.
    """
    del lat0, lon0
    waypoints_txt: list[str] = []
    for p in paradas:
        wp = _waypoint_texto(p)
        if wp:
            waypoints_txt.append(wp)
        if len(waypoints_txt) >= max(0, int(max_waypoints)):
            break
    if not waypoints_txt:
        return None
    origen_txt = (origen or DIRECCION_FADWA_MAPS).strip()
    params = {
        "api": "1",
        "origin": origen_txt,
        "destination": origen_txt,
        "travelmode": "driving",
        "waypoints": "|".join(waypoints_txt),
    }
    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(params, safe="|")


def construir_ruta_compra(
    items: list[dict],
    *,
    lat0: float = LAT_FADWA,
    lon0: float = LON_FADWA,
) -> dict:
    """Agrupa ítems por parada, ordena y genera URL de Google Maps (solo paradas en ruta)."""
    grupos: dict[str, dict] = {}
    for it in items:
        parada = it.get("parada") or asignar_parada_item(it, lat0=lat0, lon0=lon0)
        clave = parada["parada_id"]
        g = grupos.setdefault(clave, {
            "parada_id": clave,
            "nombre": parada["nombre"],
            "rubro": parada.get("rubro"),
            "lat": None,
            "lon": None,
            "distancia_m": None,
            "direccion": parada.get("direccion"),
            "maps_query": parada.get("maps_query"),
            "en_ruta": bool(parada.get("en_ruta")),
            "motivo_sin_ruta": parada.get("motivo_sin_ruta"),
            "es_proveedor_registrado": bool(parada.get("es_proveedor_registrado")),
            "es_tienda_verificada": bool(parada.get("es_tienda_verificada")),
            "orden_preferente": parada.get("orden_preferente"),
            "items": [],
            "subtotal_estimado": 0,
        })
        # Si algún ítem aporta maps_query/en_ruta, conservar lo rutabile.
        if parada.get("en_ruta") and not g["en_ruta"]:
            g["en_ruta"] = True
            g["maps_query"] = parada.get("maps_query")
            g["direccion"] = parada.get("direccion")
            g["motivo_sin_ruta"] = None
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
        # Garantizar: fuera de ruta sin coords ni maps_query.
        if not p.get("en_ruta"):
            p["lat"] = None
            p["lon"] = None
            p["distancia_m"] = None
            p["maps_query"] = None
            p["motivo_sin_ruta"] = p.get("motivo_sin_ruta") or MOTIVO_SIN_DIRECCION
        else:
            p["lat"] = None
            p["lon"] = None
            p["distancia_m"] = None
            p["motivo_sin_ruta"] = None

    en_ruta = [p for p in ordenadas if p.get("en_ruta")]
    fuera = [p for p in ordenadas if not p.get("en_ruta")]
    url = url_google_maps_ruta(en_ruta, lat0=lat0, lon0=lon0)

    return {
        "origen": {
            "nombre": FADWA_CHILLAN["nombre"],
            "lat": None,
            "lon": None,
            "direccion": DIRECCION_FADWA_MAPS,
        },
        "paradas": ordenadas,
        "total_paradas": len(ordenadas),
        "paradas_en_ruta": len(en_ruta),
        "paradas_fuera_ruta": len(fuera),
        "google_maps_url": url,
    }
