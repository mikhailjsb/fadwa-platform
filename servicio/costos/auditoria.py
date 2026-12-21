"""Auditoría de rentabilidad por producto: ¿gana o pierde cada producto al precio actual?

Reproduce el método de la hoja «Costos y Precios» de `FINAL costos corregido.xlsx` con las fórmulas del motor, y deja explícito lo que la
hoja mezcla. Función pura sobre los valores ya leídos por `etl.py` (no lee ni escribe la base).

Método de la planilla (se respeta, pero queda como parámetro):
  costo total = costo de receta + costos extra (en la planilla, 170 % del costo de receta)
  precio neto = precio actual / (1 + IVA)         [si el precio de carta incluye IVA]
  ganancia    = precio neto − costo total

Lo que la planilla etiqueta distinto de lo que calcula (la auditoría usa las definiciones del motor):
  «Margen real»                = ganancia / costo total  -> es **markup**, no margen
  «% Ganancia/Precio venta»    = ganancia (neta) / precio **con IVA** -> mezcla neto con bruto; el margen se mide sobre el neto
  «Precio sugerido»            = costo total × (1 + 15 %) en la mayoría de filas, pero costo total / (1 − 15 %) en las primeras: dos fórmulas distintas
  «Margen objetivo» (65 %)     = celda no usada por ninguna fila
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal as D
from typing import Iterable, Sequence

from . import motor as m

GANANCIA, EQUILIBRIO, PERDIDA, INCOMPLETO = "GANANCIA", "EQUILIBRIO", "PERDIDA", "INCOMPLETO"


@dataclass(frozen=True)
class Reglas:
    tasa_iva: D = D("0.19")
    precio_incluye_iva: bool = True          # False: el precio de carta es neto y el IVA se suma al pagar
    markup_objetivo: D = D("0.15")           # «Porcentaje ganancia» de la planilla (es un recargo sobre costo)
    margen_objetivo: D | None = None         # fracción sobre el neto; la celda B1 de la planilla (65 %) no se usa en sus filas


@dataclass(frozen=True)
class FilaAuditoria:
    producto: str
    estado: str
    costo_receta: D | None
    costos_extra: D | None
    costo_total: D | None
    precio_actual: D | None
    precio_neto: D | None
    precio_con_iva: D | None
    utilidad: D | None                 # neto − costo total
    utilidad_directa: D | None         # neto − costo de receta (sin costos extra)
    margen: D | None                   # utilidad / neto
    markup: D | None                   # utilidad / costo total
    gana_sin_extras: bool | None
    cumple_markup_objetivo: bool | None
    cumple_margen_objetivo: bool | None
    precio_minimo_sin_perdida_con_iva: D | None   # neto = costo total, más IVA
    precio_sugerido_markup_con_iva: D | None
    advertencias: tuple[str, ...] = ()


def auditar(nombre: str, costo_receta, costos_extra, precio_actual, reglas: Reglas = Reglas()) -> FilaAuditoria:
    cr, ce, pa = m.d(costo_receta, "costo receta"), m.d(costos_extra, "costos extra"), m.d(precio_actual, "precio actual")
    adv = []
    if cr is None:
        adv.append("sin costo de receta (receta incompleta)")
    if pa is None or pa == 0:
        adv.append("sin precio actual")
        pa = None
    if cr is not None and ce is None:
        adv.append("sin costos extra: el costo total es solo el de receta")
    total = None if cr is None else cr + (ce or m.CERO)
    if pa is None:
        neto = con_iva = None
    elif reglas.precio_incluye_iva:
        neto, con_iva = m.neto_desde_final(pa, reglas.tasa_iva), pa
    else:
        neto, con_iva = pa, m.final_desde_neto(pa, reglas.tasa_iva)
    r = m.rentabilidad(total, neto)
    directa = None if cr is None or neto is None else neto - cr
    estado = INCOMPLETO if (total is None or neto is None) else (GANANCIA if r.utilidad > 0 else PERDIDA if r.utilidad < 0 else EQUILIBRIO)
    return FilaAuditoria(
        producto=nombre, estado=estado, costo_receta=cr, costos_extra=ce, costo_total=total, precio_actual=pa, precio_neto=neto, precio_con_iva=con_iva,
        utilidad=r.utilidad, utilidad_directa=directa, margen=r.margen, markup=r.markup,
        gana_sin_extras=None if directa is None else directa > 0,
        cumple_markup_objetivo=None if r.markup is None else r.markup >= reglas.markup_objetivo,
        cumple_margen_objetivo=None if r.margen is None or reglas.margen_objetivo is None else r.margen >= reglas.margen_objetivo,
        precio_minimo_sin_perdida_con_iva=m.final_desde_neto(total, reglas.tasa_iva),
        precio_sugerido_markup_con_iva=m.final_desde_neto(m.precio_neto_por_markup(total, reglas.markup_objetivo), reglas.tasa_iva),
        advertencias=tuple(adv))


def auditar_registros(registros: Iterable, reglas: Reglas = Reglas()) -> list[FilaAuditoria]:
    """Aplica `auditar` a los registros `precio_producto` del ETL (excluidos ya vienen fuera)."""
    return [auditar(r.datos["producto"], r.datos.get("costo_receta"), r.datos.get("costos_extra"), r.datos.get("precio_actual"), reglas) for r in registros]


def resumen(filas: Sequence[FilaAuditoria]) -> dict:
    por = {e: [f.producto for f in filas if f.estado == e] for e in (GANANCIA, EQUILIBRIO, PERDIDA, INCOMPLETO)}
    ev = [f for f in filas if f.utilidad is not None]
    return {"productos": len(filas), **{e.lower(): len(v) for e, v in por.items()},
            "pierden_aun_sin_costos_extra": sum(1 for f in ev if f.gana_sin_extras is False),
            "ganan_solo_sin_extras": sum(1 for f in ev if f.estado == PERDIDA and f.gana_sin_extras),
            "perdida_total_por_unidad_vendida": m.a_pesos(sum((f.utilidad for f in ev if f.utilidad < 0), m.CERO))}


def diagnostico_planilla(registros: Iterable) -> list[dict]:
    """Compara lo que la planilla calculó con lo que corresponde, para mostrar qué etiquetas confunden."""
    out = []
    for r in registros:
        d = r.datos
        if d.get("ganancia_planilla") is None or d.get("costo_total") in (None, 0) or d.get("precio_actual") in (None, 0):
            continue
        neto = m.neto_desde_final(d["precio_actual"], D("0.19"))
        u = neto - d["costo_total"]
        out.append({"producto": d["producto"], "ganancia_coincide": abs(u - d["ganancia_planilla"]) < D("0.5"),
                    "margen_real_planilla_es_markup": d.get("margen_real_planilla") is not None and abs(u / d["costo_total"] - d["margen_real_planilla"]) < D("0.0005"),
                    "pct_sobre_precio_con_iva": d.get("pct_sobre_precio_planilla") is not None and abs(u / d["precio_actual"] - d["pct_sobre_precio_planilla"]) < D("0.0005"),
                    "margen_correcto_sobre_neto": u / neto if neto else None})
    return out
