"""Exportaciones tabulares (CSV / Excel / PDF) con neutralización de fórmulas.

Reutilizable por caja, inventario e inteligencia. Toda celda de texto que empiece
con `=`, `+`, `-`, `@`, tab o CR se antepone con `'` para que Excel/LibreOffice
no la interpreten como fórmula.
"""
from __future__ import annotations

import csv
import io
from decimal import Decimal
from typing import Any

from fastapi.responses import Response

INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")
FIN_LINEA = "\r\n"
BOM = "\ufeff"


def celda(valor: Any) -> str:
    """Texto seguro para planilla: números sin comilla; texto con riesgo, con `'`."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, (int, float, Decimal)) and not isinstance(valor, bool):
        return format(valor, "f") if isinstance(valor, Decimal) else str(valor)
    texto = str(valor)
    if texto[:1] in INICIO_FORMULA:
        return "'" + texto
    return texto


def planilla_csv(nombre: str, encabezado: list[str], filas: list[list], *, separador: str = ";") -> Response:
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=separador, lineterminator=FIN_LINEA)
    w.writerow([celda(x) for x in encabezado])
    for fila in filas:
        w.writerow([celda(x) for x in fila])
    return Response(
        content=BOM + salida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}.csv"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def planilla_xlsx(nombre: str, encabezado: list[str], filas: list[list], *, hoja: str = "Datos") -> Response:
    from openpyxl import Workbook

    libro = Workbook()
    ws = libro.active
    ws.title = (hoja or "Datos")[:31]
    ws.append([celda(x) for x in encabezado])
    for fila in filas:
        ws.append([celda(x) for x in fila])
    buf = io.BytesIO()
    libro.save(buf)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}.xlsx"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def _pdf_escape(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def planilla_pdf(nombre: str, titulo: str, encabezado: list[str], filas: list[list], *, max_filas: int = 80) -> Response:
    """PDF mínimo (texto) sin dependencias nuevas: tabla simple en una página o más."""
    lineas = [titulo, ""]
    lineas.append(" | ".join(str(c) for c in encabezado))
    lineas.append("-" * min(90, max(20, len(lineas[-1]))))
    for fila in filas[:max_filas]:
        lineas.append(" | ".join("" if x is None else str(x) for x in fila))
    if len(filas) > max_filas:
        lineas.append(f"… y {len(filas) - max_filas} filas más (abre Excel o CSV para ver todo).")
    lineas.append("")
    lineas.append("Cafetería Fadwa · documento interno")

    # Construye un PDF 1.4 con una página por ~50 líneas.
    pages = []
    por_pagina = 48
    for i in range(0, len(lineas), por_pagina):
        bloque = lineas[i:i + por_pagina]
        y = 800
        cmds = ["BT", "/F1 9 Tf", "50 800 Td"]
        primero = True
        for ln in bloque:
            safe = _pdf_escape(celda(ln) if not isinstance(ln, str) else ln)[:120]
            if primero:
                cmds.append(f"({safe}) Tj")
                primero = False
            else:
                cmds.append(f"0 -14 Td ({safe}) Tj")
            y -= 14
        cmds.append("ET")
        pages.append("\n".join(cmds))

    objs: list[bytes] = []
    objs.append(b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    kids = " ".join(f"{3 + i * 2} 0 R" for i in range(len(pages)))
    objs.append(f"2 0 obj<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>endobj\n".encode())
    next_id = 3
    content_ids = []
    for stream in pages:
        content = stream.encode("latin-1", errors="replace")
        page_id = next_id
        content_id = next_id + 1
        content_ids.append(content_id)
        objs.append(
            f"{page_id} 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {3 + len(pages) * 2} 0 R >> >> >>endobj\n".encode()
        )
        objs.append(
            f"{content_id} 0 obj<< /Length {len(content)} >>stream\n".encode() + content + b"\nendstream\nendobj\n"
        )
        next_id += 2
    font_id = next_id
    objs.append(f"{font_id} 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n".encode())

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode())
    return Response(
        content=bytes(out),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def respuesta_tabla(nombre: str, encabezado: list[str], filas: list[list], formato: str, *, titulo: str | None = None) -> Response:
    fmt = (formato or "csv").lower()
    if fmt in ("xlsx", "excel"):
        return planilla_xlsx(nombre, encabezado, filas)
    if fmt == "pdf":
        return planilla_pdf(nombre, titulo or nombre, encabezado, filas)
    return planilla_csv(nombre, encabezado, filas)
