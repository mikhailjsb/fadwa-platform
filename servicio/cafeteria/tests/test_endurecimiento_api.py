"""Un dato fuera de rango o mal formado responde 422, nunca 500 (hallazgo del concilio)."""
from __future__ import annotations

import pytest

from servicio.cafeteria.tests.test_mesas_orden_y_tope import URL_SERVIDOR, clientes  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def test_un_fondo_de_caja_desbordado_responde_422_y_no_500(clientes):
    r = clientes["cajera-a"].post("/cafeteria/caja/A/turnos", json={"fondo_inicial_clp": 3_000_000_000, "caja": "principal"},
                                  headers={"Idempotency-Key": "fondo-enorme-1"})
    assert r.status_code in (409, 422), r.text
    assert r.status_code != 500


def test_un_texto_con_byte_nulo_responde_422_y_no_500(clientes):
    r = clientes["gerente"].put("/cafeteria/formato", json={"moneda_simbolo": "a\x00b"})
    assert r.status_code == 422, r.text
