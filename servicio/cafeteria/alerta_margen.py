"""Alerta de margen: cuando sube el costo de un insumo, qué productos pierden margen y qué precio lo recupera.

Compara el último precio de compra de cada insumo con el vigente `dias` atrás (historial `precios_compra`) y lo propaga por la receta
(base o del tamaño). Si no hay precio anterior a la ventana, no se alerta: no se inventa una base. El precio sugerido recupera el
margen % de antes con el costo de ahora; se contrasta con la mediana de la competencia si existe. Nunca cambia precios ni la carta.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from decimal import Decimal

from .. import iva
from ..core.permisos import Actor
from .radar_comercial import ZONA, RadarComercial

UMBRAL_PP = 2.0           # puntos de margen perdidos para alertar
REDONDEO_CLP = 10


class AlertaMargen(RadarComercial):
    def _costos_por_insumo(self, empresa_id: str, antes_de: datetime | None) -> dict[str, Decimal]:
        filtro = "AND vigente_desde < %s" if antes_de else ""
        params = (empresa_id, antes_de) if antes_de else (empresa_id,)
        return {i: Decimal(c) for i, c in self.c.execute(
            "SELECT DISTINCT ON (insumo_id) insumo_id, costo_unitario_clp FROM precios_compra "
            f"WHERE empresa_id = %s {filtro} ORDER BY insumo_id, vigente_desde DESC, id DESC", params).fetchall()}

    def _lineas(self, empresa_id: str, producto_id: str, version: int, variante_id: str | None) -> list[tuple[str, Decimal]]:
        if variante_id:
            propias = self.c.execute(
                "SELECT r.insumo_id, r.cantidad FROM receta_variante_lineas r WHERE r.empresa_id = %s AND r.producto_id = %s AND r.variante_id = %s "
                "AND r.rev = (SELECT max(x.rev) FROM receta_variante_lineas x WHERE x.empresa_id = r.empresa_id AND x.producto_id = r.producto_id "
                "AND x.variante_id = r.variante_id)", (empresa_id, producto_id, variante_id)).fetchall()
            if propias:
                return [(i, Decimal(q)) for i, q in propias]
        return [(i, Decimal(q)) for i, q in self.c.execute(
            "SELECT insumo_id, cantidad FROM receta_lineas WHERE empresa_id = %s AND producto_id = %s AND version = %s",
            (empresa_id, producto_id, version)).fetchall()]

    def alertas_de_costo(self, actor: Actor, empresa_id: str, sucursal_id: str, *, dias: int = 30, umbral_pp: float = UMBRAL_PP) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        dias = max(1, min(int(dias), 365))
        ahora = datetime.now(ZONA)
        actual = self._costos_por_insumo(empresa_id, None)
        previo = self._costos_por_insumo(empresa_id, ahora - timedelta(days=dias))
        cambios = {i: (previo[i], actual[i]) for i in actual if i in previo and actual[i] != previo[i]}
        nombres = dict(self.c.execute("SELECT id, nombre FROM insumos WHERE empresa_id = %s", (empresa_id,)).fetchall()) if cambios else {}
        medianas = {f["producto_id"]: f.get("mediana_mercado_clp") for f in self.paridad(actor, empresa_id, sucursal_id)["filas"]} if cambios else {}
        tasa = iva.tasa(self.c)
        alertas = []
        for p in (self._carta_y_ventas(empresa_id, sucursal_id) if cambios else []):
            costo, neto = p["costo_receta_clp"], p["precio_neto_clp"]
            if costo is None or not neto:
                continue
            tamanos = p["variantes"] or [{"variante_id": None, "unidades_vendidas": 1}]
            pesos = [v["unidades_vendidas"] for v in tamanos] if sum(v["unidades_vendidas"] for v in tamanos) else [1] * len(tamanos)
            delta, tocados = Decimal(0), {}
            for v, w in zip(tamanos, pesos):
                d = Decimal(0)
                for ins, cant in self._lineas(empresa_id, p["producto_id"], p["version"], v["variante_id"]):
                    if ins in cambios:
                        d += cant * (cambios[ins][1] - cambios[ins][0])
                        tocados[ins] = cambios[ins]
                delta += d * w
            delta = int(round(delta / sum(pesos)))
            if delta <= 0:
                continue
            margen_ahora = (neto - costo) * 100 / neto
            margen_antes = (neto - (costo - delta)) * 100 / neto
            caida = round(margen_antes - margen_ahora, 1)
            if caida < umbral_pp:
                continue
            sugerido = None
            if margen_antes < 100:
                neto_objetivo = math.ceil(costo / (1 - margen_antes / 100))
                sugerido = -(-iva.precio_desde_neto(neto_objetivo, tasa) // REDONDEO_CLP) * REDONDEO_CLP
                if sugerido <= p["precio_clp"]:
                    sugerido = None
            mediana = medianas.get(p["producto_id"])
            alertas.append({
                "producto_id": p["producto_id"], "producto": p["nombre"], "precio_actual_clp": p["precio_clp"],
                "costo_antes_clp": costo - delta, "costo_ahora_clp": costo,
                "margen_antes_pct": round(margen_antes, 1), "margen_ahora_pct": round(margen_ahora, 1), "caida_pp": caida,
                "precio_sugerido_clp": sugerido,
                "mediana_mercado_clp": mediana,
                "sugerido_dentro_de_mercado": None if sugerido is None or not mediana else sugerido <= mediana * 1.05,
                "insumos": [{"insumo_id": i, "nombre": nombres.get(i, i), "costo_antes": float(a), "costo_ahora": float(b),
                             "variacion_pct": round(float((b - a) * 100 / a), 1) if a else None} for i, (a, b) in sorted(tocados.items())],
            })
        alertas.sort(key=lambda a: (-a["caida_pp"], a["producto"].casefold()))
        return {"alertas": alertas, "dias": dias, "umbral_pp": umbral_pp, "insumos_con_cambio": len(cambios),
                "modifica_precios": False,
                "nota": "Compara el último precio de compra con el de hace "
                        f"{dias} días. Sin precio anterior no se alerta. Solo informativo: no cambia la carta."}
