"""Capa geoespacial de competencia: Haversine, presión por cercanía, radar y Overpass por radio.

Ancla por defecto: Cafetería Fadwa Chillán (Arturo Prat 430, Loc 14).
No inventa ubicaciones: sin coords → distancia nula. Overpass es opcional y mockeable en tests.
"""
from __future__ import annotations

import json
import logging
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from ..core.permisos import Actor, NoEncontrado
from .descubrimiento_mercado import normalizar_texto
from .inteligencia_mercado import InteligenciaMercado
from .operacion import Nucleo, TransicionInvalida, _id
from .radar_comercial import RadarComercial, _semaforo

_log = logging.getLogger(__name__)

# Ancla verificada Cafetería Fadwa Chillán
FADWA_CHILLAN = {
    "nombre": "Cafetería Fadwa",
    "direccion": "Arturo Prat 430, Loc 14, Chillán",
    "latitud": -36.612842,
    "longitud": -72.097311,
}

RADIOS_M = (300, 600, 1000, 2000)
VELOCIDAD_CAMINATA_M_MIN = 80.0  # ~4,8 km/h urbano

# Presión: peso = 1 / (1 + (d/D0)^2) con D0 = 500 m (muy cerca pesa mucho más).
D0_PRESION_M = 500.0

OVERPASS_URLS = (
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
)
USER_AGENT = "FadwaGeoCompetencia/1.0 (+https://cafeteriafadwa.com; open-data-only)"
TIMEOUT_OVERPASS = 12.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros entre dos puntos WGS84."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def rumbo_grados(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Azimut inicial en grados (0 = Norte, 90 = Este)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlmb = math.radians(lon2 - lon1)
    y = math.sin(dlmb) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dlmb)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def peso_cercania(distancia_m: float | None, d0: float = D0_PRESION_M) -> float:
    if distancia_m is None or distancia_m < 0:
        return 0.0
    return 1.0 / (1.0 + (float(distancia_m) / d0) ** 2)


def minutos_caminata(distancia_m: float | None) -> int | None:
    if distancia_m is None:
        return None
    return max(1, int(round(float(distancia_m) / VELOCIDAD_CAMINATA_M_MIN)))


def construir_consulta_radio(lat: float, lon: float, radio_m: int) -> str:
    r = max(50, min(int(radio_m), 5000))
    return (
        f"[out:json][timeout:25];"
        f"("
        f'node["amenity"="cafe"](around:{r},{lat},{lon});'
        f'way["amenity"="cafe"](around:{r},{lat},{lon});'
        f'node["shop"~"bakery|pastry|coffee"](around:{r},{lat},{lon});'
        f'way["shop"~"bakery|pastry|coffee"](around:{r},{lat},{lon});'
        f");out tags center;"
    )


def parsear_overpass_radio(payload: Any, lat0: float, lon0: float) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    salida = []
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
        salida.append({
            "osm_id": f"{el.get('type', 'node')}/{el.get('id')}",
            "nombre": nombre[:120],
            "latitud": float(lat),
            "longitud": float(lon),
            "direccion": (direccion or "")[:200] or None,
            "distancia_m": int(round(dist)),
            "amenity": tags.get("amenity") or tags.get("shop"),
            "sitio_web": tags.get("website") or tags.get("contact:website"),
        })
    salida.sort(key=lambda x: (x["distancia_m"], x["nombre"].casefold()))
    return salida


Fetcher = Callable[[str], tuple[int, bytes]]


def consultar_overpass_radio(
    lat: float, lon: float, radio_m: int, *, fetcher: Fetcher | None = None,
) -> list[dict[str, Any]]:
    consulta = construir_consulta_radio(lat, lon, radio_m)
    if fetcher is not None:
        status, cuerpo = fetcher(consulta)
        if status != 200:
            raise TransicionInvalida(f"Overpass respondió {status}")
        return parsear_overpass_radio(json.loads(cuerpo.decode("utf-8")), lat, lon)

    ultimo_error: Exception | None = None
    body = urllib.parse.urlencode({"data": consulta}).encode("utf-8")
    for url in OVERPASS_URLS:
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_OVERPASS) as resp:
                raw = resp.read()
                return parsear_overpass_radio(json.loads(raw.decode("utf-8")), lat, lon)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            _log.warning("Overpass %s falló: %s", url, err)
            ultimo_error = err
            continue
    raise TransicionInvalida(
        "No se pudo consultar OpenStreetMap ahora. Intenta de nuevo en unos minutos."
        + (f" ({ultimo_error})" if ultimo_error else "")
    )


class GeoCompetencia(Nucleo):
    """Radar geoespacial y descubrimiento por radio desde la sucursal Fadwa."""

    def ancla_sucursal(self, empresa_id: str, sucursal_id: str) -> dict:
        fila = self.c.execute(
            "SELECT id, nombre, direccion, latitud, longitud FROM sucursales "
            "WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("sucursal no encontrada")
        sid, nombre, direccion, lat, lon = fila
        if lat is None or lon is None:
            # Asegura ancla Chillán si aún no hay coords (idempotente).
            self.c.execute(
                "UPDATE sucursales SET "
                "direccion = COALESCE(NULLIF(direccion, ''), %s), "
                "latitud = COALESCE(latitud, %s), longitud = COALESCE(longitud, %s) "
                "WHERE empresa_id = %s AND id = %s",
                (
                    FADWA_CHILLAN["direccion"], FADWA_CHILLAN["latitud"],
                    FADWA_CHILLAN["longitud"], empresa_id, sucursal_id,
                ),
            )
            direccion = direccion or FADWA_CHILLAN["direccion"]
            lat, lon = FADWA_CHILLAN["latitud"], FADWA_CHILLAN["longitud"]
        return {
            "sucursal_id": sid,
            "nombre": nombre or FADWA_CHILLAN["nombre"],
            "direccion": direccion or FADWA_CHILLAN["direccion"],
            "latitud": float(lat),
            "longitud": float(lon),
        }

    def _competidores_con_geo(self, empresa_id: str) -> list[dict]:
        filas = self.c.execute(
            "SELECT c.id, c.nombre, p.direccion, p.latitud, p.longitud "
            "FROM mi_competidores c "
            "LEFT JOIN mi_competidor_perfil p ON p.empresa_id = c.empresa_id AND p.competidor_id = c.id "
            "WHERE c.empresa_id = %s AND COALESCE(c.activo, true) "
            "ORDER BY c.nombre",
            (empresa_id,),
        ).fetchall()
        return [
            {
                "competidor_id": r[0], "nombre": r[1],
                "direccion": r[2], "latitud": float(r[3]) if r[3] is not None else None,
                "longitud": float(r[4]) if r[4] is not None else None,
            }
            for r in filas
        ]

    def _indices_vs_fadwa(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict[str, float]:
        """Una sola paridad → índice (precio_fadwa / precio_comp × 100) por competidor.

        Antes se recalculaba la matriz completa por cada pin del mapa y el endpoint
        `/radar/geo` se volvía inutilizable con decenas de competidores.
        """
        radar = RadarComercial(self.c)
        try:
            par = radar.paridad(actor, empresa_id, sucursal_id)
        except Exception:  # noqa: BLE001
            return {}
        por_comp: dict[str, list[float]] = {}
        for f in par.get("filas") or []:
            pf = f.get("precio_fadwa_clp")
            for c in f.get("competidores") or []:
                cid = c.get("competidor_id")
                pc = c.get("precio_clp")
                if not cid or not pf or not pc or pc <= 0:
                    continue
                por_comp.setdefault(cid, []).append(pf * 100 / pc)
        return {cid: round(sum(vals) / len(vals), 1) for cid, vals in por_comp.items() if vals}

    def _indice_vs_fadwa(self, actor: Actor, empresa_id: str, sucursal_id: str, competidor_id: str) -> float | None:
        """Índice local de un competidor (usa el mapa completo una sola vez)."""
        return self._indices_vs_fadwa(actor, empresa_id, sucursal_id).get(competidor_id)

    def _semaforo_competidor(self, actor: Actor, empresa_id: str, sucursal_id: str, competidor_id: str) -> str:
        idx = self._indice_vs_fadwa(actor, empresa_id, sucursal_id, competidor_id)
        if idx is None:
            return "sin_dato"
        # índice 100 = paridad; <100 Fadwa más barata vs ese competidor
        return _semaforo(idx - 100)

    def _estrategia_desde_indice(self, idx: float | None) -> str | None:
        if idx is None:
            return None
        if idx >= 108:
            return "Premium / alzas"
        if idx <= 92:
            return "Promocional / combos"
        return "Competitivo / estable"

    def _upsert_perfil_geo(
        self, empresa_id: str, competidor_id: str, *,
        latitud: float, longitud: float, direccion: str | None, osm_id: str | None,
        forzar: bool = False,
    ) -> None:
        """Guarda o completa coordenadas. Con forzar=False no pisa coords ya existentes."""
        fuente = f"overpass:{osm_id}" if osm_id else "overpass_radio"
        if forzar:
            self.c.execute(
                "INSERT INTO mi_competidor_perfil "
                "(empresa_id, competidor_id, direccion, latitud, longitud, fuente_perfil, actualizado_en) "
                "VALUES (%s, %s, %s, %s, %s, %s, clock_timestamp()) "
                "ON CONFLICT (empresa_id, competidor_id) DO UPDATE SET "
                "latitud = EXCLUDED.latitud, "
                "longitud = EXCLUDED.longitud, "
                "direccion = COALESCE(EXCLUDED.direccion, mi_competidor_perfil.direccion), "
                "fuente_perfil = COALESCE(mi_competidor_perfil.fuente_perfil, EXCLUDED.fuente_perfil), "
                "actualizado_en = clock_timestamp()",
                (
                    empresa_id, competidor_id,
                    (direccion or "")[:200] or None,
                    float(latitud), float(longitud), fuente,
                ),
            )
        else:
            self.c.execute(
                "INSERT INTO mi_competidor_perfil "
                "(empresa_id, competidor_id, direccion, latitud, longitud, fuente_perfil, actualizado_en) "
                "VALUES (%s, %s, %s, %s, %s, %s, clock_timestamp()) "
                "ON CONFLICT (empresa_id, competidor_id) DO UPDATE SET "
                "latitud = COALESCE(mi_competidor_perfil.latitud, EXCLUDED.latitud), "
                "longitud = COALESCE(mi_competidor_perfil.longitud, EXCLUDED.longitud), "
                "direccion = COALESCE(mi_competidor_perfil.direccion, EXCLUDED.direccion), "
                "fuente_perfil = COALESCE(mi_competidor_perfil.fuente_perfil, EXCLUDED.fuente_perfil), "
                "actualizado_en = clock_timestamp()",
                (
                    empresa_id, competidor_id,
                    (direccion or "")[:200] or None,
                    float(latitud), float(longitud), fuente,
                ),
            )

    def radar_geo(
        self, actor: Actor, empresa_id: str, sucursal_id: str, *, radio_m: int | None = None,
    ) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        ancla = self.ancla_sucursal(empresa_id, sucursal_id)
        comps = self._competidores_con_geo(empresa_id)
        indices = self._indices_vs_fadwa(actor, empresa_id, sucursal_id)
        # Contadores OSINT nuevas por competidor
        osint = {
            r[0]: int(r[1])
            for r in self.c.execute(
                "SELECT competidor_id, count(*) FROM mi_osint_alertas "
                "WHERE empresa_id = %s AND estado = 'nueva' GROUP BY competidor_id",
                (empresa_id,),
            ).fetchall()
        }
        puntos = []
        sin_coords = []
        fuera_radio = 0
        presion_total = 0.0
        for c in comps:
            dist = rumbo = None
            sin_geo = c["latitud"] is None or c["longitud"] is None
            if not sin_geo:
                dist = haversine_m(ancla["latitud"], ancla["longitud"], c["latitud"], c["longitud"])
                rumbo = rumbo_grados(ancla["latitud"], ancla["longitud"], c["latitud"], c["longitud"])
            if sin_geo:
                sin_coords.append({
                    "competidor_id": c["competidor_id"], "nombre": c["nombre"],
                    "sin_coordenadas": True,
                })
                if radio_m is not None:
                    continue
            elif radio_m is not None and (dist is None or dist > radio_m):
                fuera_radio += 1
                continue
            peso = peso_cercania(dist)
            presion_total += peso
            idx = indices.get(c["competidor_id"])
            sem = _semaforo(idx - 100) if idx is not None else "sin_dato"
            estrategia = self._estrategia_desde_indice(idx)
            puntos.append({
                "competidor_id": c["competidor_id"],
                "nombre": c["nombre"],
                "direccion": c["direccion"],
                "latitud": c["latitud"],
                "longitud": c["longitud"],
                "distancia_m": int(round(dist)) if dist is not None else None,
                "rumbo_grados": round(rumbo, 1) if rumbo is not None else None,
                "minutos_caminata": minutos_caminata(dist),
                "peso_cercania": round(peso, 4),
                "indice_vs_fadwa": idx,
                "semaforo": sem,
                "clasificacion_estrategia": estrategia,
                "estrategia": estrategia,
                "estado_mapa": "monitoreado",
                "alertas_osint_nuevas": osint.get(c["competidor_id"], 0),
                "sin_coordenadas": sin_geo,
            })
        puntos.sort(key=lambda p: (p["distancia_m"] is None, p["distancia_m"] or 10**9, p["nombre"].casefold()))
        return {
            "ancla": ancla,
            "radio_m": radio_m,
            "radios_disponibles_m": list(RADIOS_M),
            "competidores": puntos,
            "sin_coordenadas": sin_coords,
            "fuera_radio": fuera_radio,
            "presion_competitiva": round(presion_total, 3),
            "modifica_precios": False,
            "nota": (
                "Radar centrado en Cafetería Fadwa. Distancia Haversine real. "
                "Sin coordenadas = no se inventa ubicación. Presión ponderada por cercanía (D0=500 m)."
            ),
        }

    def descubrir_radio(
        self, actor: Actor, empresa_id: str, sucursal_id: str, *,
        radio_m: int = 1000, fetcher: Fetcher | None = None,
        persistir: bool = True, zona: str = "Chillán",
    ) -> dict:
        """Descubre cafés/panaderías vía Overpass. Con persistir=True guarda coords de inmediato.

        Los ya registrados (mismo nombre normalizado) reciben coordenadas si faltaban y
        vuelven en `ya_en_panel` / `en_radio` para que el mapa y la lista los pinten
        aunque no haya negocios «nuevos» en esa corrida.
        """
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        ancla = self.ancla_sucursal(empresa_id, sucursal_id)
        radio_m = max(50, min(int(radio_m), 5000))
        try:
            hallados = consultar_overpass_radio(
                ancla["latitud"], ancla["longitud"], radio_m, fetcher=fetcher,
            )
        except TransicionInvalida as err:
            return {
                "ancla": ancla, "radio_m": radio_m, "encontrados": 0,
                "nuevos": [], "ya_en_panel": [], "agregados": [], "en_radio": [],
                "coords_actualizadas": 0, "error": str(err),
                "modifica_precios": False,
            }
        existentes = self._competidores_con_geo(empresa_id)
        por_nombre: dict[str, dict] = {}
        for c in existentes:
            clave = normalizar_texto(c["nombre"])
            if clave and clave not in por_nombre:
                por_nombre[clave] = c

        nuevos, ya = [], []
        coords_actualizadas = 0
        for n in hallados:
            clave = normalizar_texto(n["nombre"])
            match = por_nombre.get(clave)
            item = {
                **n,
                "minutos_caminata": minutos_caminata(n.get("distancia_m")),
                "ya_registrado": match is not None,
                "latitud": n.get("latitud"),
                "longitud": n.get("longitud"),
            }
            if match:
                item["competidor_id"] = match["competidor_id"]
                item["estado_mapa"] = "monitoreado"
                faltaban = match.get("latitud") is None or match.get("longitud") is None
                if faltaban and n.get("latitud") is not None and n.get("longitud") is not None:
                    try:
                        self._upsert_perfil_geo(
                            empresa_id, match["competidor_id"],
                            latitud=float(n["latitud"]), longitud=float(n["longitud"]),
                            direccion=n.get("direccion"), osm_id=n.get("osm_id"),
                            forzar=False,
                        )
                        coords_actualizadas += 1
                        match["latitud"] = float(n["latitud"])
                        match["longitud"] = float(n["longitud"])
                        if n.get("direccion"):
                            match["direccion"] = n.get("direccion")
                    except Exception:  # noqa: BLE001 — un perfil no tumba el lote
                        _log.warning(
                            "no se pudo completar coords de %s", match["competidor_id"], exc_info=True,
                        )
                ya.append(item)
            else:
                item["estado_mapa"] = "hallazgo"
                nuevos.append(item)

        agregados = []
        pendientes_alta = list(nuevos)
        if persistir:
            pendientes_alta = []
            for n in nuevos:
                if n.get("latitud") is None or n.get("longitud") is None:
                    pendientes_alta.append(n)
                    continue
                try:
                    r = self.agregar_descubierto(
                        actor, empresa_id,
                        nombre=n["nombre"], latitud=float(n["latitud"]), longitud=float(n["longitud"]),
                        direccion=n.get("direccion"), osm_id=n.get("osm_id"),
                        sitio_web=n.get("sitio_web"), zona=zona,
                    )
                    guardado = {
                        **n,
                        "competidor_id": r["competidor_id"],
                        "guardado": True,
                        "ya_registrado": True,
                        "estado_mapa": "monitoreado",
                    }
                    agregados.append(guardado)
                    # Evita re-alta si OSM trae el mismo nombre otra vez en el lote.
                    por_nombre[normalizar_texto(n["nombre"])] = {
                        "competidor_id": r["competidor_id"],
                        "nombre": n["nombre"],
                        "latitud": float(n["latitud"]),
                        "longitud": float(n["longitud"]),
                        "direccion": n.get("direccion"),
                    }
                except Exception:  # noqa: BLE001 — no tumbar el lote por un duplicado
                    _log.warning("no se pudo agregar hallazgo OSM %s", n.get("nombre"), exc_info=True)
                    pendientes_alta.append({**n, "guardado": False})
                    agregados.append({**n, "guardado": False})

        en_radio = []
        vistos: set[str] = set()
        for item in [*ya, *[a for a in agregados if a.get("guardado")], *pendientes_alta]:
            if item.get("latitud") is None or item.get("longitud") is None:
                continue
            clave = item.get("competidor_id") or item.get("osm_id") or normalizar_texto(item.get("nombre") or "")
            if not clave or clave in vistos:
                continue
            vistos.add(clave)
            en_radio.append({
                "competidor_id": item.get("competidor_id"),
                "osm_id": item.get("osm_id"),
                "nombre": item.get("nombre"),
                "direccion": item.get("direccion"),
                "latitud": item.get("latitud"),
                "longitud": item.get("longitud"),
                "distancia_m": item.get("distancia_m"),
                "minutos_caminata": item.get("minutos_caminata"),
                "ya_registrado": bool(item.get("ya_registrado") or item.get("guardado")),
                "estado_mapa": item.get("estado_mapa") or (
                    "monitoreado" if item.get("ya_registrado") or item.get("guardado") else "hallazgo"
                ),
                "semaforo": "sin_dato",
            })
        en_radio.sort(key=lambda x: (x.get("distancia_m") is None, x.get("distancia_m") or 10**9, (x.get("nombre") or "").casefold()))

        guardados_ok = len([a for a in agregados if a.get("guardado")])
        if persistir:
            nota = (
                f"Datos abiertos OpenStreetMap (ODbL). "
                f"{len(hallados)} negocios en el radio: {len(ya)} ya monitoreados, "
                f"{guardados_ok} nuevos guardados"
                + (f", {coords_actualizadas} con coordenadas completadas." if coords_actualizadas else ".")
            )
        else:
            nota = (
                f"Datos abiertos OpenStreetMap (ODbL). "
                f"{len(hallados)} negocios en el radio ({len(ya)} ya en panel). "
                "Nada se guarda hasta que agregues un competidor."
            )

        return {
            "ancla": ancla,
            "radio_m": radio_m,
            "encontrados": len(hallados),
            "nuevos": pendientes_alta if persistir else nuevos,
            "ya_en_panel": ya,
            "agregados": agregados,
            "en_radio": en_radio,
            "coords_actualizadas": coords_actualizadas,
            "modifica_precios": False,
            "nota": nota,
        }

    def agregar_descubierto(
        self, actor: Actor, empresa_id: str, *,
        nombre: str, latitud: float, longitud: float,
        direccion: str | None = None, osm_id: str | None = None,
        sitio_web: str | None = None, zona: str = "Chillán",
    ) -> dict:
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        mi = InteligenciaMercado(self.c)
        # Reusar homónimo ya monitoreado (misma normalización que el descubrimiento por zona).
        homonimo = None
        clave_n = normalizar_texto(nombre)
        for c in self._competidores_con_geo(empresa_id):
            if normalizar_texto(c["nombre"]) == clave_n:
                homonimo = c
                break
        with self.c.transaction():
            if homonimo:
                cid = homonimo["competidor_id"]
            else:
                r = mi.registrar_competidor(
                    actor, empresa_id, nombre.strip()[:120], "cafeteria", zona,
                    url_publica=sitio_web if sitio_web and str(sitio_web).startswith("http") else None,
                    clave=f"geo-{osm_id or _id('GEO')}",
                )
                cid = r["competidor_id"]
            self._upsert_perfil_geo(
                empresa_id, cid,
                latitud=float(latitud), longitud=float(longitud),
                direccion=direccion, osm_id=osm_id, forzar=True,
            )
        return {
            "competidor_id": cid, "nombre": nombre,
            "latitud": float(latitud), "longitud": float(longitud),
            "direccion": direccion, "estado_mapa": "monitoreado",
            "modifica_precios": False,
        }
