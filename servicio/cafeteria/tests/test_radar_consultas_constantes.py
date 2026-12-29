"""Eficiencia: el costeo de la carta y el radar hacen un número FIJO de consultas, sin importar cuántos productos tenga la carta.

Antes eran ~17 consultas por producto (receta, costo de cada insumo, variantes, sinónimos…): con 150 productos el resumen
del radar hacía 2.569 consultas, que en Railway (la base está en otro contenedor) se pagan en milisegundos de red cada una."""
from __future__ import annotations

import pytest

from servicio.cafeteria.alerta_margen import AlertaMargen
from servicio.cafeteria.radar_comercial import RadarComercial
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, c, sucursal, url,
)
from servicio.cafeteria.tests.test_caja_extras import _montar, inv  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


class Contador:
    def __init__(self, c):
        self._c, self.n = c, 0

    def execute(self, *a, **k):
        self.n += 1
        return self._c.execute(*a, **k)

    def __getattr__(self, x):
        return getattr(self._c, x)


def _clonar(c, sucursal, producto, cuantos):  # noqa: F811
    for i in range(cuantos):
        nuevo = f"{producto}-clon{i}"
        c.execute("INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, %s)", (EMP, nuevo, f"Producto clon {i}"))
        c.execute("INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
                  "SELECT empresa_id, %s, version, precio_clp, estacion, creado_por FROM producto_versiones WHERE empresa_id = %s AND producto_id = %s AND version = 1",
                  (nuevo, EMP, producto))
        c.execute("INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) "
                  "SELECT empresa_id, %s, version, insumo_id, cantidad FROM receta_lineas WHERE empresa_id = %s AND producto_id = %s AND version = 1",
                  (nuevo, EMP, producto))
        c.execute("INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible) VALUES (%s, %s, %s, 1, true)", (EMP, sucursal, nuevo))


def _consultas(c, sucursal, fn):  # noqa: F811
    cont = Contador(c)
    fn(RadarComercial(cont))
    return cont.n


def test_carta_y_ventas_no_crece_con_la_carta(inv, c, sucursal):  # noqa: F811
    _, producto, _, _ = _montar(inv, c, sucursal)
    pocas = _consultas(c, sucursal, lambda r: r._carta_y_ventas(EMP, sucursal))
    _clonar(c, sucursal, producto, 25)
    muchas = _consultas(c, sucursal, lambda r: r._carta_y_ventas(EMP, sucursal))
    assert muchas == pocas, f"el costeo hace {muchas} consultas con 26 productos y {pocas} con 1: volvió el N+1"
    assert muchas <= 10


def test_alertas_de_costo_no_crece_con_la_carta(inv, c, sucursal):  # noqa: F811
    _, producto, _, _ = _montar(inv, c, sucursal)
    _clonar(c, sucursal, producto, 25)
    cont = Contador(c)
    AlertaMargen(cont)._carta_y_ventas(EMP, sucursal)
    assert cont.n <= 10


def test_ranking_de_proveedores_no_consulta_por_insumo(inv, c, sucursal):  # noqa: F811
    from servicio.cafeteria.inteligencia_abastecimiento import InteligenciaAbastecimiento
    ids = [r[0] for r in c.execute("SELECT id FROM insumos WHERE empresa_id = %s", (EMP,)).fetchall()]
    ia = InteligenciaAbastecimiento(Contador(c))
    for i in ids * 3:
        ia.ranking_proveedores(EMP, i)
    # 2 consultas de precios + 1 de insumos para TODOS los insumos, no 4 por insumo
    assert ia.c.n <= 3, f"{ia.c.n} consultas para {len(ids) * 3} rankings: volvió el N+1"
