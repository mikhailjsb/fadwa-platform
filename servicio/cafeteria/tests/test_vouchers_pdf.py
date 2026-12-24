"""PDFs de vouchers corporativos Fadwa: membrete, filtrado y leyendas."""
from __future__ import annotations

import io

import pypdfium2 as pdfium

from servicio.cafeteria.documentos_pdf import (
    IdentidadDocumento,
    documento_voucher_pdf,
    formatear_fecha_hora_clt,
    normalizar_razon_social,
    normalizar_rut,
)
from servicio.cafeteria.vouchers import (
    pdf_credito_factura,
    pdf_credito_guia,
    pdf_orden_compra,
    pdf_recepcion,
)


IDENTIDAD = IdentidadDocumento(
    razon_social="Cafetería Fadwa SpA",
    rut="76.123.456-7",
    sucursal_nombre="Salón Centro",
    localidad="Chillán",
    usuario_emisor="Prueba QA",
)


def _texto_pdf(contenido: bytes) -> str:
    doc = pdfium.PdfDocument(io.BytesIO(contenido))
    partes = []
    for i in range(len(doc)):
        partes.append(doc[i].get_textpage().get_text_bounded())
    doc.close()
    return "\n".join(partes)


def test_formatear_fecha_hora_clt_iso_y_fallback():
    assert "CLT" in formatear_fecha_hora_clt("2026-12-24T15:04:00-03:00")
    assert "24/12/2026" in formatear_fecha_hora_clt("2026-12-24T15:04:00-03:00")
    assert "CLT" in formatear_fecha_hora_clt(None)


def test_normalizar_omiten_placeholders():
    assert normalizar_razon_social("Empresa pendiente de RUT") == "Cafetería Fadwa"
    assert normalizar_rut("pendiente-local-1") == ""
    assert normalizar_rut("sintetico-empresa-x") == ""
    assert normalizar_rut("76.123.456-7") == "76.123.456-7"


def test_documento_voucher_basico_utf8_y_firmas():
    r = documento_voucher_pdf(
        "vale_prueba",
        "Vale de prueba · Café Árabe",
        identidad=IDENTIDAD,
        meta=[("Insumo", "Champiñón"), ("Cantidad", "2 kg")],
        firmas=("Responsable", "Supervisor"),
        leyenda="Documento interno de prueba.",
    )
    assert r.media_type == "application/pdf"
    assert r.body.startswith(b"%PDF")
    txt = _texto_pdf(r.body)
    assert "Cafetería Fadwa" in txt
    assert "Café Árabe" in txt or "Champiñón" in txt
    assert "Responsable" in txt and "Supervisor" in txt
    assert "pendiente-" not in txt.lower()
    assert "Empresa pendiente" not in txt


def test_pdf_recepcion_y_orden():
    recepcion = {
        "recepcion_id": "REC-1",
        "creado_en": "2026-12-24T10:00:00-03:00",
        "proveedor": "Distribuidora Norte",
        "proveedor_rut": "76.000.009-7",
        "guia_o_documento": "G-100",
        "orden_id": "OC-1",
        "responsable": "Ana",
        "lineas": [{
            "insumo": "Café Árabe", "pedido": 10, "recibido": 10, "rechazado": 0,
            "lote": "L1", "vencimiento": "2027-06-01", "destino": "Bodega",
            "costo_unitario_clp": 4200, "subtotal_clp": 42000,
        }],
        "total_clp": 42000,
    }
    r = pdf_recepcion(recepcion, identidad=IDENTIDAD, con_costos=True)
    txt = _texto_pdf(r.body)
    assert "recepción" in txt.lower() or "Recepción" in txt
    assert "Café Árabe" in txt
    assert "$4.200" in txt and "$42.000" in txt
    assert "Quien recibe" in txt and "Quien entrega" in txt
    assert "factura del proveedor no acredita" in txt.lower() or "no acredita" in txt.lower()

    orden = {
        "orden_id": "OC-1", "estado": "aprobada",
        "creada_en": "2026-12-20T09:00:00-03:00",
        "proveedor": "Distribuidora Norte", "proveedor_rut": "pendiente-x",
        "contacto": "+56911112222", "sucursal_nombre": "Salón Centro",
        "localidad": "Chillán", "creado_por": "Luis", "aprobado_por": "Gerencia",
        "lineas": [{"insumo": "Aliños", "cantidad": 5, "unidad": "kg",
                    "precio_estimado_clp": 900, "subtotal_clp": 4500}],
        "total_estimado_clp": 4500,
    }
    o = pdf_orden_compra(orden, identidad=IDENTIDAD)
    txt_o = _texto_pdf(o.body)
    assert "Orden de compra" in txt_o
    assert "Aliños" in txt_o
    assert "$900" in txt_o and "$4.500" in txt_o
    assert "pendiente-x" not in txt_o
    assert "Aprueba" in txt_o


def test_pdf_credito_leyenda_simulada():
    doc = {
        "folio": "SIM-1", "emitida_en": "24/12/2026 12:00 CLT",
        "emisor": {"razon_social": "Cafetería Fadwa SpA", "rut": "76.123.456-7"},
        "receptor": {"razon_social": "Empresa Cliente", "rut": "76.111.111-1"},
        "sucursal_nombre": "Salón Centro", "localidad": "Chillán",
        "lineas": [{"producto": "Espresso", "cantidad": 2, "precio_unitario_clp": 2200, "subtotal_clp": 4400}],
        "total_clp": 4400,
        "leyenda": "DOCUMENTO SIMULADO: sin validez tributaria (emisión real pendiente). No es un documento del SII.",
    }
    g = pdf_credito_guia(doc, identidad=IDENTIDAD)
    txt = _texto_pdf(g.body)
    assert "Espresso" in txt
    assert "$2.200" in txt and "$4.400" in txt
    assert "SIMULADO" in txt.upper() or "simulado" in txt.lower()
    assert "SII" in txt

    fac = {
        "folio": "SIM-FM-1", "periodo": "2026-12", "estado": "emitida",
        "emisor": doc["emisor"], "receptor": doc["receptor"],
        "sucursal_nombre": "Salón Centro", "localidad": "Chillán",
        "guias": [{"guia_id": "GUI-INTERNO-99", "folio": "SIM-1", "monto_clp": 4400}],
        "total_clp": 4400, "abonado_clp": 0, "saldo_clp": 4400,
        "vence_en": "2027-01-23", "cobranza": "pendiente",
        "leyenda": doc["leyenda"],
    }
    f = pdf_credito_factura(fac, identidad=IDENTIDAD)
    txt_f = _texto_pdf(f.body)
    assert "Factura mensual" in txt_f
    assert "SIM-1" in txt_f
    assert "$4.400" in txt_f
    assert "GUI-INTERNO-99" not in txt_f
    assert "sin validez tributaria" in txt_f.lower() or "SIMULADO" in txt_f.upper()
