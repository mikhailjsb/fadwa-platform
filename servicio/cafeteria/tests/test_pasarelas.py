"""Pasarelas de pago (#222): migración, enmascarado de secretos, roles y prueba de configuración."""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [pytest.mark.postgres,
              pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

EMP = "EMP-FADWA-PASARELAS"
CLAVE = "clave-de-prueba-larga-2"
BASE = "/cafeteria/pasarelas"


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture(scope="module")
def clientes():
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno

    nombre = f"fadwa_pasarelas_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    previo = {k: os.environ.get(k) for k in (
        "DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE",
        "EMPRESA_ES_SINTETICA", "PASARELAS_SECRETO_MAESTRO", "TAREAS_DE_FONDO",
    )}
    os.environ.update(
        DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa Pasarelas", EMPRESA_ES_SINTETICA="1",
        PASARELAS_SECRETO_MAESTRO="secreto-maestro-de-prueba-pasarelas-32b",
        TAREAS_DE_FONDO="0",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("INSERT INTO empresas VALUES (%s, '76000009-7', 'Herencia SpA') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                      "(%s, 'A', 'CAFETERIA', 'Local A', true) ON CONFLICT DO NOTHING", (EMP,))
            ids = {}
            for usuario, sucursal, rol in (
                ("adm-a", None, "administracion"),  # ámbito de empresa: configura pasarelas
                ("caja-a", "A", "caja"),
                ("ger", None, "gerencia"),
            ):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute("INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                          (ids[usuario], EMP, sucursal, rol))
        sesiones = {"url": _url(nombre), "ids": ids}
        for usuario in ("adm-a", "caja-a", "ger"):
            cliente = TestClient(app)
            assert cliente.post("/sesion", json={"usuario": usuario, "clave": CLAVE}).status_code == 200, usuario
            sesiones[usuario] = cliente
        # Administración/gerencia exigen 2FA: se activa tras abrir la sesión de prueba.
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("UPDATE usuarios SET totp_activado = true WHERE id = ANY(%s)", ([ids["adm-a"], ids["ger"]],))
        yield sesiones
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def h():
    return {"Idempotency-Key": uuid.uuid4().hex}


def test_migracion_0149_idempotente_y_reversible():
    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones
    nombre = f"fadwa_rev49_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as c:
            assert c.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_name = 'pasarelas_pago'"
            ).fetchone() == (1,)
            # Reaplicar el SQL no rompe (idempotente a nivel DDL IF NOT EXISTS).
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "0149_pasarelas_y_barrera_pago.sql").read_text(encoding="utf-8"))
            c.commit()
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0149_pasarelas_y_barrera_pago.sql").read_text(encoding="utf-8"))
            c.commit()
            assert c.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_name = 'pasarelas_pago'"
            ).fetchone() == (0,)
        assert aplicar_migraciones(_url(nombre)) == ["0149_pasarelas_y_barrera_pago"]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_get_nunca_devuelve_secretos_en_texto_plano(clientes):
    adm = clientes["adm-a"]
    secreto = "super-secreto-getnet-xyz999"
    r = adm.post(f"{BASE}/getnet", headers=h(), json={
        "activa": True,
        "entorno": "sandbox",
        "credenciales": {
            "comercio_id": "COM-123456",
            "api_key": "key-abcdef-1234",
            "api_secret": secreto,
        },
    })
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    texto = r.text
    assert secreto not in texto
    assert "super-secreto" not in texto
    getnet = next(p for p in cuerpo["pasarelas"] if p["proveedor"] == "getnet")
    assert getnet["tiene_credenciales"] is True
    assert getnet["secret_enmascarado"].endswith("9999") or getnet["secret_enmascarado"].endswith(secreto[-4:])
    assert getnet["api_key_enmascarada"].startswith("••••")
    assert "secreto_cifrado" not in getnet
    assert "api_secret" not in getnet
    # GET listado tampoco filtra el secreto.
    lista = adm.get(BASE)
    assert lista.status_code == 200
    assert secreto not in lista.text
    # Caja no configura ni lista.
    assert clientes["caja-a"].get(BASE).status_code == 403
    assert clientes["caja-a"].post(f"{BASE}/getnet", headers=h(), json={"activa": True}).status_code == 403


def test_probar_conexion_y_politica(clientes):
    adm = clientes["adm-a"]
    assert adm.post(f"{BASE}/politica", headers=h(), json={"pago_online_obligatorio": True}).status_code == 200
    prueba = adm.post(f"{BASE}/getnet/probar")
    assert prueba.status_code == 200
    assert "api_secret" not in prueba.text
    assert "secreto_cifrado" not in prueba.text
    assert prueba.json()["ok"] is True
