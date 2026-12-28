"""Valoración pública de competidores: puntaje y cantidad de reseñas (Google Places API oficial).

Solo agregados del negocio (puntaje, total de reseñas, fecha). No se guarda texto de reseñas ni nombres de
quienes opinan (RF-085). Respeta los términos de la API: solo `place_id` se guarda sin límite; el puntaje se
conserva `VALORACION_RETENCION_DIAS` días (30 por defecto) y se purga después. Consultas limitadas por día
(`VALORACION_MAX_CONSULTAS_DIA`). Una recomendación nunca cambia precios ni carta.
"""
from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Callable
from zoneinfo import ZoneInfo

from ..core.permisos import Actor
from .operacion import Nucleo, TransicionInvalida, _id

_log = logging.getLogger("servicio.valoracion_competencia")
ZONA = ZoneInfo("America/Santiago")
URL_BUSQUEDA = "https://places.googleapis.com/v1/places:searchText"
URL_DETALLE = "https://places.googleapis.com/v1/places/"
RETENCION_DIAS = 30
MAX_CONSULTAS_DIA = 40
MUESTRA_MINIMA_RESENAS = 10

Fetcher = Callable[[str, str, dict[str, str], dict | None], tuple[int, Any]]


def _plano(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    return re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def nombres_coinciden(buscado: str, encontrado: str) -> bool:
    """Evita adoptar el local equivocado: todas las palabras significativas del buscado deben estar en el hallado."""
    a = {p for p in _plano(buscado).split() if len(p) > 2 and p not in {"cafe", "cafeteria", "the", "del", "los", "las"}}
    b = _plano(encontrado)
    return bool(a) and all(p in b for p in a)


def parsear_lugar(payload: Any) -> dict | None:
    """Extrae {place_id, nombre, puntaje, total_resenas} de una respuesta de Places; None si no hay puntaje usable."""
    if not isinstance(payload, dict):
        return None
    pid = str(payload.get("id") or "").strip()
    if not pid:
        return None
    nombre = ((payload.get("displayName") or {}).get("text") or "").strip()
    rating = payload.get("rating")
    puntaje = None
    if isinstance(rating, (int, float)) and not isinstance(rating, bool) and 1 <= rating <= 5:
        puntaje = Decimal(str(round(float(rating), 1)))
    total = payload.get("userRatingCount")
    total = total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else 0
    web = str(payload.get("websiteUri") or "").strip()
    return {"place_id": pid, "nombre": nombre, "puntaje": puntaje, "total_resenas": total,
            "sitio_web": web[:300] if web.lower().startswith("https://") else None}


def _fetch_places(metodo: str, url: str, cabeceras: dict[str, str], cuerpo: dict | None) -> tuple[int, Any]:
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    req = urllib.request.Request(url, data=datos, method=metodo, headers={"Content-Type": "application/json", **cabeceras})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310 - host fijo de Google
            return r.status, json.loads(r.read(256 * 1024) or b"null")
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return 599, None


class ValoracionCompetencia(Nucleo):
    def _clave_api(self) -> str:
        clave = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()
        if not clave:
            raise TransicionInvalida("falta GOOGLE_PLACES_API_KEY: la valoración no se puede consultar")
        return clave

    def _consultas_hoy(self, empresa_id: str, hoy: date) -> int:
        return int(self.c.execute(
            "SELECT count(*) FROM mi_valoraciones WHERE empresa_id = %s AND dia = %s", (empresa_id, hoy)).fetchone()[0])

    def _guardar(self, empresa_id: str, competidor_id: str | None, lugar: dict, hoy: date) -> None:
        self.c.execute(
            "INSERT INTO mi_valoraciones (empresa_id, id, competidor_id, place_id, puntaje, total_resenas, dia) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (empresa_id, COALESCE(competidor_id, '_propio'), proveedor, dia) DO UPDATE "
            "SET puntaje = EXCLUDED.puntaje, total_resenas = EXCLUDED.total_resenas, place_id = EXCLUDED.place_id, capturado_en = clock_timestamp()",
            (empresa_id, _id("VAL"), competidor_id, lugar["place_id"], lugar["puntaje"], lugar["total_resenas"], hoy))

    def _registrar_sitio(self, actor: Actor, empresa_id: str, competidor_id: str, sitio: str) -> int:
        """Places publica el sitio web del negocio: si el competidor no tenía uno, se guarda y se registra su carta como fuente
        PENDIENTE de aprobación humana (cierra la brecha del descubrimiento abierto, que casi no trae sitios, #253/#264)."""
        from datetime import date as _d
        from .descubrimiento_mercado import CUOTA_CARTA, es_sitio_propio
        from .inteligencia_mercado import InteligenciaMercado
        if not es_sitio_propio(sitio):
            return 0
        (url_actual,) = self.c.execute("SELECT url_publica FROM mi_competidores WHERE empresa_id = %s AND id = %s", (empresa_id, competidor_id)).fetchone()
        if url_actual:
            return 0
        self.c.execute("UPDATE mi_competidores SET url_publica = %s WHERE empresa_id = %s AND id = %s", (sitio, empresa_id, competidor_id))
        try:
            InteligenciaMercado(self.c).registrar_fuente(
                actor, empresa_id, competidor_id, sitio, "web_publica", "Inteligencia de negocio",
                "Sitio comercial público (dato de Google Places); robots.txt respetado; aprobación humana pendiente",
                uso_comercial=True, vigencia_hasta=_d.today() + timedelta(days=365), cuota_diaria_items=CUOTA_CARTA,
                clave=f"places-{competidor_id}")
            return 1
        except TransicionInvalida:
            return 0

    def sincronizar(self, actor: Actor, empresa_id: str, *, fetcher: Fetcher | None = None, hoy: date | None = None,
                    place_id_propio: str | None = None) -> dict:
        """Consulta puntaje y total de reseñas de cada competidor activo (y del local propio si hay place_id)."""
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        clave = self._clave_api()
        llamar = fetcher or _fetch_places
        hoy = hoy or datetime.now(ZONA).date()
        tope = int(os.environ.get("VALORACION_MAX_CONSULTAS_DIA", MAX_CONSULTAS_DIA))
        usadas = self._consultas_hoy(empresa_id, hoy)
        propio = place_id_propio or os.environ.get("GOOGLE_PLACE_ID_FADWA") or None
        objetivos: list[tuple[str | None, str, str, str | None]] = []
        for cid, nombre, zona, pid in self.c.execute(
                "SELECT id, nombre, zona, google_place_id FROM mi_competidores WHERE empresa_id = %s AND activo ORDER BY nombre",
                (empresa_id,)).fetchall():
            objetivos.append((cid, nombre, zona, pid))
        if propio:
            objetivos.append((None, "Fadwa", "", propio))
        res = {"consultados": 0, "guardados": 0, "sin_coincidencia": [], "sin_puntaje": [], "omitidos_por_tope": 0, "errores": []}
        base = {"X-Goog-Api-Key": clave}
        for cid, nombre, zona, pid in objetivos:
            if usadas + res["consultados"] >= tope:
                res["omitidos_por_tope"] += 1
                continue
            res["consultados"] += 1
            if pid:
                estado, payload = llamar("GET", URL_DETALLE + pid, {**base, "X-Goog-FieldMask": "id,displayName,rating,userRatingCount,websiteUri"}, None)
            else:
                estado, payload = llamar("POST", URL_BUSQUEDA, {**base, "X-Goog-FieldMask": "places.id,places.displayName,places.rating,places.userRatingCount,places.websiteUri"},
                                         {"textQuery": f"{nombre} {zona}, Chile".strip(), "languageCode": "es", "regionCode": "CL", "maxResultCount": 3})
                lugares = (payload or {}).get("places") if isinstance(payload, dict) else None
                payload = next((p for p in (lugares or []) if nombres_coinciden(nombre, ((p.get("displayName") or {}).get("text") or ""))), None)
                if estado < 400 and payload is None:
                    res["sin_coincidencia"].append(nombre)
                    continue
            if estado in (401, 403, 429) or estado >= 500:
                res["errores"].append({"competidor": nombre, "http_status": estado})
                if estado in (401, 403, 429):
                    break                      # no se insiste ni se evade: se difiere al próximo ciclo
                continue
            lugar = parsear_lugar(payload)
            if lugar is None or lugar["puntaje"] is None:
                res["sin_puntaje"].append(nombre)
                continue
            if cid is not None and not pid:
                self.c.execute("UPDATE mi_competidores SET google_place_id = %s, google_place_nombre = %s WHERE empresa_id = %s AND id = %s",
                               (lugar["place_id"], lugar["nombre"][:160], empresa_id, cid))
            self._guardar(empresa_id, cid, lugar, hoy)
            res["guardados"] += 1
            if cid is not None and lugar.get("sitio_web"):
                res["sitios_nuevos"] = res.get("sitios_nuevos", 0) + self._registrar_sitio(actor, empresa_id, cid, lugar["sitio_web"])
        dias = int(os.environ.get("VALORACION_RETENCION_DIAS", RETENCION_DIAS))
        res["purgados"] = self.c.execute("DELETE FROM mi_valoraciones WHERE empresa_id = %s AND dia < %s", (empresa_id, hoy - timedelta(days=dias))).rowcount
        return res

    def valoraciones(self, actor: Actor, empresa_id: str, *, dias: int = 30) -> dict:
        """Ranking por puntaje con variación en la ventana. Un puntaje con pocas reseñas se marca poco fiable."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        hoy = datetime.now(ZONA).date()
        filas = self.c.execute(
            "SELECT v.competidor_id, COALESCE(c.nombre, 'Fadwa'), v.puntaje, v.total_resenas, v.dia FROM mi_valoraciones v "
            "LEFT JOIN mi_competidores c ON c.empresa_id = v.empresa_id AND c.id = v.competidor_id "
            "WHERE v.empresa_id = %s AND v.dia >= %s AND v.puntaje IS NOT NULL ORDER BY v.dia", (empresa_id, hoy - timedelta(days=dias))).fetchall()
        series: dict[str | None, list[tuple]] = {}
        for cid, nombre, puntaje, total, dia in filas:
            series.setdefault(cid, []).append((nombre, float(puntaje), int(total), dia))
        salida = []
        for cid, serie in series.items():
            nombre, puntaje, total, dia = serie[-1]
            primero = serie[0]
            salida.append({
                "competidor_id": cid, "nombre": nombre, "propio": cid is None, "puntaje": puntaje, "total_resenas": total, "fecha": dia.isoformat(),
                "variacion_puntaje": round(puntaje - primero[1], 1) if len(serie) > 1 else None,
                "variacion_resenas": total - primero[2] if len(serie) > 1 else None,
                "poco_fiable": total < MUESTRA_MINIMA_RESENAS,
            })
        salida.sort(key=lambda f: (-f["puntaje"], -f["total_resenas"], f["nombre"].casefold()))
        propio = next((f for f in salida if f["propio"]), None)
        otros = [f for f in salida if not f["propio"] and not f["poco_fiable"]]
        return {
            "ranking": salida, "dias": dias,
            "fadwa_vs_mercado": None if propio is None or not otros else {
                "puntaje_fadwa": propio["puntaje"], "puntaje_promedio_competencia": round(sum(f["puntaje"] for f in otros) / len(otros), 1),
                "competidores_comparados": len(otros)},
            "nota": "Puntaje y cantidad de reseñas públicas; no se guardan textos ni autores. Con menos de "
                    f"{MUESTRA_MINIMA_RESENAS} reseñas el puntaje es poco fiable. Solo informativo.",
            "modifica_precios": False,
        }
