"""#387 (solo el orden): el costo vigente es el ÚLTIMO precio registrado (id mayor), aunque la marca de tiempo de ese registro sea anterior.

`precios_compra.vigente_desde` es `clock_timestamp()`: si el reloj del servidor retrocede (este equipo registra «Time jumped backwards»),
un precio más viejo podía quedar como «vigente». Caso visto en la prueba intermitente: costo gerencial −150 (3 × 50) en vez de −750 (3 × 250).
Sin migración: solo cambia el orden de la consulta."""
from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest

from servicio.cafeteria import lotes
from servicio.cafeteria.tests.test_abastecimiento import EMP, URL_SERVIDOR, a, actor, c, sucursal, url  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _insumo(c):  # noqa: F811
    iid = f"ins-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, 'Insumo de prueba', 'g', 7)", (EMP, iid))
    return iid


def _precio(c, insumo, costo, desde_sql="clock_timestamp()"):  # noqa: F811
    c.execute(f"INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia, vigente_desde) "
              f"VALUES (%s, %s, %s, 'recepcion', 'prueba', {desde_sql})", (EMP, insumo, costo))


def test_con_el_reloj_atrasado_gana_el_precio_registrado_despues(c):  # noqa: F811
    ins = _insumo(c)
    _precio(c, ins, 50, "clock_timestamp() + interval '1 hour'")   # registrado primero, con una marca «del futuro» (reloj adelantado)
    _precio(c, ins, 250)                                            # registrado después, con la marca real (el reloj retrocedió)
    assert lotes.costo_vigente(c, EMP, ins) == Decimal(250), "antes devolvía 50: ganaba la marca de tiempo mayor"


def test_dos_precios_con_la_misma_marca_gana_el_de_id_mayor(c):  # noqa: F811
    ins = _insumo(c)
    for costo in (30, 40, 35):
        _precio(c, ins, costo, "'2026-12-01 10:00:00+00'")
    assert lotes.costo_vigente(c, EMP, ins) == Decimal(35)


def test_sin_precios_sigue_usando_el_costo_de_referencia(c):  # noqa: F811
    assert lotes.costo_vigente(c, EMP, _insumo(c)) == Decimal(7)


def test_el_costo_gerencial_del_ajuste_usa_el_ultimo_precio_aunque_el_reloj_haya_retrocedido(a, c, sucursal):  # noqa: F811
    ins = _insumo(c)
    _precio(c, ins, 50, "clock_timestamp() + interval '1 hour'")
    _precio(c, ins, 250)
    lote, _ = lotes.crear_lote(c, EMP, sucursal, ins, fecha_recepcion=lotes.hoy() - timedelta(days=1))
    c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
              "VALUES (%s, %s, %s, 10, 'inventario_inicial', %s, 'u-bodega', 'COCINA')", (EMP, sucursal, ins, lote))
    conteo = a.registrar_conteo(actor(c, "u-bodega"), EMP, sucursal, ins, 7, "conteo")["conteo_id"]
    r = a.resolver_conteo(actor(c, "u-admin"), EMP, conteo, "aprobado", "faltaban tres unidades")
    assert Decimal(r["costo_gerencial_clp"]) == Decimal(-750), "3 × 250, no 3 × 50"


def test_el_radar_usa_el_mismo_criterio_que_costo_vigente(c, sucursal):  # noqa: F811
    from datetime import datetime

    from servicio.cafeteria.radar_comercial import RadarComercial
    ins = _insumo(c)
    _precio(c, ins, 50, "clock_timestamp() + interval '1 hour'")
    _precio(c, ins, 250)
    _recetas, costos, *_ = RadarComercial(c)._cargar_costeo(EMP, sucursal, datetime.now(lotes.ZONA))
    assert Decimal(costos[ins]) == lotes.costo_vigente(c, EMP, ins) == Decimal(250)


# ---------------------------------------------------------------- C3: un solo precio vigente en todas las consultas
def _dos_precios_con_reloj_atrasado(c, proveedor=None):  # noqa: F811
    ins = _insumo(c)
    for costo, desde in ((50, "clock_timestamp() + interval '1 hour'"), (250, "clock_timestamp()")):
        c.execute(f"INSERT INTO precios_compra (empresa_id, insumo_id, proveedor_id, costo_unitario_clp, origen, referencia, vigente_desde) "
                  f"VALUES (%s, %s, %s, %s, 'recepcion', 'prueba', {desde})", (EMP, ins, proveedor, costo))
    return ins


def test_la_comparacion_de_precios_usa_el_ultimo_precio_pagado(c, sucursal):  # noqa: F811
    from servicio.cafeteria.precios import Precios
    ins = _dos_precios_con_reloj_atrasado(c)
    pagado = Precios(c)._comparar(EMP, sucursal)[ins]["pagado"]
    assert Decimal(pagado["neto_por_unidad"]) == Decimal(250)


def test_la_alerta_de_margen_usa_el_ultimo_precio(c):  # noqa: F811
    from servicio.cafeteria.alerta_margen import AlertaMargen
    ins = _dos_precios_con_reloj_atrasado(c)
    assert AlertaMargen(c)._costos_por_insumo(EMP, None)[ins] == Decimal(250)


def test_el_abastecimiento_usa_el_ultimo_precio_por_proveedor(c, sucursal):  # noqa: F811
    from servicio.cafeteria.inteligencia_abastecimiento import InteligenciaAbastecimiento
    prov = f"prov-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO proveedores (empresa_id, id, rut, razon_social) VALUES (%s, %s, '76543210-3', 'Proveedor de prueba')", (EMP, prov))
    ins = _dos_precios_con_reloj_atrasado(c, prov)
    compras, _ = InteligenciaAbastecimiento(c)._precios_de_proveedores(EMP, ins)
    costos = [Decimal(str(f[2])) for f in compras]
    assert Decimal(250) in costos and Decimal(50) not in costos
