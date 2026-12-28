"""Vistas de solo lectura de la inteligencia de mercado (SDD-14): estado de las fuentes, comparativa de precios, alertas de cambio y
informe por competidor. Parten de lo ya recolectado y aprobado; no recolectan, no escriben y no cambian precios ni carta (RF-085).
Un fallo aquí no afecta al POS: son consultas que no comparten transacción con la caja."""
from __future__ import annotations

import re
import statistics
import unicodedata
from functools import lru_cache
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, NoEncontrado
from . import descubrimiento_mercado, extractor_cafeteria
from .operacion import Nucleo

ZONA = ZoneInfo("America/Santiago")
DIAS_PROMOCION_VISIBLE = 14          # una promoción se considera «vista» si se capturó en los últimos 14 días (el texto de vigencia es libre)
UMBRAL_CUOTA = 0.8
UMBRAL_EN_RANGO_PCT = 7.0   # dentro de ±7 % de la mediana se considera «en rango»
DIAS_AVISO_VENCIMIENTO = 14


@lru_cache(maxsize=131072)        # función pura de un texto: se llama millones de veces al cruzar carta × competencia
def _clave(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _pct(nuevo: int, anterior: int) -> float:
    return round((nuevo - anterior) * 100 / anterior, 1) if anterior else 0.0


def pesos_txt(n: int) -> str:
    return "$" + f"{int(n):,}".replace(",", ".")


def _es_atipico(s: dict) -> bool:
    """Precios que no son de una taza o una porción (torta entera, bolsa de café, pack): no deben mezclarse con lo comparable."""
    v = _clave(s["variante"] or "")
    if v == "entera" or "porciones" in v:
        return False  # tamaño explícito: se compara contra su equivalente
    tope = 12_000 if s["categoria"] in ("Cafés", "Cafés fríos", "Otras bebidas") else 15_000
    return int(s["precio_clp"]) > tope or s["categoria"] == "Venta de café"


def _hoy() -> date:
    return datetime.now(ZONA).date()


class VistasMercado(Nucleo):
    # ------------------------------------------------------------------ estado de las fuentes (panel)
    def estado_fuentes(self, actor: Actor, empresa_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        hoy = _hoy()
        filas = self.c.execute(
            "SELECT f.id, f.competidor_id, c.nombre, f.url, f.metodo, f.estado, f.vigencia_hasta, f.cuota_diaria_items, "
            "f.presupuesto_mensual_clp, f.uso_comercial, f.motivo_estado, f.canal_captura "
            "FROM mi_fuentes f JOIN mi_competidores c ON c.empresa_id = f.empresa_id AND c.id = f.competidor_id "
            "WHERE f.empresa_id = %s ORDER BY c.nombre, f.creado_en LIMIT 300", (empresa_id,)).fetchall()
        salida = []
        for fid, cid, cnombre, url, metodo, estado, vig, cuota, presupuesto, comercial, motivo, canal_cap in filas:
            items_hoy, costo_mes = self.c.execute(
                "SELECT COALESCE(sum(items_nuevos) FILTER (WHERE estado = 'ejecutada' AND (creado_en AT TIME ZONE 'America/Santiago')::date = %s), 0), "
                "COALESCE(sum(costo_clp) FILTER (WHERE date_trunc('month', creado_en AT TIME ZONE 'America/Santiago') = date_trunc('month', %s::timestamp)), 0) "
                "FROM mi_recolecciones WHERE empresa_id = %s AND fuente_id = %s", (hoy, hoy, empresa_id, fid)).fetchone()
            ultima = self.c.execute(
                "SELECT estado, creado_en, http_status, error_detalle, items_nuevos FROM mi_recolecciones WHERE empresa_id = %s AND fuente_id = %s ORDER BY creado_en DESC LIMIT 1",
                (empresa_id, fid)).fetchone()
            bloqueos = self.c.execute(
                "SELECT count(*) FROM mi_recolecciones WHERE empresa_id = %s AND fuente_id = %s AND http_status IN (401, 403, 429) AND creado_en > now() - interval '30 days'",
                (empresa_id, fid)).fetchone()[0]
            dias = (vig - hoy).days
            alertas = []
            if estado == "pendiente": alertas.append({"nivel": "atencion", "texto": "Falta la aprobación de otra persona."})
            if estado in ("suspendida", "revocada"): alertas.append({"nivel": "bloqueo", "texto": f"Fuente {estado}" + (f": {motivo}" if motivo else ".")})
            if dias < 0: alertas.append({"nivel": "bloqueo", "texto": f"La licencia venció hace {-dias} días."})
            elif dias <= DIAS_AVISO_VENCIMIENTO: alertas.append({"nivel": "atencion", "texto": f"La licencia vence en {dias} días."})
            if not comercial: alertas.append({"nivel": "bloqueo", "texto": "La licencia no permite uso comercial."})
            if cuota and items_hoy >= cuota * UMBRAL_CUOTA: alertas.append({"nivel": "atencion", "texto": f"Cuota diaria al {round(items_hoy * 100 / cuota)} %."})
            if presupuesto and costo_mes >= presupuesto * UMBRAL_CUOTA: alertas.append({"nivel": "atencion", "texto": f"Presupuesto del mes al {round(costo_mes * 100 / presupuesto)} %."})
            if bloqueos: alertas.append({"nivel": "atencion", "texto": f"{bloqueos} bloqueos (401, 403 o 429) en 30 días."})
            if ultima and ultima[0] == "fallida": alertas.append({"nivel": "atencion", "texto": f"La última recolección falló: {(ultima[3] or 'sin detalle')[:120]}"})
            es_sintetica = bool(url and "captura.local" in url.lower())
            etiqueta_tipo = {
                "texto_libre": "Texto libre",
                "foto_carta": "Foto de carta",
                "web_publica": "Carta web",
                "csv": "CSV",
            }.get(canal_cap) or (
                "OpenStreetMap" if metodo == "manual" and es_sintetica else None
            ) or {
                "web_publica": "Carta web",
                "api_oficial": "API oficial",
                "manual": "Captura manual",
                "osintgram_experimental": "Redes (experimental)",
            }.get(metodo, metodo)
            salida.append({
                "fuente_id": fid, "competidor_id": cid, "competidor": cnombre,
                "url": None if es_sintetica else url,
                "url_publica": None if es_sintetica else url,
                "es_captura_interna": es_sintetica,
                "canal_captura": canal_cap,
                "tipo_fuente": etiqueta_tipo,
                "metodo": metodo, "estado": estado,
                "vigencia_hasta": vig.isoformat(), "dias_para_vencer": dias, "uso_comercial": bool(comercial),
                "cuota_diaria_items": cuota, "items_hoy": int(items_hoy), "presupuesto_mensual_clp": presupuesto, "costo_mes_clp": int(costo_mes),
                "ultima_recoleccion": None if ultima is None else {"estado": ultima[0], "en": ultima[1].isoformat(), "http_status": ultima[2], "items_nuevos": ultima[4]},
                "bloqueos_30_dias": int(bloqueos), "alertas": alertas, "con_bloqueo": any(a["nivel"] == "bloqueo" for a in alertas)})
        salida.sort(key=lambda f: (not f["con_bloqueo"], not f["alertas"], f["competidor"]))
        return {"fuentes": salida, "resumen": {"total": len(salida), "con_alertas": sum(1 for f in salida if f["alertas"]), "con_bloqueo": sum(1 for f in salida if f["con_bloqueo"])}, "al": hoy.isoformat()}

    # ------------------------------------------------------------------ señales aprobadas agrupadas
    def _senales(self, empresa_id: str, competidor_id: str | None = None, categoria: str | None = None) -> list[dict]:
        sql = ("SELECT s.competidor_id, c.nombre, s.categoria, s.producto_nombre, s.variante_tamano, s.precio_clp, s.tipo_precio, s.canal, s.confianza, "
               "s.fecha_senal, s.enlace, s.fuente_id, f.url, s.vigencia_texto FROM mi_senales s "
               "JOIN mi_competidores c ON c.empresa_id = s.empresa_id AND c.id = s.competidor_id "
               "JOIN mi_fuentes f ON f.empresa_id = s.empresa_id AND f.id = s.fuente_id "
               "WHERE s.empresa_id = %s AND s.estado_revision = 'aprobada' AND s.precio_clp IS NOT NULL")
        p: list = [empresa_id]
        if competidor_id: sql += " AND s.competidor_id = %s"; p.append(competidor_id)
        if categoria: sql += " AND s.categoria = %s"; p.append(categoria)
        sql += " ORDER BY s.fecha_senal DESC, s.creado_en DESC LIMIT 5000"
        cols = ("competidor_id", "competidor", "categoria", "producto", "variante", "precio_clp", "tipo_precio", "canal", "confianza", "fecha", "enlace", "fuente_id", "fuente_url", "vigencia_texto")
        return [dict(zip(cols, f)) for f in self.c.execute(sql, tuple(p)).fetchall()]

    def _agrupar(self, senales: list[dict], tipos: tuple[str, ...]) -> dict:
        grupos: dict = {}
        for s in senales:
            if s["tipo_precio"] in tipos:
                grupos.setdefault((s["competidor_id"], _clave(s["producto"]), _clave(s["variante"] or ""), s["tipo_precio"]), []).append(s)   # ya vienen de la más nueva a la más antigua
        return grupos

    # ------------------------------------------------------------------ comparativa de precios
    def comparativa_precios(self, actor: Actor, empresa_id: str, sucursal_id: str | None = None, categoria: str | None = None, competidor_id: str | None = None) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        senales = self._senales(empresa_id, competidor_id, categoria)
        propios: dict[str, int] = {}
        if sucursal_id:
            for nombre, precio in self.c.execute(
                "SELECT p.nombre, v.precio_clp FROM carta_sucursal cs JOIN productos_venta p ON p.empresa_id = cs.empresa_id AND p.id = cs.producto_id "
                "JOIN producto_versiones v ON v.empresa_id = cs.empresa_id AND v.producto_id = cs.producto_id AND v.version = cs.version "
                "WHERE cs.empresa_id = %s AND cs.sucursal_id = %s AND cs.disponible", (empresa_id, sucursal_id)).fetchall():
                propios[_clave(nombre)] = precio
        corte = _hoy() - timedelta(days=DIAS_PROMOCION_VISIBLE)
        filas = []
        for (cid, prod, var, tipo), hist in self._agrupar(senales, ("regular",)).items():
            actual, previo = hist[0], (hist[1] if len(hist) > 1 else None)
            f = {"competidor_id": cid, "competidor": actual["competidor"], "categoria": actual["categoria"], "producto": actual["producto"], "variante": actual["variante"],
                 "precio_actual_clp": actual["precio_clp"], "precio_anterior_clp": None if previo is None else previo["precio_clp"],
                 "variacion_pct": None if previo is None else _pct(actual["precio_clp"], previo["precio_clp"]),
                 "fecha": actual["fecha"].isoformat(), "fuente": actual["enlace"] or actual["fuente_url"], "canal": actual["canal"], "confianza": float(actual["confianza"]),
                 "fadwa_precio_clp": None, "diferencia_vs_fadwa_pct": None, "promociones_vigentes": []}
            if prod in propios:
                f["fadwa_precio_clp"] = propios[prod]
                f["diferencia_vs_fadwa_pct"] = _pct(actual["precio_clp"], propios[prod])      # + = la competencia cobra más que Fadwa
            filas.append(f)
        promos = [s for s in senales if s["tipo_precio"] in ("promocional", "combo") and s["fecha"] >= corte]
        for f in filas:
            f["promociones_vigentes"] = [{"producto": s["producto"], "tipo": s["tipo_precio"], "precio_clp": s["precio_clp"], "vigencia": s["vigencia_texto"], "fecha": s["fecha"].isoformat(), "fuente": s["enlace"] or s["fuente_url"]}
                                         for s in promos if s["competidor_id"] == f["competidor_id"] and _clave(s["producto"]) == _clave(f["producto"])]
        filas.sort(key=lambda f: (f["categoria"], f["producto"].casefold(), f["competidor"].casefold()))
        sueltas = [{"competidor": s["competidor"], "producto": s["producto"], "tipo": s["tipo_precio"], "precio_clp": s["precio_clp"], "vigencia": s["vigencia_texto"], "fecha": s["fecha"].isoformat(), "fuente": s["enlace"] or s["fuente_url"]}
                   for s in promos if not any(s["competidor_id"] == f["competidor_id"] and _clave(s["producto"]) == _clave(f["producto"]) for f in filas)]
        return {"filas": filas, "promociones_sin_precio_regular": sueltas, "informativo": True, "modifica_precios": False,
                "nota": "Solo informativo: no cambia los precios de Fadwa. Positivo = la competencia cobra más.", "dias_promocion_visible": DIAS_PROMOCION_VISIBLE}

    # ------------------------------------------------------------------ posición de mercado (estratégica)
    def posicion_mercado(self, actor: Actor, empresa_id: str, sucursal_id: str | None = None) -> dict:
        """Dónde está Fadwa frente al mercado, por producto y tamaño equivalentes. Solo informativo (no cambia precios ni carta).

        Reglas que cuidan la relevancia: un precio por competidor (el más reciente), solo lo regular, valores atípicos fuera
        (tortas enteras contra porciones, bolsas de café contra tazas), y solo se afirma una posición con 3 o más competidores
        (2 es «baja», 1 «insuficiente»; CA-14.04). Sin tamaño no entra al benchmark equivalente (CA-14.03)."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        senales = self._senales(empresa_id)
        ultimas: dict = {}
        for s in senales:  # de la más nueva a la más antigua
            if s["tipo_precio"] == "regular":
                ultimas.setdefault((s["competidor_id"], _clave(s["producto"]), _clave(s["variante"] or "")), s)
        grupos: dict = {}
        excluidos = 0
        for (cid, prod, var), s in ultimas.items():
            if _es_atipico(s):
                excluidos += 1
                continue
            grupos.setdefault((prod, var), []).append(s)
        propios: dict = {}
        if sucursal_id:
            for nombre, precio in self.c.execute(
                "SELECT p.nombre, v.precio_clp FROM carta_sucursal cs JOIN productos_venta p ON p.empresa_id = cs.empresa_id AND p.id = cs.producto_id "
                "JOIN producto_versiones v ON v.empresa_id = cs.empresa_id AND v.producto_id = cs.producto_id AND v.version = cs.version "
                "WHERE cs.empresa_id = %s AND cs.sucursal_id = %s AND cs.disponible", (empresa_id, sucursal_id)).fetchall():
                canon, _, tam = extractor_cafeteria.clasificar(nombre)
                if canon:
                    propios.setdefault((_clave(canon), _clave(tam or "")), (nombre, int(precio)))
        filas = []
        for (prod, var), lista in grupos.items():
            precios = sorted(int(s["precio_clp"]) for s in lista)
            mediana = int(round(statistics.median(precios)))
            n = len(lista)
            propio = propios.get((prod, var))
            dif = None if propio is None or not mediana else round((propio[1] - mediana) * 100 / mediana, 1)
            posicion = "sin_precio_fadwa" if propio is None else ("en_rango" if abs(dif) <= UMBRAL_EN_RANGO_PCT else ("sobre" if dif > 0 else "bajo"))
            filas.append({
                "producto": lista[0]["producto"], "variante": lista[0]["variante"], "categoria": lista[0]["categoria"],
                "comparable": bool(var), "competidores": n, "solidez": "solida" if n >= 3 else ("baja" if n == 2 else "insuficiente"),
                "minimo_clp": precios[0], "mediana_clp": mediana, "maximo_clp": precios[-1],
                "fadwa_nombre": None if propio is None else propio[0], "fadwa_precio_clp": None if propio is None else propio[1],
                "diferencia_vs_mediana_pct": dif, "posicion": posicion,
                "detalle": sorted(({"competidor": s["competidor"], "precio_clp": int(s["precio_clp"]), "fecha": s["fecha"].isoformat(),
                                    "fuente": s["enlace"] or s["fuente_url"], "confianza": float(s["confianza"])} for s in lista),
                                  key=lambda d: d["precio_clp"]),
            })
        orden_sol = {"solida": 0, "baja": 1, "insuficiente": 2}
        filas.sort(key=lambda f: (not f["comparable"], orden_sol[f["solidez"]], f["posicion"] == "sin_precio_fadwa", -abs(f["diferencia_vs_mediana_pct"] or 0), f["producto"].casefold()))
        hallazgos = []
        for f in filas:
            if f["comparable"] and f["fadwa_precio_clp"] and f["solidez"] != "insuficiente" and f["posicion"] in ("sobre", "bajo"):
                signo = "por encima" if f["posicion"] == "sobre" else "por debajo"
                hallazgos.append({
                    "tipo": f["posicion"], "producto": f["producto"], "variante": f["variante"], "solidez": f["solidez"],
                    "texto": (f"{f['producto']} {f['variante']}: Fadwa cobra {pesos_txt(f['fadwa_precio_clp'])}, {abs(f['diferencia_vs_mediana_pct'])} % {signo} de la mediana "
                              f"({pesos_txt(f['mediana_clp'])}) de {f['competidores']} competidores."
                              + ("" if f["solidez"] == "solida" else " Hipótesis con evidencia limitada: se necesitan 3 o más.")),
                })
        corte = _hoy() - timedelta(days=DIAS_PROMOCION_VISIBLE)
        promos = [s for s in senales if s["tipo_precio"] in ("promocional", "combo") and s["fecha"] >= corte][:8]
        return {
            "filas": filas, "hallazgos": hallazgos[:6], "excluidos_por_atipicos": excluidos,
            "promociones": [{"competidor": s["competidor"], "producto": s["producto"], "tipo": s["tipo_precio"], "precio_clp": s["precio_clp"], "vigencia": s["vigencia_texto"]} for s in promos],
            "cobertura": self._cobertura(empresa_id), "fuentes": self._certificacion_fuentes(empresa_id),
            "regla": {"en_rango_pct": UMBRAL_EN_RANGO_PCT, "minimo_competidores_para_afirmar": 3},
            "informativo": True, "modifica_precios": False,
            "nota": "Solo informativo: no cambia los precios de Fadwa. Un precio por competidor (el más reciente), solo lo regular, sin valores atípicos."}

    def _cobertura(self, empresa_id: str) -> dict:
        """Qué parte del mercado se está viendo y por qué el resto no: la respuesta honesta a «¿y las demás cafeterías?»."""
        comps = self.c.execute("SELECT id, url_publica FROM mi_competidores WHERE empresa_id = %s AND activo", (empresa_id,)).fetchall()
        fuentes: dict = {}
        for cid, estado in self.c.execute("SELECT competidor_id, estado FROM mi_fuentes WHERE empresa_id = %s", (empresa_id,)).fetchall():
            fuentes.setdefault(cid, set()).add(estado)
        con_precios = {r[0] for r in self.c.execute("SELECT DISTINCT competidor_id FROM mi_senales WHERE empresa_id = %s AND estado_revision = 'aprobada' AND precio_clp IS NOT NULL", (empresa_id,)).fetchall()}
        motivos = {"sin_sitio_web": 0, "solo_red_social_o_delivery": 0, "fuente_pendiente_de_aprobacion": 0, "fuente_sin_precios_legibles": 0, "fuente_suspendida_o_revocada": 0}
        for cid, url in comps:
            if cid in con_precios:
                continue
            est = fuentes.get(cid, set())
            if "aprobada" in est:
                motivos["fuente_sin_precios_legibles"] += 1
            elif "pendiente" in est:
                motivos["fuente_pendiente_de_aprobacion"] += 1
            elif est & {"suspendida", "revocada"}:
                motivos["fuente_suspendida_o_revocada"] += 1
            elif url and not descubrimiento_mercado.es_sitio_propio(url):
                motivos["solo_red_social_o_delivery"] += 1
            else:
                motivos["sin_sitio_web"] += 1
        total = len(comps)
        return {"competidores_conocidos": total, "con_fuente_aprobada": sum(1 for c, _ in comps if "aprobada" in fuentes.get(c, set())),
                "con_precios": sum(1 for c, _ in comps if c in con_precios),
                "cobertura_pct": round(len([1 for c, _ in comps if c in con_precios]) * 100 / total, 1) if total else 0.0,
                "sin_precios_por_motivo": motivos}

    def _certificacion_fuentes(self, empresa_id: str) -> list[dict]:
        """Nota por fuente según lo que realmente entrega: A (≥ 20 precios de cafetería, ≥ 5 comparables y lectura de menos de 48 h),
        B (≥ 8 precios), C (menos), sin datos. Es la certificación de que el dato es relevante."""
        filas = self.c.execute(
            "SELECT f.id, c.nombre, f.url, f.estado, "
            "count(s.id) FILTER (WHERE s.estado_revision = 'aprobada'), "
            "count(s.id) FILTER (WHERE s.estado_revision = 'aprobada' AND s.comparable_equivalente), "
            "(SELECT max(r.creado_en) FROM mi_recolecciones r WHERE r.empresa_id = f.empresa_id AND r.fuente_id = f.id AND r.estado = 'ejecutada') "
            "FROM mi_fuentes f JOIN mi_competidores c ON c.empresa_id = f.empresa_id AND c.id = f.competidor_id "
            "LEFT JOIN mi_senales s ON s.empresa_id = f.empresa_id AND s.fuente_id = f.id AND s.tipo_precio = 'regular' "
            "WHERE f.empresa_id = %s GROUP BY f.id, c.nombre, f.url, f.estado, f.empresa_id ORDER BY 5 DESC, c.nombre LIMIT 200", (empresa_id,)).fetchall()
        avisos: dict[str, str] = {}
        try:  # el motivo por el que una fuente no entrega: viene de los errores de la última corrida («fuente FNT-…: mensaje»)
            fila = self.c.execute("SELECT resumen -> 'errores' FROM mi_vigilancia_corridas WHERE empresa_id = %s AND estado <> 'en_curso' "
                                  "ORDER BY iniciada_en DESC LIMIT 1", (empresa_id,)).fetchone()
            for e in (fila[0] if fila and fila[0] else []):
                m = re.match(r"fuente (FNT-\w+): (.+)", str(e))
                if m:
                    avisos[m.group(1)] = m.group(2)[:200]
        except Exception:  # noqa: BLE001 — sin la tabla no hay avisos, y la certificación sigue
            pass
        salida = []
        for fid, nombre, url, estado, precios, comparables, ultima in filas:
            horas = None if ultima is None else (datetime.now(ZONA) - ultima.astimezone(ZONA)).total_seconds() / 3600
            if estado != "aprobada":
                nota = "sin_aprobar"
            elif not precios:
                nota = "sin_datos"
            elif precios >= 20 and comparables >= 5 and horas is not None and horas <= 48:
                nota = "A"
            elif precios >= 8:
                nota = "B"
            else:
                nota = "C"
            salida.append({"fuente_id": fid, "competidor": nombre, "url": url, "estado": estado, "precios": int(precios), "comparables": int(comparables),
                           "ultima_lectura_horas": None if horas is None else round(horas, 1), "nota": nota, "ultimo_aviso": avisos.get(fid)})
        return salida

    # ------------------------------------------------------------------ alertas de cambio
    def alertas_precios(self, actor: Actor, empresa_id: str, umbral_pct: float = 10.0, dias: int = 30) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        senales = self._senales(empresa_id)
        desde = _hoy() - timedelta(days=dias)
        alertas = []
        for (cid, prod, var, tipo), hist in self._agrupar(senales, ("regular",)).items():
            if len(hist) < 2 or hist[0]["fecha"] < desde: continue
            nuevo, previo = hist[0], hist[1]
            v = _pct(nuevo["precio_clp"], previo["precio_clp"])
            if abs(v) >= umbral_pct:
                alertas.append({"tipo": "cambio_precio", "competidor": nuevo["competidor"], "producto": nuevo["producto"], "variante": nuevo["variante"], "valor_anterior_clp": previo["precio_clp"],
                                "valor_nuevo_clp": nuevo["precio_clp"], "variacion_pct": v, "fecha": nuevo["fecha"].isoformat(), "enlace": nuevo["enlace"] or nuevo["fuente_url"]})
        for (cid, prod, var, tipo), hist in self._agrupar(senales, ("promocional", "combo")).items():
            nuevo = hist[0]
            if nuevo["fecha"] >= desde and len(hist) == 1:           # primera vez que se ve esa oferta en esa fuente
                alertas.append({"tipo": "nueva_promocion", "competidor": nuevo["competidor"], "producto": nuevo["producto"], "variante": nuevo["variante"], "valor_anterior_clp": None,
                                "valor_nuevo_clp": nuevo["precio_clp"], "variacion_pct": None, "fecha": nuevo["fecha"].isoformat(), "enlace": nuevo["enlace"] or nuevo["fuente_url"], "vigencia": nuevo["vigencia_texto"]})
        alertas.sort(key=lambda a: (a["fecha"], abs(a["variacion_pct"] or 0)), reverse=True)
        return {"alertas": alertas, "umbral_pct": umbral_pct, "dias": dias, "modifica_precios": False}

    # ------------------------------------------------------------------ informe de una página por competidor
    def informe_competidor(self, actor: Actor, empresa_id: str, competidor_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        c = self.c.execute("SELECT id, nombre, categoria, zona, url_publica, activo FROM mi_competidores WHERE empresa_id = %s AND id = %s", (empresa_id, competidor_id)).fetchone()
        if c is None:
            raise NoEncontrado("competidor no encontrado")
        hoy = _hoy()
        fuentes = [{"fuente_id": f[0], "url": f[1], "metodo": f[2], "estado": f[3], "licencia": f[4], "uso_comercial": bool(f[5]), "vigencia_hasta": f[6].isoformat(),
                    "datos_vigentes": f[3] == "aprobada" and f[6] >= hoy and bool(f[5]), "aprobada_por": f[7]}
                   for f in self.c.execute("SELECT id, url, metodo, estado, licencia, uso_comercial, vigencia_hasta, aprobado_por FROM mi_fuentes WHERE empresa_id = %s AND competidor_id = %s ORDER BY creado_en", (empresa_id, competidor_id)).fetchall()]
        senales = self._senales(empresa_id, competidor_id)
        corte = hoy - timedelta(days=DIAS_PROMOCION_VISIBLE)
        precios = [{"producto": h[0]["producto"], "variante": h[0]["variante"], "precio_clp": h[0]["precio_clp"], "variacion_pct": _pct(h[0]["precio_clp"], h[1]["precio_clp"]) if len(h) > 1 else None,
                    "fecha": h[0]["fecha"].isoformat(), "confianza": float(h[0]["confianza"]), "fuente": h[0]["enlace"] or h[0]["fuente_url"]} for h in self._agrupar(senales, ("regular",)).values()]
        precios.sort(key=lambda p: p["producto"].casefold())
        promos = [{"producto": s["producto"], "tipo": s["tipo_precio"], "precio_clp": s["precio_clp"], "vigencia": s["vigencia_texto"], "fecha": s["fecha"].isoformat()} for s in senales if s["tipo_precio"] != "regular" and s["fecha"] >= corte]
        act = self.c.execute("SELECT count(*) FILTER (WHERE o.capturado_en > now() - interval '30 days'), max(o.capturado_en) FROM mi_observaciones o JOIN mi_fuentes f ON f.empresa_id = o.empresa_id AND f.id = o.fuente_id "
                             "WHERE o.empresa_id = %s AND f.competidor_id = %s AND NOT o.purgado_por_revocacion", (empresa_id, competidor_id)).fetchone()
        calidad = self.c.execute("SELECT count(*), COALESCE(avg(confianza), 0), count(*) FILTER (WHERE estado_revision = 'aprobada'), count(*) FILTER (WHERE estado_revision = 'pendiente') FROM mi_senales WHERE empresa_id = %s AND competidor_id = %s", (empresa_id, competidor_id)).fetchone()
        return {"competidor": {"competidor_id": c[0], "nombre": c[1], "categoria": c[2], "zona": c[3], "url_publica": c[4], "activo": bool(c[5])},
                "fecha_corte": hoy.isoformat(), "fuentes": fuentes, "hay_datos_sin_licencia_vigente": any(not f["datos_vigentes"] for f in fuentes),
                "precios": precios, "promociones_vistas": promos,
                "actividad": {"publicaciones_30_dias": int(act[0]), "ultima_captura": act[1].isoformat() if act[1] else None},
                "calidad": {"senales": int(calidad[0]), "confianza_promedio": round(float(calidad[1]), 2), "aprobadas": int(calidad[2]), "pendientes_de_revision": int(calidad[3])},
                "contacto": self._contacto(empresa_id, competidor_id),
                "nota_contacto": "Solo contacto del negocio, tomado de su propio sitio aprobado. Los correos personales (gmail, hotmail…) se descartan y se cuentan para revisión."}

    def _contacto(self, empresa_id: str, competidor_id: str) -> dict | None:
        try:
            f = self.c.execute(
                "SELECT direccion, horarios, telefono, email_comercial, sitio_web, contacto_fuente, contacto_capturado_en, contacto_descartado "
                "FROM mi_competidor_perfil WHERE empresa_id = %s AND competidor_id = %s", (empresa_id, competidor_id)).fetchone()
        except Exception:  # noqa: BLE001 — ambiente sin migrar
            return None
        if f is None or not any(f[:5]) and not f[7]:
            return None
        return {"direccion": f[0], "horarios": f[1], "telefono": f[2], "email_comercial": f[3], "sitio_web": f[4], "fuente": f[5],
                "capturado_en": f[6].isoformat() if f[6] else None, "descartados_por_parecer_personales": int(f[7] or 0)}


def informe_a_csv(informe: dict) -> str:
    """Exportable del informe: cabecera, fuentes y precios, listo para abrir en una planilla."""
    def esc(v) -> str:
        t = "" if v is None else str(v)
        if t[:1] in "=+-@": t = "'" + t                  # una celda no debe poder ejecutarse como fórmula
        return '"' + t.replace('"', '""') + '"'
    c = informe["competidor"]
    filas = [["Informe de competidor", c["nombre"], c["categoria"], c["zona"], "corte " + informe["fecha_corte"]], [],
             ["FUENTES", "método", "estado", "licencia", "uso comercial", "vigencia hasta", "datos vigentes"]]
    filas += [[f["url"], f["metodo"], f["estado"], f["licencia"], "sí" if f["uso_comercial"] else "no", f["vigencia_hasta"], "sí" if f["datos_vigentes"] else "NO (sin licencia vigente)"] for f in informe["fuentes"]]
    filas += [[], ["PRECIOS", "variante", "precio CLP", "variación %", "fecha", "confianza", "fuente"]]
    filas += [[p["producto"], p["variante"], p["precio_clp"], p["variacion_pct"], p["fecha"], p["confianza"], p["fuente"]] for p in informe["precios"]]
    filas += [[], ["PROMOCIONES", "tipo", "precio CLP", "vigencia", "fecha"]]
    filas += [[p["producto"], p["tipo"], p["precio_clp"], p["vigencia"], p["fecha"]] for p in informe["promociones_vistas"]]
    return "\ufeff" + "\r\n".join(";".join(esc(v) for v in fila) for fila in filas) + "\r\n"
