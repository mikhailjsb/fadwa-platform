"""Lectura del voucher «CIERRE TERMINAL» de Getnet con el proveedor de visión de la plataforma (`servicio.vision`).

La IA solo transcribe: lo que no se ve claro queda vacío y nunca se calcula ni se inventa. La lectura es una **sugerencia**: la plataforma la
valida sola (las partes del voucher deben sumar su total, la ventana horaria debe coincidir con lo cobrado) y la persona confirma los montos
antes de que entren al cierre. La foto o el PDF se guarda siempre tal cual, se logre o no leer.
"""
from __future__ import annotations

import base64
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from .. import vision

ZONA = ZoneInfo("America/Santiago")

INSTRUCCIONES = """Eres un transcriptor del comprobante «CIERRE TERMINAL» de Getnet (terminal de pagos con tarjeta, Chile).
Devuelve SOLO un JSON con esta forma exacta (todos los montos en pesos enteros, sin separador de miles):
{"tipo": "cierre_terminal" | "detalle" | "otro",
 "terminal": string | null, "razon_social": string | null,
 "fecha_cierre": "AAAA-MM-DDTHH:MM:SS" | null, "cierre_anterior": "AAAA-MM-DDTHH:MM:SS" | null,
 "compras": {"credito": {"cantidad": entero|null, "monto": entero|null}, "debito": {...}, "efectivo": {...}, "prepago": {...}, "total": {...}},
 "anulaciones": {"credito": {...}, "debito": {...}, "efectivo": {...}, "prepago": {...}, "total": {...}},
 "propinas": {"cantidad": entero|null, "monto": entero|null},
 "vueltos": {"cantidad": entero|null, "monto": entero|null}}
Reglas:
- Transcribe solo lo que se ve impreso. Si un dato no se lee con claridad, usa null. NUNCA inventes, redondees ni calcules totales.
- «compras.total» es la línea «TOTAL VENTAS». «anulaciones.total» es la línea «TOTAL» de ANULACIONES/DEVOLUCIONES.
- «propinas» es la línea «TOTAL PROPINAS» y «vueltos» la línea «TOTAL VUELTOS».
- Las fechas del encabezado vienen como DD/MM/AAAA HH:MM:SS; conviértelas a ISO. «CIERRE ANTERIOR» es la fecha y hora del cierre previo.
- Un monto impreso como $ 37.760 es 37760. Si hay anotaciones a mano, ignóralas: solo lo impreso por la terminal."""

_BLOQUE = {"type": "OBJECT", "nullable": True, "properties": {"cantidad": {"type": "NUMBER", "nullable": True}, "monto": {"type": "NUMBER", "nullable": True}}}
_TXT = {"type": "STRING", "nullable": True}
_MEDIOS = {m: _BLOQUE for m in ("credito", "debito", "efectivo", "prepago", "total")}
ESQUEMA = {
    "type": "OBJECT",
    "properties": {
        "tipo": {"type": "STRING", "enum": ["cierre_terminal", "detalle", "otro"]},
        "terminal": _TXT, "razon_social": _TXT, "fecha_cierre": _TXT, "cierre_anterior": _TXT,
        "compras": {"type": "OBJECT", "nullable": True, "properties": _MEDIOS},
        "anulaciones": {"type": "OBJECT", "nullable": True, "properties": _MEDIOS},
        "propinas": _BLOQUE, "vueltos": _BLOQUE,
    },
    "required": ["tipo"],
}


def _partes(contenido: bytes, mime: str) -> tuple[list[bytes], str]:
    if mime == "application/pdf":
        imagenes = vision._png_de_pdf(contenido)
        if not imagenes:
            raise vision.VisionFallida("no se pudo leer el PDF")
        return imagenes[:3], "image/jpeg"
    return [contenido], mime


def extraer(proveedor, contenido: bytes, mime: str) -> dict:
    """Pide al proveedor (Gemini u OpenAI compatible) la transcripción del voucher. Devuelve el JSON crudo."""
    imagenes, mime_img = _partes(contenido, mime)
    if getattr(proveedor, "nombre", "") == "gemini":
        cuerpo = {
            "systemInstruction": {"parts": [{"text": INSTRUCCIONES}]},
            "contents": [{"role": "user", "parts": [{"text": "Transcribe este voucher de cierre de terminal."}] + [
                {"inline_data": {"mime_type": mime_img, "data": base64.b64encode(i).decode()}} for i in imagenes]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "responseSchema": ESQUEMA},
        }
        ultimo: Exception | None = None
        for modelo in proveedor.modelos:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
            for intento in range(2):
                try:
                    r = proveedor.post(url, {"x-goog-api-key": proveedor.clave}, cuerpo)
                    texto = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
                    proveedor.modelo_usado = modelo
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
        raise ultimo if isinstance(ultimo, vision.VisionFallida) else vision.VisionFallida("respuesta inesperada del proveedor de visión")
    if getattr(proveedor, "nombre", "") == "openai":
        partes = [{"type": "text", "text": "Transcribe este voucher de cierre de terminal."}] + [
            {"type": "image_url", "image_url": {"url": f"data:{mime_img};base64,{base64.b64encode(i).decode()}", "detail": "high"}} for i in imagenes]
        r = proveedor.post(f"{proveedor.url_base}/chat/completions", {"Authorization": f"Bearer {proveedor.clave}"}, {
            "model": proveedor.modelo, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": INSTRUCCIONES}, {"role": "user", "content": partes}]})
        try:
            return vision._json_de_texto(r["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as error:
            raise vision.VisionFallida("respuesta inesperada del proveedor de visión") from error
    raise vision.VisionNoConfigurada("este proveedor de visión no sabe leer vouchers")


def _bloque(d) -> dict:
    d = d if isinstance(d, dict) else {}
    cantidad, monto = vision._entero(d.get("cantidad")), vision._entero(d.get("monto"))
    return {"cantidad": cantidad if cantidad is None or cantidad >= 0 else None, "monto_clp": monto if monto is None or monto >= 0 else None}


def _fecha(valor) -> str | None:
    t = vision._texto(valor, 40)
    if not t:
        return None
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})[ T](\d{2}):(\d{2})(?::(\d{2}))?", t)
    if m:
        d, mes, a, h, mi, s = m.groups()
        t = f"{a}-{mes}-{d}T{h}:{mi}:{s or '00'}"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=ZONA)).isoformat()


def normalizar(datos: dict) -> dict:
    """JSON del proveedor -> lectura con tipos seguros y su propia comprobación de coherencia."""
    compras, anul = (datos.get("compras") or {}), (datos.get("anulaciones") or {})
    lectura = {
        "tipo": datos.get("tipo") if datos.get("tipo") in ("cierre_terminal", "detalle", "otro") else "otro",
        "terminal": vision._texto(datos.get("terminal"), 40), "razon_social": vision._texto(datos.get("razon_social"), 150),
        "fecha_cierre": _fecha(datos.get("fecha_cierre")), "cierre_anterior": _fecha(datos.get("cierre_anterior")),
        "compras": {k: _bloque(compras.get(k)) for k in ("credito", "debito", "efectivo", "prepago", "total")},
        "anulaciones": {k: _bloque(anul.get(k)) for k in ("credito", "debito", "efectivo", "prepago", "total")},
        "propinas": _bloque(datos.get("propinas")), "vueltos": _bloque(datos.get("vueltos")),
    }
    partes = [lectura["compras"][k]["monto_clp"] for k in ("credito", "debito", "efectivo", "prepago")]
    total = lectura["compras"]["total"]["monto_clp"]
    suma = sum(p for p in partes if p is not None)
    lectura["coherencia"] = {"suma_partes_clp": suma, "total_leido_clp": total, "cuadra": None if total is None else suma == total}
    return lectura


def partidas_sugeridas(lectura: dict, conceptos: list[dict]) -> list[dict]:
    """De la lectura a los ítems del cierre: crédito, débito y prepago (por su identificador de fábrica), total, anulaciones, propinas y vueltos."""
    activos = {c["concepto_id"]: c for c in conceptos if c["activo"]}
    por_rol: dict[str, list[dict]] = {}
    for c in activos.values():
        por_rol.setdefault(c["rol"], []).append(c)
    salida: list[dict] = []

    def poner(concepto_id: str | None, bloque: dict):
        if concepto_id in activos and bloque["monto_clp"] is not None:
            p = {"concepto_id": concepto_id, "monto_clp": bloque["monto_clp"]}
            if activos[concepto_id]["con_cantidad"] and bloque["cantidad"] is not None:
                p["cantidad"] = bloque["cantidad"]
            salida.append(p)

    for medio in ("credito", "debito", "prepago"):
        poner(f"tarjeta_{medio}", lectura["compras"][medio])
    for rol, bloque in (("total_tarjeta", lectura["compras"]["total"]), ("anulaciones", lectura["anulaciones"]["total"]),
                        ("propina_tarjeta", lectura["propinas"]), ("vueltos", lectura["vueltos"])):
        for c in por_rol.get(rol, [])[:1]:
            poner(c["concepto_id"], bloque)
    return salida
