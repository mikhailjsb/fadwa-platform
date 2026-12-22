"""Vistas de solo lectura de la inteligencia de mercado (SDD-14): estado de las fuentes, comparativa de precios, alertas de cambio y
informe por competidor. Parten de lo ya recolectado y aprobado; no recolectan, no escriben y no cambian precios ni carta (RF-085).
Un fallo aquí no afecta al POS: son consultas que no comparten transacción con la caja."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, NoEncontrado
from .operacion import Nucleo

ZONA = ZoneInfo("America/Santiago")
DIAS_PROMOCION_VISIBLE = 14          # una promoción se considera «vista» si se capturó en los últimos 14 días (el texto de vigencia es libre)
UMBRAL_CUOTA = 0.8
DIAS_AVISO_VENCIMIENTO = 14


def _clave(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _pct(nuevo: int, anterior: int) -> float:
    return round((nuevo - anterior) * 100 / anterior, 1) if anterior else 0.0


def _hoy() -> date:
    return datetime.now(ZONA).date()


class VistasMercado(Nucleo):
    # ------------------------------------------------------------------ estado de las fuentes (panel)
    def estado_fuentes(self, actor: Actor, empresa_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        hoy = _hoy()
        filas = self.c.execute(
            "SELECT f.id, f.competidor_id, c.nombre, f.url, f.metodo, f.estado, f.vigencia_hasta, f.cuota_diaria_items, f.presupuesto_mensual_clp, f.uso_comercial, f.motivo_estado "
            "FROM mi_fuentes f JOIN mi_competidores c ON c.empresa_id = f.empresa_id AND c.id = f.competidor_id "
            "WHERE f.empresa_id = %s ORDER BY c.nombre, f.creado_en LIMIT 300", (empresa_id,)).fetchall()
        salida = []
        for fid, cid, cnombre, url, metodo, estado, vig, cuota, presupuesto, comercial, motivo in filas:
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
            salida.append({
                "fuente_id": fid, "competidor_id": cid, "competidor": cnombre, "url": url, "metodo": metodo, "estado": estado,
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
                "contacto": None, "nota_contacto": "El contacto público del negocio aún no se recolecta (IN-04)."}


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
    return "\r\n".join(",".join(esc(v) for v in fila) for fila in filas) + "\r\n"
