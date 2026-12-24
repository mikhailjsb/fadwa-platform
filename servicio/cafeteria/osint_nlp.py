"""Clasificación liviana de texto OSINT (sin dependencias de base de datos).

Sentimiento, precios, descuentos, tipo, severidad y temas de audiencia Fadwa.
Una recomendación no cambia precios ni carta.
"""
from __future__ import annotations

import re
import unicodedata

_HASHTAG = re.compile(r"(?<![\w#])#([^\W\d_][\w]{1,59})", re.UNICODE)
_PRECIO = re.compile(
    r"(?:\$\s*|\bCLP\s*)?(\d{1,3}(?:[.\s]\d{3})+|\d{3,6})(?:\s*(?:CLP|pesos))?",
    re.IGNORECASE,
)
_DESCUENTO = re.compile(
    r"\b(2\s*x\s*1|3\s*x\s*2|\d{1,2}\s*%\s*off|\d{1,2}\s*%\s*dto|\d{1,2}\s*%|"
    r"mitad\s+de\s+precio|combo|promoci[oó]n|oferta|happy\s*hour)\b",
    re.IGNORECASE,
)

TIPOS_SENAL = (
    "post", "comentario", "promocion", "cambio_precio",
    "lanzamiento_carta", "horario_evento", "resena",
)
CANALES = (
    "manual", "web_publica", "rss", "instagram", "facebook", "x",
    "google_maps", "archivo", "observacion",
)
SEVERIDADES = ("alta", "seguimiento", "oportunidad")
ALCANCES = ("audiencia_fadwa", "competencia")
ETIQUETA_AUDIENCIA = "Nuestra audiencia (Cafetería Fadwa)"

TEMAS_AUDIENCIA: dict[str, tuple[str, ...]] = {
    "atencion": (
        "atencion", "atención", "servicio", "amable", "garzon", "garzón",
        "mesero", "mesera", "caja", "trato",
    ),
    "cafe": (
        "cafe", "café", "espresso", "latte", "cappuccino", "americano",
        "granos", "tostado",
    ),
    "espera": (
        "espera", "demora", "lento", "lenta", "cola", "fila", "tardaron",
        "rapido", "rápido",
    ),
    "productos": (
        "kuchen", "torta", "sandwich", "sándwich", "croissant", "producto",
        "carta", "menu", "menú", "pastel", "empanada", "jugo",
    ),
    "ambiente": (
        "ambiente", "local", "musica", "música", "wifi", "limpio", "sucio",
        "espacio", "terraza", "ruido", "comodo", "cómodo",
    ),
    "precio": (
        "precio", "caro", "cara", "barato", "barata", "vale", "pesos",
        "costo", "overpriced",
    ),
}

_NEGATIVO = (
    "malo", "mala", "pésimo", "pesimo", "horrible", "lento", "lenta", "demora",
    "espera", "caro", "cara", "carísimo", "carisimo", "sucio", "fria", "fría",
    "fria", "quemado", "insípido", "insipido", "asco", "nunca más", "nunca mas",
    "decepcion", "decepción", "malo el servicio", "mala atención", "mala atencion",
    "cold", "overpriced", "slow", "worst", "terrible", "disgusting",
)
_POSITIVO = (
    "rico", "rica", "delicioso", "deliciosa", "excelente", "genial", "recomiendo",
    "maravilloso", "maravillosa", "rápido", "rapido", "amable", "calidad", "perfecto",
    "perfecta", "encantó", "encanto", "buenísimo", "buenisimo", "top", "10/10",
    "love", "amazing", "great", "delicious", "perfect",
)


def plano_texto(tag: str) -> str:
    t = unicodedata.normalize("NFD", (tag or "").casefold())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def hashtags_de(texto: str) -> list[str]:
    """Hashtags únicos del texto, sin distinguir mayúsculas ni tildes."""
    return list(dict.fromkeys(plano_texto(m) for m in _HASHTAG.findall(texto or "")))


def sentimiento_de(texto: str) -> str:
    """Sentimiento liviano en español chileno / inglés básico sobre reseñas y comentarios."""
    plano = plano_texto(texto or "")
    if not plano.strip():
        return "neutro"
    neg = sum(1 for w in _NEGATIVO if w in plano)
    pos = sum(1 for w in _POSITIVO if w in plano)
    if neg > pos and neg > 0:
        return "negativo"
    if pos > neg and pos > 0:
        return "positivo"
    return "neutro"


def precios_en(texto: str) -> list[int]:
    hallados: list[int] = []
    for m in _PRECIO.finditer(texto or ""):
        bruto = re.sub(r"[.\s]", "", m.group(1))
        if not bruto.isdigit():
            continue
        n = int(bruto)
        if 500 <= n <= 200_000:
            hallados.append(n)
    return list(dict.fromkeys(hallados))


def descuentos_en(texto: str) -> list[str]:
    return list(dict.fromkeys(m.group(0).strip().lower() for m in _DESCUENTO.finditer(texto or "")))


def clasificar_tipo(texto: str, tipo_sugerido: str | None = None) -> str:
    if tipo_sugerido and tipo_sugerido in TIPOS_SENAL:
        return tipo_sugerido
    plano = plano_texto(texto or "")
    if descuentos_en(texto) or "promo" in plano or "2x1" in plano.replace(" ", ""):
        return "promocion"
    if "horario" in plano or "abierto" in plano or "cerrado" in plano or "evento" in plano:
        return "horario_evento"
    if "lanzamiento" in plano or "nueva carta" in plano or "nuevo menu" in plano or "nuevo menú" in plano:
        return "lanzamiento_carta"
    if "precio" in plano and precios_en(texto):
        return "cambio_precio"
    if any(w in plano for w in ("reseña", "resena", "review", "estrella", "stars")):
        return "resena"
    if any(w in plano for w in ("comentario", "opinión", "opinion", "dijeron", "cliente")):
        return "comentario"
    return "post"


def severidad_de(
    *, tipo: str, sentimiento: str, precios: list[int], descuentos: list[str],
    productos_clave: list[str], alcance: str = "competencia",
) -> str:
    """alta = amenaza / reclamo propio; seguimiento = ruido; oportunidad = queja rival o elogio usable."""
    if alcance == "audiencia_fadwa":
        if sentimiento == "negativo":
            return "alta"
        if sentimiento == "positivo" and tipo in ("comentario", "resena"):
            return "oportunidad"
        return "seguimiento"
    if sentimiento == "negativo" and tipo in ("comentario", "resena"):
        return "oportunidad"
    if tipo == "promocion" and (descuentos or productos_clave):
        return "alta"
    if tipo == "cambio_precio" and precios:
        return "alta"
    if tipo == "lanzamiento_carta":
        return "alta"
    if sentimiento == "negativo":
        return "oportunidad"
    return "seguimiento"


def temas_audiencia_de(texto: str) -> list[str]:
    """Temas OSINT de audiencia Fadwa detectados en el texto (orden estable)."""
    plano = plano_texto(texto or "")
    if not plano.strip():
        return []
    hallados = []
    for tema, claves in TEMAS_AUDIENCIA.items():
        if any(plano_texto(c) in plano for c in claves):
            hallados.append(tema)
    return hallados
