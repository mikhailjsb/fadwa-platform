"""Exportaciones tabulares (CSV / Excel / PDF) con identidad corporativa Fadwa.

Reutilizable por caja, inventario e inteligencia. Toda celda de texto que empiece
con `=`, `+`, `-`, `@`, tab o CR se antepone con `'` para que Excel/LibreOffice
no la interpreten como fórmula (salvo las SUM generadas por el motor).
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .. import formato_numerico
from .documentos_pdf import (
    IdentidadDocumento,
    documento_corte_pdf,
    documento_tabla_pdf,
    formato_pesos,
)

INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")
FIN_LINEA = "\r\n"
BOM = "\ufeff"
ZONA = ZoneInfo("America/Santiago")

# Paleta oficial
_CAFE = "362114"
_DORADO = "B69143"
_TEAL = "307F80"
_CREMA = "F8F4EB"

_DIR = Path(__file__).resolve().parent
_LOGO_CANDIDATOS = (
    _DIR / "recursos" / "insignia-96.png",
    _DIR.parent.parent / "frontend" / "public" / "insignia-96.png",
)

_NUM_RE = re.compile(r"^-?\d+(?:[.,]\d+)?$")
_NUM_MILES_RE = re.compile(r"^-?\d{1,3}(?:\.\d{3})+(?:,\d+)?$")


def celda(valor: Any) -> str:
    """Texto seguro para planilla: números sin comilla; texto con riesgo, con `'`."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, (int, float, Decimal)) and not isinstance(valor, bool):
        # Número: con el decimal elegido en la configuración (coma por defecto: Excel en Chile lo abre como número) y sin notación científica.
        return formato_numerico.numero_archivo(valor, formato_numerico.actual())
    texto = str(valor)
    if texto[:1] in INICIO_FORMULA:
        return "'" + texto
    return texto


def _logo_path() -> Path | None:
    for p in _LOGO_CANDIDATOS:
        if p.is_file():
            return p
    return None


def _ahora_clt() -> str:
    return datetime.now(ZONA).strftime("%d/%m/%Y %H:%M CLT")


def _a_numero(valor: Any) -> int | float | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool):
        return None
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() else float(valor)
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float):
        return int(valor) if valor.is_integer() else valor
    t = str(valor).strip().replace("$", "").replace(" ", "")
    if not t or t in ("—", "-", "Pendiente"):
        return None
    try:
        if _NUM_MILES_RE.match(t):
            t = t.replace(".", "").replace(",", ".")
        elif "," in t and "." in t:
            t = t.replace(".", "").replace(",", ".")
        elif "," in t:
            t = t.replace(",", ".")
        elif not _NUM_RE.match(t) and not re.fullmatch(r"-?\d+\.\d+", t):
            return None
        d = Decimal(t)
        return int(d) if d == d.to_integral_value() else float(d)
    except (InvalidOperation, ValueError):
        return None


def _parece_conteo(encabezado: str) -> bool:
    """Cantidades/porcentajes: numéricos, nunca formato moneda (evita «Cantidad de ventas» → $)."""
    h = (encabezado or "").lower()
    if "%" in h or "porcentaje" in h or "participación" in h or "participacion" in h:
        return True
    return any(k in h for k in ("cantidad", "unidades", "conteo", "visitas", "permanencia",
                                "rotación", "rotacion", "posición", "posicion"))


def _parece_moneda(encabezado: str) -> bool:
    h = (encabezado or "").lower()
    if _parece_conteo(h):
        return False
    claves = ("clp", "valor", "precio", "monto", "venta", "costo", "margen", "fondo",
              "efectivo", "ingreso", "egreso", "retiro", "ticket", "arqueo", "diferencia",
              "débito", "debito", "fiado", "($)", "total $")
    return any(k in h for k in claves)


def _parece_numero(encabezado: str) -> bool:
    h = (encabezado or "").lower()
    if _parece_moneda(h) or _parece_conteo(h):
        return True
    claves = ("saldo", "mínimo", "minimo", "n°", "nº", "total", "no apto", "contenido",
              "bodega", "cocina")
    return any(k in h for k in claves)


def _es_sumable(encabezado: str) -> bool:
    """Solo columnas aditivas (cantidades/valores totales). Nunca precios unitarios."""
    h = (encabezado or "").lower().strip()
    if any(x in h for x in ("unitario", "último precio", "ultimo precio")):
        return False
    if re.search(r"(^|\s)precio(\s|$)", h) and "venta" not in h and "valor" not in h:
        return False
    if any(x in h for x in ("posición", "posicion", "código", "codigo", "rotación", "rotacion",
                            "mínimo", "minimo", "n°", "nº", "%", "saldo")):
        return False
    if h.startswith("valor ") or h in ("total", "valor total", "bodega", "cocina"):
        return True
    if "no apto" in h:
        return True
    if any(x in h for x in ("ventas netas", "margen contribución", "margen contribucion",
                            "costo histórico", "costo historico",
                            "unidades netas", "unidades brutas", "unidades devueltas")):
        return True
    if h == "cantidad":
        return True
    return False


class EscritorCsv:
    """`csv.writer` con el formato de archivos elegido (separador de campos y decimal) que, además, neutraliza las celdas de texto que una
    planilla leería como fórmula (`=`, `+`, `-`, `@`). TODA exportación CSV debe usar este escritor: no escribir con `csv.writer` a mano."""

    def __init__(self, destino, fin_linea: str = FIN_LINEA, separador: str | None = None):
        self._w = csv.writer(destino, delimiter=separador or formato_numerico.actual().archivo_separador, lineterminator=fin_linea)

    def writerow(self, fila) -> None:
        self._w.writerow([celda(x) for x in fila])

    def writerows(self, filas) -> None:
        for fila in filas:
            self.writerow(fila)


def escritor_csv(destino, fin_linea: str = FIN_LINEA, separador: str | None = None) -> EscritorCsv:
    return EscritorCsv(destino, fin_linea, separador)


def planilla_csv(nombre: str, encabezado: list[str], filas: list[list], *, separador: str | None = None) -> Response:
    salida = io.StringIO()
    w = escritor_csv(salida, separador=separador)
    w.writerow(encabezado)
    for fila in filas:
        w.writerow(fila)
    return Response(
        content=BOM + salida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}.csv"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def _escribir_cabecera_xlsx(ws, identidad: IdentidadDocumento | None, titulo: str, *,
                            periodo: str | None, n_cols: int) -> int:
    """Filas de marca Fadwa + logo. Devuelve la fila (1-based) del encabezado de tabla."""
    fill_crema = PatternFill("solid", fgColor=_CREMA)
    font_marca = Font(name="Calibri", bold=True, size=14, color=_CAFE)
    font_meta = Font(name="Calibri", size=10, color=_TEAL)
    font_titulo = Font(name="Calibri", bold=True, size=12, color=_CAFE)

    # Reserva columna A para el sello; texto desde B.
    ws.merge_cells(start_row=1, start_column=2, end_row=1, end_column=max(2, n_cols))
    ws["B1"] = "Cafetería Fadwa · Café Cultura"
    ws["B1"].font = font_marca
    ws["B1"].fill = fill_crema

    fila = 2
    if identidad:
        razon = identidad.razon_social or "Cafetería Fadwa"
        linea_emp = f"{razon} · RUT {identidad.rut}" if identidad.rut else razon
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=max(2, n_cols))
        ws.cell(fila, 2, linea_emp).font = font_meta
        fila += 1
        suc = identidad.sucursal_nombre or ""
        if identidad.localidad:
            suc = f"{suc} · {identidad.localidad}" if suc else identidad.localidad
        if suc:
            ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=max(2, n_cols))
            ws.cell(fila, 2, f"Sucursal / Local: {suc}").font = font_meta
            fila += 1
    ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=max(2, n_cols))
    ws.cell(fila, 2, titulo).font = font_titulo
    fila += 1
    if periodo:
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=max(2, n_cols))
        ws.cell(fila, 2, f"Período / filtros: {periodo}").font = font_meta
        fila += 1
    ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=max(2, n_cols))
    ws.cell(fila, 2, f"Emisión: {_ahora_clt()}").font = font_meta
    fila += 1

    logo = _logo_path()
    if logo:
        try:
            img = XLImage(str(logo))
            img.width = 52
            img.height = 52
            ws.add_image(img, "A1")
            ws.row_dimensions[1].height = 42
        except Exception:
            pass

    # Fila en blanco antes de la tabla
    fila += 1
    return fila


def planilla_xlsx(
    nombre: str,
    encabezado: list[str],
    filas: list[list],
    *,
    hoja: str = "Reporte",
    titulo: str | None = None,
    identidad: IdentidadDocumento | None = None,
    periodo: str | None = None,
    glosa: Sequence[tuple[str, str]] | None = None,
    mensaje_vacio: str | None = None,
    totales: bool = True,
) -> Response:
    """Excel corporativo Fadwa: logo, hoja descriptiva, números reales, SUM, freeze, filtros."""
    libro = Workbook()
    ws = libro.active
    nombre_hoja = (hoja or titulo or "Reporte")[:31]
    ws.title = nombre_hoja

    n_cols = max(1, len(encabezado))
    titulo_doc = titulo or nombre_hoja
    fila_tabla = _escribir_cabecera_xlsx(ws, identidad, titulo_doc, periodo=periodo, n_cols=n_cols)

    # Glosa ejecutiva
    if glosa:
        fill_g = PatternFill("solid", fgColor=_CREMA)
        font_ge = Font(name="Calibri", size=8, color="5A4A3A")
        font_gv = Font(name="Calibri", bold=True, size=11, color=_CAFE)
        for i, (etiq, val) in enumerate(glosa[:n_cols], start=1):
            c = ws.cell(fila_tabla, i, etiq)
            c.font = font_ge
            c.fill = fill_g
            c.alignment = Alignment(horizontal="center", wrap_text=True)
        fila_tabla += 1
        for i, (etiq, val) in enumerate(glosa[:n_cols], start=1):
            c = ws.cell(fila_tabla, i, val)
            c.font = font_gv
            c.fill = fill_g
            c.alignment = Alignment(horizontal="center", wrap_text=True)
        fila_tabla += 1
        fila_tabla += 1  # espacio

    fill_head = PatternFill("solid", fgColor=_CAFE)
    font_head = Font(name="Calibri", bold=True, size=10, color=_CREMA)
    fill_zebra = PatternFill("solid", fgColor=_CREMA)
    fill_vacio = PatternFill("solid", fgColor=_CREMA)
    font_vacio = Font(name="Calibri", bold=True, size=11, color=_TEAL)
    thin = Side(style="thin", color=_DORADO)
    borde = Border(left=thin, right=thin, top=thin, bottom=thin)
    font_dato = Font(name="Calibri", size=10, color=_CAFE)
    font_total = Font(name="Calibri", bold=True, size=10, color=_CAFE)
    fill_total = PatternFill("solid", fgColor="EDE4D4")

    monedas = [_parece_moneda(h) for h in encabezado]
    numeros = [False] * n_cols
    for i, h in enumerate(encabezado):
        if monedas[i] or _parece_numero(h):
            numeros[i] = True
        else:
            # Si la mayoría de valores de la columna son numéricos, tratarla como número.
            nums = 0
            vistos = 0
            for fila in filas[:50]:
                if i < len(fila) and fila[i] not in (None, ""):
                    vistos += 1
                    if _a_numero(fila[i]) is not None:
                        nums += 1
            if vistos and nums == vistos:
                numeros[i] = True

    # Encabezado de tabla
    for i, h in enumerate(encabezado, start=1):
        c = ws.cell(fila_tabla, i, h)
        c.fill = fill_head
        c.font = font_head
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = borde
    ws.row_dimensions[fila_tabla].height = 22
    ws.freeze_panes = f"A{fila_tabla + 1}"
    ws.auto_filter.ref = f"A{fila_tabla}:{get_column_letter(n_cols)}{fila_tabla}"

    msg = mensaje_vacio or "Sin registros en el período consultado"
    primera_dato = fila_tabla + 1

    if not filas:
        # Estado vacío elegante: una fila fusionada con mensaje, no tabla hueca.
        ws.merge_cells(
            start_row=primera_dato, start_column=1,
            end_row=primera_dato, end_column=n_cols,
        )
        c = ws.cell(primera_dato, 1, msg)
        c.fill = fill_vacio
        c.font = font_vacio
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = borde
        for col in range(2, n_cols + 1):
            ws.cell(primera_dato, col).border = borde
            ws.cell(primera_dato, col).fill = fill_vacio
        ws.row_dimensions[primera_dato].height = 36
        ultima = primera_dato
    else:
        for r_i, fila in enumerate(filas):
            excel_row = primera_dato + r_i
            for i in range(n_cols):
                bruto = fila[i] if i < len(fila) else None
                c = ws.cell(excel_row, i + 1)
                c.border = borde
                c.font = font_dato
                if r_i % 2 == 1:
                    c.fill = fill_zebra
                if numeros[i]:
                    num = _a_numero(bruto)
                    if num is not None:
                        c.value = num
                        # Tablas Concepto|Monto: no formatear conteos (p. ej. Cantidad de ventas) como $.
                        etiqueta_fila = str(fila[0]).lower() if fila else ""
                        es_conteo_fila = any(
                            k in etiqueta_fila
                            for k in ("cantidad", "unidades", "conteo", "visitas")
                        )
                        usar_moneda = monedas[i] and not es_conteo_fila
                        c.number_format = '"$"#,##0' if usar_moneda else "#,##0.##"
                        c.alignment = Alignment(horizontal="right")
                    else:
                        c.value = celda(bruto) if bruto is not None else None
                else:
                    if isinstance(bruto, (int, float, Decimal)) and not isinstance(bruto, bool):
                        # Valor numérico en columna de texto: conservar como número si cabe.
                        num = _a_numero(bruto)
                        c.value = num if num is not None else celda(bruto)
                    else:
                        c.value = celda(bruto) if bruto is not None else None
                    c.alignment = Alignment(horizontal="left", wrap_text=True)
        ultima = primera_dato + len(filas) - 1

        # Fila de totales con SUM solo en columnas aditivas (no precios unitarios).
        if totales and filas:
            cols_sum = [i for i, h in enumerate(encabezado) if _es_sumable(h)]
            if cols_sum:
                fila_tot = ultima + 1
                ws.cell(fila_tot, 1, "TOTAL").font = font_total
                ws.cell(fila_tot, 1).fill = fill_total
                ws.cell(fila_tot, 1).border = borde
                for i in range(n_cols):
                    c = ws.cell(fila_tot, i + 1)
                    c.fill = fill_total
                    c.border = borde
                    c.font = font_total
                    if i in cols_sum:
                        col = get_column_letter(i + 1)
                        c.value = f"=SUM({col}{primera_dato}:{col}{ultima})"
                        c.number_format = '"$"#,##0' if monedas[i] else "#,##0.##"
                        c.alignment = Alignment(horizontal="right")
                ultima = fila_tot

        ws.auto_filter.ref = f"A{fila_tabla}:{get_column_letter(n_cols)}{primera_dato + len(filas) - 1}"

    # Anchos de columna
    for i, h in enumerate(encabezado, start=1):
        muestras = [str(h)]
        for fila in filas[:80]:
            if i - 1 < len(fila) and fila[i - 1] is not None:
                muestras.append(str(fila[i - 1]))
        ancho = min(42, max(10, max(len(s) for s in muestras) + 2))
        if monedas[i - 1]:
            ancho = max(ancho, 14)
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 10, 12)

    # Impresión
    ws.print_title_rows = f"{fila_tabla}:{fila_tabla}"
    ws.page_setup.orientation = "landscape" if n_cols >= 7 else "portrait"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.oddHeader.center.text = "Cafetería Fadwa"
    ws.oddFooter.center.text = "Página &P de &N · Documento interno · No tributario"
    if identidad and identidad.usuario_emisor:
        ws.oddFooter.left.text = f"Emitido por {identidad.usuario_emisor}"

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


def planilla_pdf(
    nombre: str,
    titulo: str,
    encabezado: list[str],
    filas: list[list],
    *,
    identidad: IdentidadDocumento | None = None,
    periodo: str | None = None,
    glosa: Sequence[tuple[str, str]] | None = None,
    orientacion: str | None = None,
    mensaje_vacio: str | None = None,
    max_filas: int | None = None,  # compat: ignorado (sin tope)
) -> Response:
    """PDF corporativo Fadwa (ReportLab). Sin tope de filas ni truncado UTF-8."""
    return documento_tabla_pdf(
        nombre, titulo, encabezado, filas,
        identidad=identidad, periodo=periodo, glosa=glosa,
        orientacion=orientacion, mensaje_vacio=mensaje_vacio,
    )


def respuesta_tabla(
    nombre: str,
    encabezado: list[str],
    filas: list[list],
    formato: str,
    *,
    titulo: str | None = None,
    hoja: str | None = None,
    identidad: IdentidadDocumento | None = None,
    periodo: str | None = None,
    glosa: Sequence[tuple[str, str]] | None = None,
    orientacion: str | None = None,
    mensaje_vacio: str | None = None,
    totales: bool = True,
) -> Response:
    fmt = (formato or "csv").lower()
    titulo_doc = titulo or nombre
    if fmt in ("xlsx", "excel"):
        return planilla_xlsx(
            nombre, encabezado, filas,
            hoja=hoja or titulo_doc,
            titulo=titulo_doc,
            identidad=identidad,
            periodo=periodo,
            glosa=glosa,
            mensaje_vacio=mensaje_vacio,
            totales=totales,
        )
    if fmt == "pdf":
        return planilla_pdf(
            nombre, titulo_doc, encabezado, filas,
            identidad=identidad, periodo=periodo, glosa=glosa,
            orientacion=orientacion, mensaje_vacio=mensaje_vacio,
        )
    return planilla_csv(nombre, encabezado, filas)


def exportar_corte(
    datos: dict,
    formato: str,
    *,
    identidad: IdentidadDocumento | None = None,
) -> Response:
    """Exporta Corte X/Z: PDF formal; Excel/CSV con montos numéricos y hoja descriptiva."""
    medio = datos.get("por_medio_clp") or {}
    etiqueta = datos.get("etiqueta") or "Corte de caja"
    tipo = (datos.get("tipo_corte") or "x").lower()
    hoja = "Corte X" if tipo == "x" else "Corte Z"
    nombre = f"corte_{tipo}_{datos.get('turno_id')}"

    if (formato or "").lower() == "pdf":
        return documento_corte_pdf(nombre, datos, identidad=identidad)

    encabezado = ["Concepto", "Monto"]
    filas = [
        ["Caja", datos.get("caja")],
        ["Fecha de negocio", str(datos.get("fecha_negocio") or "")],
        ["Estado", datos.get("estado_turno")],
        ["Abierto por", datos.get("abierto_por")],
        ["Fondo inicial", datos.get("fondo_inicial_clp")],
        ["Efectivo", medio.get("efectivo")],
        ["Débito", medio.get("debito")],
        ["Tarjeta (crédito)", medio.get("credito_tarjeta")],
        ["Transferencia", medio.get("transferencia")],
        ["Fiado", medio.get("fiado")],
        ["Ingresos", datos.get("ingresos_clp")],
        ["Egresos", datos.get("egresos_clp")],
        ["Retiros", datos.get("retiros_clp")],
        ["Cantidad de ventas", datos.get("cantidad_ventas")],
        ["Total ventas", datos.get("total_ventas_clp")],
        ["Ticket promedio", datos.get("ticket_promedio_clp")],
        ["Anulaciones / devoluciones", datos.get("anulaciones_devoluciones_clp")],
        ["Efectivo esperado", datos.get("efectivo_esperado_clp")],
        ["Efectivo contado", datos.get("efectivo_contado_clp")],
        ["Diferencia de arqueo", datos.get("diferencia_arqueo_clp")],
    ]
    glosa = [
        ("Ventas", str(datos.get("cantidad_ventas") or 0)),
        ("Total", formato_pesos(datos.get("total_ventas_clp"))),
        ("Arqueo", formato_pesos(datos.get("diferencia_arqueo_clp"))
         if datos.get("diferencia_arqueo_clp") is not None else "Pendiente"),
    ]
    return respuesta_tabla(
        nombre, encabezado, filas, formato,
        titulo=etiqueta, hoja=hoja, identidad=identidad,
        glosa=glosa, orientacion="portrait", totales=False,
    )
