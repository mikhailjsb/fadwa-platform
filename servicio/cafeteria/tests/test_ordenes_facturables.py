"""La factura llega después de la mercadería: la orden ya recibida completa tiene que poder elegirse para facturar."""
from __future__ import annotations

import pytest

from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, a, actor, c, proveedor, sucursal, url,
)

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def test_una_orden_recibida_completa_solo_se_lista_para_facturar_si_se_pide(a, c, sucursal):  # noqa: F811
    adm, bod = actor(c, "u-admin"), actor(c, "u-bodega")
    prv = proveedor(a, c)
    orden = a.crear_orden(adm, EMP, sucursal, prv, [{"insumo_id": "pan", "cantidad": 10, "precio_unitario_clp": 300}])["orden_id"]
    a.aprobar_orden(actor(c, "u-ger"), EMP, orden)
    ids = lambda **kw: [o["orden_id"] for o in a.ordenes_abiertas(adm, EMP, sucursal, **kw)]  # noqa: E731
    assert ids() == [orden] and ids(recibidas_dias=60) == [orden]
    a.registrar_recepcion(bod, EMP, sucursal, prv, [{"insumo_id": "pan", "recibida": 10}], orden_id=orden)
    assert ids() == [], "recibida completa: ya no está «abierta»"
    assert ids(recibidas_dias=60) == [orden], "pero sigue disponible para compararla con su factura"
    assert ids(recibidas_dias=0) == [] and ids(recibidas_dias=-5) == [], "sin pedirlo, o con un valor inválido, no aparece"
    c.execute("UPDATE ordenes_compra SET creado_en = now() - interval '90 days' WHERE id = %s", (orden,))
    assert ids(recibidas_dias=60) == [] and ids(recibidas_dias=120) == [orden], "la ventana son los días indicados"
    fac = a.registrar_factura(actor(c, "u-admin"), EMP, prv, 33, "9001", [{"insumo_id": "pan", "cantidad": 10, "precio_unitario_clp": 300}], orden_id=orden)
    assert fac["diferencias"] == [], "facturada contra su orden y lo recibido: sin diferencias"
