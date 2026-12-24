"""Margen por tamaño: el Radar y la ingeniería de menú usan el precio y el costo de lo que realmente se vende (cada tamaño), no la receta base."""
from __future__ import annotations

import pytest

from servicio.cafeteria.radar_comercial import RadarComercial
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, c, sucursal, url,
)
from servicio.cafeteria.tests.test_caja_extras import _cobrar, _montar, inv  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _fila(c, sucursal, producto):  # noqa: F811
    return [p for p in RadarComercial(c)._carta_y_ventas(EMP, sucursal) if p["producto_id"] == producto][0]


def test_cada_tamano_tiene_su_costo_y_su_margen_y_el_producto_es_el_promedio_de_lo_vendido(inv, c, sucursal):  # noqa: F811
    ids, producto, _, _ = _montar(inv, c, sucursal)
    # costos reales de los lotes: chico = 18 g·24 + 150 ml·1,2 + vaso 50 = 662; grande = 27·24 + 250·1,2 + vaso 80 = 1.028
    _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1},
                               {"producto_id": producto, "variante_id": "chico", "cantidad": 3}])
    fila = _fila(c, sucursal, producto)
    por = {v["variante_id"]: v for v in fila["variantes"]}
    assert por["chico"]["costo_receta_clp"] == 662 and por["grande"]["costo_receta_clp"] == 1028
    assert por["chico"]["precio_neto_clp"] == 2353 and por["grande"]["precio_neto_clp"] == 3025
    assert por["chico"]["margen_clp"] == 2353 - 662 and por["grande"]["margen_clp"] == 3025 - 1028
    assert (por["chico"]["unidades_vendidas"], por["grande"]["unidades_vendidas"]) == (3, 1)
    assert fila["tiene_tamanos"] is True and fila["unidades_vendidas"] == 4
    # promedio ponderado por lo vendido: 3 chicos y 1 grande
    assert fila["precio_clp"] == round((2800 * 3 + 3600) / 4) == 3000
    assert fila["costo_receta_clp"] == round((662 * 3 + 1028) / 4) == 754
    assert fila["margen_clp"] == fila["precio_neto_clp"] - 754, "margen = precio neto promedio menos costo promedio"


def test_sin_ventas_el_promedio_es_a_partes_iguales_y_un_tamano_sin_receta_propia_usa_la_base(inv, c, sucursal):  # noqa: F811
    ids, producto, _, _ = _montar(inv, c, sucursal)
    fila = _fila(c, sucursal, producto)
    assert fila["unidades_vendidas"] == 0 and fila["precio_clp"] == 3200 and fila["costo_receta_clp"] == (662 + 1028) // 2
    # un tamaño nuevo sin receta propia cuesta lo que la receta base (café 18 g, leche 150 ml, vaso chico = 662)
    c.execute("INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden) VALUES (%s, %s, 'xl', 'XL', 4200, 3)", (EMP, producto))
    por = {v["variante_id"]: v for v in _fila(c, sucursal, producto)["variantes"]}
    assert por["xl"]["costo_receta_clp"] == 662


def test_sin_tamanos_nada_cambia(inv, c, sucursal):  # noqa: F811
    ids, producto, _, _ = _montar(inv, c, sucursal)
    c.execute("UPDATE producto_variantes SET activo = false WHERE producto_id = %s", (producto,))
    fila = _fila(c, sucursal, producto)
    assert fila["tiene_tamanos"] is False and fila["precio_clp"] == 2800 and fila["costo_receta_clp"] == 662
