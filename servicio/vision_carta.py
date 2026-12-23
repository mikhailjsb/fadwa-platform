"""Lectura de cartas / stories de cafetería con el mismo proveedor de visión que facturas.

No altera `ProveedorGemini.extraer` ni el flujo de facturas: usa el HTTP post
compartido y un prompt/esquema propios para devolver ítems de carta.
"""
from __future__ import annotations

import base64
import json
import re
from typing import Any

from . import vision
from .cafeteria import extractor_cafeteria

INSTRUCCIONES_CARTA = """Eres un transcriptor de cartas, menús y stories de cafeterías chilenas.
Devuelve SOLO un JSON con esta forma exacta:
{"items": [{"producto": string, "tamano": string | null, "precio_clp": entero | null,
            "tipo_precio": "regular" | "promocional" | "combo", "nota": string | null}]}
Reglas:
- Transcribe solo lo que se ve. Si un precio no se lee con claridad, usa null. NUNCA inventes precios.
- precio_clp en pesos chilenos enteros sin separador de miles (3500, no 3.500).
- tamano: chico/mediano/grande/doble o volumen (250 ml, 12 oz) si aparece; si no, null.
- tipo_precio: "promocional" si dice promo/oferta/2x1; "combo" si es combo/desayuno/pack; si no, "regular".
- Incluye bebidas, pastelería, sandwiches y combos legibles. Omite textos sin producto ni precio.
- Máximo 80 ítems."""

_TXT = {"type": "STRING", "nullable": True}
_NUM = {"type": "NUMBER", "nullable": True}
ESQUEMA_CARTA = {
    "type": "OBJECT",
    "properties": {
        "items": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "producto": {"type": "STRING"},
                    "tamano": _TXT,
                    "precio_clp": _NUM,
                    "tipo_precio": {"type": "STRING", "enum": ["regular", "promocional", "combo"]},
                    "nota": _TXT,
                },
                "required": ["producto"],
            },
        },
    },
    "required": ["items"],
}


class ProveedorCarta:
    """Envuelve un ProveedorGemini (u otro con `.post`/`.clave`/`.modelos`) para cartas."""

    def __init__(self, proveedor: Any):
        self.proveedor = proveedor
        self.modelo_usado: str | None = None

    def extraer_carta(self, contenido: bytes, tipo_mime: str) -> dict:
        if tipo_mime == "application/pdf":
            imagenes = vision._png_de_pdf(contenido)
            mime = "image/jpeg"
            partes = [{"text": "Transcribe esta carta o menú de cafetería."}]
            for img in imagenes[:4]:
                partes.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(img).decode()}})
        else:
            partes = [
                {"text": "Transcribe esta carta o menú de cafetería."},
                {"inline_data": {"mime_type": tipo_mime, "data": base64.b64encode(contenido).decode()}},
            ]
        cuerpo = {
            "systemInstruction": {"parts": [{"text": INSTRUCCIONES_CARTA}]},
            "contents": [{"role": "user", "parts": partes}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": ESQUEMA_CARTA,
            },
        }
        modelos = getattr(self.proveedor, "modelos", None) or [getattr(self.proveedor, "modelo", "gemini")]
        post = getattr(self.proveedor, "post", vision._post_json)
        clave = getattr(self.proveedor, "clave", "")
        espera = getattr(self.proveedor, "espera_reintento", 2.0)
        ultimo: Exception | None = None
        for modelo in modelos:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
            for intento in range(2):
                try:
                    r = post(url, {"x-goog-api-key": clave}, cuerpo)
                    texto = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
                    datos = vision._json_de_texto(texto)
                    self.modelo_usado = modelo
                    return datos
                except vision.VisionFallida as error:
                    ultimo = error
                    if error.transitoria and intento == 0:
                        import time
                        time.sleep(espera)
                        continue
                    break
                except (KeyError, IndexError, TypeError) as error:
                    ultimo = error
                    break
        if isinstance(ultimo, vision.VisionFallida):
            raise ultimo
        raise vision.VisionFallida("respuesta inesperada del proveedor de visión")


def proveedor_carta(entorno: dict | None = None) -> ProveedorCarta | None:
    """None si la visión no está activa en este ambiente."""
    try:
        base = vision.proveedor_configurado(entorno)
    except vision.VisionNoConfigurada:
        return None
    if base is None or not isinstance(base, vision.ProveedorGemini):
        # OpenAI u otros: aún no hay adaptador de carta; se trata como no configurado.
        if base is None:
            return None
        return None
    return ProveedorCarta(base)


def normalizar_items_carta(datos: dict) -> list[dict]:
    """JSON del proveedor → lista limpia de ítems de carta (sin inventar precios)."""
    salida: list[dict] = []
    for bruto in (datos.get("items") or [])[:80]:
        if not isinstance(bruto, dict):
            continue
        producto = " ".join(str(bruto.get("producto") or "").split())[:120]
        if not producto:
            continue
        precio = vision._entero(bruto.get("precio_clp"))
        if precio is not None and not (
            extractor_cafeteria.PRECIO_MIN <= precio <= extractor_cafeteria.PRECIO_MAX
        ):
            precio = None
        tipo = (bruto.get("tipo_precio") or "regular").strip().casefold()
        if tipo not in ("regular", "promocional", "combo"):
            tipo = "regular"
        tamano = " ".join(str(bruto.get("tamano") or "").split())[:40] or None
        nota = " ".join(str(bruto.get("nota") or "").split())[:120] or None
        plano = extractor_cafeteria._plano(producto)
        canon, categoria = extractor_cafeteria._producto(plano)
        if not tamano:
            tamano = extractor_cafeteria._tamano(plano)
        it = {
            "producto_canonico": canon or producto[:80],
            "producto_nombre": (canon if canon and tipo == "regular" else producto)[:80],
            "nombre_original": producto[:120],
            "categoria": categoria or "Sin categoría",
            "variante_tamano": tamano,
            "precio_clp": precio,
            "tipo_precio": tipo,
            "vigencia_texto": None,
            "confianza": 0.75 if canon and precio else 0.5,
            "fuente": "vision_carta",
            "en_rubro": canon is not None,
            "enlace": None,
            "nota": nota,
        }
        if precio is not None:
            it["texto"] = extractor_cafeteria.texto_observacion(it)
        salida.append(it)
    return salida


def extraer_de_imagen(
    contenido: bytes,
    tipo_mime: str,
    *,
    proveedor: ProveedorCarta | None = None,
    entorno: dict | None = None,
) -> list[dict]:
    """Extrae ítems de una imagen/PDF. Lanza VisionNoConfigurada / VisionFallida."""
    if tipo_mime not in ("image/jpeg", "image/png", "image/webp", "application/pdf"):
        raise vision.VisionFallida("tipo de archivo no soportado para carta")
    p = proveedor if proveedor is not None else proveedor_carta(entorno)
    if p is None:
        raise vision.VisionNoConfigurada(
            "la lectura automática de imágenes no está habilitada en este ambiente"
        )
    datos = p.extraer_carta(contenido, tipo_mime)
    return normalizar_items_carta(datos)


def items_desde_texto(texto: str, *, canal: str = "carta_fisica", maximo: int = 200) -> list[dict]:
    """Pega de WhatsApp/IG/carta: reutiliza el extractor de HTML línea a línea."""
    crudo = (texto or "").strip()
    if not crudo:
        return []
    # El extractor HTML ya parte por líneas y precios; envolvemos el texto plano.
    html = "<pre>" + "\n".join(re.sub(r"[<>&]", " ", ln) for ln in crudo.splitlines()) + "</pre>"
    items = extractor_cafeteria.extraer_items(html, f"captura://{canal}", maximo=maximo)
    for it in items:
        it["fuente"] = "texto_libre"
        it["canal_origen"] = canal
    return items
