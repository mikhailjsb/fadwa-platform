"""OCR de documentos en Bodega: Gemini mock, matching, límites y confirmación atómica."""
from __future__ import annotations

import io
import os
import uuid
from decimal import Decimal
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from PIL import Image

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-FADWA-OCR"
CLAVE = "clave-de-prueba-larga-2"
SUC = "A"


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(240, 240, 240)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def clientes():
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno

    nombre = f"fadwa_ocr_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE",
              "EMPRESA_ES_SINTETICA", "GEMINI_API_KEY")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa OCR", EMPRESA_ES_SINTETICA="1",
        GEMINI_API_KEY="test-key-fake",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("INSERT INTO empresas VALUES (%s, '76000009-7', 'Fadwa OCR') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (EMP,))
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                "(%s, 'A', 'CAFETERIA', 'Local A', true) ON CONFLICT DO NOTHING", (EMP,),
            )
            c.execute(
                "INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES "
                "(%s, 'leche', 'Leche entera', 'ml', 1), (%s, 'cafe', 'Café grano', 'g', 30)",
                (EMP, EMP),
            )
            ids = {}
            for usuario, sucursal, rol in (
                ("bodega-a", "A", "bodega"),
                ("administra", None, "administracion"),
                ("cajera", "A", "caja"),
            ):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute(
                    "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                    (ids[usuario], EMP, sucursal, rol),
                )
        sesiones = {"url": _url(nombre), "ids": ids, "app": app}
        for usuario in ids:
            cliente = TestClient(app)
            r = cliente.post("/sesion", json={"usuario": usuario, "clave": CLAVE})
            assert r.status_code == 200, r.text
            sesiones[usuario] = cliente
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "UPDATE usuarios SET totp_activado = true WHERE id = ANY(%s)",
                ([ids["administra"]],),
            )
        yield sesiones
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def _mock_gemini(_contenido, _mime):
    return {
        "tipo_documento": "factura",
        "proveedor": {"nombre": "Lácteos del Sur", "rut": "76.543.210-3", "telefono": "912345678"},
        "documento": {"folio": "1234", "fecha": "2026-12-20", "neto": 10000, "iva": 1900, "total": 11900},
        "items": [
            {"descripcion_doc": "Leche entera 1L", "cantidad": 12, "unidad": "u", "precio_unitario": 900, "subtotal": 10800},
            {"descripcion_doc": "Cafe molido especial", "cantidad": 2, "unidad": "kg", "precio_unitario": 5000, "subtotal": 10000},
        ],
    }


def test_reconocer_documento_mock_y_matching(clientes, monkeypatch):
    from servicio.cafeteria import ocr_documentos_bodega as ocr

    monkeypatch.setattr(ocr, "_llamar_gemini", _mock_gemini)
    adm = clientes["administra"]
    r = adm.post(
        "/bodega/reconocer-documento",
        files={"archivo": ("factura.png", _png_bytes(), "image/png")},
        data={"sucursal_id": SUC},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tipo_documento"] == "factura"
    assert body["proveedor"]["nombre"] == "Lácteos del Sur"
    assert len(body["items"]) == 2
    leche = body["items"][0]
    assert leche["insumo_sugerido_id"] == "leche"
    assert leche["confianza"] > 0.5
    cafe = body["items"][1]
    assert cafe["insumo_sugerido_id"] == "cafe"


def test_reconocer_rechaza_mime_y_sin_clave(clientes, monkeypatch):
    from servicio.cafeteria import ocr_documentos_bodega as ocr

    adm = clientes["administra"]
    malo = adm.post(
        "/bodega/reconocer-documento",
        files={"archivo": ("x.txt", b"hola mundo", "text/plain")},
        data={"sucursal_id": SUC},
    )
    assert malo.status_code == 400

    enorme = adm.post(
        "/bodega/reconocer-documento",
        files={"archivo": ("x.png", b"\x89PNG\r\n\x1a\n" + b"0" * (8 * 1024 * 1024), "image/png")},
        data={"sucursal_id": SUC},
    )
    assert enorme.status_code == 400

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    # Sin monkeypatch: _llamar_gemini lee el entorno y responde 503 limpio.
    r = adm.post(
        "/bodega/reconocer-documento",
        files={"archivo": ("factura.png", _png_bytes(), "image/png")},
        data={"sucursal_id": SUC},
    )
    assert r.status_code == 503
    assert "GEMINI_API_KEY" in r.json()["detail"]


def test_limite_diario_429(clientes, monkeypatch):
    from servicio.cafeteria import ocr_documentos_bodega as ocr

    monkeypatch.setattr(ocr, "_llamar_gemini", _mock_gemini)
    llamadas = {"n": 0}

    def cupo(*_a, **_k):
        llamadas["n"] += 1
        if llamadas["n"] > 2:
            raise ocr.OcrBodegaError("límite diario de reconocimiento de documentos alcanzado", status=429)

    monkeypatch.setattr(ocr, "_exigir_cupo", cupo)
    adm = clientes["administra"]
    for _ in range(2):
        r = adm.post(
            "/bodega/reconocer-documento",
            files={"archivo": ("f.png", _png_bytes(), "image/png")},
            data={"sucursal_id": SUC},
        )
        assert r.status_code == 200, r.text
    r3 = adm.post(
        "/bodega/reconocer-documento",
        files={"archivo": ("f.png", _png_bytes(), "image/png")},
        data={"sucursal_id": SUC},
    )
    assert r3.status_code == 429
    assert "límite diario" in r3.json()["detail"]


def test_confirmar_documento_stock_y_precio(clientes):
    adm = clientes["administra"]
    cuerpo = {
        "sucursal_id": SUC,
        "tipo_documento": "factura",
        "proveedor": {"nombre": "Lácteos del Sur", "rut": "76.543.210-3", "telefono": ""},
        "documento": {"folio": "999", "fecha": "2026-12-21", "neto": 1000, "iva": 190, "total": 1190},
        "items": [
            {
                "insumo_id": "leche",
                "insumo_nombre": "Leche entera",
                "cantidad": 50,
                "unidad": "ml",
                "precio_unitario": 2,
                "incluir": True,
            },
        ],
    }
    r = adm.post("/bodega/confirmar-documento", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True and r.json()["lineas"] == 1
    ex = adm.get(f"/cafeteria/abastecimiento/{SUC}/existencias").json()
    saldos = {e["insumo_id"]: float(e["saldo"]) for e in ex}
    assert saldos["leche"] >= 50
    with psycopg.connect(clientes["url"]) as c:
        prv = c.execute(
            "SELECT id FROM proveedores WHERE empresa_id = %s AND rut = %s",
            (EMP, "76.543.210-3"),
        ).fetchone()
        assert prv
        precio = c.execute(
            "SELECT costo_unitario_clp FROM precios_compra WHERE empresa_id = %s AND insumo_id = 'leche' "
            "AND proveedor_id = %s ORDER BY id DESC LIMIT 1",
            (EMP, prv[0]),
        ).fetchone()
        assert precio and precio[0] == Decimal(2)
        assert c.execute(
            "SELECT count(*) FROM auditoria_operaciones WHERE accion = 'confirmar_documento_bodega'",
        ).fetchone()[0] >= 1


def test_caja_no_puede_reconocer(clientes, monkeypatch):
    from servicio.cafeteria import ocr_documentos_bodega as ocr

    monkeypatch.setattr(ocr, "_llamar_gemini", _mock_gemini)
    r = clientes["cajera"].post(
        "/bodega/reconocer-documento",
        files={"archivo": ("f.png", _png_bytes(), "image/png")},
        data={"sucursal_id": SUC},
    )
    assert r.status_code == 403
