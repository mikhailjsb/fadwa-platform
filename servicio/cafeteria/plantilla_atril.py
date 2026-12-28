"""Plantilla editable del atril QR de mesa (frente + reverso).

GET fusiona lo guardado con los defaults físicos de Cafetería Fadwa.
PUT valida, sanea y persiste por (empresa_id, sucursal_id).
"""
from __future__ import annotations

import base64
import json
import re
from copy import deepcopy
from typing import Any

from ..core.permisos import Actor, NoEncontrado

REVERSO_URL_DEFAULT = "https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac"
TEMAS = frozenset({"clasico", "esmeralda_noche", "arena_dorada"})
ORNAMENTOS = frozenset({"taza", "farol", "estrella", "rama", "logo"})
TAMANOS_QR = frozenset({"normal", "grande"})
ESCALAS_TITULO = frozenset({"pequeno", "normal", "grande"})
MODOS_IMAGEN = frozenset({"fondo", "sello"})
MAX_TEXTO = 240
MAX_PASO = 120
MAX_URL = 500
MAX_CONFIG_BYTES = 500 * 1024  # 500 KB
MAX_IMAGEN_CHARS = 480_000
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DATA_URL_IMG = re.compile(r"^data:image/(png|jpeg|jpg|webp|svg\+xml);base64,", re.I)

COLORES_DEFAULT = {
    "color_frente_fondo": "#f7f4ec",
    "color_frente_primario": "#2d7a77",
    "color_ornamento": "#c5a255",
    "color_reverso_fondo": "#4c6666",
    "color_reverso_acento": "#ea9b4c",
}

ESTUDIOS_MODO = frozenset({"atril", "triptico"})
MAX_MENU_ITEMS = 8
MAX_COMBOS = 5

DEFAULTS_TRIPTICO: dict[str, Any] = {
    "portada_titulo": "Especial Día de la Madre",
    "portada_subtitulo": "Cafetería Fadwa · Eventos",
    "portada_fecha": "Domingo · 11:00–17:00",
    "portada_arabe": "أهلاً وسهلاً",
    "solapa_titulo": "Historia & Cultura Fadwa",
    "solapa_texto": (
        "Un rinconcito árabe en Chillán: café turco, dulces de la casa "
        "y hospitalidad de verdad."
    ),
    "solapa_promo": "Invitación especial: pregunta por el menú del día y el combo familiar.",
    "solapa_wifi": "Wi-Fi FadwaCafe · clave en caja",
    "solapa_nota": "Nota del anfitrión: siéntete como en casa.",
    "contraportada_titulo": "¿Te gustó?",
    "contraportada_direccion": "Arturo Prat 430, Loc 14 · Chillán",
    "contraportada_horario": "Lun–Sáb 9:00–20:00 · Dom 10:00–18:00",
    "contraportada_instagram": "@fadwacafecultura",
    "contraportada_pie": "Cafetería Fadwa · RUT 76.000.009-7",
    "menu_titulo": "Destacados del día",
    "menu_items": [
        {"nombre": "Café turco", "precio": "$3.500"},
        {"nombre": "Dulces árabes", "precio": "$2.800"},
        {"nombre": "Empanada árabe", "precio": "$2.200"},
        {"nombre": "Té con menta", "precio": "$2.500"},
        {"nombre": "Baklava de la casa", "precio": "$3.200"},
    ],
    "combos_titulo": "Combos para compartir",
    "combos": [
        {"titulo": "Combo Fadwa", "descripcion": "Café turco + dulce árabe", "precio": "$5.500"},
        {"titulo": "Mesa árabe", "descripcion": "2 empanadas + té con menta", "precio": "$6.900"},
        {"titulo": "Dulce encuentro", "descripcion": "Selección de postres para 2", "precio": "$7.500"},
    ],
    "combos_nota": "Pregunta por la promoción del evento — cupos limitados.",
    "pedido_titulo": "¿Qué pido?",
    "pedido_pasos": [
        "Escanea el código con tu cámara",
        "Revisa nuestra carta",
        "Haz tu pedido con calma",
    ],
    "pedido_bienvenida": "Bienvenido a Fadwa",
}

DEFAULTS: dict[str, Any] = {
    "tema": "clasico",
    "mostrar_rut": True,
    "mostrar_sucursal": True,
    "incluir_reverso": True,
    "frente_titulo": "¿Qué pido?",
    "frente_subtitulo": "Escanea y descubre nuestra carta completa desde tu celular.",
    "frente_mensaje_especial": "",
    "frente_pasos": [
        "Escanea el código con tu cámara",
        "Revisa nuestra carta",
        "Ingresa el PIN y pide desde tu mesa",
    ],
    "frente_arabe": "أهلاً وسهلاً",
    "frente_mostrar_arabe": True,
    "frente_bienvenida": "Bienvenido a Fadwa",
    "frente_pie_url": "También en cafeteriafadwa.com/carta.html",
    "reverso_titulo": "¿Te gustó?",
    "reverso_subtitulo": "Déjanos tu reseña en Google Maps. Así más gente descubre nuestro rinconcito árabe.",
    "reverso_url": REVERSO_URL_DEFAULT,
    "reverso_etiqueta": "Google Maps",
    "reverso_pasos": [
        "Escanea el código con tu cámara o acerca el celular",
        "Elige tus estrellas",
        "Cuéntanos qué probaste",
    ],
    "reverso_mensaje_especial": "",
    **COLORES_DEFAULT,
    "imagen_frente_url": "",
    "imagen_frente_modo": "fondo",
    "imagen_frente_opacidad": 0.12,
    "imagen_reverso_url": "",
    "imagen_reverso_opacidad": 0.12,
    "ornamento": "taza",
    "tamano_qr": "normal",
    "escala_titulo": "grande",
    "plantilla_id": "original",
    "estudio_modo": "atril",
    "triptico": {
        **{k: v for k, v in DEFAULTS_TRIPTICO.items() if k not in ("menu_items", "combos", "pedido_pasos")},
        "menu_items": [dict(x) for x in DEFAULTS_TRIPTICO["menu_items"]],
        "combos": [dict(x) for x in DEFAULTS_TRIPTICO["combos"]],
        "pedido_pasos": list(DEFAULTS_TRIPTICO["pedido_pasos"]),
    },
}

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_SCRIPTISH = re.compile(r"<script|javascript:", re.I)


def reverso_url_efectiva(url: str | None = None, env_url: str | None = None) -> str:
    """URL de reseñas: override explícito → env → default físico Fadwa."""
    for candidata in (url, env_url, REVERSO_URL_DEFAULT):
        t = str(candidata or "").strip()
        if t.startswith(("https://", "http://")):
            return t[:MAX_URL]
    return REVERSO_URL_DEFAULT


def _sanea_texto(valor: Any, max_len: int = MAX_TEXTO) -> str:
    t = _CTRL.sub("", str(valor if valor is not None else "")).strip()
    t = t.replace("Cafeter?a", "Cafetería").replace("Chill?n", "Chillán")
    return t[:max_len]


def _sanea_bool(valor: Any, default: bool) -> bool:
    if isinstance(valor, bool):
        return valor
    return default


def _sanea_pasos(valor: Any, defaults: list[str]) -> list[str]:
    if not isinstance(valor, list):
        return list(defaults)
    out: list[str] = []
    for i, d in enumerate(defaults):
        raw = valor[i] if i < len(valor) else d
        paso = _sanea_texto(raw, MAX_PASO) or d
        out.append(paso)
    return out[:3]


def _sanea_url(valor: Any) -> str | None:
    t = _sanea_texto(valor, MAX_URL)
    if not t:
        return None
    if not t.startswith(("https://", "http://")):
        raise ValueError("reverso_url debe empezar con https:// o http://")
    return t


def _sanea_hex(valor: Any, default: str) -> str:
    t = str(valor or "").strip()
    return t.lower() if HEX.match(t) else default


def _sanea_imagen(valor: Any) -> str:
    t = str(valor if valor is not None else "").strip()
    if not t:
        return ""
    if not DATA_URL_IMG.match(t):
        raise ValueError("imagen debe ser data URL PNG/JPG/WebP/SVG")
    if _SCRIPTISH.search(t):
        raise ValueError("imagen rechazada: contenido no permitido")
    if len(t) > MAX_IMAGEN_CHARS:
        raise ValueError("imagen demasiado grande (máx. ~350 KB)")
    # SVG: decodifica y rechaza scripts embebidos (el base64 no los muestra en claro).
    if t.lower().startswith("data:image/svg+xml;base64,"):
        try:
            raw = base64.b64decode(t.split(",", 1)[1], validate=False).decode("utf-8", errors="ignore")
        except Exception as error:
            raise ValueError("imagen SVG inválida") from error
        if _SCRIPTISH.search(raw):
            raise ValueError("imagen rechazada: contenido no permitido")
    return t


def _sanea_opacidad(valor: Any, default: float = 0.12) -> float:
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return default
    return max(0.05, min(0.35, n))


def _sanea_menu_items(valor: Any) -> list[dict[str, str]]:
    defaults = [dict(x) for x in DEFAULTS_TRIPTICO["menu_items"]]
    if not isinstance(valor, list) or not valor:
        return defaults
    out: list[dict[str, str]] = []
    for i, raw in enumerate(valor[:MAX_MENU_ITEMS]):
        if not isinstance(raw, dict):
            continue
        nombre = _sanea_texto(raw.get("nombre"), 80) or (defaults[i]["nombre"] if i < len(defaults) else f"Ítem {i + 1}")
        precio = _sanea_texto(raw.get("precio"), 24)
        out.append({"nombre": nombre, "precio": precio})
    return out or defaults


def _sanea_combos(valor: Any) -> list[dict[str, str]]:
    defaults = [dict(x) for x in DEFAULTS_TRIPTICO["combos"]]
    if not isinstance(valor, list) or not valor:
        return defaults
    out: list[dict[str, str]] = []
    for i, raw in enumerate(valor[:MAX_COMBOS]):
        if not isinstance(raw, dict):
            continue
        titulo = _sanea_texto(raw.get("titulo"), 80) or (defaults[i]["titulo"] if i < len(defaults) else f"Combo {i + 1}")
        out.append({
            "titulo": titulo,
            "descripcion": _sanea_texto(raw.get("descripcion"), 160),
            "precio": _sanea_texto(raw.get("precio"), 24),
        })
    return out or defaults


def fusionar_triptico(guardado: dict | None = None) -> dict[str, Any]:
    """Defaults del tríptico Letter + overrides saneados."""
    base = {
        **{k: v for k, v in DEFAULTS_TRIPTICO.items() if k not in ("menu_items", "combos", "pedido_pasos")},
        "menu_items": [dict(x) for x in DEFAULTS_TRIPTICO["menu_items"]],
        "combos": [dict(x) for x in DEFAULTS_TRIPTICO["combos"]],
        "pedido_pasos": list(DEFAULTS_TRIPTICO["pedido_pasos"]),
    }
    if not isinstance(guardado, dict):
        return base
    for clave in (
        "portada_titulo", "portada_subtitulo", "portada_fecha", "portada_arabe",
        "solapa_titulo", "solapa_texto", "solapa_promo", "solapa_wifi", "solapa_nota",
        "contraportada_titulo", "contraportada_direccion", "contraportada_horario",
        "contraportada_instagram", "contraportada_pie",
        "menu_titulo", "combos_titulo", "combos_nota",
        "pedido_titulo", "pedido_bienvenida",
    ):
        if clave in guardado:
            max_len = 320 if clave in ("solapa_texto", "solapa_promo", "combos_nota") else MAX_TEXTO
            base[clave] = _sanea_texto(guardado.get(clave), max_len)
    if "menu_items" in guardado:
        base["menu_items"] = _sanea_menu_items(guardado.get("menu_items"))
    if "combos" in guardado:
        base["combos"] = _sanea_combos(guardado.get("combos"))
    if "pedido_pasos" in guardado:
        base["pedido_pasos"] = _sanea_pasos(guardado.get("pedido_pasos"), DEFAULTS_TRIPTICO["pedido_pasos"])
    return base


def fusionar_config(guardado: dict | None = None, *, env_reviews_url: str | None = None) -> dict[str, Any]:
    """Defaults + guardado saneado. Siempre devuelve las 3 claves de pasos."""
    base = deepcopy(DEFAULTS)
    if env_reviews_url:
        base["reverso_url"] = reverso_url_efectiva(env_reviews_url)
    if not isinstance(guardado, dict):
        return base
    tema = _sanea_texto(guardado.get("tema"), 40).lower().replace(" ", "_")
    if tema in TEMAS:
        base["tema"] = tema
    for clave in ("mostrar_rut", "mostrar_sucursal", "incluir_reverso", "frente_mostrar_arabe"):
        if clave in guardado:
            base[clave] = _sanea_bool(guardado.get(clave), base[clave])
    for clave in (
        "frente_titulo", "frente_subtitulo", "frente_mensaje_especial", "frente_arabe",
        "frente_bienvenida", "frente_pie_url", "reverso_titulo", "reverso_subtitulo",
        "reverso_etiqueta", "reverso_mensaje_especial", "plantilla_id",
    ):
        if clave in guardado:
            base[clave] = _sanea_texto(guardado.get(clave))
    if "frente_pasos" in guardado:
        base["frente_pasos"] = _sanea_pasos(guardado.get("frente_pasos"), DEFAULTS["frente_pasos"])
    if "reverso_pasos" in guardado:
        base["reverso_pasos"] = _sanea_pasos(guardado.get("reverso_pasos"), DEFAULTS["reverso_pasos"])
    if "reverso_url" in guardado:
        url = _sanea_url(guardado.get("reverso_url"))
        if url:
            base["reverso_url"] = url
    for clave, default in COLORES_DEFAULT.items():
        if clave in guardado:
            base[clave] = _sanea_hex(guardado.get(clave), default)
    for clave in ("imagen_frente_url", "imagen_reverso_url"):
        if clave in guardado:
            try:
                base[clave] = _sanea_imagen(guardado.get(clave))
            except ValueError:
                base[clave] = ""
    if "imagen_frente_modo" in guardado:
        modo = _sanea_texto(guardado.get("imagen_frente_modo"), 20).lower()
        base["imagen_frente_modo"] = modo if modo in MODOS_IMAGEN else "fondo"
    if "imagen_frente_opacidad" in guardado:
        base["imagen_frente_opacidad"] = _sanea_opacidad(guardado.get("imagen_frente_opacidad"))
    if "imagen_reverso_opacidad" in guardado:
        base["imagen_reverso_opacidad"] = _sanea_opacidad(guardado.get("imagen_reverso_opacidad"))
    if "ornamento" in guardado:
        orn = _sanea_texto(guardado.get("ornamento"), 20).lower()
        base["ornamento"] = orn if orn in ORNAMENTOS else "taza"
    if "tamano_qr" in guardado:
        tam = _sanea_texto(guardado.get("tamano_qr"), 20).lower()
        base["tamano_qr"] = tam if tam in TAMANOS_QR else "normal"
    if "escala_titulo" in guardado:
        esc = _sanea_texto(guardado.get("escala_titulo"), 20).lower().replace("pequeño", "pequeno")
        base["escala_titulo"] = esc if esc in ESCALAS_TITULO else "grande"
    if "estudio_modo" in guardado:
        modo_est = _sanea_texto(guardado.get("estudio_modo"), 20).lower()
        base["estudio_modo"] = modo_est if modo_est in ESTUDIOS_MODO else "atril"
    base["triptico"] = fusionar_triptico(guardado.get("triptico") if isinstance(guardado.get("triptico"), dict) else None)
    return base


def validar_para_guardar(payload: dict | None) -> dict[str, Any]:
    """Valida cuerpo PUT y devuelve config limpia (o ValueError)."""
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ValueError("el cuerpo debe ser un objeto JSON")
    datos = payload.get("config") if isinstance(payload.get("config"), dict) else payload
    # Validación estricta de imágenes (fusionar traga errores; aquí sí fallamos).
    for clave in ("imagen_frente_url", "imagen_reverso_url"):
        if clave in datos and datos.get(clave):
            _sanea_imagen(datos.get(clave))
    limpio = fusionar_config(datos)
    url = _sanea_url(limpio.get("reverso_url"))
    if not url:
        raise ValueError("reverso_url debe empezar con https:// o http://")
    limpio["reverso_url"] = url
    serial = json.dumps(limpio, ensure_ascii=False)
    if len(serial.encode("utf-8")) > MAX_CONFIG_BYTES:
        raise ValueError("la plantilla supera el límite de 500 KB; reduce o quita las imágenes")
    return limpio


class PlantillaAtril:
    def __init__(self, conexion):
        self.c = conexion

    def obtener(self, actor: Actor, empresa_id: str, sucursal_id: str, *, env_reviews_url: str | None = None) -> dict:
        actor.exigir("ver", empresa_id, sucursal_id)
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")
        fila = self.c.execute(
            "SELECT config, actualizado_en, actualizado_por FROM plantilla_atril_qr "
            "WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        guardado = fila[0] if fila else None
        if isinstance(guardado, str):
            guardado = json.loads(guardado)
        config = fusionar_config(guardado, env_reviews_url=env_reviews_url)
        return {
            "sucursal_id": sucursal_id,
            "config": config,
            "defaults": deepcopy(DEFAULTS),
            "actualizado_en": fila[1].isoformat() if fila and fila[1] else None,
            "actualizado_por": fila[2] if fila else None,
        }

    def guardar(self, actor: Actor, empresa_id: str, sucursal_id: str, payload: dict) -> dict:
        actor.exigir("configurar_plantilla_atril", empresa_id, sucursal_id)
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")
        config = validar_para_guardar(payload)
        with self.c.transaction():
            self.c.execute(
                "INSERT INTO plantilla_atril_qr (empresa_id, sucursal_id, config, actualizado_por, actualizado_en) "
                "VALUES (%s, %s, %s::jsonb, %s, clock_timestamp()) "
                "ON CONFLICT (empresa_id, sucursal_id) DO UPDATE SET "
                "config = EXCLUDED.config, actualizado_por = EXCLUDED.actualizado_por, "
                "actualizado_en = clock_timestamp()",
                (empresa_id, sucursal_id, json.dumps(config, ensure_ascii=False), actor.usuario_id),
            )
            self.c.execute(
                "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                (empresa_id, sucursal_id, actor.usuario_id, "guardar_plantilla_atril", "plantilla_atril_qr",
                 sucursal_id, "plantilla atril QR", json.dumps({
                     "tema": config.get("tema"),
                     "plantilla_id": config.get("plantilla_id"),
                     "colores": {k: config.get(k) for k in COLORES_DEFAULT},
                 }, ensure_ascii=False)),
            )
        return self.obtener(actor, empresa_id, sucursal_id)
