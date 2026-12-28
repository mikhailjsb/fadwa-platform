"""Códigos de respaldo TOTP, estado 2FA y cambio de clave self-service."""
from __future__ import annotations

import os
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from fastapi.testclient import TestClient

from servicio import seguridad, totp
from servicio.aplicacion import crear_app
from servicio.configuracion import cargar_desde_entorno

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-TOTP-RESP"
CLAVE = "clave-de-prueba-larga-1"
CLAVE_NUEVA = "clave-nueva-segura-99"


def _url(nombre: str) -> str:
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture
def cliente_totp():
    nombre = f"fadwa_totp_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    prev = {k: os.environ.get(k) for k in (
        "DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE",
        "EMPRESA_ES_SINTETICA", "TAREAS_DE_FONDO",
    )}
    os.environ.update(
        DATABASE_URL=_url(nombre),
        ADMIN_USUARIO="admin_totp",
        ADMIN_CLAVE=CLAVE,
        EMPRESA_ID=EMP,
        EMPRESA_NOMBRE="Totp",
        EMPRESA_ES_SINTETICA="1",
        TAREAS_DE_FONDO="0",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        client = TestClient(app)
        client.get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            uid = c.execute("SELECT id FROM usuarios WHERE nombre = 'admin_totp'").fetchone()[0]
        yield {"client": client, "url": _url(nombre), "uid": uid}
    finally:
        for k, v in prev.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def _activar_2fa(client: TestClient, url: str, uid: str) -> list[str]:
    assert client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE}).status_code == 200
    alta = client.post("/cuenta/2fa")
    assert alta.status_code == 200, alta.text
    secreto = alta.json()["secreto"]
    codigo = totp.codigo(secreto)
    act = client.post("/cuenta/2fa/activar", json={"codigo": codigo})
    assert act.status_code == 200, act.text
    codigos = act.json()["codigos_respaldo"]
    assert len(codigos) == 8
    assert all(totp.parece_codigo_respaldo(c) for c in codigos)
    with psycopg.connect(url, autocommit=True) as c:
        assert seguridad.contar_codigos_respaldo_restantes(c, uid) == 8
    return codigos


def test_activar_emite_codigos_y_estado_refleja_restantes(cliente_totp):
    c = cliente_totp["client"]
    _activar_2fa(c, cliente_totp["url"], cliente_totp["uid"])
    est = c.get("/cuenta/2fa/estado")
    assert est.status_code == 200
    body = est.json()
    assert body == {
        "activo": True,
        "obligatorio": True,
        "codigos_respaldo_restantes": 8,
    }


def test_login_acepta_codigo_respaldo_una_sola_vez(cliente_totp):
    client = cliente_totp["client"]
    codigos = _activar_2fa(client, cliente_totp["url"], cliente_totp["uid"])
    client.delete("/sesion")
    codigo = codigos[0]
    r1 = client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE, "totp": codigo})
    assert r1.status_code == 200, r1.text
    client.delete("/sesion")
    r2 = client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE, "totp": codigo})
    assert r2.status_code == 401
    est = client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE})
    assert est.status_code == 401 and est.json()["detail"] == "codigo_totp_requerido"
    # Completar con otro código de respaldo
    r3 = client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE, "totp": codigos[1]})
    assert r3.status_code == 200
    restante = client.get("/cuenta/2fa/estado").json()["codigos_respaldo_restantes"]
    assert restante == 6


def test_rotar_codigos_respaldo_exige_clave(cliente_totp):
    client = cliente_totp["client"]
    _activar_2fa(client, cliente_totp["url"], cliente_totp["uid"])
    malo = client.post("/cuenta/2fa/codigos-respaldo", json={"clave": "no-es-la-clave"})
    assert malo.status_code == 401
    ok = client.post("/cuenta/2fa/codigos-respaldo", json={"clave": CLAVE})
    assert ok.status_code == 200
    assert len(ok.json()["codigos_respaldo"]) == 8
    assert client.get("/cuenta/2fa/estado").json()["codigos_respaldo_restantes"] == 8


def test_cambiar_clave_propia_revoca_otras_sesiones(cliente_totp):
    client = cliente_totp["client"]
    assert client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE}).status_code == 200
    otra = TestClient(crear_app(configuracion=cargar_desde_entorno()))
    assert otra.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE}).status_code == 200
    assert otra.get("/sesion").status_code == 200
    r = client.post("/cuenta/clave", json={"clave_actual": CLAVE, "clave_nueva": CLAVE_NUEVA})
    assert r.status_code == 200, r.text
    assert r.json()["sesiones_revocadas"] >= 1
    assert client.get("/sesion").status_code == 200  # sesión actual conservada
    assert otra.get("/sesion").status_code in (401, 403)
    assert client.delete("/sesion").status_code == 200
    assert client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE}).status_code == 401
    assert client.post("/sesion", json={"usuario": "admin_totp", "clave": CLAVE_NUEVA}).status_code == 200
