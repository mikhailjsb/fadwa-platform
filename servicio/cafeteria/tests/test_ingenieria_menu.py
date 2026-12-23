"""Ingeniería de menú: qué empujar, qué subir y qué revisar con costo de receta y ventas propias (sin inventar con pocos datos)."""
from __future__ import annotations

import pytest

from servicio.cafeteria import ciclo_comercial as cc
from servicio.cafeteria.ciclo_comercial import CicloComercial
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.cafeteria.tests.test_decisiones_margen_neto import _venta, neto19
from servicio.cafeteria.tests.test_radar_comercial import _carta_fadwa


def _p(nombre, margen, unidades, neto):
    return {"producto_id": nombre, "nombre": nombre, "margen_clp": margen, "unidades_vendidas": unidades,
            "precio_neto_clp": neto, "precio_clp": round(neto * 1.19), "costo_receta_clp": neto - margen, "margen_pct": 0}


CARTA = [_p("Latte", 2341, 120, 2941), _p("Americano", 781, 100, 1681), _p("Brownie", 1921, 6, 2521),
         _p("Sandwich", 782, 8, 3782), _p("Té", 1363, 90, 1513)]


# ------------------------------------------------------------------ funciones puras
def test_clasifica_los_cuatro_grupos_con_la_regla_del_70_por_ciento():
    r = cc.clasificar_menu(CARTA)
    clases = {p["nombre"]: p["clase"] for p in r["productos"]}
    assert clases == {"Latte": "estrella", "Americano": "caballo", "Brownie": "puzzle", "Sandwich": "perro", "Té": "caballo"}
    assert r["margen_promedio_clp"] == 1542 and r["umbral_popular_unidades"] == 45.4 and r["unidades_total"] == 324
    latte = [p for p in r["productos"] if p["nombre"] == "Latte"][0]
    assert latte["participacion_ventas_pct"] == 37.0 and latte["margen_vs_promedio_pct"] == pytest.approx(51.9, abs=0.05)


def test_sin_datos_suficientes_no_clasifica_nada():
    assert cc.clasificar_menu(CARTA[:3]) == {}, "menos de 4 productos"
    assert cc.clasificar_menu([{**p, "unidades_vendidas": 3} for p in CARTA]) == {}, "menos de 50 unidades en total: es ruido"
    assert cc.clasificar_menu([{**p, "margen_clp": None} for p in CARTA]) == {}, "sin costo de receta no hay margen"
    assert cc.clasificar_menu([]) == {}


@pytest.mark.parametrize("precio,esperado", [(2000, 2100), (2500, 2600), (3300, 3400), (950, 1000), (1000, 1100), (900, None), (0, None)])
def test_el_alza_de_un_caballo_es_un_escalon_de_100_y_no_mas_de_10_por_ciento(precio, esperado):
    assert cc.escalon_menu(precio) == esperado


# ------------------------------------------------------------------ con base de datos
def _montar_carta(c, suc):  # noqa: F811
    """La carta de CARTA con costo y ventas reales: precio (con IVA), costo de receta = cantidad de leche × 150 y unidades vendidas."""
    ids = {}
    for nombre, precio, leche, unidades in (("Latte", 3500, 4, 120), ("Americano", 2000, 6, 100), ("Brownie", 3000, 4, 6), ("Sandwich", 4500, 20, 8), ("Té", 1800, 1, 90)):
        ids[nombre] = _carta_fadwa(c, suc, nombre=f"{nombre} menú", precio=precio, costo_leche=leche)
        _venta(c, suc, ids[nombre], precio, unidades)
    return ids


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_genera_una_decision_por_grupo_con_su_monto_neto_o_sin_monto(c, sucursal):  # noqa: F811
    ids = _montar_carta(c, sucursal)
    cic, admin = CicloComercial(c), actor(c, "u-admin")
    assert cic._gen_ingenieria_menu(admin, EMP, sucursal) == (4, 0)
    d = {x["titulo"].split(":")[0]: x for x in cic.listar_decisiones(admin, EMP, sucursal_id=sucursal)["decisiones"] if x["tipo"] == "ingenieria_menu"}
    assert set(d) == {"Subir Americano menú", "Subir Té menú", "Empujar Brownie menú", "Revisar Sandwich menú"}, "la estrella (Latte) no se toca"

    caballo = d["Subir Americano menú"]
    esc = cc.escenarios_margen_precio(2000, 2100, 900, 100, neto19)
    assert caballo["impacto_mensual_estimado_clp"] == esc[-1.0] > 0 and caballo["base_calculo"] == "pos_real" and caballo["prioridad"] == 1
    cm = caballo["evidencia"]["costo_margen"]
    assert cm["clase_menu"] == "caballo" and cm["precio_sugerido_clp"] == 2100 and cm["margen_actual_clp"] == 781
    assert {float(a): b for a, b in cm["escenarios_margen_neto_mensual_clp"].items()} == esc
    assert "no una predicción" in caballo["resumen"] and "con IVA" in caballo["accion_sugerida"]

    puzzle = d["Empujar Brownie menú"]
    assert puzzle["impacto_mensual_estimado_clp"] == round(6 * 0.15 * 1921) and puzzle["evidencia"]["costo_margen"]["supuestos"]["uplift_ventas_pct"] == 15
    assert "supuesto" in puzzle["resumen"]

    perro = d["Revisar Sandwich menú"]
    assert perro["impacto_mensual_estimado_clp"] is None and perro["base_calculo"] == "pos_real" and perro["prioridad"] == 3
    assert "no se estima un monto" in perro["resumen"].lower()
    assert perro["requiere_datos_pos"] is False, "hay ventas reales: lo que falta no es el POS sino un monto honesto que dar"
    assert caballo["requiere_datos_pos"] is False
    assert ids["Latte"] not in {x["producto_id"] for x in d.values()}


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_regenerar_no_duplica_y_actualiza(c, sucursal):  # noqa: F811
    _montar_carta(c, sucursal)
    cic, admin = CicloComercial(c), actor(c, "u-admin")
    assert cic._gen_ingenieria_menu(admin, EMP, sucursal) == (4, 0)
    assert cic._gen_ingenieria_menu(admin, EMP, sucursal) == (0, 4)
    assert c.execute("SELECT count(*) FROM mi_decisiones_comerciales WHERE sucursal_id = %s AND tipo = 'ingenieria_menu'", (sucursal,)).fetchone()[0] == 4


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_no_duplica_una_propuesta_de_precio_basada_en_el_mercado(c, sucursal):  # noqa: F811
    ids = _montar_carta(c, sucursal)
    cic, admin = CicloComercial(c), actor(c, "u-admin")
    cic._upsert_decision(EMP, sucursal_id=sucursal, tipo="ajuste_precio", dedup_clave=f"ajuste_precio:{sucursal}:{ids['Americano']}", titulo="Subir Americano",
                         resumen="r", accion="a", producto_id=ids["Americano"], impacto=None, base_calculo="estimado_sin_pos", evidencia={})
    cic._gen_ingenieria_menu(admin, EMP, sucursal)
    titulos = {x["titulo"] for x in cic.listar_decisiones(admin, EMP, sucursal_id=sucursal)["decisiones"] if x["tipo"] == "ingenieria_menu"}
    assert not any("Americano" in t for t in titulos), "ya hay una propuesta de precio para ese producto"
    assert any("Té" in t for t in titulos)


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_con_pocas_ventas_no_propone_nada(c, sucursal):  # noqa: F811
    for nombre, precio, leche, unidades in (("A", 3500, 4, 5), ("B", 2000, 6, 4), ("C", 3000, 4, 3), ("D", 4500, 20, 2)):
        pid = _carta_fadwa(c, sucursal, nombre=f"{nombre} poco", precio=precio, costo_leche=leche)
        _venta(c, sucursal, pid, precio, unidades)
    assert CicloComercial(c)._gen_ingenieria_menu(actor(c, "u-admin"), EMP, sucursal) == (0, 0)
