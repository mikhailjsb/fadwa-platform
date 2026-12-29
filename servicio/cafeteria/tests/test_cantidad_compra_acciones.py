"""T-92: acciones de compra usan pack comercial (cantidad_compra_base), no demanda cruda.

Palta 200 g → 1 kg (1000 g) en OC simple, lote e ingresar_comprados.
Sin proveedor, ingresar_comprados SUMA al stock (no conteo físico).
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from servicio.cafeteria.abastecimiento import Abastecimiento
from servicio.cafeteria.inteligencia_abastecimiento import InteligenciaAbastecimiento
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, rut_nuevo, sucursal, url,
)
from servicio.cafeteria.tests.test_inteligencia_abastecimiento import (
    _insumo, _precio_compra, _producto_con_receta, _recibir,
)

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def _stock(c, suc, iid) -> Decimal:
    fila = c.execute(
        "SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex "
        "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
        (EMP, suc, iid),
    ).fetchone()
    return Decimal(fila[0])


def _orden_cantidad(c, orden_id, iid) -> Decimal:
    fila = c.execute(
        "SELECT cantidad FROM orden_lineas "
        "WHERE empresa_id = %s AND orden_id = %s AND insumo_id = %s",
        (EMP, orden_id, iid),
    ).fetchone()
    assert fila is not None
    return Decimal(fila[0])


def test_preparar_orden_palta_usa_pack_1000g(c, sucursal):  # noqa: F811
    """Cliente manda demanda 200 g; el borrador guarda 1000 g (1 kg)."""
    a = Abastecimiento(c)
    adm = actor(c, "u-admin")
    _insumo(c, "palta-oc", "Palta", "g")
    _producto_con_receta(c, sucursal, "Tostada palta", [("palta-oc", 50)])
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Vega Sur")["proveedor_id"]
    _precio_compra(c, "palta-oc", p1, Decimal("5.445"))

    ia = InteligenciaAbastecimiento(c)
    r = ia.preparar_orden_compra(
        adm, EMP, sucursal,
        proveedor_id=p1,
        lineas=[{
            "insumo_id": "palta-oc",
            "cantidad": 200,  # demanda cruda (como cliente viejo)
            "precio_unitario_clp": 5.445,
        }],
        clave=k(),
    )
    assert r["estado"] == "borrador"
    assert _orden_cantidad(c, r["orden_id"], "palta-oc") == Decimal("1000")


def test_preparar_ordenes_lote_palta_usa_pack_1000g(c, sucursal):  # noqa: F811
    a = Abastecimiento(c)
    adm, ger = actor(c, "u-admin"), actor(c, "u-ger")
    _insumo(c, "palta-lote", "Palta", "g")
    _producto_con_receta(c, sucursal, "Bowl palta", [("palta-lote", 50)])
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Vega Lote")["proveedor_id"]
    _precio_compra(c, "palta-lote", p1, Decimal("5.445"))

    ia = InteligenciaAbastecimiento(c)
    lista = ia.lista_compra_consolidada(ger, EMP, sucursal, dias_cobertura=7)
    item = next(x for x in lista["items"] if x["insumo_id"] == "palta-lote")
    assert item["cantidad_sugerida"] > 0
    assert item["cantidad_sugerida"] < 1000
    assert item["cantidad_compra_base"] == 1000.0
    assert item["cantidad_compra_texto"] == "1 kg"

    r = ia.preparar_ordenes_lote(adm, EMP, sucursal, clave=k(), dias_cobertura=7)
    assert r["creadas"] >= 1
    filas = c.execute(
        "SELECT ol.cantidad FROM orden_lineas ol "
        "JOIN ordenes_compra oc ON oc.empresa_id = ol.empresa_id AND oc.id = ol.orden_id "
        "WHERE ol.empresa_id = %s AND ol.insumo_id = %s AND oc.origen = 'sugerida' "
        "ORDER BY oc.creado_en DESC LIMIT 1",
        (EMP, "palta-lote"),
    ).fetchone()
    assert filas is not None
    assert Decimal(filas[0]) == Decimal("1000")
    assert Decimal(filas[0]) != Decimal(str(item["cantidad_sugerida"]))


def test_ingresar_comprados_con_proveedor_palta_1000g(c, sucursal):  # noqa: F811
    a = Abastecimiento(c)
    adm, bod = actor(c, "u-admin"), actor(c, "u-bodega")
    _insumo(c, "palta-rec", "Palta", "g")
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Vega Rec")["proveedor_id"]
    _precio_compra(c, "palta-rec", p1, Decimal("5.445"))

    ia = InteligenciaAbastecimiento(c)
    antes = _stock(c, sucursal, "palta-rec")
    r = ia.ingresar_comprados(
        bod, EMP, sucursal,
        proveedor_id=p1,
        lineas=[{
            "insumo_id": "palta-rec",
            "cantidad": 200,  # demanda cruda
            "precio_unitario_clp": 5.445,
        }],
        clave=k(),
    )
    assert r.get("recepcion_id") or r.get("lineas")
    despues = _stock(c, sucursal, "palta-rec")
    assert despues - antes == Decimal("1000")


def test_ingresar_comprados_sin_proveedor_suma_no_sobrescribe(c, sucursal):  # noqa: F811
    """Hunch confirmado: antes conteo_rapido podía dejar stock=1000; ahora 300+1000=1300."""
    bod = actor(c, "u-bodega")
    _insumo(c, "palta-sum", "Palta", "g")
    # Stock inicial 300 g vía recepción (crea movimientos; no es «sin conteo»).
    _recibir(c, sucursal, [("palta-sum", 300, 5.445)])
    assert _stock(c, sucursal, "palta-sum") == Decimal("300")

    ia = InteligenciaAbastecimiento(c)
    r = ia.ingresar_comprados(
        bod, EMP, sucursal,
        proveedor_id=None,
        lineas=[{
            "insumo_id": "palta-sum",
            "cantidad": 200,  # demanda → pack 1000
            "precio_unitario_clp": 5.445,
        }],
        clave=k(),
    )
    assert r["modo"] == "ingresos"
    assert r["proveedor_id"] is None
    assert _stock(c, sucursal, "palta-sum") == Decimal("1300")
    # Kardex: movimiento de ingreso (recepcion), no ajuste/conteo que pisa el saldo.
    causas = [
        row[0]
        for row in c.execute(
            "SELECT causa FROM movimientos_kardex "
            "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s "
            "ORDER BY id",
            (EMP, sucursal, "palta-sum"),
        ).fetchall()
    ]
    assert "recepcion" in causas
    assert sum(1 for csa in causas if csa == "recepcion") >= 2


def test_conteo_rapido_manual_sigue_disponible(c, sucursal):  # noqa: F811
    """El flujo manual «Contar stock» no se altera (sigue siendo conteo)."""
    bod = actor(c, "u-bodega")
    _insumo(c, "palta-cnt", "Palta", "g")
    _recibir(c, sucursal, [("palta-cnt", 300, 5.445)])
    ia = InteligenciaAbastecimiento(c)
    r = ia.conteo_rapido(
        bod, EMP, sucursal,
        insumo_id="palta-cnt", cantidad=1000, clave=k(),
    )
    assert r["modo"] == "conteo"
    assert r.get("pendiente_aprobacion") is True
