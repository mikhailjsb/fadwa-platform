"""Exportaciones CSV/Excel/PDF: neutralización de fórmulas y formatos."""
from __future__ import annotations

from servicio.cafeteria.exportaciones import celda, planilla_csv, planilla_pdf, planilla_xlsx, respuesta_tabla


def test_celda_neutraliza_formulas():
    for peligro in ("=1+1", "+2", "-3", "@SUM(A1)", "\tpegado", "\rpegado"):
        assert celda(peligro).startswith("'"), peligro
    assert celda("café") == "café"
    assert celda(1500) == "1500"
    assert celda(None) == ""
    assert celda(True) == "Sí"


def test_planillas_csv_xlsx_pdf():
    encabezado = ["Nombre", "Monto"]
    filas = [["=CMD", 100], ["Normal", 50]]
    csv_r = planilla_csv("prueba", encabezado, filas)
    assert csv_r.media_type.startswith("text/csv")
    assert b"=CMD" in csv_r.body or "'=CMD" in csv_r.body.decode("utf-8")
    assert "attachment" in csv_r.headers.get("content-disposition", "").lower()

    xlsx_r = planilla_xlsx("prueba", encabezado, filas)
    assert "spreadsheetml" in xlsx_r.media_type
    assert xlsx_r.body[:2] == b"PK"

    pdf_r = planilla_pdf("prueba", "Título", encabezado, filas)
    assert pdf_r.media_type == "application/pdf"
    assert pdf_r.body.startswith(b"%PDF")

    assert respuesta_tabla("x", encabezado, filas, "xlsx").media_type == xlsx_r.media_type
    assert respuesta_tabla("x", encabezado, filas, "pdf").media_type == "application/pdf"
