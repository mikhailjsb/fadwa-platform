"""Auditoría de rentabilidad: gana o pierde cada producto, con y sin costos extra, con precio con IVA o neto. Datos sintéticos."""
from __future__ import annotations

import io
from decimal import Decimal as D

import openpyxl

from servicio.costos import auditoria as a
from servicio.costos import etl

IVA19 = a.Reglas()


def test_precio_con_iva_se_convierte_a_neto_y_la_ganancia_se_mide_sobre_el_neto():
    f = a.auditar("Café", 100, 170, 2380)                       # neto 2.000; costo total 270
    assert f.precio_neto == D(2000) and f.costo_total == D(270) and f.utilidad == D(1730)
    assert f.margen == D(1730) / D(2000) and f.markup == D(1730) / D(270) and f.estado == a.GANANCIA


def test_si_el_precio_es_neto_el_iva_se_suma_al_pagar_y_cambia_el_resultado():
    con = a.auditar("X", 500, 850, 1500, a.Reglas(precio_incluye_iva=True))      # neto 1.260,5 < costo total 1.350 -> pérdida
    neto = a.auditar("X", 500, 850, 1500, a.Reglas(precio_incluye_iva=False))    # neto 1.500 > 1.350 -> ganancia
    assert con.estado == a.PERDIDA and neto.estado == a.GANANCIA
    assert neto.precio_con_iva == D(1500) * D("1.19") and neto.precio_neto == D(1500)


def test_pierde_aun_sin_costos_extra_y_pierde_solo_por_los_extra_son_cosas_distintas():
    sin_extra = a.auditar("A", 1300, 2210, 1000)                # neto 840 < receta 1.300: pierde incluso con costo directo
    solo_extra = a.auditar("B", 500, 850, 1190)                 # neto 1.000 > receta 500, pero < total 1.350
    assert sin_extra.estado == a.PERDIDA and sin_extra.gana_sin_extras is False
    assert solo_extra.estado == a.PERDIDA and solo_extra.gana_sin_extras is True


def test_incompleto_no_se_cuenta_como_ganancia_ni_perdida():
    assert a.auditar("Latte", None, None, 3200).estado == a.INCOMPLETO
    assert a.auditar("Latte", 100, 170, None).estado == a.INCOMPLETO
    assert a.auditar("Latte", 100, 170, 0).estado == a.INCOMPLETO
    f = a.auditar("Latte", 100, None, 3200)
    assert f.costo_total == D(100) and any("sin costos extra" in x for x in f.advertencias)


def test_equilibrio():
    assert a.auditar("E", 100, 0, 119).estado == a.EQUILIBRIO


def test_objetivos_de_markup_y_de_margen_son_independientes():
    f = a.auditar("P", 100, 170, 1190, a.Reglas(markup_objetivo=D("0.15"), margen_objetivo=D("0.65")))   # neto 1.000, costo 270
    assert f.cumple_markup_objetivo is True and f.cumple_margen_objetivo is True
    g = a.auditar("P", 100, 170, 357, a.Reglas(markup_objetivo=D("0.15"), margen_objetivo=D("0.65")))     # neto 300, costo 270: markup 11 % margen 10 %
    assert g.estado == a.GANANCIA and g.cumple_markup_objetivo is False and g.cumple_margen_objetivo is False


def test_precio_minimo_y_sugerido_por_markup_incluyen_iva():
    f = a.auditar("P", 100, 170, 2000)                           # costo total 270
    assert f.precio_minimo_sin_perdida_con_iva == D(270) * D("1.19")
    assert f.precio_sugerido_markup_con_iva == D(270) * D("1.15") * D("1.19")


def libro_precios(filas):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Costos y Precios"
    ws.append(["Margen objetivo", 0.65])
    ws.append([])
    ws.append(["Producto", "Costo receta", "Costos extra", "Costo total", "Porcentaje ganancia", "Precio sugerido", "Precio actual", "Ganancia por unidad", "% Ganancia/Precio venta", "Margen real"])
    for f in filas:
        ws.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def test_flujo_completo_desde_la_planilla():
    # neto de 2.380 = 2.000; costo total 1.000 -> ganancia 1.000; la planilla etiqueta ganancia/costo como «Margen real» y ganancia/precio con IVA como %
    inf = etl.analizar("c.xlsx", libro_precios([["Torta", 400, 600, 1000, 0.15, None, 2380, 1000, 1000 / 2380, 1.0], ["Latte", None, None, None, 0.15, None, 3200, None, None, None]]))
    filas = a.auditar_registros(inf.reales("precio_producto"))
    assert [f.estado for f in filas] == [a.GANANCIA, a.INCOMPLETO]
    r = a.resumen(filas)
    assert r["ganancia"] == 1 and r["incompleto"] == 1 and r["perdida"] == 0
    dx = a.diagnostico_planilla(inf.reales("precio_producto"))
    assert len(dx) == 1 and dx[0]["ganancia_coincide"] and dx[0]["margen_real_planilla_es_markup"] and dx[0]["pct_sobre_precio_con_iva"]
    assert dx[0]["margen_correcto_sobre_neto"] == D(1000) / D(2000)    # 50 % sobre el neto, no 42 % como sugiere la columna de la planilla


def test_resumen_suma_la_perdida_por_unidad_solo_de_lo_que_pierde():
    filas = [a.auditar("A", 100, 170, 119), a.auditar("B", 500, 850, 1190), a.auditar("C", 10, 17, 2380)]
    r = a.resumen(filas)
    assert (r["perdida"], r["ganancia"]) == (2, 1)
    assert r["perdida_total_por_unidad_vendida"] == -((270 - 100) + (1350 - 1000))
