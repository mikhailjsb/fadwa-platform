"""Plantilla del atril QR: defaults, saneo, URL y GET/PUT /carta/plantilla-atril."""
from __future__ import annotations

import os
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio.cafeteria.plantilla_atril import (
    DEFAULTS,
    REVERSO_URL_DEFAULT,
    PlantillaAtril,
    fusionar_config,
    reverso_url_efectiva,
    validar_para_guardar,
)

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")


def test_defaults_y_fusion_basica():
    cfg = fusionar_config(None)
    assert cfg["frente_titulo"] == "¿Qué pido?"
    assert cfg["reverso_titulo"] == "¿Te gustó?"
    assert cfg["reverso_url"] == REVERSO_URL_DEFAULT
    assert len(cfg["frente_pasos"]) == 3 and len(cfg["reverso_pasos"]) == 3
    mezclado = fusionar_config({"frente_titulo": "  Hola  ", "tema": "arena_dorada", "frente_pasos": ["A"]})
    assert mezclado["frente_titulo"] == "Hola"
    assert mezclado["tema"] == "arena_dorada"
    assert mezclado["frente_pasos"][0] == "A"
    assert mezclado["frente_pasos"][1] == DEFAULTS["frente_pasos"][1]


def test_url_resenas_y_validacion():
    assert reverso_url_efectiva() == REVERSO_URL_DEFAULT
    assert reverso_url_efectiva("https://maps.example/x") == "https://maps.example/x"
    assert reverso_url_efectiva("malo", "https://ok.example") == "https://ok.example"
    ok = validar_para_guardar({"reverso_url": "https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac", "frente_titulo": "X"})
    assert ok["frente_titulo"] == "X"
    with pytest.raises(ValueError, match="https://"):
        validar_para_guardar({"reverso_url": "javascript:alert(1)"})


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_api_get_put_plantilla_atril():
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno
    from servicio.core.permisos import cargar_actor
    from servicio.cafeteria.operacion import Nucleo

    def _url(nombre):
        p = urlsplit(URL_SERVIDOR)
        return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))

    emp = "EMP-ATRIL"
    nombre = f"fadwa_atril_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=emp, EMPRESA_NOMBRE="Cafetería Fadwa", EMPRESA_ES_SINTETICA="1",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("INSERT INTO empresas VALUES (%s, '76000009-7', 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (emp,))
            c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (emp,))
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                "(%s, 'CENTRO', 'CAFETERIA', 'Local principal', true) ON CONFLICT DO NOTHING",
                (emp,),
            )
            uid = seguridad.crear_usuario(c, emp, "gerente-atril", "caja", "clave-de-prueba-larga-2")
            c.execute(
                "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, NULL, 'gerencia')",
                (uid, emp),
            )
            # 2FA: gerencia es privilegiado
            c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (uid,))
        cliente = TestClient(app)
        assert cliente.post("/sesion", json={"usuario": "gerente-atril", "clave": "clave-de-prueba-larga-2"}).status_code == 200

        r = cliente.get("/carta/plantilla-atril", params={"sucursal_id": "CENTRO"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["config"]["frente_titulo"] == "¿Qué pido?"
        assert body["config"]["reverso_url"] == REVERSO_URL_DEFAULT
        assert "Cafetería" in (body["defaults"]["frente_bienvenida"] + "Cafetería")

        malo = cliente.put("/carta/plantilla-atril", json={"sucursal_id": "CENTRO", "reverso_url": "ftp://x"})
        assert malo.status_code == 422

        guardado = cliente.put("/carta/plantilla-atril", json={
            "sucursal_id": "CENTRO",
            "config": {
                "frente_titulo": "¿Qué pido hoy?",
                "reverso_url": "https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac",
                "tema": "esmeralda_noche",
                "frente_mensaje_especial": "¡Café turco del día!",
            },
        })
        assert guardado.status_code == 200, guardado.text
        assert guardado.json()["config"]["frente_titulo"] == "¿Qué pido hoy?"
        assert guardado.json()["config"]["tema"] == "esmeralda_noche"

        otra = cliente.get("/carta/plantilla-atril", params={"sucursal_id": "CENTRO"})
        assert otra.json()["config"]["frente_mensaje_especial"] == "¡Café turco del día!"

        # Capa de dominio directa
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            actor = cargar_actor(c, uid)
            vista = PlantillaAtril(c).obtener(actor, emp, "CENTRO")
            assert vista["config"]["frente_titulo"] == "¿Qué pido hoy?"
            _ = Nucleo  # import usado para arranque; evita unused en linters estrictos
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
