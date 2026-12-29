"""Ruta POST /cafeteria/cuentas/{id}/anular (#385): clave de idempotencia, motivo bien tipado y permisos."""
from __future__ import annotations

import pytest

from servicio.cafeteria.tests.test_mesas_orden_y_tope import URL_SERVIDOR, clientes  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def test_sin_clave_de_idempotencia_responde_400(clientes):
    r = clientes["cajera-a"].post("/cafeteria/cuentas/C-X/anular", json={"motivo": "Cliente se fue sin consumir"})
    assert r.status_code == 400, r.text


def test_un_motivo_que_no_es_texto_responde_422_y_no_500(clientes):
    for malo in (5, ["x"], {"a": 1}, True):
        r = clientes["cajera-a"].post("/cafeteria/cuentas/C-X/anular", json={"motivo": malo}, headers={"Idempotency-Key": "k-anular-1"})
        assert r.status_code == 422, (malo, r.text)


def test_una_cuenta_inexistente_responde_404(clientes):
    r = clientes["cajera-a"].post("/cafeteria/cuentas/C-NO-EXISTE/anular", json={"motivo": "Cliente se fue sin consumir"},
                                  headers={"Idempotency-Key": "k-anular-2"})
    assert r.status_code == 404, r.text


def test_sin_sesion_responde_401():
    """Exige 401 exacto: con la base sustituida por un nulo, la sesión se rechaza antes de tocar nada (antes aceptaba 401 o 503)."""
    from fastapi.testclient import TestClient

    from servicio.aplicacion import crear_app
    from servicio.rutas import comun

    app = crear_app()
    app.dependency_overrides[comun.conexion] = lambda: None
    r = TestClient(app).post("/cafeteria/cuentas/C-X/anular", json={"motivo": "Cliente se fue"}, headers={"Idempotency-Key": "k-anular-3"})
    assert r.status_code == 401, r.text
