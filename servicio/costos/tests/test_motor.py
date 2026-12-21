"""Motor de costos y precios: cálculos a mano, faltante != cero, margen != markup, vigencia y escenarios sin efecto lateral.
No usa base de datos."""
from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest

from servicio.costos import motor as m

IVA = D("0.19")


def L(insumo, cantidad, costo):
    return m.LineaReceta(insumo, None if cantidad is None else D(str(cantidad)), None if costo is None else D(str(costo)))


# ------------------------------------------------------------ costo unitario
def test_costo_unitario_es_precio_sobre_cantidad_en_unidad_base():
    assert m.costo_unitario(27500, 1000) == D("27.5")          # café: $27.500 el kilo -> $27,5 por gramo
    assert m.costo_unitario(6500, 10) == D(650)


def test_iva_recuperable_usa_neto_y_no_recuperable_conserva_el_bruto():
    assert m.costo_unitario(11900, 100, incluye_iva=True, tasa_impuesto=IVA, iva_recuperable=True) == D(100)      # 11.900/1,19/100
    assert m.costo_unitario(11900, 100, incluye_iva=True, tasa_impuesto=IVA, iva_recuperable=False) == D(119)
    assert m.costo_unitario(10000, 100, incluye_iva=False, tasa_impuesto=IVA, iva_recuperable=False) == D(119)  # se le suma
    assert m.costo_unitario(10000, 100, incluye_iva=False, tasa_impuesto=IVA, iva_recuperable=True) == D(100)


@pytest.mark.parametrize("precio,cant", [(None, 10), (100, None), (None, None)])
def test_faltante_no_es_cero(precio, cant):
    assert m.costo_unitario(precio, cant) is None


def test_cero_es_un_dato_valido_y_distinto_del_faltante():
    assert m.costo_unitario(0, 10) == D(0)           # algo regalado: costo 0
    assert m.costo_unitario(None, 10) is None


@pytest.mark.parametrize("precio,cant", [(100, 0), (100, -5), (-1, 10)])
def test_cantidad_no_positiva_o_precio_negativo_se_rechaza(precio, cant):
    with pytest.raises(m.ReglaInvalida):
        m.costo_unitario(precio, cant)


@pytest.mark.parametrize("malo", ["abc", True, float("nan"), float("inf")])
def test_entradas_no_numericas_se_rechazan(malo):
    with pytest.raises(m.ReglaInvalida):
        m.d(malo)


def test_coma_decimal_se_acepta():
    assert m.d("2,5") == D("2.5")


# ------------------------------------------------------------ receta
def test_costo_de_receta_suma_ingredientes():
    rec = m.costo_receta([L("pan", 1, 650), L("queso", 30, "12.5"), L("jamon", 20, 9)])
    assert rec.costo == D(650) + D(375) + D(180) and rec.completo and rec.faltantes == ()


def test_receta_con_un_insumo_sin_precio_no_es_completa_y_no_afirma_un_costo_total():
    rec = m.costo_receta([L("pan", 1, 650), L("queso", 30, None)])
    assert not rec.completo and rec.faltantes == ("queso",) and rec.costo == D(650)
    tot = m.costo_total(rec, [m.CostoAdicional("embalaje", "fijo", D(100))])
    assert tot.costo is None and not tot.completo       # el 650 parcial NO se presenta como costo del producto


def test_receta_sin_lineas_no_es_utilizable():
    assert not m.costo_receta([]).utilizable and m.costo_total(m.costo_receta([])).costo is None


def test_cantidad_faltante_en_linea_tambien_cuenta_como_faltante():
    assert m.costo_receta([L("pan", None, 650)]).faltantes == ("pan",)


def test_costos_adicionales_fijo_y_porcentaje_de_receta():
    rec = m.costo_receta([L("a", 10, 100)])                        # 1.000
    tot = m.costo_total(rec, [m.CostoAdicional("embalaje", "fijo", D(150)), m.CostoAdicional("indirectos", "porcentaje_receta", D("0.5"))])
    assert dict(tot.adicionales) == {"embalaje": D(150), "indirectos": D(500)} and tot.costo == D(1650)


def test_adicional_invalido_se_rechaza():
    with pytest.raises(m.ReglaInvalida):
        m.CostoAdicional("x", "porcentaje_precio", D(1))
    with pytest.raises(m.ReglaInvalida):
        m.CostoAdicional("x", "fijo", D(-1))


# ------------------------------------------------------------ margen vs markup
def test_margen_y_markup_son_distintos():
    r = m.rentabilidad(D(600), D(1000))
    assert r.utilidad == D(400) and r.margen == D("0.4")
    assert r.markup == D(400) / D(600)
    assert r.margen != r.markup


def test_margen_65_y_markup_65_dan_precios_distintos():
    por_margen = m.precio_neto_por_margen(D(1000), D("0.65"))     # 1000 / 0,35
    por_markup = m.precio_neto_por_markup(D(1000), D("0.65"))     # 1000 x 1,65
    assert por_margen == D(1000) / D("0.35") and por_markup == D(1650)
    assert m.a_pesos(por_margen) == 2857 and m.a_pesos(por_markup) == 1650


def test_precio_sugerido_logra_el_margen_pedido_y_el_markup_equivalente():
    costo, objetivo = D(777), D("0.65")
    p = m.precio_neto_por_margen(costo, objetivo)
    r = m.rentabilidad(costo, p)
    assert r.margen == objetivo
    assert m.precio_neto_por_markup(costo, r.markup) == p          # ida y vuelta margen <-> markup


@pytest.mark.parametrize("malo", [D(1), D("1.2"), D("-0.1")])
def test_margen_de_100_o_mas_o_negativo_se_rechaza(malo):
    with pytest.raises(m.ReglaInvalida):
        m.precio_neto_por_margen(D(100), malo)


def test_margen_cero_deja_precio_igual_al_costo():
    assert m.precio_neto_por_margen(D(100), D(0)) == D(100)


def test_rentabilidad_con_faltantes_no_inventa_nada():
    r = m.rentabilidad(None, D(1000))
    assert r.utilidad is None and r.margen is None and r.bajo_costo is None


def test_precio_bajo_el_costo_se_marca():
    r = m.rentabilidad(D(1500), D(1000))
    assert r.bajo_costo and r.utilidad == D(-500) and r.margen == D(-0.5) and r.markup < 0


def test_precio_cero_no_divide_por_cero():
    r = m.rentabilidad(D(100), D(0))
    assert r.margen is None and r.utilidad == D(-100)


# ------------------------------------------------------------ impuestos
def test_neto_y_final_son_inversos_y_el_final_se_redondea_solo_al_presentar():
    final = D(2380)
    neto = m.neto_desde_final(final, IVA)
    assert neto == D(2000) and m.final_desde_neto(neto, IVA) == final
    assert m.a_pesos(D("2380.5")) == 2381 and m.a_pesos(D("2380.49")) == 2380


def test_a_pesos_es_medio_hacia_arriba_no_bancario():
    assert [m.a_pesos(D(x)) for x in ("0.5", "1.5", "2.5")] == [1, 2, 3]


# ------------------------------------------------------------ evaluación completa
def test_evaluar_producto_completo():
    lineas = [L("pan", 1, 650), L("queso", 30, 10)]                 # 950
    p = m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.65"), markup_objetivo=D("1.5"), adicionales=(m.CostoAdicional("embalaje", "fijo", D(50)),))
    ev = m.evaluar("Sándwich", lineas, 3570, p)                       # 3.570 con IVA = 3.000 neto
    assert ev.costo.costo == D(1000) and ev.precio_neto_vigente == D(3000)
    assert ev.rentabilidad.utilidad == D(2000) and ev.rentabilidad.margen == D(2000) / D(3000)
    assert ev.sugerido_neto_margen == D(1000) / D("0.35") and ev.sugerido_neto_markup == D(2500)
    assert ev.margen_bajo_objetivo is False                           # margen 66,7 % >= objetivo 65 %
    assert ev.advertencias == ()


def test_evaluar_marca_margen_bajo_objetivo_correctamente():
    p = m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.70"))
    ev = m.evaluar("x", [L("a", 1, 1000)], 3570, p)                   # margen 66,7 % < 70 %
    assert ev.margen_bajo_objetivo is True and ev.diferencia_final_vs_sugerido_margen < 0
    ok = m.evaluar("x", [L("a", 1, 1000)], 3570, m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.60")))
    assert ok.margen_bajo_objetivo is False and ok.diferencia_final_vs_sugerido_margen > 0


def test_evaluar_con_costo_incompleto_advierte_y_no_calcula_rentabilidad():
    ev = m.evaluar("Latte", [L("leche", 200, None)], 3200, m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.65")))
    assert ev.costo.costo is None and ev.rentabilidad.margen is None and ev.sugerido_neto_margen is None
    assert any("costo incompleto" in a for a in ev.advertencias)


def test_evaluar_sin_precio_vigente_advierte():
    ev = m.evaluar("x", [L("a", 1, 100)], None, m.Parametros(margen_objetivo=D("0.5")))
    assert "sin precio vigente" in ev.advertencias and ev.sugerido_neto_margen == D(200)


def test_parametros_invalidos_se_rechazan():
    for mal in (dict(tasa_impuesto=D(-1)), dict(margen_objetivo=D(1)), dict(markup_objetivo=D(-1))):
        with pytest.raises(m.ReglaInvalida):
            m.Parametros(**mal)


# ------------------------------------------------------------ vigencia histórica
def test_vigente_elige_el_valor_que_regia_en_la_fecha():
    vs = [m.ValorVigente("tasa_iva", D("0.19"), date(2024, 1, 1)), m.ValorVigente("tasa_iva", D("0.21"), date(2027, 1, 1))]
    assert m.vigente(vs, "tasa_iva", date(2026, 12, 21)).valor == D("0.19")        # el cambio futuro no rige todavía
    assert m.vigente(vs, "tasa_iva", date(2027, 1, 1)).valor == D("0.21")
    assert m.vigente(vs, "tasa_iva", date(2023, 12, 31)) is None                   # antes de existir: no se inventa
    assert m.vigente(vs, "otra", date(2026, 1, 1)) is None


def test_ambito_especifico_gana_sobre_el_general():
    vs = [m.ValorVigente("margen", D("0.65"), date(2026, 1, 1)), m.ValorVigente("margen", D("0.75"), date(2026, 6, 1), ambito="Dulces")]
    assert m.vigente(vs, "margen", date(2026, 12, 1), "Dulces").valor == D("0.75")
    assert m.vigente(vs, "margen", date(2026, 12, 1), "Salado").valor == D("0.65")   # sin regla propia: usa la general
    assert m.vigente(vs, "margen", date(2026, 3, 1), "Dulces").valor == D("0.65")    # la regla de Dulces aún no regía


# ------------------------------------------------------------ propagación y escenarios
RECETAS = {
    "Sándwich": (L("pan", 1, 650), L("queso", 30, 10)),
    "Tostada": (L("pan", 1, 650),),
    "Café": (L("grano", 18, "27.5"),),
}
PRECIOS = {"Sándwich": D(4500), "Tostada": D(2000), "Café": D(2500)}


def test_productos_afectados_por_un_insumo():
    assert m.productos_afectados(RECETAS, "pan") == ["Sándwich", "Tostada"]
    assert m.productos_afectados(RECETAS, "grano") == ["Café"] and m.productos_afectados(RECETAS, "nada") == []


def test_cambiar_el_precio_de_un_insumo_recalcula_solo_lo_afectado_y_no_muta_lo_original():
    base = m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.65"))
    antes = {p: m.evaluar(p, ls, PRECIOS[p], base) for p, ls in RECETAS.items()}
    nuevas = m.con_precio_de_insumo(RECETAS, "pan", 800)
    despues = {p: m.evaluar(p, ls, PRECIOS[p], base) for p, ls in nuevas.items()}
    assert despues["Sándwich"].costo.costo == D(800) + D(300) and despues["Tostada"].costo.costo == D(800)
    assert despues["Café"].costo.costo == antes["Café"].costo.costo                  # no afectado: igual
    assert RECETAS["Tostada"][0].costo_unitario == D(650)                            # original intacto (histórico no se reescribe)
    assert antes["Tostada"].costo.costo == D(650)


def test_simular_muestra_actual_vs_simulado_con_diferencias():
    base = m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.65"))
    res = {c.producto: c for c in m.simular(RECETAS, PRECIOS, base, m.Escenario(costo_insumos={"pan": D(800)}))}
    c = res["Tostada"]
    assert c.delta_costo == D(150) and c.delta_costo_pct == D(150) / D(650)
    assert c.delta_utilidad == D(-150) and c.delta_margen_puntos < 0
    assert res["Café"].delta_costo == D(0)


def test_simular_descuento_y_margen_no_alteran_los_datos_de_entrada():
    base = m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.65"))
    esc = m.Escenario(descuento_precio=D("0.10"), parametros=m.Parametros(tasa_impuesto=IVA, margen_objetivo=D("0.5")))
    res = {c.producto: c for c in m.simular(RECETAS, PRECIOS, base, esc)}
    assert res["Café"].despues.precio_final_vigente == D(2250) and res["Café"].antes.precio_final_vigente == D(2500)
    assert res["Café"].despues.sugerido_neto_margen == res["Café"].antes.costo.costo / D("0.5")
    assert PRECIOS["Café"] == D(2500)


def test_descuento_invalido_se_rechaza():
    with pytest.raises(m.ReglaInvalida):
        m.simular(RECETAS, PRECIOS, m.Parametros(), m.Escenario(descuento_precio=D(1)))


def test_cambio_de_impuesto_cambia_el_neto_y_por_tanto_el_margen():
    res = m.simular(RECETAS, PRECIOS, m.Parametros(tasa_impuesto=IVA), m.Escenario(parametros=m.Parametros(tasa_impuesto=D("0.10"))))
    c = {x.producto: x for x in res}["Café"]
    assert c.despues.precio_neto_vigente > c.antes.precio_neto_vigente and c.delta_utilidad > 0


def test_escenario_con_receta_incompleta_deja_diferencias_vacias_en_vez_de_inventarlas():
    recetas = {"Latte": (L("leche", 200, None),)}
    res = m.simular(recetas, {"Latte": D(3200)}, m.Parametros(tasa_impuesto=IVA), m.Escenario(costo_insumos={"cafe": D(30)}))
    assert res[0].delta_costo is None and res[0].delta_utilidad is None
    res2 = m.simular(recetas, {"Latte": D(3200)}, m.Parametros(tasa_impuesto=IVA), m.Escenario(costo_insumos={"leche": D("1.5")}))
    assert res2[0].antes.costo.costo is None and res2[0].despues.costo.costo == D(300) and res2[0].delta_costo is None
