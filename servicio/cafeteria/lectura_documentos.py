"""Lectura inteligente de documentos para bodega: factura/guía/XML y hoja de conteo.

Reutiliza `servicio.ted` (timbre SII PDF417) y `servicio.vision` (Gemini / OpenAI
compatible). El XML DTE se parsea de forma determinista con defusedxml vía
`importacion_productos` (sin costo de IA).

Nada de esto escribe inventario: solo sugiere proveedor, líneas e insumos para
que la persona valide y confirme con los flujos reales de recepción/conteo.
"""
from __future__ import annotations

import base64
import difflib
import re
import time
import unicodedata
from .. import importacion_productos as importacion
from .. import ted as ted_mod
from .. import vision
from ..facturas_proveedor import tipo_real

MAX_ARCHIVO = 15 * 1024 * 1024
MIME_IMAGEN = ("image/jpeg", "image/png", "image/webp")
MIME_PDF = ("application/pdf",)
MIME_XML = ("application/xml", "text/xml")
MIME_LECTURA = MIME_IMAGEN + MIME_PDF + MIME_XML
MIME_CONTEO = MIME_IMAGEN + MIME_PDF

TIPOS_RECEPCION = {
    **importacion.TIPOS_DTE,
    **importacion.TIPOS_NOTA_CREDITO,
    52: "Guía de despacho electrónica",
}

AVISO_VISION_APAGADA = (
    "Lectura por visión no configurada en este entorno; puedes subir el XML del SII o completar manualmente"
)
AVISO_VISION_FALLO = "La lectura automática de líneas no respondió; revisa el timbre y completa a mano si hace falta."

UMBRAL_ALTA = 0.92
UMBRAL_MEDIA = 0.72
UMBRAL_PROVEEDOR = 0.78

INSTRUCCIONES_CONTEO = """Eres un transcriptor de hojas de conteo de inventario (listas físicas o planillas impresas).
Devuelve SOLO un JSON con esta forma exacta:
{"filas": [{"descripcion": string, "cantidad": número | null, "unidad": string | null}]}
Reglas:
- Transcribe solo lo que se ve. Si una cantidad no se lee con claridad, usa null. NUNCA inventes cantidades.
- Incluye cada ítem legible (nombre del insumo y cantidad contada).
- unidad solo si aparece impresa (g, ml, u, kg, caja, etc.); si no, null.
- Números sin separador de miles (12500, no 12.500). Máximo 200 filas."""

_TXT = {"type": "STRING", "nullable": True}
_NUM = {"type": "NUMBER", "nullable": True}
ESQUEMA_CONTEO = {
    "type": "OBJECT",
    "properties": {
        "filas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "descripcion": {"type": "STRING"},
                    "cantidad": _NUM,
                    "unidad": _TXT,
                },
                "required": ["descripcion"],
            },
        },
    },
    "required": ["filas"],
}


class DocumentoIlegible(Exception):
    """422: el archivo no se puede usar para lectura."""


class LecturaVisionFallida(Exception):
    """El proveedor de visión falló; puede acompañarse de datos del TED."""

    def __init__(self, mensaje: str, ted: dict | None = None):
        super().__init__(mensaje)
        self.ted = ted


# ------------------------------------------------------------------ utilidades

def _normalizar_texto(texto: str | None) -> str:
    sin = "".join(c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sin.lower()).split())


def _es_xml(contenido: bytes, nombre: str | None, tipo_mime: str | None) -> bool:
    nombre = (nombre or "").lower()
    if nombre.endswith(".xml") or (tipo_mime or "").lower() in MIME_XML:
        return True
    cabeza = contenido.lstrip()[:200].lower()
    return cabeza.startswith(b"<?xml") or b"<dte" in cabeza or b"<enviodte" in cabeza or b"<documento" in cabeza


def _tipo_archivo(contenido: bytes, tipo_mime: str | None, nombre: str | None) -> str:
    if not contenido:
        raise DocumentoIlegible("El archivo está vacío.")
    if len(contenido) > MAX_ARCHIVO:
        raise DocumentoIlegible("El archivo es demasiado grande (máximo 15 MB).")
    if _es_xml(contenido, nombre, tipo_mime):
        return "application/xml"
    real = tipo_real(contenido)
    if real is None:
        raise DocumentoIlegible("Sube una foto (JPG, PNG o WebP), un PDF o un XML del SII.")
    declarado = (tipo_mime or "").lower().replace("image/jpg", "image/jpeg")
    if declarado and declarado not in ("application/octet-stream",) and declarado != real:
        if not (declarado.startswith("image/") and real in MIME_IMAGEN):
            raise DocumentoIlegible("El archivo no es del tipo que dice ser.")
    return real


def _confianza(puntaje: float) -> str:
    if puntaje >= UMBRAL_ALTA:
        return "alta"
    if puntaje >= UMBRAL_MEDIA:
        return "media"
    return "baja"


def _parecido(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if sorted(re.findall(r"\d+", a)) != sorted(re.findall(r"\d+", b)):
        return 0.0
    base = difflib.SequenceMatcher(None, a, b).ratio()
    pa, pb = set(a.split()), set(b.split())
    jaccard = len(pa & pb) / len(pa | pb) if pa | pb else 0.0
    contenido = 1.0 if (a in b or b in a) and min(len(a), len(b)) >= 4 else 0.0
    return max(base, jaccard, 0.8 * contenido)


def catalogo_insumos(conexion, empresa_id: str) -> list[dict]:
    filas = conexion.execute(
        "SELECT id, nombre, unidad FROM insumos WHERE empresa_id = %s AND COALESCE(activo, true) ORDER BY nombre",
        (empresa_id,),
    ).fetchall()
    return [{"insumo_id": i, "nombre": n, "unidad": u, "codigo": i} for i, n, u in filas]


def catalogo_proveedores(conexion, empresa_id: str) -> list[dict]:
    filas = conexion.execute(
        "SELECT id, rut, razon_social FROM proveedores WHERE empresa_id = %s AND activo ORDER BY razon_social",
        (empresa_id,),
    ).fetchall()
    return [{"proveedor_id": i, "rut": r, "razon_social": n} for i, r, n in filas]


def mapear_proveedor(proveedores: list[dict], emisor_rut: str | None, razon: str | None) -> dict | None:
    rut = importacion.normalizar_rut_emisor(emisor_rut)
    if rut:
        for p in proveedores:
            if importacion.normalizar_rut_emisor(p.get("rut")) == rut:
                return {**p, "confianza": "alta", "motivo": "rut"}
    nombre = _normalizar_texto(razon)
    if not nombre:
        return None
    mejor, puntaje = None, 0.0
    for p in proveedores:
        s = _parecido(nombre, _normalizar_texto(p.get("razon_social")))
        if s > puntaje:
            mejor, puntaje = p, s
    if mejor is None or puntaje < UMBRAL_PROVEEDOR:
        return None
    return {**mejor, "confianza": _confianza(puntaje), "motivo": "razon_social", "puntaje": round(puntaje, 2)}


def mapear_insumo(catalogo: list[dict], descripcion: str | None, codigo: str | None = None) -> dict:
    """Devuelve sugerencia con confianza alta|media|baja y top 3 candidatos."""
    codigo_n = _normalizar_texto(codigo)
    nombre = _normalizar_texto(descripcion)
    puntuados: list[tuple[float, dict]] = []
    for item in catalogo:
        score = 0.0
        id_n = _normalizar_texto(item.get("insumo_id"))
        nom_n = _normalizar_texto(item.get("nombre"))
        if codigo_n and (codigo_n == id_n or codigo_n == nom_n):
            score = 1.0
        elif nombre and nombre == nom_n:
            score = 1.0
        elif nombre and nombre == id_n:
            score = 0.98
        elif nombre:
            score = max(_parecido(nombre, nom_n), _parecido(nombre, id_n) * 0.95)
        if score > 0:
            puntuados.append((score, item))
    puntuados.sort(key=lambda x: (-x[0], x[1]["nombre"]))
    candidatos = [{"insumo_id": p["insumo_id"], "nombre": p["nombre"]} for _, p in puntuados[:3]]
    if not puntuados:
        return {
            "insumo_id": None,
            "insumo_nombre": None,
            "confianza": "baja",
            "candidatos": [],
            "puntaje": 0.0,
        }
    mejor_score, mejor = puntuados[0]
    confianza = _confianza(mejor_score)
    return {
        "insumo_id": mejor["insumo_id"] if confianza != "baja" else None,
        "insumo_nombre": mejor["nombre"] if confianza != "baja" else None,
        "confianza": confianza,
        "candidatos": candidatos,
        "puntaje": round(mejor_score, 2),
    }


def _precio_linea(linea: dict) -> tuple[int | None, bool]:
    """(precio_unitario_clp, calculado). No inventa: solo precio neto o total/cantidad."""
    precio = linea.get("precio_unitario_clp")
    if precio is None and linea.get("precio_neto") is not None:
        n = vision._entero(linea.get("precio_neto"))
        precio = n
    if precio is not None:
        return int(precio) if precio >= 0 else None, False
    cantidad = linea.get("cantidad")
    total = linea.get("monto_neto_clp")
    if total is None and linea.get("total_linea") is not None:
        total = vision._entero(linea.get("total_linea"))
    if cantidad and float(cantidad) > 0 and total is not None:
        return round(float(total) / float(cantidad)), True
    if linea.get("costo_unitario_clp") is not None:
        return int(linea["costo_unitario_clp"]), True
    return None, False


def _lineas_mapeadas(lineas: list[dict], catalogo: list[dict]) -> list[dict]:
    salida = []
    for bruta in lineas:
        desc = bruta.get("nombre") or bruta.get("descripcion") or bruta.get("descripcion_documento")
        mapa = mapear_insumo(catalogo, desc, bruta.get("codigo"))
        precio, calculado = _precio_linea(bruta)
        cantidad = bruta.get("cantidad")
        if cantidad is not None:
            try:
                cantidad = float(cantidad)
            except (TypeError, ValueError):
                cantidad = None
        salida.append({
            "descripcion_documento": (desc or "")[:120] or None,
            "codigo": bruta.get("codigo"),
            "cantidad": cantidad,
            "unidad": bruta.get("unidad"),
            "precio_unitario_clp": precio,
            "precio_calculado": calculado if precio is not None else False,
            "descuento": bruta.get("descuento_clp") if bruta.get("descuento_clp") is not None else bruta.get("descuento"),
            "total_linea": bruta.get("monto_neto_clp") if bruta.get("monto_neto_clp") is not None else bruta.get("total_linea"),
            "nota_manuscrita": bruta.get("nota") or bruta.get("nota_manuscrita"),
            "insumo_id": mapa["insumo_id"],
            "insumo_nombre": mapa["insumo_nombre"],
            "confianza": mapa["confianza"],
            "candidatos": mapa["candidatos"],
        })
    return salida


def _alertas_de(discrepancias: list[dict]) -> list[str]:
    return [d["mensaje"] for d in discrepancias if isinstance(d, dict) and d.get("mensaje")]


# ----------------------------------------------------------- lectura XML / foto

def _leer_xml(contenido: bytes) -> dict:
    try:
        raiz = importacion._raiz_xml(contenido)
        documentos = importacion.documentos_xml(raiz)
        if not documentos:
            raise DocumentoIlegible("El archivo no parece una factura o guía electrónica del SII.")
        if len(documentos) > 1:
            raise DocumentoIlegible(f"El archivo trae {len(documentos)} documentos. Sube uno por vez.")
        leido = importacion.leer_documento_dte(documentos[0], TIPOS_RECEPCION)
    except importacion.FacturaInvalida as error:
        # XML inválido, XXE/DOCTYPE o DTE no legible → 422 en el endpoint, nunca 500.
        raise DocumentoIlegible(str(error)) from error
    return {
        "origen": "xml",
        "documento": leido["documento"],
        "lineas": leido["lineas"],
        "ted": leido.get("ted"),
        "vision_disponible": True,
        "vision_usada": False,
        "alertas": [],
    }


def _leer_foto_pdf(contenido: bytes, tipo_mime: str, *, exigir_vision: bool = False) -> dict:
    timbre = ted_mod.leer_timbre(contenido, tipo_mime)
    documento: dict = {}
    lineas: list[dict] = []
    vision_usada = False
    alertas: list[str] = []
    vision_disponible = True

    try:
        proveedor = vision.proveedor_configurado()
    except vision.VisionNoConfigurada:
        proveedor = None

    if proveedor is None:
        vision_disponible = False
        alertas.append(AVISO_VISION_APAGADA)
        if timbre:
            documento = {
                "emisor_rut": timbre.get("emisor_rut"),
                "emisor_razon_social": None,
                "folio": timbre.get("folio"),
                "fecha_emision": timbre.get("fecha_emision"),
                "tipo_dte": timbre.get("tipo_dte"),
                "tipo_nombre": timbre.get("tipo_nombre"),
                "monto_total_clp": timbre.get("monto_total_clp"),
                "monto_neto_clp": None,
                "iva_clp": None,
                "monto_exento_clp": None,
            }
        return {
            "origen": "pdf" if tipo_mime == "application/pdf" else "foto",
            "documento": documento,
            "lineas": [],
            "ted": timbre,
            "vision_disponible": False,
            "vision_usada": False,
            "alertas": alertas,
        }

    try:
        extraido = vision.normalizar(proveedor.extraer(contenido, tipo_mime))
        documento, lineas = extraido["documento"], extraido["lineas"]
        vision_usada = True
    except vision.VisionFallida as error:
        if exigir_vision and not timbre:
            raise LecturaVisionFallida(str(error) or AVISO_VISION_FALLO, ted=timbre) from error
        alertas.append(str(error) or AVISO_VISION_FALLO)
        if not timbre:
            raise LecturaVisionFallida(str(error) or AVISO_VISION_FALLO, ted=None) from error

    if timbre:
        documento = {
            **documento,
            "emisor_rut": timbre["emisor_rut"],
            "tipo_dte": timbre["tipo_dte"],
            "tipo_nombre": timbre.get("tipo_nombre") or documento.get("tipo_nombre"),
            "folio": timbre["folio"],
            "fecha_emision": timbre.get("fecha_emision") or documento.get("fecha_emision"),
        }
        if documento.get("monto_total_clp") is None:
            documento["monto_total_clp"] = timbre.get("monto_total_clp")

    discrepancias = vision.validar(documento, lineas, timbre) if lineas or timbre else []
    alertas.extend(_alertas_de(discrepancias))
    return {
        "origen": "pdf" if tipo_mime == "application/pdf" else "foto",
        "documento": documento,
        "lineas": lineas,
        "ted": timbre,
        "vision_disponible": vision_disponible,
        "vision_usada": vision_usada,
        "alertas": alertas,
    }


def leer_documento(contenido: bytes, tipo_mime: str | None, nombre: str | None,
                   proveedores: list[dict], insumos: list[dict]) -> dict:
    """Punto de entrada recepción: XML o foto/PDF → cabecera + líneas mapeadas."""
    tipo = _tipo_archivo(contenido, tipo_mime, nombre)
    if tipo == "application/xml":
        bruto = _leer_xml(contenido)
        bruto["alertas"] = _alertas_de(vision.validar(bruto["documento"], bruto["lineas"], bruto.get("ted")))
    else:
        if tipo not in MIME_IMAGEN + MIME_PDF:
            raise DocumentoIlegible("Sube una foto (JPG, PNG o WebP), un PDF o un XML del SII.")
        bruto = _leer_foto_pdf(contenido, tipo)

    doc = bruto.get("documento") or {}
    proveedor = mapear_proveedor(proveedores, doc.get("emisor_rut"), doc.get("emisor_razon_social"))
    lineas = _lineas_mapeadas(bruto.get("lineas") or [], insumos)
    ted = bruto.get("ted")
    return {
        "origen": bruto["origen"],
        "vision_disponible": bruto.get("vision_disponible", True),
        "vision_usada": bruto.get("vision_usada", False),
        "timbre_verificado": bool(ted),
        "ted": ted,
        "documento": {
            "emisor_rut": doc.get("emisor_rut"),
            "emisor_razon_social": doc.get("emisor_razon_social"),
            "folio": doc.get("folio"),
            "fecha_emision": doc.get("fecha_emision"),
            "tipo_dte": doc.get("tipo_dte"),
            "tipo_nombre": doc.get("tipo_nombre"),
            "monto_neto_clp": doc.get("monto_neto_clp"),
            "iva_clp": doc.get("iva_clp"),
            "monto_exento_clp": doc.get("monto_exento_clp"),
            "monto_total_clp": doc.get("monto_total_clp"),
        },
        "proveedor": proveedor,
        "lineas": lineas,
        "alertas": bruto.get("alertas") or [],
        "aviso": None if bruto.get("vision_disponible", True) else AVISO_VISION_APAGADA,
    }


# --------------------------------------------------------------- hoja de conteo

def _extraer_conteo_gemini(proveedor: vision.ProveedorGemini, contenido: bytes, tipo_mime: str) -> dict:
    try:
        if tipo_mime == "application/pdf":
            imagenes = vision._png_de_pdf(contenido)
            if not imagenes:
                raise vision.VisionFallida("no se pudo leer el PDF")
            mime = "image/jpeg"
            partes = [{"text": "Transcribe esta hoja de conteo de inventario."}]
            for img in imagenes[:4]:
                partes.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(img).decode()}})
        else:
            partes = [
                {"text": "Transcribe esta hoja de conteo de inventario."},
                {"inline_data": {"mime_type": tipo_mime, "data": base64.b64encode(contenido).decode()}},
            ]
    except vision.VisionFallida:
        raise
    except Exception as error:  # noqa: BLE001
        raise vision.VisionFallida("no se pudo abrir el archivo") from error

    cuerpo = {
        "systemInstruction": {"parts": [{"text": INSTRUCCIONES_CONTEO}]},
        "contents": [{"role": "user", "parts": partes}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseSchema": ESQUEMA_CONTEO,
        },
    }
    ultimo: Exception | None = None
    for modelo in proveedor.modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        for intento in range(2):
            try:
                r = proveedor.post(url, {"x-goog-api-key": proveedor.clave}, cuerpo)
                texto = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
                return vision._json_de_texto(texto)
            except vision.VisionFallida as error:
                ultimo = error
                if error.transitoria and intento == 0:
                    time.sleep(getattr(proveedor, "espera_reintento", 2.0))
                    continue
                break
            except (KeyError, IndexError, TypeError) as error:
                ultimo = error
                break
    if isinstance(ultimo, vision.VisionFallida):
        raise ultimo
    raise vision.VisionFallida("respuesta inesperada del proveedor de visión")


def _extraer_conteo_openai(proveedor: vision.ProveedorOpenAI, contenido: bytes, tipo_mime: str) -> dict:
    imagenes = vision._png_de_pdf(contenido) if tipo_mime == "application/pdf" else [contenido]
    mime = "image/jpeg" if tipo_mime == "application/pdf" else tipo_mime
    partes = [{"type": "text", "text": "Transcribe esta hoja de conteo de inventario."}] + [
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(i).decode()}", "detail": "high"}}
        for i in imagenes
    ]
    r = proveedor.post(f"{proveedor.url_base}/chat/completions", {"Authorization": f"Bearer {proveedor.clave}"}, {
        "model": proveedor.modelo, "temperature": 0, "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": INSTRUCCIONES_CONTEO},
            {"role": "user", "content": partes},
        ],
    })
    try:
        texto = r["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise vision.VisionFallida("respuesta inesperada del proveedor de visión") from error
    return vision._json_de_texto(texto)


def _normalizar_filas_conteo(datos: dict) -> list[dict]:
    filas = []
    for item in (datos.get("filas") or [])[:200]:
        if not isinstance(item, dict):
            continue
        desc = " ".join(str(item.get("descripcion") or "").split())[:120]
        if not desc:
            continue
        cantidad = vision._numero(item.get("cantidad"))
        if cantidad is not None and cantidad < 0:
            cantidad = None
        unidad = " ".join(str(item.get("unidad") or "").split())[:20] or None
        filas.append({"descripcion": desc, "cantidad": cantidad, "unidad": unidad})
    return filas


def leer_conteo(contenido: bytes, tipo_mime: str | None, nombre: str | None, insumos: list[dict]) -> dict:
    """Foto/PDF de hoja de conteo → filas mapeadas al catálogo de insumos."""
    tipo = _tipo_archivo(contenido, tipo_mime, nombre)
    if tipo not in MIME_CONTEO:
        raise DocumentoIlegible("Sube una foto (JPG, PNG o WebP) o un PDF de la hoja de conteo.")

    try:
        proveedor = vision.proveedor_configurado()
    except vision.VisionNoConfigurada:
        proveedor = None

    if proveedor is None:
        return {
            "vision_disponible": False,
            "aviso": AVISO_VISION_APAGADA,
            "filas": [],
            "sin_coincidencia": [],
            "alertas": [AVISO_VISION_APAGADA],
        }

    try:
        if isinstance(proveedor, vision.ProveedorGemini):
            bruto = _extraer_conteo_gemini(proveedor, contenido, tipo)
        elif isinstance(proveedor, vision.ProveedorOpenAI):
            bruto = _extraer_conteo_openai(proveedor, contenido, tipo)
        else:
            raise vision.VisionNoConfigurada(AVISO_VISION_APAGADA)
    except vision.VisionNoConfigurada:
        return {
            "vision_disponible": False,
            "aviso": AVISO_VISION_APAGADA,
            "filas": [],
            "sin_coincidencia": [],
            "alertas": [AVISO_VISION_APAGADA],
        }
    except vision.VisionFallida as error:
        raise LecturaVisionFallida(str(error) or AVISO_VISION_FALLO) from error

    filas_brutas = _normalizar_filas_conteo(bruto)
    mapeadas = []
    sin = []
    for f in filas_brutas:
        mapa = mapear_insumo(insumos, f["descripcion"])
        fila = {
            "descripcion_documento": f["descripcion"],
            "cantidad": f["cantidad"],
            "unidad": f["unidad"],
            "insumo_id": mapa["insumo_id"],
            "insumo_nombre": mapa["insumo_nombre"],
            "confianza": mapa["confianza"],
            "candidatos": mapa["candidatos"],
        }
        mapeadas.append(fila)
        if mapa["confianza"] == "baja" or not mapa["insumo_id"]:
            sin.append({"descripcion_documento": f["descripcion"], "cantidad": f["cantidad"], "candidatos": mapa["candidatos"]})

    return {
        "vision_disponible": True,
        "aviso": None,
        "filas": mapeadas,
        "sin_coincidencia": sin,
        "alertas": [],
    }
