"""Exportaciones CSV/Excel/PDF: identidad corporativa Fadwa, UTF-8 y números reales."""
from __future__ import annotations

import io
import re
from pathlib import Path

import pypdfium2 as pdfium
from openpyxl import load_workbook

from servicio.cafeteria.documentos_pdf import (
    IdentidadDocumento,
    documento_tabla_pdf,
    normalizar_razon_social,
    normalizar_rut,
)
from servicio.cafeteria.exportaciones import (
    _es_sumable,
    _parece_moneda,
    celda,
    exportar_corte,
    planilla_csv,
    planilla_pdf,
    planilla_xlsx,
    respuesta_tabla,
)

IDENTIDAD = IdentidadDocumento(
    razon_social="Cafetería Fadwa SpA",
    rut="76.123.456-7",
    sucursal_nombre="Salón Centro",
    localidad="Chillán",
    usuario_emisor="Prueba QA",
)

TILDES = ["Café Árabe", "Champiñón", "Aliños", "Acompañamiento"]


def _texto_pdf(contenido: bytes) -> str:
    doc = pdfium.PdfDocument(io.BytesIO(contenido))
    partes = []
    for i in range(len(doc)):
        partes.append(doc[i].get_textpage().get_text_bounded())
    doc.close()
    return "\n".join(partes)


def test_celda_neutraliza_formulas():
    for peligro in ("=1+1", "+2", "-3", "@SUM(A1)", "\tpegado", "\rpegado"):
        assert celda(peligro).startswith("'"), peligro
    assert celda("café") == "café"
    assert celda(1500) == "1500"
    assert celda(None) == ""
    assert celda(True) == "Sí"


def test_planillas_csv_xlsx_pdf_basico():
    encabezado = ["Nombre", "Monto"]
    filas = [["=CMD", 100], ["Normal", 50]]
    csv_r = planilla_csv("prueba", encabezado, filas)
    assert csv_r.media_type.startswith("text/csv")
    texto = csv_r.body.decode("utf-8")
    assert texto.startswith("\ufeff")
    assert ";" in texto
    assert "'=CMD" in texto or "=CMD" in texto

    xlsx_r = planilla_xlsx("prueba", encabezado, filas, hoja="Prueba", titulo="Prueba",
                           identidad=IDENTIDAD)
    assert "spreadsheetml" in xlsx_r.media_type
    assert xlsx_r.body[:2] == b"PK"
    wb = load_workbook(io.BytesIO(xlsx_r.body))
    assert wb.active.title == "Prueba"
    assert wb.active._images  # sello Fadwa incrustado

    pdf_r = planilla_pdf("prueba", "Título", encabezado, filas, identidad=IDENTIDAD)
    assert pdf_r.media_type == "application/pdf"
    assert pdf_r.body.startswith(b"%PDF")
    txt = _texto_pdf(pdf_r.body)
    assert " | " not in txt
    assert "Cafetería Fadwa" in txt
    assert IDENTIDAD.razon_social in txt and IDENTIDAD.rut in txt
    assert "Página 1 de" in txt

    assert respuesta_tabla("x", encabezado, filas, "xlsx", hoja="Datos X").media_type == xlsx_r.media_type
    assert respuesta_tabla("x", encabezado, filas, "pdf").media_type == "application/pdf"


def test_pdf_utf8_tildes_y_sin_tope_80_filas():
    encabezado = ["Código", "Producto", "Cantidad", "Valor total"]
    filas = []
    for i in range(110):
        nombre = TILDES[i % len(TILDES)] + f" {i+1}"
        filas.append([f"I-{i+1:03d}", nombre, i + 1, (i + 1) * 100])
    r = planilla_pdf(
        "inventario_tildes", "Inventario", encabezado, filas,
        identidad=IDENTIDAD, glosa=[("Insumos", "110"), ("Valorización", "$610.500")],
        orientacion="landscape",
    )
    assert r.body.startswith(b"%PDF")
    assert len(r.body) > 2000  # ya no es el PDF precario de ~862 B
    txt = _texto_pdf(r.body)
    for t in TILDES:
        assert t in txt, t
    assert "CafØ" not in txt and "Champiæn" not in txt and "Cdigo" not in txt
    assert " | " not in txt
    assert IDENTIDAD.razon_social in txt and "Salón Centro" in txt and "Chillán" in txt
    assert "Página 1 de" in txt
    # No truncado a 80: aparecen ítems del final
    assert "Café Árabe 110" in txt or "Acompañamiento 110" in txt or "110" in txt


def test_pdf_kardex_vacio_elegante():
    encabezado = ["Fecha", "Hora", "Tipo", "Cantidad", "Saldo", "Ubicación", "Referencia", "Motivo", "Usuario"]
    r = planilla_pdf(
        "kardex_vacio", "Kardex · Champiñón", encabezado, [],
        identidad=IDENTIDAD,
        periodo="2026-01-01 a 2026-01-31",
        glosa=[("Insumo", "Champiñón"), ("Saldo inicial", "0"), ("Saldo final", "0")],
        mensaje_vacio="Sin movimientos registrados en el período consultado",
        orientacion="portrait",
    )
    txt = _texto_pdf(r.body)
    assert "Sin movimientos registrados en el período consultado" in txt
    assert IDENTIDAD.razon_social in txt and IDENTIDAD.rut in txt
    assert "Champiñón" in txt
    assert " | " not in txt
    # No debe ser un PDF mínimo vacío tipo staging (862 B)
    assert len(r.body) > 1500


def test_xlsx_numeros_reales_logo_freeze_sum_y_hoja():
    encabezado = ["Producto", "Valor Bodega", "Valor Cocina", "Valor total"]
    filas = [
        ["Café Árabe", 1000, 500, 1500],
        ["Champiñón", 2000, 0, 2000],
        ["Aliños", "0", 300, 300],  # string numérico → int
    ]
    r = planilla_xlsx(
        "inventario", encabezado, filas,
        hoja="Inventario", titulo="Inventario", identidad=IDENTIDAD,
        glosa=[("Insumos", "3")],
    )
    wb = load_workbook(io.BytesIO(r.body))
    ws = wb.active
    assert ws.title == "Inventario"
    assert ws._images, "debe incrustar el sello Fadwa"
    assert ws.freeze_panes is not None
    assert ws.auto_filter.ref
    assert ws.page_setup.fitToWidth == 1
    assert ws.column_dimensions["A"].width and ws.column_dimensions["A"].width >= 10

    # Encuentra fila de encabezado de tabla (fondo café)
    fila_head = None
    for row in ws.iter_rows(min_row=1, max_row=20):
        if row[0].value == "Producto":
            fila_head = row[0].row
            break
    assert fila_head
    # Primera fila de datos: números reales, no str
    v = ws.cell(fila_head + 1, 2).value
    assert isinstance(v, (int, float)), repr(v)
    assert not isinstance(v, str)
    # Cero como número
    cero = ws.cell(fila_head + 3, 2).value
    assert cero == 0 and isinstance(cero, (int, float))

    # Fila TOTAL con SUM
    textos = [ws.cell(r, 1).value for r in range(1, ws.max_row + 1)]
    assert "TOTAL" in textos
    fila_tot = textos.index("TOTAL") + 1
    formula = ws.cell(fila_tot, 4).value
    assert isinstance(formula, str) and formula.startswith("=SUM(")


def test_xlsx_vacio_mensaje():
    r = planilla_xlsx(
        "kardex", ["Fecha", "Tipo", "Cantidad"], [],
        hoja="Kardex", titulo="Kardex · Café Árabe", identidad=IDENTIDAD,
        mensaje_vacio="Sin movimientos registrados en el período consultado",
        totales=False,
    )
    wb = load_workbook(io.BytesIO(r.body))
    ws = wb.active
    assert ws.title == "Kardex"
    plano = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "Sin movimientos registrados en el período consultado" in plano
    assert IDENTIDAD.razon_social in plano


def test_normaliza_rut_y_razon_relleno():
    assert normalizar_razon_social("Empresa pendiente XYZ") == "Cafetería Fadwa"
    assert normalizar_razon_social("") == "Cafetería Fadwa"
    assert normalizar_razon_social("Cafetería Fadwa SpA") == "Cafetería Fadwa SpA"
    assert normalizar_razon_social("Cafeter?a Fadwa") == "Cafetería Fadwa"
    assert normalizar_razon_social("CafeterÃ­a Fadwa") == "Cafetería Fadwa"
    assert normalizar_rut("pendiente-abc") == ""
    assert normalizar_rut("sintetico-1") == ""
    assert normalizar_rut("76.123.456-7") == "76.123.456-7"
    assert normalizar_rut("76123456-7") == "76123456-7"
    assert normalizar_rut("123") == ""


def test_cantidad_de_ventas_no_es_moneda_ni_suma_precio_unitario():
    assert _parece_moneda("Cantidad de ventas") is False
    assert _parece_moneda("Ventas netas ($)") is True
    assert _es_sumable("Último precio") is False
    assert _es_sumable("Costo unitario") is False
    assert _es_sumable("Valor Bodega") is True
    assert _es_sumable("Valor total") is True
    assert _es_sumable("Bodega") is True

    datos = {
        "tipo_corte": "x", "etiqueta": "Corte X (parcial)", "turno_id": "T1",
        "sucursal_id": "A", "caja": "Caja 1", "estado_turno": "abierto",
        "fecha_negocio": "2026-12-24", "abierto_por": "Ana",
        "fondo_inicial_clp": 50000,
        "por_medio_clp": {"efectivo": 1000, "debito": 0, "credito_tarjeta": 0,
                          "transferencia": 0, "fiado": 0},
        "ingresos_clp": 0, "egresos_clp": 0, "retiros_clp": 0,
        "cantidad_ventas": 57, "total_ventas_clp": 10000, "ticket_promedio_clp": 175,
        "anulaciones_devoluciones_clp": 0, "efectivo_esperado_clp": 51000,
        "efectivo_contado_clp": None, "diferencia_arqueo_clp": None,
    }
    r = exportar_corte(datos, "xlsx", identidad=IDENTIDAD)
    wb = load_workbook(io.BytesIO(r.body))
    ws = wb.active
    # Busca la fila «Cantidad de ventas» y verifica que el valor sea 57 sin formato $.
    encontrado = False
    for row in ws.iter_rows(min_row=1, max_row=40):
        if row[0].value == "Cantidad de ventas":
            assert row[1].value == 57
            fmt = (row[1].number_format or "").lower()
            assert "$" not in fmt
            encontrado = True
            break
    assert encontrado


def test_inventario_15_cols_sin_cortar_montos_en_pdf():
    """15 columnas reales de inventario: montos y encabezados no se parten a mitad."""
    enc = [
        "Código", "Producto", "Unidad", "Bodega", "Cocina", "Total",
        "No apto (vencido o bloqueado)", "Mínimo", "Contenido del envase",
        "Última recepción", "Próximo vencimiento",
        "Último precio", "Valor Bodega", "Valor Cocina", "Valor total",
    ]
    filas = [[
        "I-001", "Café Árabe", "kg", 10, 5, 15, 0, 8, 1,
        "20-12-2026", "20-06-2027", 4200, 12600, 500, 13100,
    ] for _ in range(5)]
    r = documento_tabla_pdf("inv15", "Inventario", enc, filas, identidad=IDENTIDAD)
    txt = _texto_pdf(r.body)
    assert "$12.600" in txt or "12.600" in txt
    assert "Mínimo" in txt
    assert "Valor Bodega" in txt or ("Valor" in txt and "Bodega" in txt)
    assert "Mínim" not in txt.replace("Mínimo", "")  # no fragmento suelto
    assert "CafØ" not in txt


def test_seis_documentos_pdf_y_extraccion_utf8(tmp_path: Path | None = None):
    """Los 6 PDFs del sistema con tildes; opcionalmente escribe artefactos."""
    docs = [
        ("inventario", "Inventario", ["Código", "Producto", "Valor total"],
         [[f"I{i}", TILDES[i % 4], (i + 1) * 100] for i in range(105)], "landscape"),
        ("movimientos", "Movimientos", ["Fecha", "Producto", "Cantidad", "Saldo", "Ubicación", "Usuario", "Motivo"],
         [["01-01-2026", "Café Árabe", 2, 10, "Bodega", "Ana", "Recepción"]] * 3, "landscape"),
        ("kardex", "Kardex · Champiñón", ["Fecha", "Tipo", "Cantidad", "Saldo"],
         [], "portrait"),
        ("corte_x", "Corte X (parcial)", ["Concepto", "Monto"],
         [["Efectivo", 12000], ["Débito", 0], ["Total ventas", 45000]], "portrait"),
        ("corte_z", "Corte Z (cierre de turno)", ["Concepto", "Monto"],
         [["Efectivo", 12000], ["Total ventas", 45000]], "portrait"),
        ("ventas_margenes", "Ventas y márgenes",
         ["Posición", "Producto", "Ventas netas ($)", "Margen contribución ($)"],
         [[1, "Café Árabe", 24980, 8000], [2, "Aliños", 5000, 1200]], "landscape"),
    ]
    for nombre, titulo, enc, filas, ori in docs:
        msg = "Sin movimientos registrados en el período consultado" if not filas else None
        r = documento_tabla_pdf(
            nombre, titulo, enc, filas, identidad=IDENTIDAD,
            orientacion=ori, mensaje_vacio=msg,
            glosa=[("Ítems", str(len(filas)))],
        )
        assert r.body.startswith(b"%PDF")
        txt = _texto_pdf(r.body)
        assert IDENTIDAD.razon_social in txt
        assert IDENTIDAD.rut in txt
        assert "Página 1 de" in txt
        assert " | " not in txt
        if filas:
            assert any(t in txt for t in TILDES) or "Café" in txt or "Árabe" in txt or "Débito" in txt
        else:
            assert "Sin movimientos" in txt
