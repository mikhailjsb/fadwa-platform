"""POST /sesion: 6 claves malas desde otra IP no bloquean el ingreso correcto del titular (#389)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from servicio import seguridad
from servicio.cafeteria.tests.test_mesas_orden_y_tope import CLAVE, URL_SERVIDOR, clientes  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def test_seis_claves_malas_desde_otra_ip_no_dejan_fuera_al_titular(clientes):
    app = clientes["cajera-a"].app
    app.state.freno_logins = seguridad.FrenoDeLogins()
    atacante = TestClient(app, client=("198.51.100.7", 5000))
    titular = TestClient(app, client=("203.0.113.5", 6000))
    estados = [atacante.post("/sesion", json={"usuario": "cajera-a", "clave": f"mala-{i}"}).status_code for i in range(6)]
    assert estados[:5] == [401] * 5 and estados[5] == 429, estados          # la IP atacante queda frenada
    ok = titular.post("/sesion", json={"usuario": "cajera-a", "clave": CLAVE})
    assert ok.status_code == 200, ok.text                                    # el titular entra desde su IP


def test_la_misma_ip_que_falla_si_queda_frenada_aunque_ponga_la_clave_correcta(clientes):
    app = clientes["cajera-a"].app
    app.state.freno_logins = seguridad.FrenoDeLogins()
    atacante = TestClient(app, client=("198.51.100.8", 5001))
    for i in range(5):
        atacante.post("/sesion", json={"usuario": "cajera-a", "clave": f"mala-{i}"})
    assert atacante.post("/sesion", json={"usuario": "cajera-a", "clave": CLAVE}).status_code == 429
