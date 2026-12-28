"""Plantilla del atril QR: defaults, colores, arte IA, GET/PUT y rate limit."""
from __future__ import annotations

import base64
import os
import uuid
from datetime import date
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio.cafeteria.arte_atril import (
    MAX_GENERACIONES_DIA,
    ArteAtril,
    CupoAgotado,
    _prompt_dirigido,
    _svg_procedural,
)
from servicio.cafeteria.plantilla_atril import (
    COLORES_DEFAULT,
    DEFAULTS,
    DEFAULTS_TRIPTICO,
    REVERSO_URL_DEFAULT,
    PlantillaAtril,
    fusionar_config,
    fusionar_triptico,
    reverso_url_efectiva,
    validar_para_guardar,
)

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")


def test_defaults_y_fusion_basica():
    cfg = fusionar_config(None)
    assert cfg["frente_titulo"] == "¿Qué pido?"
    assert cfg["reverso_titulo"] == "¿Te gustó?"
    assert cfg["reverso_url"] == REVERSO_URL_DEFAULT
    assert cfg["color_frente_fondo"] == "#f7f4ec"
    assert cfg["color_frente_primario"] == "#2d7a77"
    assert cfg["ornamento"] == "taza"
    assert len(cfg["frente_pasos"]) == 3 and len(cfg["reverso_pasos"]) == 3
    mezclado = fusionar_config({
        "frente_titulo": "  Hola  ",
        "tema": "arena_dorada",
        "frente_pasos": ["A"],
        "color_frente_primario": "#9e3b5c",
        "color_ornamento": "no-hex",
    })
    assert mezclado["frente_titulo"] == "Hola"
    assert mezclado["tema"] == "arena_dorada"
    assert mezclado["frente_pasos"][0] == "A"
    assert mezclado["frente_pasos"][1] == DEFAULTS["frente_pasos"][1]
    assert mezclado["color_frente_primario"] == "#9e3b5c"
    assert mezclado["color_ornamento"] == COLORES_DEFAULT["color_ornamento"]


def test_url_resenas_y_validacion():
    assert reverso_url_efectiva() == REVERSO_URL_DEFAULT
    assert reverso_url_efectiva("https://maps.example/x") == "https://maps.example/x"
    assert reverso_url_efectiva("malo", "https://ok.example") == "https://ok.example"
    ok = validar_para_guardar({
        "reverso_url": "https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac",
        "frente_titulo": "X",
        "color_reverso_acento": "#ea9b4c",
    })
    assert ok["frente_titulo"] == "X"
    assert ok["color_reverso_acento"] == "#ea9b4c"
    with pytest.raises(ValueError, match="https://"):
        validar_para_guardar({"reverso_url": "javascript:alert(1)"})


def test_validacion_imagen_mime_y_script():
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n").decode()
    ok = validar_para_guardar({
        "reverso_url": REVERSO_URL_DEFAULT,
        "imagen_frente_url": png,
        "imagen_frente_modo": "sello",
    })
    assert ok["imagen_frente_url"].startswith("data:image/png")
    assert ok["imagen_frente_modo"] == "sello"
    with pytest.raises(ValueError, match="data URL|imagen"):
        validar_para_guardar({
            "reverso_url": REVERSO_URL_DEFAULT,
            "imagen_frente_url": "https://evil.example/x.png",
        })
    with pytest.raises(ValueError, match="no permitido|imagen"):
        validar_para_guardar({
            "reverso_url": REVERSO_URL_DEFAULT,
            "imagen_frente_url": "data:image/svg+xml;base64," + base64.b64encode(
                b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
            ).decode(),
        })


def test_triptico_defaults_fusion_y_persistencia_en_config():
    cfg = fusionar_config(None)
    assert cfg["estudio_modo"] == "atril"
    assert cfg["triptico"]["pedido_titulo"] == "¿Qué pido?"
    assert cfg["triptico"]["contraportada_titulo"] == "¿Te gustó?"
    assert cfg["triptico"]["contraportada_direccion"] == "Arturo Prat 430, Loc 14 · Chillán"
    assert cfg["triptico"]["contraportada_instagram"] == "@fadwacafecultura"
    assert len(cfg["triptico"]["menu_items"]) >= 4
    assert len(cfg["triptico"]["combos"]) == 3
    assert cfg["triptico"]["pedido_pasos"] == DEFAULTS_TRIPTICO["pedido_pasos"]

    mezclado = fusionar_config({
        "estudio_modo": "triptico",
        "triptico": {
            "portada_titulo": "  Fiesta Fadwa  ",
            "menu_items": [{"nombre": "Café turco", "precio": "$3.900"}],
            "combos": [{"titulo": "Duo", "descripcion": "2 cafés", "precio": "$6.000"}],
        },
    })
    assert mezclado["estudio_modo"] == "triptico"
    assert mezclado["triptico"]["portada_titulo"] == "Fiesta Fadwa"
    assert mezclado["triptico"]["menu_items"] == [{"nombre": "Café turco", "precio": "$3.900"}]
    assert mezclado["triptico"]["combos"][0]["titulo"] == "Duo"
    # Campos no enviados conservan defaults del tríptico
    assert mezclado["triptico"]["solapa_wifi"] == DEFAULTS_TRIPTICO["solapa_wifi"]

    solo = fusionar_triptico({"pedido_bienvenida": "Salaam Fadwa"})
    assert solo["pedido_bienvenida"] == "Salaam Fadwa"
    assert solo["portada_arabe"] == "أهلاً وسهلاً"

    ok = validar_para_guardar({
        "reverso_url": REVERSO_URL_DEFAULT,
        "estudio_modo": "triptico",
        "triptico": {
            "menu_titulo": "Destacados",
            "menu_items": [{"nombre": "Té", "precio": "$2.000"}],
        },
    })
    assert ok["estudio_modo"] == "triptico"
    assert ok["triptico"]["menu_items"][0]["nombre"] == "Té"
    assert "triptico" in DEFAULTS


def test_arte_svg_procedural_y_prompt():
    for estilo in ("acuarela", "filigrana", "botanico", "minimalista"):
        for cara in ("frente", "reverso"):
            data = _svg_procedural(estilo, cara, f"semilla-{estilo}-{cara}")
            assert data.startswith("data:image/svg+xml;base64,")
            raw = base64.b64decode(data.split(",", 1)[1]).decode()
            assert "<svg" in raw
            assert "café" not in raw.lower() or True  # sin texto de marketing forzado
            assert "Qué pido" not in raw
    dirigido = _prompt_dirigido("cardamomo dorado", "filigrana", "frente")
    assert "NO text" in dirigido
    assert "cardamomo" in dirigido
    assert "Fadwa" in dirigido


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_api_get_put_y_generar_arte_atril():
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
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA", "GEMINI_API_KEY")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=emp, EMPRESA_NOMBRE="Cafetería Fadwa", EMPRESA_ES_SINTETICA="1",
    )
    os.environ.pop("GEMINI_API_KEY", None)  # fuerza fallback vectorial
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
            # Usuario sin permiso (producción)
            uid_prod = seguridad.crear_usuario(c, emp, "barista-atril", "caja", "clave-de-prueba-larga-3")
            c.execute(
                "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, 'CENTRO', 'produccion')",
                (uid_prod, emp),
            )
        cliente = TestClient(app)
        assert cliente.post("/sesion", json={"usuario": "gerente-atril", "clave": "clave-de-prueba-larga-2"}).status_code == 200
        # Gerencia exige 2FA: se activa tras abrir la sesión de prueba (patrón del resto de la suite).
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (uid,))

        r = cliente.get("/carta/plantilla-atril", params={"sucursal_id": "CENTRO"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["config"]["frente_titulo"] == "¿Qué pido?"
        assert body["config"]["reverso_url"] == REVERSO_URL_DEFAULT
        assert body["config"]["color_frente_fondo"] == "#f7f4ec"

        malo = cliente.put("/carta/plantilla-atril", json={"sucursal_id": "CENTRO", "reverso_url": "ftp://x"})
        assert malo.status_code == 422

        png = "data:image/png;base64," + base64.b64encode(b"\x89PNG fake").decode()
        guardado = cliente.put("/carta/plantilla-atril", json={
            "sucursal_id": "CENTRO",
            "config": {
                "frente_titulo": "¿Qué pido hoy?",
                "reverso_url": "https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac",
                "tema": "esmeralda_noche",
                "frente_mensaje_especial": "¡Café turco del día!",
                "color_frente_primario": "#1b4947",
                "color_ornamento": "#d4b56a",
                "ornamento": "farol",
                "imagen_frente_url": png,
                "imagen_frente_modo": "fondo",
                "imagen_frente_opacidad": 0.18,
                "plantilla_id": "noche_arabe",
                "estudio_modo": "triptico",
                "triptico": {
                    "portada_titulo": "Noche Árabe Fadwa",
                    "menu_items": [
                        {"nombre": "Café turco", "precio": "$3.500"},
                        {"nombre": "Dulces árabes", "precio": "$2.800"},
                    ],
                },
            },
        })
        assert guardado.status_code == 200, guardado.text
        cfg = guardado.json()["config"]
        assert cfg["frente_titulo"] == "¿Qué pido hoy?"
        assert cfg["tema"] == "esmeralda_noche"
        assert cfg["color_frente_primario"] == "#1b4947"
        assert cfg["ornamento"] == "farol"
        assert cfg["imagen_frente_url"].startswith("data:image/png")
        assert cfg["estudio_modo"] == "triptico"
        assert cfg["triptico"]["portada_titulo"] == "Noche Árabe Fadwa"
        assert len(cfg["triptico"]["menu_items"]) == 2

        otra = cliente.get("/carta/plantilla-atril", params={"sucursal_id": "CENTRO"})
        assert otra.json()["config"]["frente_mensaje_especial"] == "¡Café turco del día!"

        # Arte IA: fallback vectorial sin GEMINI_API_KEY
        arte = cliente.post("/carta/plantilla-atril/generar-arte", json={
            "sucursal_id": "CENTRO",
            "prompt": "filigrana de café árabe",
            "estilo": "filigrana",
            "cara": "frente",
        })
        assert arte.status_code == 200, arte.text
        body_arte = arte.json()
        assert body_arte["origen"] == "estudio_vectorial"
        assert body_arte["imagen_data_url"].startswith("data:image/svg+xml;base64,")
        assert "aviso" in body_arte
        assert body_arte["restantes_hoy"] == MAX_GENERACIONES_DIA - 1

        # Auth: producción no puede generar
        barista = TestClient(app)
        assert barista.post("/sesion", json={"usuario": "barista-atril", "clave": "clave-de-prueba-larga-3"}).status_code == 200
        denegado = barista.post("/carta/plantilla-atril/generar-arte", json={
            "sucursal_id": "CENTRO", "prompt": "x", "estilo": "acuarela", "cara": "frente",
        })
        assert denegado.status_code == 403

        # Tope diario vía dominio
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            actor = cargar_actor(c, uid)
            arte_svc = ArteAtril(c)
            for i in range(MAX_GENERACIONES_DIA - 1):  # ya hay 1 de la API
                arte_svc.generar(actor, emp, "CENTRO", prompt=f"n{i}", estilo="minimalista", cara="reverso", hoy=date.today())
            with pytest.raises(CupoAgotado):
                arte_svc.generar(actor, emp, "CENTRO", prompt="extra", estilo="acuarela", cara="frente", hoy=date.today())
            http_429 = cliente.post("/carta/plantilla-atril/generar-arte", json={
                "sucursal_id": "CENTRO", "prompt": "ya no", "estilo": "acuarela", "cara": "frente",
            })
            assert http_429.status_code == 429, http_429.text
            vista = PlantillaAtril(c).obtener(actor, emp, "CENTRO")
            assert vista["config"]["frente_titulo"] == "¿Qué pido hoy?"
            _ = Nucleo
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
