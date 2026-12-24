"""Lectura de documentos para bodega: XML DTE, TED+visión mock, fallback sin visión y conteo."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from servicio import vision
from servicio.cafeteria import lectura_documentos as lectura

FACTURA_XML = (Path(__file__).resolve().parents[2] / "tests" / "datos" / "factura_33_sintetica.xml").read_bytes()


def test_leer_xml_dte_sin_ia_y_mapea_insumos_y_proveedor():
    proveedores = [
        {"proveedor_id": "dist", "rut": "76.123.456-0", "razon_social": "DISTRIBUIDORA SINTÉTICA DE BEBIDAS SPA"},
        {"proveedor_id": "otro", "rut": "76.999.999-9", "razon_social": "Otro SpA"},
    ]
    insumos = [
        {"insumo_id": "agua-500", "nombre": "Agua mineral sin gas 500 ml", "unidad": "u", "codigo": "agua-500"},
        {"insumo_id": "cola", "nombre": "Bebida cola lata 350 ml", "unidad": "u", "codigo": "cola"},
        {"insumo_id": "papas", "nombre": "Papas fritas corte americano 45 g", "unidad": "u", "codigo": "papas"},
    ]
    r = lectura.leer_documento(FACTURA_XML, "application/xml", "factura.xml", proveedores, insumos)
    assert r["origen"] == "xml"
    assert r["vision_usada"] is False
    assert r["documento"]["folio"] == "1001"
    assert r["documento"]["emisor_rut"] == "76123456-0"
    assert r["proveedor"]["proveedor_id"] == "dist"
    assert r["proveedor"]["confianza"] == "alta"
    assert len(r["lineas"]) == 3
    assert r["lineas"][0]["insumo_id"] == "agua-500"
    assert r["lineas"][0]["confianza"] == "alta"
    assert r["lineas"][0]["cantidad"] == 24
    assert r["lineas"][0]["precio_unitario_clp"] == 650
    assert r["lineas"][0]["precio_calculado"] is False
    assert r["lineas"][1]["insumo_id"] == "cola"


def test_mapear_insumo_fuzzy_y_baja_confianza_sin_sugerencia():
    catalogo = [
        {"insumo_id": "leche", "nombre": "Leche entera", "unidad": "ml", "codigo": "leche"},
        {"insumo_id": "cafe", "nombre": "Café en grano", "unidad": "g", "codigo": "cafe"},
    ]
    alta = lectura.mapear_insumo(catalogo, "Leche entera")
    assert alta["insumo_id"] == "leche" and alta["confianza"] == "alta"

    media = lectura.mapear_insumo(catalogo, "Leche entera UHT")
    assert media["insumo_id"] == "leche"
    assert media["confianza"] in ("alta", "media")
    assert len(media["candidatos"]) >= 1

    baja = lectura.mapear_insumo(catalogo, "Servilletas de papel reciclado xyz")
    assert baja["insumo_id"] is None
    assert baja["confianza"] == "baja"


def test_mapear_proveedor_por_razon_social_si_no_hay_rut():
    proveedores = [
        {"proveedor_id": "verduras", "rut": "76999888-1", "razon_social": "Verdulería Los Álamos SpA"},
    ]
    m = lectura.mapear_proveedor(proveedores, None, "Verduleria Los Alamos")
    assert m is not None
    assert m["proveedor_id"] == "verduras"
    assert m["motivo"] == "razon_social"


def test_foto_con_vision_mock_y_cruce_ted():
    jpeg = b"\xff\xd8\xff" + b"fake-jpeg-body"
    ted = {
        "emisor_rut": "76123456-0",
        "tipo_dte": 33,
        "tipo_nombre": "Factura electrónica",
        "folio": "1001",
        "fecha_emision": "2026-11-18",
        "monto_total_clp": 47362,
        "receptor_rut": "77777777-7",
    }
    vision_json = {
        "tipo_documento": "factura",
        "emisor_rut": "76.123.456-0",
        "emisor_razon_social": "DISTRIBUIDORA SINTÉTICA DE BEBIDAS SPA",
        "folio": "1001",
        "fecha_emision": "2026-11-18",
        "monto_neto": 39800,
        "iva": 7562,
        "monto_total": 47362,
        "lineas": [
            {"descripcion": "Agua mineral sin gas 500 ml", "cantidad": 24, "unidad": "UN",
             "precio_neto": 650, "total_linea": 15600},
            {"descripcion": "Producto desconocido raro", "cantidad": 1, "unidad": "UN",
             "precio_neto": 100, "total_linea": 100},
        ],
    }

    class FakeProveedor:
        nombre = "gemini"

        def extraer(self, contenido, tipo_mime):
            assert contenido == jpeg
            assert tipo_mime == "image/jpeg"
            return vision_json

    proveedores = [{"proveedor_id": "dist", "rut": "76123456-0", "razon_social": "DISTRIBUIDORA SINTÉTICA"}]
    insumos = [
        {"insumo_id": "agua-500", "nombre": "Agua mineral sin gas 500 ml", "unidad": "u", "codigo": "agua-500"},
    ]

    with patch.object(lectura.ted_mod, "leer_timbre", return_value=ted), \
         patch.object(vision, "proveedor_configurado", return_value=FakeProveedor()):
        r = lectura.leer_documento(jpeg, "image/jpeg", "foto.jpg", proveedores, insumos)

    assert r["timbre_verificado"] is True
    assert r["vision_usada"] is True
    assert r["vision_disponible"] is True
    assert r["documento"]["folio"] == "1001"
    assert r["proveedor"]["proveedor_id"] == "dist"
    assert r["lineas"][0]["insumo_id"] == "agua-500"
    assert r["lineas"][0]["confianza"] == "alta"
    assert r["lineas"][1]["insumo_id"] is None
    assert r["lineas"][1]["confianza"] == "baja"
    # Totales cuadran: sin alerta de suma/timbre_total
    assert not any("timbre" in (a or "").lower() and "no coincide" in (a or "").lower() for a in r["alertas"])


def test_vision_no_configurada_devuelve_200_limpio_con_ted():
    jpeg = b"\xff\xd8\xff" + b"x"
    ted = {
        "emisor_rut": "76123456-0", "tipo_dte": 33, "tipo_nombre": "Factura electrónica",
        "folio": "55", "fecha_emision": "2026-12-01", "monto_total_clp": 1000,
    }
    with patch.object(lectura.ted_mod, "leer_timbre", return_value=ted), \
         patch.object(vision, "proveedor_configurado", return_value=None):
        r = lectura.leer_documento(jpeg, "image/jpeg", "f.jpg", [], [])
    assert r["vision_disponible"] is False
    assert r["vision_usada"] is False
    assert r["timbre_verificado"] is True
    assert r["documento"]["folio"] == "55"
    assert r["lineas"] == []
    assert r["aviso"]
    assert "visión no configurada" in r["aviso"].lower() or "vision" in r["aviso"].lower() or "XML" in r["aviso"]


def test_vision_fallida_sin_ted_lanza_para_502():
    jpeg = b"\xff\xd8\xff" + b"x"

    class Malo:
        nombre = "gemini"

        def extraer(self, *a, **k):
            raise vision.VisionFallida("timeout del proveedor")

    with patch.object(lectura.ted_mod, "leer_timbre", return_value=None), \
         patch.object(vision, "proveedor_configurado", return_value=Malo()):
        with pytest.raises(lectura.LecturaVisionFallida):
            lectura.leer_documento(jpeg, "image/jpeg", "f.jpg", [], [])


def test_leer_conteo_con_vision_mock_y_mapeo():
    png = b"\x89PNG\r\n\x1a\n" + b"fake"
    insumos = [
        {"insumo_id": "leche", "nombre": "Leche", "unidad": "ml", "codigo": "leche"},
        {"insumo_id": "azucar", "nombre": "Azúcar", "unidad": "g", "codigo": "azucar"},
    ]

    class FakeGemini(vision.ProveedorGemini):
        def __init__(self):
            self.clave = "k"
            self.modelos = ["m"]
            self.espera_reintento = 0
            self.post = MagicMock(return_value={
                "candidates": [{"content": {"parts": [{"text":
                    '{"filas":[{"descripcion":"Leche","cantidad":12,"unidad":"L"},'
                    '{"descripcion":"Cosa inventada xyz","cantidad":3,"unidad":"u"}]}'
                }]}}]},
            )

    with patch.object(vision, "proveedor_configurado", return_value=FakeGemini()):
        r = lectura.leer_conteo(png, "image/png", "conteo.png", insumos)

    assert r["vision_disponible"] is True
    assert len(r["filas"]) == 2
    leche = next(f for f in r["filas"] if f["descripcion_documento"] == "Leche")
    assert leche["insumo_id"] == "leche"
    assert leche["cantidad"] == 12
    assert leche["confianza"] in ("alta", "media")
    assert any(s["descripcion_documento"] == "Cosa inventada xyz" for s in r["sin_coincidencia"])


def test_leer_conteo_sin_vision_limpia():
    png = b"\x89PNG\r\n\x1a\n" + b"fake"
    with patch.object(vision, "proveedor_configurado", return_value=None):
        r = lectura.leer_conteo(png, "image/png", "c.png", [])
    assert r["vision_disponible"] is False
    assert r["filas"] == []
    assert r["aviso"]


def test_rechaza_archivo_vacio_o_gigante():
    with pytest.raises(lectura.DocumentoIlegible):
        lectura.leer_documento(b"", "image/jpeg", "x.jpg", [], [])
    with pytest.raises(lectura.DocumentoIlegible):
        lectura.leer_documento(b"x" * (lectura.MAX_ARCHIVO + 1), "image/jpeg", "x.jpg", [], [])


def test_xml_mal_formado_y_xxe_son_ilegibles():
    with pytest.raises(lectura.DocumentoIlegible) as exc:
        lectura.leer_documento(b"<no-es-xml", "application/xml", "roto.xml", [], [])
    assert "XML" in str(exc.value) or "válido" in str(exc.value).lower() or "factura" in str(exc.value).lower()

    xxe = b"""<?xml version="1.0"?>
    <!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
    <DTE><Documento><Encabezado/></Documento></DTE>"""
    with pytest.raises(lectura.DocumentoIlegible):
        lectura.leer_documento(xxe, "application/xml", "xxe.xml", [], [])


def test_endpoint_xml_mal_formado_responde_422():
    """El endpoint mapea FacturaInvalida/DocumentoIlegible a HTTP 422 (nunca 500)."""
    from contextlib import contextmanager
    from unittest.mock import MagicMock

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from servicio.cafeteria import rutas_abastecimiento as rutas
    from servicio.rutas import comun

    app = FastAPI()
    app.include_router(rutas.router)

    class Actor:
        def exigir(self, *a, **k):
            return None

    class Abast:
        c = MagicMock()

        def existencias(self, *a, **k):
            return []

    @contextmanager
    def _abast_falso(sesion, conexion):
        yield Abast(), Actor(), "EMP"

    def sesion_ok():
        return MagicMock(usuario_id="u", empresa_id="EMP", nombre="bodega")

    def conexion_ok():
        return MagicMock()

    app.dependency_overrides[comun.requerir_sesion] = sesion_ok
    app.dependency_overrides[comun.conexion] = conexion_ok

    with patch.object(rutas, "_abast", _abast_falso), \
         patch.object(lectura, "catalogo_proveedores", return_value=[]), \
         patch.object(lectura, "catalogo_insumos", return_value=[]):
        cliente = TestClient(app)
        r = cliente.post(
            "/cafeteria/abastecimiento/SUC/leer-documento",
            files={"archivo": ("roto.xml", b"<no-es-xml", "application/xml")},
        )
    assert r.status_code == 422, r.text
    assert "detail" in r.json()
