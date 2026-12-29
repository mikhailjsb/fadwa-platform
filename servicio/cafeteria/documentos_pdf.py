"""Motor corporativo de PDFs de Cafetería Fadwa (ReportLab + UTF-8).

Identidad visual oficial en todos los documentos exportables: sello, razón social,
RUT, sucursal/localidad, título, período, glosa, tablas con wrapping y pie
«Página X de Y». Fuentes TrueType embebidas (DejaVu) para tildes y ñ.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from .. import formato_numerico

from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ZONA = ZoneInfo("America/Santiago")

# Paleta oficial Fadwa
CAFE = colors.HexColor("#362114")
DORADO = colors.HexColor("#b69143")
TEAL = colors.HexColor("#307f80")
CREMA = colors.HexColor("#f8f4eb")
CREMA_FILA = colors.HexColor("#f8f4eb")
BLANCO = colors.white
GRIS = colors.HexColor("#5a4a3a")

_DIR = Path(__file__).resolve().parent
_FUENTES = _DIR / "recursos" / "fuentes"
_LOGO_CANDIDATOS = (
    _DIR / "recursos" / "insignia-96.png",
    _DIR.parent.parent / "frontend" / "public" / "insignia-96.png",
)
_RUT_OK = re.compile(r"^\d{7,8}-[\dkK]$")

_FUENTES_REGISTRADAS = False
_FUENTE = "Helvetica"
_FUENTE_BOLD = "Helvetica-Bold"


@dataclass(frozen=True)
class IdentidadDocumento:
    """Datos de empresa/sucursal leídos de PostgreSQL; nunca inventados."""

    razon_social: str
    rut: str
    sucursal_nombre: str
    localidad: str
    usuario_emisor: str | None = None


def reparar_texto_empresa(texto: str | None) -> str:
    """Sanea mojibake / `?` por acentos (Cafeter?a, Chill?n, CafeterÃ­a)."""
    t = texto or ""
    if not t:
        return t
    t = re.sub(r"Cafeter\?a", "Cafetería", t, flags=re.IGNORECASE)
    t = re.sub(r"Chill\?n", "Chillán", t, flags=re.IGNORECASE)
    for malo, bueno in (
        ("CafeterÃ­a", "Cafetería"),
        ("ChillÃ¡n", "Chillán"),
        ("cafÃ©", "café"),
        ("CafÃ©", "Café"),
        ("Ã­", "í"),
        ("Ã¡", "á"),
        ("Ã©", "é"),
        ("Ã³", "ó"),
        ("Ãº", "ú"),
        ("Ã±", "ñ"),
    ):
        t = t.replace(malo, bueno)
    return t


def normalizar_razon_social(razon: str | None) -> str:
    """Omite relleno «Empresa pendiente…»; fallback a Cafetería Fadwa."""
    r = reparar_texto_empresa((razon or "").strip())
    if not r or r.lower().startswith("empresa pendiente"):
        return "Cafetería Fadwa"
    return r


def normalizar_rut(rut: str | None) -> str:
    """Devuelve RUT solo si es chileno válido; omite pendiente-/sintetico-."""
    r = (rut or "").strip()
    if not r:
        return ""
    low = r.lower()
    if low.startswith("pendiente-") or low.startswith("sintetico-") or low.startswith("sintético-"):
        return ""
    limpio = r.replace(".", "").replace(" ", "")
    if not _RUT_OK.match(limpio):
        return ""
    return r


def cargar_identidad(conexion, empresa_id: str, sucursal_id: str | None = None, *,
                     usuario: str | None = None) -> IdentidadDocumento:
    """Lee razón social, RUT y sucursal/localidad desde `empresas` y `sucursales`."""
    emp = conexion.execute(
        "SELECT razon_social, rut FROM empresas WHERE id = %s", (empresa_id,)
    ).fetchone()
    if not emp:
        raise LookupError(f"empresa no encontrada: {empresa_id}")
    razon, rut = emp[0], emp[1]
    nombre_suc, localidad = "", ""
    if sucursal_id:
        suc = conexion.execute(
            "SELECT nombre, COALESCE(localidad, '') FROM sucursales "
            "WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        if suc:
            nombre_suc, localidad = suc[0], suc[1] or ""
    return IdentidadDocumento(
        razon_social=normalizar_razon_social(razon),
        rut=normalizar_rut(rut),
        sucursal_nombre=nombre_suc or (sucursal_id or ""),
        localidad=localidad,
        usuario_emisor=usuario,
    )


def _registrar_fuentes() -> None:
    global _FUENTES_REGISTRADAS, _FUENTE, _FUENTE_BOLD
    if _FUENTES_REGISTRADAS:
        return
    candidatos = [
        (_FUENTES / "DejaVuSans.ttf", _FUENTES / "DejaVuSans-Bold.ttf"),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
         Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")),
    ]
    for regular, bold in candidatos:
        if regular.is_file() and bold.is_file():
            pdfmetrics.registerFont(TTFont("FadwaSans", str(regular)))
            pdfmetrics.registerFont(TTFont("FadwaSans-Bold", str(bold)))
            _FUENTE = "FadwaSans"
            _FUENTE_BOLD = "FadwaSans-Bold"
            _FUENTES_REGISTRADAS = True
            return
    # Fallback Helvetica (sin UTF-8 completo): solo si no hay TTF en el entorno.
    _FUENTES_REGISTRADAS = True


def _logo_path() -> Path | None:
    for p in _LOGO_CANDIDATOS:
        if p.is_file():
            return p
    return None


def _ahora_clt() -> str:
    return datetime.now(ZONA).strftime("%d/%m/%Y %H:%M CLT")


def formatear_fecha_hora_clt(valor: Any) -> str:
    """Fecha/hora en Chile: `24/12/2026 15:04 CLT`. Acepta datetime, ISO o vacío (→ ahora)."""
    if valor is None or valor == "":
        return _ahora_clt()
    if isinstance(valor, datetime):
        dt = valor if valor.tzinfo else valor.replace(tzinfo=ZONA)
        return dt.astimezone(ZONA).strftime("%d/%m/%Y %H:%M CLT")
    try:
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZONA)
        return dt.astimezone(ZONA).strftime("%d/%m/%Y %H:%M CLT")
    except ValueError:
        return str(valor)


def _esc(texto: Any) -> str:
    t = "" if texto is None else str(texto)
    return (
        t.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def formato_pesos(valor: Any) -> str:
    """Pesos chilenos: $24.980. Acepta int/float/Decimal o texto numérico."""
    if valor is None or valor == "":
        return "—"
    try:
        if isinstance(valor, str):
            v = valor.strip().replace("$", "").replace(".", "").replace(",", ".")
            n = int(Decimal(v).to_integral_value())
        else:
            n = int(Decimal(str(valor)).to_integral_value())
    except (InvalidOperation, ValueError, TypeError):
        return str(valor)
    return formato_numerico.moneda_pantalla(n, formato_numerico.actual())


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
    if not t:
        return None
    try:
        if "," in t and "." in t:
            t = t.replace(".", "").replace(",", ".")
        elif "," in t:
            t = t.replace(",", ".")
        d = Decimal(t)
        return int(d) if d == d.to_integral_value() else float(d)
    except (InvalidOperation, ValueError):
        return None


def _parece_conteo(encabezado: str) -> bool:
    """Cantidades/porcentajes: numéricos, pero nunca formato moneda."""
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
              "débito", "debito", "fiado", "subtotal", "total $", "($)")
    return any(k in h for k in claves)


def _parece_numero(encabezado: str) -> bool:
    h = (encabezado or "").lower()
    if _parece_moneda(h) or _parece_conteo(h):
        return True
    claves = ("saldo", "mínimo", "minimo", "n°", "nº", "no apto", "contenido", "bodega", "cocina", "total")
    return any(k in h for k in claves)


def _celda_parrafo(valor: Any, estilo: ParagraphStyle, *, moneda: bool = False,
                   numerico: bool = False) -> Paragraph | str:
    if valor is None or valor == "":
        return Paragraph("—", estilo)
    if moneda:
        num = _a_numero(valor)
        texto = formato_pesos(num if num is not None else valor)
        return Paragraph(_esc(texto), estilo)
    if numerico:
        num = _a_numero(valor)
        if num is not None:
            if isinstance(num, float):
                texto = f"{num:.4f}".rstrip("0").rstrip(".").replace(".", ",")
            else:
                texto = f"{num:,}".replace(",", ".")
            return Paragraph(_esc(texto), estilo)
    return Paragraph(_esc(valor), estilo)


def _estilos(*, tabla_pt: float = 7.5) -> dict[str, ParagraphStyle]:
    _registrar_fuentes()
    base = getSampleStyleSheet()
    lead = tabla_pt + 1.0
    return {
        "marca": ParagraphStyle(
            "FadwaMarca", parent=base["Normal"], fontName=_FUENTE_BOLD,
            fontSize=14, textColor=CAFE, leading=17, splitLongWords=0,
        ),
        "subtitulo": ParagraphStyle(
            "FadwaSub", parent=base["Normal"], fontName=_FUENTE,
            fontSize=9, textColor=TEAL, leading=12, splitLongWords=0,
        ),
        "meta": ParagraphStyle(
            "FadwaMeta", parent=base["Normal"], fontName=_FUENTE,
            fontSize=8, textColor=GRIS, leading=11, splitLongWords=0,
        ),
        "titulo": ParagraphStyle(
            "FadwaTitulo", parent=base["Normal"], fontName=_FUENTE_BOLD,
            fontSize=13, textColor=CAFE, leading=16, spaceBefore=2, spaceAfter=4,
            splitLongWords=0,
        ),
        "glosa_etiq": ParagraphStyle(
            "FadwaGlosaE", parent=base["Normal"], fontName=_FUENTE,
            fontSize=7, textColor=GRIS, leading=9, alignment=TA_CENTER, splitLongWords=0,
        ),
        "glosa_val": ParagraphStyle(
            "FadwaGlosaV", parent=base["Normal"], fontName=_FUENTE_BOLD,
            fontSize=10, textColor=CAFE, leading=12, alignment=TA_CENTER, splitLongWords=0,
        ),
        "th": ParagraphStyle(
            "FadwaTH", parent=base["Normal"], fontName=_FUENTE_BOLD,
            fontSize=tabla_pt, textColor=CREMA, leading=lead, alignment=TA_LEFT,
            splitLongWords=0,
        ),
        "td": ParagraphStyle(
            "FadwaTD", parent=base["Normal"], fontName=_FUENTE,
            fontSize=tabla_pt, textColor=CAFE, leading=lead, alignment=TA_LEFT,
            splitLongWords=0,
        ),
        "td_num": ParagraphStyle(
            "FadwaTDN", parent=base["Normal"], fontName=_FUENTE,
            fontSize=tabla_pt, textColor=CAFE, leading=lead, alignment=TA_RIGHT,
            splitLongWords=0,
        ),
        "firma": ParagraphStyle(
            "FadwaFirma", parent=base["Normal"], fontName=_FUENTE,
            fontSize=9, textColor=CAFE, leading=12, alignment=TA_CENTER, splitLongWords=0,
        ),
        "cuerpo": ParagraphStyle(
            "FadwaCuerpo", parent=base["Normal"], fontName=_FUENTE,
            fontSize=9, textColor=CAFE, leading=12, splitLongWords=0,
        ),
        "cuerpo_der": ParagraphStyle(
            "FadwaCuerpoDer", parent=base["Normal"], fontName=_FUENTE,
            fontSize=9, textColor=CAFE, leading=12, alignment=TA_RIGHT, splitLongWords=0,
        ),
        "cuerpo_bold": ParagraphStyle(
            "FadwaCuerpoB", parent=base["Normal"], fontName=_FUENTE_BOLD,
            fontSize=9, textColor=CAFE, leading=12, splitLongWords=0,
        ),
    }


def _ancho_texto(texto: str, fuente: str, size: float) -> float:
    return pdfmetrics.stringWidth(texto or "", fuente, size)


def _anchos_columnas(
    encabezado: list[str],
    filas: list[list],
    monedas: list[bool],
    numeros: list[bool],
    ancho_util: float,
    *,
    font_size: float,
) -> list[float]:
    """Anchos por stringWidth: montos/fechas/cantidades no se recortan; texto largo wrapea por palabras."""
    _registrar_fuentes()
    n = len(encabezado)
    pad = 6.0
    mins: list[float] = []
    for i, h in enumerate(encabezado):
        # Ancho mínimo = palabra más larga del encabezado (sin cortar a mitad).
        palabras = [p for p in (h or "").split() if p] or [h or "·"]
        need = max(_ancho_texto(p, _FUENTE_BOLD, font_size) for p in palabras) + pad
        if monedas[i]:
            need = max(need, _ancho_texto("$999.999", _FUENTE, font_size) + pad)
        elif numeros[i]:
            need = max(need, _ancho_texto("999.999,99", _FUENTE, font_size) + pad)
        if "fecha" in (h or "").lower():
            need = max(need, _ancho_texto("24-12-2026", _FUENTE, font_size) + pad)
        if "hora" in (h or "").lower():
            need = max(need, _ancho_texto("23:59", _FUENTE, font_size) + pad)
        # Muestra de datos (sin forzar columnas de texto largo al máximo medido).
        if monedas[i] or numeros[i] or "fecha" in (h or "").lower() or "hora" in (h or "").lower():
            for fila in filas[:60]:
                if i >= len(fila) or fila[i] in (None, ""):
                    continue
                if monedas[i]:
                    s = formato_pesos(fila[i])
                else:
                    num = _a_numero(fila[i])
                    if num is not None and isinstance(num, float):
                        s = f"{num:.4f}".rstrip("0").rstrip(".").replace(".", ",")
                    elif num is not None:
                        s = f"{num:,}".replace(",", ".")
                    else:
                        s = str(fila[i])
                need = max(need, _ancho_texto(s, _FUENTE, font_size) + pad)
        else:
            # Texto largo: mínimo del encabezado; techo relativo para dejar sitio a montos.
            need = max(need, 28)
        mins.append(need)

    total = sum(mins)
    if total <= ancho_util + 0.5:
        extra = ancho_util - total
        flex = [i for i in range(n) if not monedas[i] and not numeros[i]]
        if flex and extra > 0:
            for i in flex:
                mins[i] += extra / len(flex)
        elif extra > 0:
            for i in range(n):
                mins[i] += extra / n
        return mins

    # Encoge solo columnas de texto; preserva mínimos de montos/números/fechas.
    fijo_idx = [i for i in range(n) if monedas[i] or numeros[i]
                or "fecha" in (encabezado[i] or "").lower()
                or "hora" in (encabezado[i] or "").lower()]
    flex_idx = [i for i in range(n) if i not in fijo_idx]
    fijo = sum(mins[i] for i in fijo_idx)
    resto = max(ancho_util - fijo, len(flex_idx) * 22.0)
    if flex_idx:
        # Pesos relativos por mínimo actual
        peso = sum(mins[i] for i in flex_idx) or 1
        for i in flex_idx:
            mins[i] = max(22.0, resto * (mins[i] / peso))
    # Si aún no cabe (muchas columnas fijas), escala proporcional todo con piso suave.
    total = sum(mins)
    if total > ancho_util:
        factor = ancho_util / total
        mins = [max(18.0, w * factor) for w in mins]
        # Re-normaliza a ancho_util exacto
        s = sum(mins) or 1
        mins = [w * (ancho_util / s) for w in mins]
    return mins


def _encabezado_flowables(
    estilos: dict[str, ParagraphStyle],
    identidad: IdentidadDocumento | None,
    titulo: str,
    *,
    periodo: str | None = None,
    ancho: float,
) -> list:
    logo = _logo_path()
    izq = []
    if logo:
        img = Image(str(logo), width=14 * mm, height=14 * mm, kind="proportional")
        izq.append(img)
    marca = [
        Paragraph("Cafetería Fadwa · Café Cultura", estilos["marca"]),
        Paragraph("Documento interno · No tributario", estilos["subtitulo"]),
    ]
    if identidad:
        razon = identidad.razon_social or "Cafetería Fadwa"
        if identidad.rut:
            marca.append(Paragraph(
                f"<b>{_esc(razon)}</b> · RUT {_esc(identidad.rut)}",
                estilos["meta"],
            ))
        else:
            marca.append(Paragraph(f"<b>{_esc(razon)}</b>", estilos["meta"]))
        suc = identidad.sucursal_nombre
        if identidad.localidad:
            suc = f"{suc} · {identidad.localidad}" if suc else identidad.localidad
        if suc:
            marca.append(Paragraph(f"Sucursal / Local: {_esc(suc)}", estilos["meta"]))
    marca.append(Paragraph(f"Emisión: {_esc(_ahora_clt())}", estilos["meta"]))
    if periodo:
        marca.append(Paragraph(f"Período / filtros: {_esc(periodo)}", estilos["meta"]))

    cab = Table(
        [[izq[0] if izq else "", marca]],
        colWidths=[18 * mm, max(40 * mm, ancho - 22 * mm)],
    )
    cab.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LINEBELOW", (0, 0), (-1, -1), 1.2, DORADO),
    ]))
    return [cab, Spacer(1, 3 * mm), Paragraph(_esc(titulo), estilos["titulo"])]


def _glosa_flowables(
    estilos: dict[str, ParagraphStyle],
    glosa: Sequence[tuple[str, str]] | None,
    ancho: float,
) -> list:
    if not glosa:
        return []
    n = len(glosa)
    col_w = ancho / n
    fila_e = [Paragraph(_esc(e), estilos["glosa_etiq"]) for e, _ in glosa]
    fila_v = [Paragraph(_esc(v), estilos["glosa_val"]) for _, v in glosa]
    t = Table([fila_e, fila_v], colWidths=[col_w] * n)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CREMA),
        ("BOX", (0, 0), (-1, -1), 0.6, DORADO),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, DORADO),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return [Spacer(1, 2 * mm), t, Spacer(1, 3 * mm)]


class _CanvasNumerado(pdf_canvas.Canvas):
    """Una sola pasada: guarda el estado de cada página y al final escribe «Página X de Y»."""

    def __init__(self, *args, identidad: IdentidadDocumento | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._identidad = identidad
        self._estados: list[dict] = []

    def showPage(self):
        self._estados.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._estados)
        for estado in self._estados:
            self.__dict__.update(estado)
            self._dibujar_pie(total)
            pdf_canvas.Canvas.showPage(self)
        pdf_canvas.Canvas.save(self)

    def _dibujar_pie(self, total: int):
        _registrar_fuentes()
        page = self._pageNumber
        y = 10 * mm
        ancho = self._pagesize[0]
        self.setStrokeColor(DORADO)
        self.setLineWidth(0.6)
        margen = 12 * mm
        self.line(margen, y + 6 * mm, ancho - margen, y + 6 * mm)
        self.setFont(_FUENTE, 7)
        self.setFillColor(GRIS)
        emisor = ""
        if self._identidad and self._identidad.usuario_emisor:
            emisor = f" · Emitido por {self._identidad.usuario_emisor}"
        izq = f"Documento interno · Cafetería Fadwa · No tributario{emisor}"
        der = f"Página {page} de {total}"
        self.drawString(margen, y, izq[:90])
        self.drawRightString(ancho - margen, y, der)


def _respuesta_pdf(nombre: str, contenido: bytes) -> Response:
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def _caja_vacio(estilos: dict[str, ParagraphStyle], mensaje: str, ancho: float) -> Table:
    """Caja estilizada cuando no hay filas (nunca tabla en blanco ni línea punteada)."""
    vacio = ParagraphStyle(
        "FadwaVacio", parent=estilos["cuerpo"], fontName=_FUENTE_BOLD,
        fontSize=10, textColor=TEAL, leading=14, alignment=TA_CENTER,
    )
    t = Table([[Paragraph(_esc(mensaje), vacio)]], colWidths=[ancho])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CREMA),
        ("BOX", (0, 0), (-1, -1), 1.2, DORADO),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def documento_tabla_pdf(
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
) -> Response:
    """PDF corporativo tabular. Sin tope de filas; orientación automática si no se indica."""
    _registrar_fuentes()
    n_cols = max(1, len(encabezado))
    # >= 8 columnas → A4 horizontal (Kardex 9, Inventario 15, Movimientos 16).
    usar_horizontal = orientacion == "landscape" or (orientacion is None and n_cols >= 8)
    if usar_horizontal:
        pagesize = landscape(A4)
        margen = 10 * mm
    else:
        pagesize = A4
        margen = 12 * mm

    # Tipografía compacta en tablas muy anchas.
    tabla_pt = 6.5 if n_cols >= 12 else (7.0 if n_cols >= 8 else 7.5)
    estilos = _estilos(tabla_pt=tabla_pt)
    ancho_util = pagesize[0] - 2 * margen
    msg_vacio = mensaje_vacio or "Sin registros en el período consultado"

    monedas = [_parece_moneda(h) for h in encabezado]
    numeros = [_parece_numero(h) or monedas[i] for i, h in enumerate(encabezado)]
    col_widths = _anchos_columnas(
        encabezado, filas, monedas, numeros, ancho_util, font_size=tabla_pt,
    )
    pad_h = 3 if n_cols >= 12 else 3.5

    story_cuerpo: list = []
    if not filas:
        # Cabecera de columnas + caja de vacío (no tabla hueca).
        if encabezado:
            head_only = Table(
                [[Paragraph(_esc(h), estilos["th"]) for h in encabezado]],
                colWidths=col_widths,
            )
            head_only.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), CAFE),
                ("TEXTCOLOR", (0, 0), (-1, 0), CREMA),
                ("FONTNAME", (0, 0), (-1, 0), _FUENTE_BOLD),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
                ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
            ]))
            story_cuerpo.append(head_only)
            story_cuerpo.append(Spacer(1, 2 * mm))
        story_cuerpo.append(_caja_vacio(estilos, msg_vacio, ancho_util))
    else:
        head = [Paragraph(_esc(h), estilos["th"]) for h in encabezado]
        data = [head]
        for fila in filas:
            fila = list(fila) + [None] * (n_cols - len(fila))
            row = []
            for i in range(n_cols):
                est = estilos["td_num"] if (monedas[i] or numeros[i]) else estilos["td"]
                row.append(_celda_parrafo(
                    fila[i] if i < len(fila) else None,
                    est,
                    moneda=monedas[i],
                    numerico=numeros[i] and not monedas[i],
                ))
            data.append(row)

        tabla = Table(data, colWidths=col_widths, repeatRows=1)
        estilo_tabla = [
            ("BACKGROUND", (0, 0), (-1, 0), CAFE),
            ("TEXTCOLOR", (0, 0), (-1, 0), CREMA),
            ("FONTNAME", (0, 0), (-1, 0), _FUENTE_BOLD),
            ("FONTSIZE", (0, 0), (-1, -1), tabla_pt),
            ("ALIGN", (0, 0), (-1, 0), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.25, DORADO),
            ("LEFTPADDING", (0, 0), (-1, -1), pad_h),
            ("RIGHTPADDING", (0, 0), (-1, -1), pad_h),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ]
        for i, es_num in enumerate(numeros):
            if es_num:
                estilo_tabla.append(("ALIGN", (i, 1), (i, -1), "RIGHT"))
        for r in range(1, len(data)):
            if r % 2 == 0:
                estilo_tabla.append(("BACKGROUND", (0, r), (-1, r), CREMA_FILA))
        tabla.setStyle(TableStyle(estilo_tabla))
        story_cuerpo.append(tabla)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=margen,
        rightMargin=margen,
        topMargin=12 * mm,
        bottomMargin=18 * mm,
        title=titulo,
        author="Cafetería Fadwa",
    )
    story = []
    story.extend(_encabezado_flowables(estilos, identidad, titulo, periodo=periodo, ancho=ancho_util))
    story.extend(_glosa_flowables(estilos, glosa, ancho_util))
    story.extend(story_cuerpo)

    def _canvas(*args, **kwargs):
        return _CanvasNumerado(*args, identidad=identidad, **kwargs)

    doc.build(story, canvasmaker=_canvas)
    return _respuesta_pdf(nombre, buf.getvalue())


def documento_corte_pdf(
    nombre: str,
    datos: dict,
    *,
    identidad: IdentidadDocumento | None = None,
) -> Response:
    """Corte X/Z formal: montos en pesos, horarios, débito, firmas. No tabla Campo|Valor."""
    _registrar_fuentes()
    estilos = _estilos()
    pagesize = A4
    margen = 16 * mm
    ancho = pagesize[0] - 2 * margen
    medio = datos.get("por_medio_clp") or {}
    etiqueta = datos.get("etiqueta") or "Corte de caja"

    def _hora(v) -> str:
        if not v:
            return "—"
        if isinstance(v, datetime):
            return v.astimezone(ZONA).strftime("%d/%m/%Y %H:%M")
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(ZONA).strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return str(v)

    glosa = [
        ("Ventas", str(datos.get("cantidad_ventas") or 0)),
        ("Total ventas", formato_pesos(datos.get("total_ventas_clp"))),
        ("Ticket prom.", formato_pesos(datos.get("ticket_promedio_clp"))),
        ("Arqueo", formato_pesos(datos.get("diferencia_arqueo_clp")) if datos.get("diferencia_arqueo_clp") is not None else "Pendiente"),
    ]

    lineas = [
        ("Caja", datos.get("caja") or "—"),
        ("Fecha de negocio", str(datos.get("fecha_negocio") or "—")),
        ("Estado del turno", datos.get("estado_turno") or "—"),
        ("Abierto por", datos.get("abierto_por") or "—"),
        ("Apertura", _hora(datos.get("abierto_en"))),
        ("Cierre", _hora(datos.get("cerrado_en")) if datos.get("cerrado_en") else "—"),
        ("Fondo inicial", formato_pesos(datos.get("fondo_inicial_clp"))),
        ("Efectivo", formato_pesos(medio.get("efectivo"))),
        ("Débito", formato_pesos(medio.get("debito"))),
        ("Tarjeta (crédito)", formato_pesos(medio.get("credito_tarjeta"))),
        ("Transferencia", formato_pesos(medio.get("transferencia"))),
        ("Fiado", formato_pesos(medio.get("fiado"))),
        ("Ingresos", formato_pesos(datos.get("ingresos_clp"))),
        ("Egresos", formato_pesos(datos.get("egresos_clp"))),
        ("Retiros", formato_pesos(datos.get("retiros_clp"))),
        ("Cantidad de ventas", str(datos.get("cantidad_ventas") or 0)),
        ("Total ventas", formato_pesos(datos.get("total_ventas_clp"))),
        ("Ticket promedio", formato_pesos(datos.get("ticket_promedio_clp"))),
        ("Anulaciones / devoluciones", formato_pesos(datos.get("anulaciones_devoluciones_clp"))),
        ("Efectivo esperado", formato_pesos(datos.get("efectivo_esperado_clp"))),
        ("Efectivo contado", formato_pesos(datos.get("efectivo_contado_clp"))),
        ("Diferencia de arqueo", formato_pesos(datos.get("diferencia_arqueo_clp"))),
    ]

    cuerpo = []
    for etiq, val in lineas:
        cuerpo.append([
            Paragraph(_esc(etiq), estilos["cuerpo_bold"]),
            Paragraph(_esc(val), estilos["cuerpo_der"]),
        ])
    tabla = Table(cuerpo, colWidths=[ancho * 0.55, ancho * 0.45])
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BLANCO),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [BLANCO, CREMA_FILA]),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, DORADO),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, CAFE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    firmas = Table(
        [[
            Paragraph("_________________________<br/>Cajero / Cajera", estilos["firma"]),
            Paragraph("_________________________<br/>Supervisor / Gerencia", estilos["firma"]),
        ]],
        colWidths=[ancho * 0.5, ancho * 0.5],
    )
    firmas.setStyle(TableStyle([
        ("TOPPADDING", (0, 0), (-1, -1), 18),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=pagesize,
        leftMargin=margen, rightMargin=margen,
        topMargin=14 * mm, bottomMargin=18 * mm,
        title=etiqueta, author="Cafetería Fadwa",
    )
    story = []
    story.extend(_encabezado_flowables(estilos, identidad, etiqueta, ancho=ancho))
    story.extend(_glosa_flowables(estilos, glosa, ancho))
    story.append(tabla)
    story.append(Spacer(1, 8 * mm))
    story.append(KeepTogether([firmas]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Documento interno de cuadratura de caja. No constituye boleta, factura ni documento tributario.",
        estilos["meta"],
    ))

    def _canvas(*args, **kwargs):
        return _CanvasNumerado(*args, identidad=identidad, **kwargs)

    doc.build(story, canvasmaker=_canvas)
    return _respuesta_pdf(nombre, buf.getvalue())

def documento_voucher_pdf(
    nombre: str,
    titulo: str,
    *,
    identidad: IdentidadDocumento | None = None,
    meta: Sequence[tuple[str, str]] | None = None,
    encabezado: list[str] | None = None,
    filas: list[list] | None = None,
    totales: Sequence[tuple[str, str]] | None = None,
    notas: Sequence[str] | None = None,
    firmas: Sequence[str] | None = None,
    leyenda: str | None = None,
    orientacion: str | None = None,
    mensaje_vacio: str | None = None,
) -> Response:
    """PDF de voucher/comprobante corporativo: membrete, meta, tabla, totales, firmas y leyenda."""
    _registrar_fuentes()
    estilos = _estilos()
    pagesize = landscape(A4) if orientacion == "landscape" else A4
    margen = 14 * mm
    ancho = pagesize[0] - 2 * margen

    story: list = []
    story.extend(_encabezado_flowables(estilos, identidad, titulo, ancho=ancho))
    if meta:
        cuerpo_meta = []
        for etiq, val in meta:
            cuerpo_meta.append([
                Paragraph(_esc(etiq), estilos["cuerpo_bold"]),
                Paragraph(_esc(val), estilos["cuerpo_der"]),
            ])
        t_meta = Table(cuerpo_meta, colWidths=[ancho * 0.4, ancho * 0.6])
        t_meta.setStyle(TableStyle([
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [BLANCO, CREMA_FILA]),
            ("LINEBELOW", (0, 0), (-1, -1), 0.25, DORADO),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 3 * mm))

    if encabezado:
        monedas = [_parece_moneda(h) for h in encabezado]
        numeros = [_parece_numero(h) or monedas[i] for i, h in enumerate(encabezado)]
        data_filas = filas or []
        col_w = _anchos_columnas(encabezado, data_filas, monedas, numeros, ancho, font_size=7.5)
        if not data_filas:
            head_only = Table(
                [[Paragraph(_esc(h), estilos["th"]) for h in encabezado]],
                colWidths=col_w,
            )
            head_only.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), CAFE),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(head_only)
            story.append(Spacer(1, 2 * mm))
            story.append(_caja_vacio(estilos, mensaje_vacio or "Sin líneas en este documento", ancho))
        else:
            head = [Paragraph(_esc(h), estilos["th"]) for h in encabezado]
            data = [head]
            n_cols = len(encabezado)
            for fila in data_filas:
                fila = list(fila) + [None] * (n_cols - len(fila))
                row = []
                for i in range(n_cols):
                    est = estilos["td_num"] if (monedas[i] or numeros[i]) else estilos["td"]
                    row.append(_celda_parrafo(
                        fila[i], est, moneda=monedas[i],
                        numerico=numeros[i] and not monedas[i],
                    ))
                data.append(row)
            tabla = Table(data, colWidths=col_w, repeatRows=1)
            estilo_t = [
                ("BACKGROUND", (0, 0), (-1, 0), CAFE),
                ("TEXTCOLOR", (0, 0), (-1, 0), CREMA),
                ("GRID", (0, 0), (-1, -1), 0.25, DORADO),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]
            for i, es_num in enumerate(numeros):
                if es_num:
                    estilo_t.append(("ALIGN", (i, 1), (i, -1), "RIGHT"))
            for r in range(1, len(data)):
                if r % 2 == 0:
                    estilo_t.append(("BACKGROUND", (0, r), (-1, r), CREMA_FILA))
            tabla.setStyle(TableStyle(estilo_t))
            story.append(tabla)
        story.append(Spacer(1, 3 * mm))

    if totales:
        cuerpo_tot = [[
            Paragraph(_esc(e), estilos["cuerpo_bold"]),
            Paragraph(_esc(v), estilos["cuerpo_der"]),
        ] for e, v in totales]
        t_tot = Table(cuerpo_tot, colWidths=[ancho * 0.55, ancho * 0.45])
        t_tot.setStyle(TableStyle([
            ("LINEABOVE", (0, 0), (-1, 0), 1.0, CAFE),
            ("LINEBELOW", (0, -1), (-1, -1), 1.0, CAFE),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t_tot)
        story.append(Spacer(1, 3 * mm))

    if notas:
        for n in notas:
            story.append(Paragraph(_esc(n), estilos["cuerpo"]))
        story.append(Spacer(1, 2 * mm))

    if firmas:
        n = len(firmas)
        col = ancho / n
        celdas = [
            Paragraph(f"_________________________<br/>{_esc(f)}", estilos["firma"])
            for f in firmas
        ]
        t_f = Table([celdas], colWidths=[col] * n)
        t_f.setStyle(TableStyle([
            ("TOPPADDING", (0, 0), (-1, -1), 16),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ]))
        story.append(KeepTogether([t_f]))
        story.append(Spacer(1, 3 * mm))

    if leyenda:
        story.append(Paragraph(_esc(leyenda), estilos["meta"]))
    else:
        story.append(Paragraph(
            "Documento interno · Cafetería Fadwa · No tributario.",
            estilos["meta"],
        ))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=pagesize,
        leftMargin=margen, rightMargin=margen,
        topMargin=12 * mm, bottomMargin=18 * mm,
        title=titulo, author="Cafetería Fadwa",
    )

    def _canvas(*args, **kwargs):
        return _CanvasNumerado(*args, identidad=identidad, **kwargs)

    doc.build(story, canvasmaker=_canvas)
    return _respuesta_pdf(nombre, buf.getvalue())
