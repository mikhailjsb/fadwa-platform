"""Integraciones seguras + outbox: SSRF, cifrado, HMAC, circuit breaker e idempotencia."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark_pg = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-FADWA-INTEG"
CLAVE = "clave-de-prueba-larga-2"
SECRETO_WH = "webhook-secret-getnet-prueba-xyz"


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


# ---------------------------------------------------------------------------
# Unitarios (sin PostgreSQL)
# ---------------------------------------------------------------------------

def test_ssrf_rechaza_esquemas_y_hosts_privados():
    from servicio.integraciones.cliente_seguro import UrlInsegura, validar_url_externa

    for mala in (
        "http://example.com/x",
        "file:///etc/passwd",
        "gopher://evil",
        "https://127.0.0.1/meta",
        "https://localhost/x",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.1/interno",
        "https://192.168.1.1/x",
        "https://172.16.5.5/x",
    ):
        with pytest.raises(UrlInsegura):
            validar_url_externa(mala, resolver_dns=False)

    ok = validar_url_externa("https://api.getnet.cl/v1/payments", proveedor="getnet", modo="sandbox", resolver_dns=False)
    assert ok.startswith("https://")


def test_ssrf_allowlist_produccion():
    from servicio.integraciones.cliente_seguro import UrlInsegura, validar_url_externa

    with pytest.raises(UrlInsegura):
        validar_url_externa(
            "https://evil.example.com/hook",
            proveedor="getnet", modo="produccion", resolver_dns=False,
        )
    assert validar_url_externa(
        "https://api.getnet.cl/v2",
        proveedor="getnet", modo="produccion", resolver_dns=False,
    )


def test_cifrado_roundtrip_y_sin_plano():
    os.environ["INTEGRACIONES_MASTER_KEY"] = "clave-maestra-integraciones-test-32b"
    from servicio.integraciones import cliente_seguro as seg
    # Forzar relectura de clave
    blob = seg.cifrar_credenciales({"api_key": "secreto-super-largo", "api_secret": "xyz999abc"})
    assert "secreto-super-largo" not in blob
    assert "xyz999abc" not in blob
    plano = seg.descifrar_credenciales(blob)
    assert plano["api_key"] == "secreto-super-largo"
    huella = seg.huella_credenciales({"api_key": "secreto-super-largo", "api_secret": "xyz999abc"})
    mascara = seg.enmascarar_huella(huella)
    assert mascara.startswith("****")
    assert "secreto" not in mascara


def test_circuit_breaker_abre_tras_5_fallos_y_falla_rapido():
    from servicio.integraciones import cliente_seguro as seg

    circ = {"circuito_estado": "cerrado", "fallos_consecutivos": 0}
    for _ in range(5):
        circ.update(seg.circuito_tras_fallo(circ["fallos_consecutivos"], circ["circuito_estado"]))
    assert circ["circuito_estado"] == "abierto"
    assert circ["fallos_consecutivos"] >= 5

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no debería llamar al proveedor con circuito abierto")

    with pytest.raises(seg.CircuitoAbierto):
        seg.solicitar_con_resiliencia(
            "GET", "https://api.getnet.cl/health",
            circuito=circ,
            transport=httpx.MockTransport(handler),
            max_reintentos=0,
        )


def test_hmac_valida_rechaza_forjada_expirada_y_replay_unitario(tmp_path=None):
    from servicio.integraciones import cliente_seguro as seg

    body = b'{"estado":"aprobado","referencia":"R1"}'
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    firma = hmac.new(SECRETO_WH.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()

    # Sin BD: solo valida firma/timestamp (nonce sin conexión no persiste).
    seg.verificar_webhook_hmac(
        body, firma=firma, timestamp=ts, secreto=SECRETO_WH,
        nonce=nonce, proveedor="getnet", conexion=None,
    )

    with pytest.raises(seg.FirmaWebhookInvalida):
        seg.verificar_webhook_hmac(
            body, firma="deadbeef", timestamp=ts, secreto=SECRETO_WH,
            nonce=uuid.uuid4().hex, proveedor="getnet", conexion=None,
        )

    with pytest.raises(seg.FirmaWebhookInvalida):
        seg.verificar_webhook_hmac(
            body, firma=firma, timestamp=str(int(time.time()) - 9999),
            secreto=SECRETO_WH, nonce=uuid.uuid4().hex, proveedor="getnet", conexion=None,
        )


# ---------------------------------------------------------------------------
# Integración con PostgreSQL
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def clientes():
    if not URL_SERVIDOR:
        pytest.skip("sin DATABASE_URL_TEST")

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno

    nombre = f"fadwa_integ_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')

    previo = {k: os.environ.get(k) for k in (
        "DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE",
        "EMPRESA_ES_SINTETICA", "INTEGRACIONES_MASTER_KEY", "GETNET_WEBHOOK_SECRET",
        "TAREAS_DE_FONDO", "PASARELAS_SECRETO_MAESTRO",
    )}
    os.environ.update(
        DATABASE_URL=_url(nombre),
        ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa Integraciones", EMPRESA_ES_SINTETICA="1",
        INTEGRACIONES_MASTER_KEY="clave-maestra-integraciones-test-32b",
        GETNET_WEBHOOK_SECRET=SECRETO_WH,
        TAREAS_DE_FONDO="0",
        PASARELAS_SECRETO_MAESTRO="secreto-maestro-pasarelas-test-32bxx",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "INSERT INTO empresas VALUES (%s, '76000009-7', 'Fadwa SpA') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                "(%s, 'A', 'CAFETERIA', 'Local A', true) ON CONFLICT DO NOTHING",
                (EMP,),
            )
            uid = seguridad.crear_usuario(c, EMP, "adm-int", "caja", CLAVE)
            c.execute(
                "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, NULL, 'administracion')",
                (uid, EMP),
            )

        cliente = TestClient(app)
        assert cliente.post("/sesion", json={"usuario": "adm-int", "clave": CLAVE}).status_code == 200
        # 2FA se marca tras abrir la sesión de prueba (igual que pasarelas).
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (uid,))
        yield {"app": app, "cliente": cliente, "url": _url(nombre)}
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def h():
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_migracion_0176_idempotente_y_reversible():
    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones

    nombre = f"fadwa_rev176_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as c:
            assert c.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_name = 'integraciones_outbox'"
            ).fetchone() == (1,)
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "0176_integraciones_seguras_y_outbox.sql").read_text(encoding="utf-8"))
            c.commit()
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0176_integraciones_seguras_y_outbox.sql").read_text(encoding="utf-8"))
            c.commit()
            assert c.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_name = 'integraciones_outbox'"
            ).fetchone() == (0,)
        assert "0176_integraciones_seguras_y_outbox" in aplicar_migraciones(_url(nombre))
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_config_cifra_y_get_nunca_expone_secretos(clientes):
    adm = clientes["cliente"]
    secreto = "super-secreto-getnet-nunca-en-claro"
    r = adm.put("/integraciones/config/getnet", json={
        "modo": "sandbox",
        "activo": True,
        "endpoint_url": "https://api.getnet.cl/v1/health",  # DNS no se resuelve en sandbox
        "credenciales": {
            "comercio_id": "COM-999",
            "api_key": "key-abcdef",
            "api_secret": secreto,
            "webhook_secret": SECRETO_WH,
        },
    })
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert secreto not in r.text
    assert "credenciales_cifradas" not in cuerpo
    assert cuerpo["tiene_credenciales"] is True
    assert cuerpo["credenciales_mascara"].startswith("****")

    est = adm.get("/integraciones/estado")
    assert est.status_code == 200
    assert secreto not in est.text
    getnet = next(c for c in est.json()["conectores"] if c["proveedor"] == "getnet")
    assert getnet["credenciales_mascara"].startswith("****")

    with psycopg.connect(clientes["url"]) as c:
        (blob,) = c.execute(
            "SELECT credenciales_cifradas FROM integraciones_config WHERE empresa_id = %s AND proveedor = 'getnet'",
            (EMP,),
        ).fetchone()
        assert blob and secreto not in blob


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_webhook_hmac_acepta_rechaza_expirado_y_replay(clientes):
    adm = clientes["cliente"]
    # Asegura secreto webhook configurado
    adm.put("/integraciones/config/getnet", json={
        "modo": "simulado", "activo": True,
        "credenciales": {"webhook_secret": SECRETO_WH, "api_key": "k-123456", "api_secret": "s-123456"},
    })

    body = json.dumps({"estado": "aprobado", "referencia": "PAY-1"}).encode()
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    firma = hmac.new(SECRETO_WH.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    headers = {
        "x-getnet-signature": firma,
        "x-getnet-timestamp": ts,
        "x-getnet-nonce": nonce,
        "x-empresa-id": EMP,
        "content-type": "application/json",
    }
    ok = adm.post("/integraciones/webhooks/getnet", content=body, headers=headers)
    assert ok.status_code == 200, ok.text

    forged = adm.post("/integraciones/webhooks/getnet", content=body, headers={
        **headers, "x-getnet-signature": "0" * 64, "x-getnet-nonce": uuid.uuid4().hex,
    })
    assert forged.status_code == 401

    expired = adm.post("/integraciones/webhooks/getnet", content=body, headers={
        **headers,
        "x-getnet-timestamp": str(int(time.time()) - 9999),
        "x-getnet-nonce": uuid.uuid4().hex,
        "x-getnet-signature": hmac.new(
            SECRETO_WH.encode(),
            f"{int(time.time()) - 9999}.".encode() + body,
            hashlib.sha256,
        ).hexdigest(),
    })
    assert expired.status_code == 401

    replay = adm.post("/integraciones/webhooks/getnet", content=body, headers=headers)
    assert replay.status_code == 409


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_outbox_idempotencia_backoff_deadletter_y_reintento(clientes):
    adm = clientes["cliente"]
    clave = f"boleta-{uuid.uuid4().hex}"
    payload = {
        "items": [
            {"nombre": "Café latte", "cantidad": 2, "precio_unitario_clp": 3500},
            {"nombre": "Medialuna", "cantidad": 1, "precio_unitario_clp": 1500},
        ],
        "referencia_venta": "V-1",
    }
    r1 = adm.post("/integraciones/sii/emitir-boleta", headers={"Idempotency-Key": clave}, json=payload)
    assert r1.status_code == 200, r1.text
    assert r1.json()["boleta"]["tipo_dte"] == 39
    assert r1.json()["boleta"]["rut_emisor"] == "76000009-7"
    assert r1.json()["outbox"]["duplicado"] is False
    oid = r1.json()["outbox"]["id"]

    r2 = adm.post("/integraciones/sii/emitir-boleta", headers={"Idempotency-Key": clave}, json=payload)
    assert r2.status_code == 200
    assert r2.json()["outbox"]["duplicado"] is True
    assert r2.json()["outbox"]["id"] == oid

    with psycopg.connect(clientes["url"]) as c:
        (n,) = c.execute(
            "SELECT count(*) FROM integraciones_outbox WHERE empresa_id = %s AND idempotency_key = %s",
            (EMP, clave),
        ).fetchone()
        assert n == 1

    # Procesar (simulado → completado)
    proc = adm.post("/integraciones/outbox/procesar", json={"limite": 50})
    assert proc.status_code == 200, proc.text
    assert proc.json()["completados"] >= 1

    # Dead-letter artificial + reintento manual
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE integraciones_outbox SET estado = 'fallo_permanente', intentos = max_intentos, "
            "ultimo_error = 'forzado' WHERE id = %s",
            (oid,),
        )
    retry = adm.post(f"/integraciones/outbox/{oid}/reintentar")
    assert retry.status_code == 200
    assert retry.json()["estado"] == "pendiente"

    lista = adm.get("/integraciones/outbox", params={"estado": "pendiente"})
    assert lista.status_code == 200
    assert "pagina" in lista.json()
    assert lista.json()["paginas"] >= 1


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_getnet_intent_y_nubox_encolan(clientes):
    adm = clientes["cliente"]
    r = adm.post("/integraciones/getnet/intent", headers=h(), json={
        "monto_clp": 12500, "referencia": "MESA-3", "descripcion": "Cuenta salón",
    })
    assert r.status_code == 200, r.text
    assert r.json()["payload"]["monto_clp"] == 12500

    n = adm.post("/integraciones/nubox/sincronizar-comprobante", headers=h(), json={
        "tipo": "venta", "monto_clp": 12500, "glosa": "Venta día",
    })
    assert n.status_code == 200, n.text
    assert n.json()["comprobante"]["tipo"] == "venta"


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_publico_eventos_cache_control_y_json(clientes):
    # Cliente sin sesión (público)
    pub = TestClient(clientes["app"])
    r = pub.get("/publico/eventos")
    assert r.status_code == 200, r.text
    assert r.headers.get("cache-control", "").startswith("public")
    assert "max-age=120" in r.headers.get("cache-control", "")
    assert "etag" in {k.lower() for k in r.headers.keys()}
    cuerpo = r.json()
    assert "eventos" in cuerpo
    assert isinstance(cuerpo["eventos"], list)


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_config_rechaza_url_ssrf(clientes):
    adm = clientes["cliente"]
    r = adm.put("/integraciones/config/nubox", json={
        "modo": "sandbox",
        "endpoint_url": "https://127.0.0.1/admin",
        "activo": False,
    })
    assert r.status_code == 400


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST")
def test_probar_conexion_simulado(clientes):
    adm = clientes["cliente"]
    r = adm.post("/integraciones/probar/eventos_web")
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True
