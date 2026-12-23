"""Decisiones comerciales: el impacto es MARGEN NETO (sin IVA), mensual, con sensibilidad y sin inflar lo que se promete a Gerencia."""
from __future__ import annotations

import math
import uuid

import pytest

from servicio import iva
from servicio.cafeteria import ciclo_comercial as cc
from servicio.cafeteria.ciclo_comercial import CicloComercial
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.radar_comercial import RadarComercial
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.cafeteria.tests.test_radar_comercial import _carta_fadwa, _fuente_aprobada

db = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def neto19(p):
    return iva.neto_desde_precio(int(p), 19)


# ------------------------------------------------------------------ fórmulas puras
@pytest.mark.parametrize("precio,mediana,esperado", [
    (2500, 3500, 2700),     # +8 % tope, en múltiplos de $100: no se salta +40 % de golpe
    (2000, 2050, 2050),     # no pasa de la mediana
    (3300, 3350, 3350),     # sin escalón de $100 posible bajo la mediana: queda en la mediana
    (3500, 3500, None),     # ya está en la mediana
    (4000, 3500, None),     # sobre la mediana: no se sube
    (0, 3000, None),
])
def test_escalon_de_precio(precio, mediana, esperado):
    assert cc.escalon_precio(precio, mediana) == esperado


def test_escenarios_del_margen_neto_no_cuentan_el_iva_como_ganancia():
    e = cc.escenarios_margen_precio(2500, 2700, 800, 100, neto19)
    # neto 2500 = 2101, neto 2700 = 2269: cada unidad deja 168 más; el resto del alza es IVA.
    assert e[0.0] == (2269 - 2101) * 100 == 16_800
    assert e[-0.5] == 10_924 and e[-1.0] == 5_048
    assert e[0.0] > e[-0.5] > e[-1.0], "cuanto más sensible la demanda, menos se gana"
    viejo = (3500 - 2500) * 100          # lo que prometía el cálculo anterior: bruto, sin elasticidad y de golpe a la mediana
    assert viejo > 5 * e[0.0], "el cálculo anterior inflaba el impacto más de cinco veces"


def test_en_un_producto_de_margen_muy_alto_un_alza_con_demanda_sensible_puede_perder_plata():
    """Con costo de 100 sobre un precio de 2.500, el 96 % del neto ya es margen: perder 8 % de las unidades pesa más que el alza."""
    e = cc.escenarios_margen_precio(2500, 2700, 100, 100, neto19)
    assert e[0.0] > 0 and e[-1.0] < 0, "por eso el monto que se guarda es el escenario conservador y el alza solo se propone si el intermedio es positivo"
    medio = cc.escenarios_margen_precio(2500, 2700, 800, 100, neto19)
    assert medio[-1.0] > 0, "con un costo de receta normal el alza se paga incluso con demanda sensible"


def test_ratio_de_margen_ponderado_por_unidades():
    p = [{"margen_clp": 1000, "precio_neto_clp": 2000, "unidades_vendidas": 10},
         {"margen_clp": 500, "precio_neto_clp": 2000, "unidades_vendidas": 30},
         {"margen_clp": None, "precio_neto_clp": 2000, "unidades_vendidas": 99}]
    assert cc.ratio_margen(p) == pytest.approx((1000 * 10 + 500 * 30) / (2000 * 10 + 2000 * 30))
    assert cc.ratio_margen([{"margen_clp": None, "precio_neto_clp": 2000}]) is None, "sin costo de receta no se inventa un margen"


def test_unidades_de_equilibrio():
    assert cc.unidades_de_equilibrio(5000, 1100) == math.ceil(5000 / 1100) == 5
    assert cc.unidades_de_equilibrio(0, 1100) is None and cc.unidades_de_equilibrio(5000, 0) is None


# ------------------------------------------------------------------ con base de datos
@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_el_margen_del_radar_es_neto_de_iva(c, sucursal):  # noqa: F811
    pid = _carta_fadwa(c, sucursal, nombre="Margen neto", precio=2500)     # costo de receta = 300
    fila = [p for p in RadarComercial(c)._carta_y_ventas(EMP, sucursal) if p["producto_id"] == pid][0]
    assert fila["precio_clp"] == 2500 and fila["precio_neto_clp"] == 2101 and fila["costo_receta_clp"] == 300
    assert fila["margen_clp"] == 2101 - 300 == 1801, "antes se calculaba 2500 - 300 = 2200 y el IVA entraba como ganancia"
    assert fila["margen_pct"] == round(1801 * 100 / 2101, 1)


def _venta(c, suc, pid, precio, unidades):  # noqa: F811
    cuenta = f"CU-{uuid.uuid4().hex[:6]}"
    c.execute("INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, abierta_por, liquidada_en, comensales) "
              "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', %s, %s, 'u-caja', now(), 2)", (EMP, suc, cuenta, precio * unidades, precio * unidades))
    c.execute("INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, precio_unitario_clp, cantidad, creado_por) "
              "VALUES (%s, %s, %s, %s, %s, 1, %s, %s, 'u-caja')", (EMP, f"L-{uuid.uuid4().hex[:6]}", suc, cuenta, pid, precio, unidades))


def _competidor_con_precio(c, mediana, producto="Americano"):  # noqa: F811
    mi, radar = InteligenciaMercado(c), RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="Rival neto")
    rec = mi.ejecutar_recoleccion(admin, EMP, fid, items=[{"referencia_externa": "a", "texto": f"{producto} · ${mediana}",
                                                          "fecha_publicacion": "2026-12-20T10:00:00+00:00"}])
    radar.registrar_precio_observado(EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"], observacion_id=rec["observaciones"][0],
                                     producto_nombre=producto, precio_clp=mediana, tipo_precio="regular", confianza=0.9)
    return radar


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_ajuste_de_precio_propone_un_escalon_y_un_impacto_neto_con_rango(c, sucursal):  # noqa: F811
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    pid = _carta_fadwa(c, sucursal, nombre="Americano neto", precio=2500)    # costo de receta 300
    _venta(c, sucursal, pid, 2500, 100)
    radar = _competidor_con_precio(c, 3500)
    for e in radar.listar_emparejamientos(admin, EMP)["emparejamientos"]:
        if e["producto_id"] == pid:
            radar.confirmar_emparejamiento(ger, EMP, e["emparejamiento_id"], aprobar=True)
    d = [x for x in CicloComercial(c).generar_decisiones(admin, EMP, sucursal)["decisiones"] if x["tipo"] == "ajuste_precio" and x["producto_id"] == pid]
    assert d, "Fadwa está 29 % bajo el mercado: debe haber una propuesta"
    d = d[0]
    cm = d["evidencia"]["costo_margen"]
    assert cm["precio_sugerido_clp"] == 2700 and cm["paso_pct"] == 8.0, "un escalón, no +40 % de golpe a la mediana"
    esperado = cc.escenarios_margen_precio(2500, 2700, 300, 100, neto19)
    assert {float(k_): v for k_, v in cm["escenarios_margen_neto_mensual_clp"].items()} == esperado
    assert d["impacto_mensual_estimado_clp"] == esperado[-1.0], "lo que se guarda es el escenario conservador"
    assert d["impacto_mensual_estimado_clp"] < 0.1 * (3500 - 2500) * 100, "muy por debajo de los $100.000 que prometía el cálculo bruto"
    assert "no una predicción" in d["resumen"] and "2700" in d["accion_sugerida"] and "con IVA" in d["accion_sugerida"]
    assert cm["supuestos"]["paso_max_pct"] == 8


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_sin_costo_de_receta_no_se_inventa_el_margen(c, sucursal):  # noqa: F811
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    pid = f"P-{uuid.uuid4().hex[:8]}"        # producto en carta SIN receta (receta_lineas es de solo inserción: no se puede borrar)
    c.execute("INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, 'Capuccino sin costo')", (EMP, pid))
    c.execute("INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) VALUES (%s, %s, 1, 2500, 'barra', 'u-admin')", (EMP, pid))
    c.execute("INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible) VALUES (%s, %s, %s, 1, true)", (EMP, sucursal, pid))
    _venta(c, sucursal, pid, 2500, 100)
    radar = _competidor_con_precio(c, 3500, producto="Capuccino")
    for e in radar.listar_emparejamientos(admin, EMP)["emparejamientos"]:
        if e["producto_id"] == pid:
            radar.confirmar_emparejamiento(ger, EMP, e["emparejamiento_id"], aprobar=True)
    d = [x for x in CicloComercial(c).generar_decisiones(admin, EMP, sucursal)["decisiones"] if x["tipo"] == "ajuste_precio" and x["producto_id"] == pid]
    assert d and d[0]["impacto_mensual_estimado_clp"] is None and d[0]["base_calculo"] == "estimado_sin_pos"
