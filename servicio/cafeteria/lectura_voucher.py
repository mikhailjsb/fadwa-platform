"""Lectura del voucher «CIERRE TERMINAL» de Getnet con el proveedor de visión de la plataforma (`servicio.vision`).

La IA solo transcribe: lo que no se ve claro queda vacío y nunca se calcula ni se inventa. La lectura es una **sugerencia**: la plataforma la
valida sola (las partes del voucher deben sumar su total, la ventana horaria debe coincidir con lo cobrado) y la persona confirma los montos
antes de que entren al cierre. La foto o el PDF se guarda siempre tal cual, se logre o no leer.
"""
from __future__ import annotations

import base64
import io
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
- «compras.total» es la línea «TOTAL VENTAS». En «anulaciones» transcribe solo crédito, débito, efectivo y prepago; la línea «TOTAL» que se imprime debajo de ANULACIONES es el neto de la jornada y NO es un dato de anulaciones: déjala fuera.
- «propinas» es la línea «TOTAL PROPINAS» y «vueltos» la línea «TOTAL VUELTOS».
- Las fechas del encabezado vienen como DD/MM/AAAA HH:MM:SS; conviértelas a ISO. «CIERRE ANTERIOR» es la fecha y hora del cierre previo.
- La foto puede incluir también una planilla manuscrita u otros objetos: ignóralos. Transcribe SOLO el papel térmico impreso de Getnet.
- Un monto impreso como $ 37.760 es 37760."""


TEXTO_PEDIDO = "Transcribe este voucher de cierre de terminal."


def _partes(contenido: bytes, mime: str) -> tuple[list[bytes], str]:
    if mime == "application/pdf":
        imagenes = vision._png_de_pdf(contenido)
        if not imagenes:
            raise vision.VisionFallida("no se pudo leer el PDF")
        return imagenes[:3], "image/jpeg"
    return [contenido], mime


def extraer(proveedor, contenido: bytes, mime: str, pista: str | None = None) -> dict:
    """Pide al proveedor (Gemini u OpenAI compatible) la transcripción del voucher. Devuelve el JSON crudo."""
    imagenes, mime_img = _partes(contenido, mime)
    if getattr(proveedor, "nombre", "") == "gemini":
        cuerpo = {
            "systemInstruction": {"parts": [{"text": INSTRUCCIONES}]},
            "contents": [{"role": "user", "parts": [{"text": TEXTO_PEDIDO + (pista or "")}] + [
                {"inline_data": {"mime_type": mime_img, "data": base64.b64encode(i).decode()}} for i in imagenes]}],
            # Sin responseSchema a propósito: con el esquema, Gemini devolvía todo vacío sobre un voucher real (probado con la foto de Getnet);
            # sin él lee bien. La forma del JSON la fijan las instrucciones y `normalizar` valida los tipos.
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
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
        partes = [{"type": "text", "text": TEXTO_PEDIDO + (pista or "")}] + [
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
    # El total de anulaciones no se lee: se suma de sus partes (la línea «TOTAL» impresa debajo es el neto de la jornada).
    partes_anul = [lectura["anulaciones"][k] for k in ("credito", "debito", "efectivo", "prepago")]
    if any(p["monto_clp"] is not None for p in partes_anul):
        lectura["anulaciones"]["total"] = {"cantidad": sum(p["cantidad"] or 0 for p in partes_anul), "monto_clp": sum(p["monto_clp"] or 0 for p in partes_anul)}
    else:
        lectura["anulaciones"]["total"] = {"cantidad": None, "monto_clp": None}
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


def _recorte_del_papel(proveedor, contenido: bytes, mime: str) -> bytes | None:
    """Pide al proveedor la caja del papel térmico dentro de la foto y devuelve ese recorte ampliado (para releer dígitos pequeños).
    Solo se usa en la relectura; la evidencia guardada sigue siendo la foto original. None si no se puede (sin Gemini, PDF, caja inválida)."""
    if getattr(proveedor, "nombre", "") != "gemini" or mime not in ("image/jpeg", "image/png", "image/webp"):
        return None
    try:
        from PIL import Image
        cuerpo = {"contents": [{"role": "user", "parts": [
            {"text": 'Devuelve solo JSON {"caja": [ymin, xmin, ymax, xmax]} con coordenadas 0-1000 del rectángulo que encierra SOLO el papel térmico impreso '
                     'de la terminal (el comprobante CIERRE TERMINAL), sin planillas manuscritas ni otros objetos.'},
            {"inline_data": {"mime_type": mime, "data": base64.b64encode(contenido).decode()}}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
        modelo = proveedor.modelo_usado if getattr(proveedor, "modelo_usado", None) else proveedor.modelos[0]
        r = proveedor.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent", {"x-goog-api-key": proveedor.clave}, cuerpo)
        caja = vision._json_de_texto("".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"]))["caja"]
        y0, x0, y1, x1 = (float(v) for v in caja)
        if not (0 <= y0 < y1 <= 1000 and 0 <= x0 < x1 <= 1000) or (y1 - y0) * (x1 - x0) < 40_000:
            return None
        im = Image.open(io.BytesIO(contenido)).convert("RGB")
        w, h = im.size
        mx, my = (x1 - x0) * 0.04, (y1 - y0) * 0.04
        recorte = im.crop((int(max(0, x0 - mx) / 1000 * w), int(max(0, y0 - my) / 1000 * h), int(min(1000, x1 + mx) / 1000 * w), int(min(1000, y1 + my) / 1000 * h)))
        factor = max(1, min(3, 1600 // max(1, recorte.width)))
        if factor > 1:
            recorte = recorte.resize((recorte.width * factor, recorte.height * factor), Image.LANCZOS)
        salida = io.BytesIO()
        recorte.save(salida, "JPEG", quality=92)
        return salida.getvalue()
    except (vision.VisionFallida, KeyError, IndexError, TypeError, ValueError, OSError):
        return None


def leer(proveedor, contenido: bytes, mime: str) -> dict:
    """Extrae y normaliza. Las fuentes de matriz de puntos de la terminal confunden dígitos (8/6, 0/8): si las partes no suman el total del
    voucher, se relee UNA vez sobre un recorte ampliado del papel (si se puede ubicar) pidiendo mirar de nuevo los dígitos. La relectura solo se acepta si ahora cuadra; si no, queda la primera lectura
    con su aviso de incoherencia para que la persona corrija mirando el papel."""
    lectura = normalizar(extraer(proveedor, contenido, mime))
    if lectura["coherencia"]["cuadra"] is not False:
        return lectura
    c = lectura["coherencia"]
    pista = (f"\nAtención: en una primera lectura crédito+débito+efectivo+prepago sumaron {c['suma_partes_clp']} y «TOTAL VENTAS» dice {c['total_leido_clp']}; "
             "no cuadran, así que algún dígito se leyó mal (en esta tipografía el 8, el 6 y el 0 se parecen). Vuelve a mirar los dígitos de cada monto "
             "con mucho cuidado y transcribe exactamente lo impreso.")
    try:
        recorte = _recorte_del_papel(proveedor, contenido, mime)
        segunda = normalizar(extraer(proveedor, recorte or contenido, "image/jpeg" if recorte else mime, pista))
    except (vision.VisionFallida, vision.VisionNoConfigurada):
        return lectura
    if segunda["coherencia"]["cuadra"] is True:
        segunda["relectura"] = True
        return segunda
    return lectura
