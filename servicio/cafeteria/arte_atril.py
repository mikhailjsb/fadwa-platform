"""Generación de arte editorial para el atril QR.

Si hay GEMINI_API_KEY, intenta generación de imagen; si falla o no hay clave,
devuelve un SVG procedural rico (estilo acuarela / filigrana / botánico / minimalista).
Tope acumulado: 20 generaciones/día por (empresa, sucursal).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from datetime import date
from typing import Any

from ..core.permisos import Actor, NoEncontrado

MAX_GENERACIONES_DIA = 20
TIMEOUT_GEMINI = 20
ESTILOS = frozenset({"acuarela", "filigrana", "botanico", "minimalista"})
CARAS = frozenset({"frente", "reverso"})
PROMPT_MAX = 400

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


class CupoAgotado(Exception):
    """Tope diario de generaciones alcanzado."""


def _sanea_prompt(valor: Any) -> str:
    t = _CTRL.sub("", str(valor if valor is not None else "")).strip()
    t = re.sub(r"<[^>]+>", "", t)
    return t[:PROMPT_MAX]


def _prompt_dirigido(prompt: str, estilo: str, cara: str) -> str:
    paleta = (
        "soft warm cream (#f7f4ec), petroleum teal (#2d7a77), muted gold (#c5a255)"
        if cara == "frente"
        else "deep slate-teal (#4c6666), cream (#f7f3e8), warm amber accent (#ea9b4c)"
    )
    estilo_txt = {
        "acuarela": "soft watercolor wash, delicate coffee steam, cardamom pods",
        "filigrana": "golden geometric Moroccan/Levantine filigree lattice, thin gold lines",
        "botanico": "Arabic botanical: coffee branch, jasmine, cardamom leaves",
        "minimalista": "minimal cream editorial field with sparse gold geometric accents",
    }[estilo]
    base = (
        "High-craft editorial illustration for Cafetería Fadwa (Arabic café in Chile). "
        f"Palette: {paleta}. Style: {estilo_txt}. "
        "Clean margins, soft atmosphere, NO text, NO letters, NO logos, NO QR codes, "
        "NO people faces. Suitable as subtle background art behind typography."
    )
    extra = _sanea_prompt(prompt)
    return f"{base} Motif: {extra}." if extra else base


def _svg_procedural(estilo: str, cara: str, semilla: str) -> str:
    """SVG editorial rico, sin texto, pensado como fondo/sello del atril."""
    h = int(hashlib.sha256(semilla.encode()).hexdigest()[:8], 16)
    if cara == "reverso":
        bg1, bg2, accent, gold = "#263c3c", "#4c6666", "#9ec5c2", "#d4b56a"
    else:
        bg1, bg2, accent, gold = "#f7f4ec", "#e8efe8", "#2d7a77", "#c5a255"

    if estilo == "acuarela":
        blobs = "".join(
            f'<circle cx="{(h + i * 47) % 320}" cy="{(h // 3 + i * 61) % 220}" r="{28 + (h + i) % 40}" '
            f'fill="{accent if i % 2 == 0 else gold}" fill-opacity="{0.08 + (i % 4) * 0.03}"/>'
            for i in range(8)
        )
        steam = (
            '<path d="M150 120 C148 100,156 90,150 70" fill="none" stroke="%s" stroke-width="1.4" opacity=".35"/>'
            '<path d="M165 122 C168 98,158 88,166 68" fill="none" stroke="%s" stroke-width="1.2" opacity=".28"/>'
            '<path d="M180 118 C182 96,174 86,178 66" fill="none" stroke="%s" stroke-width="1.1" opacity=".22"/>'
            % (accent, accent, gold)
        )
        cup = (
            f'<path d="M130 130 h70 c0 38-16 58-35 58s-35-20-35-58z" fill="none" stroke="{gold}" '
            f'stroke-width="2" opacity=".55"/>'
            f'<path d="M200 145 c14 2 22 10 22 20 s-8 18-22 20" fill="none" stroke="{gold}" '
            f'stroke-width="2" opacity=".5"/>'
        )
        cuerpo = blobs + steam + cup
    elif estilo == "filigrana":
        stars = ""
        for i in range(12):
            cx = 40 + (i % 4) * 80 + (h % 17)
            cy = 35 + (i // 4) * 70 + ((h // 5) % 13)
            stars += (
                f'<g transform="translate({cx},{cy}) scale(0.55)" fill="none" stroke="{gold}" '
                f'stroke-width="1.2" opacity=".45">'
                '<path d="M0-18 L5-5 L18-5 L8 3 L12 16 L0 8 L-12 16 L-8 3 L-18-5 L-5-5 Z"/>'
                "</g>"
            )
        lattice = (
            f'<rect x="20" y="20" width="280" height="200" rx="8" fill="none" stroke="{accent}" '
            f'stroke-width="1" opacity=".25"/>'
            f'<path d="M40 40 H280 M40 200 H280 M40 40 V200 M280 40 V200" stroke="{gold}" '
            f'stroke-width=".8" opacity=".3"/>'
        )
        cuerpo = lattice + stars
    elif estilo == "botanico":
        hojas = "".join(
            f'<ellipse cx="{60 + i * 40}" cy="{80 + (h + i * 13) % 90}" rx="18" ry="8" '
            f'transform="rotate({(-35 + i * 18) % 360} {60 + i * 40} {80 + (h + i * 13) % 90})" '
            f'fill="{accent if i % 2 else gold}" fill-opacity=".18"/>'
            for i in range(7)
        )
        rama = (
            f'<path d="M40 180 C100 140,160 100,280 60" fill="none" stroke="{gold}" '
            f'stroke-width="1.6" opacity=".5"/>'
            f'<circle cx="200" cy="90" r="4" fill="{accent}" opacity=".35"/>'
            f'<circle cx="240" cy="72" r="3" fill="{gold}" opacity=".4"/>'
        )
        cuerpo = hojas + rama
    else:  # minimalista
        cuerpo = (
            f'<rect x="48" y="48" width="224" height="144" rx="12" fill="none" stroke="{gold}" '
            f'stroke-width="1.2" opacity=".35"/>'
            f'<circle cx="160" cy="120" r="36" fill="none" stroke="{accent}" stroke-width="1" opacity=".25"/>'
            f'<path d="M100 120 H220" stroke="{gold}" stroke-width="1" opacity=".3"/>'
            f'<path d="M160 70 V170" stroke="{gold}" stroke-width="1" opacity=".3"/>'
        )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="240" viewBox="0 0 320 240">'
        f"<defs>"
        f'<radialGradient id="g" cx="50%" cy="40%" r="70%">'
        f'<stop offset="0%" stop-color="{bg2}"/>'
        f'<stop offset="100%" stop-color="{bg1}"/>'
        f"</radialGradient>"
        f"</defs>"
        f'<rect width="320" height="240" fill="url(#g)"/>'
        f"{cuerpo}"
        f"</svg>"
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _llamar_gemini(prompt: str) -> str | None:
    clave = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not clave:
        return None
    modelos = [
        (os.environ.get("GEMINI_IMAGEN_MODELO") or "").strip() or "gemini-2.0-flash-preview-image-generation",
        "gemini-2.5-flash-image",
        "gemini-2.0-flash-exp-image-generation",
    ]
    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        cuerpo = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(cuerpo).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": clave},
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_GEMINI) as resp:  # noqa: S310 - host fijo Google
                data = json.loads(resp.read(8 * 1024 * 1024) or b"{}")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
            continue
        for cand in data.get("candidates") or []:
            for part in ((cand.get("content") or {}).get("parts") or []):
                inline = part.get("inlineData") or part.get("inline_data") or {}
                mime = str(inline.get("mimeType") or inline.get("mime_type") or "")
                b64 = inline.get("data")
                if b64 and mime.startswith("image/"):
                    return f"data:{mime};base64,{b64}"
    return None


class ArteAtril:
    def __init__(self, conexion):
        self.c = conexion

    def _generaciones_hoy(self, empresa_id: str, sucursal_id: str, hoy: date) -> int:
        fila = self.c.execute(
            "SELECT count(*) FROM auditoria_operaciones "
            "WHERE empresa_id = %s AND sucursal_id = %s AND accion = %s "
            "AND (creado_en AT TIME ZONE 'America/Santiago')::date = %s",
            (empresa_id, sucursal_id, "generar_arte_atril", hoy),
        ).fetchone()
        return int(fila[0] or 0)

    def generar(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        prompt: str = "",
        estilo: str = "acuarela",
        cara: str = "frente",
        hoy: date | None = None,
    ) -> dict[str, Any]:
        actor.exigir("configurar_plantilla_atril", empresa_id, sucursal_id)
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

        estilo_n = str(estilo or "acuarela").strip().lower()
        if estilo_n not in ESTILOS:
            estilo_n = "acuarela"
        cara_n = str(cara or "frente").strip().lower()
        if cara_n not in CARAS:
            cara_n = "frente"
        prompt_n = _sanea_prompt(prompt)
        dia = hoy or date.today()

        usadas = self._generaciones_hoy(empresa_id, sucursal_id, dia)
        if usadas >= MAX_GENERACIONES_DIA:
            raise CupoAgotado(
                f"Llegaste al tope de {MAX_GENERACIONES_DIA} artes con IA por día en este local. "
                "Prueba mañana o usa una foto propia."
            )

        dirigido = _prompt_dirigido(prompt_n, estilo_n, cara_n)
        origen = "estudio_vectorial"
        aviso = "Generado con motor vectorial Fadwa"
        imagen = None
        try:
            imagen = _llamar_gemini(dirigido)
            if imagen:
                origen = "gemini_ia"
                aviso = None
        except Exception:  # noqa: BLE001 — cualquier fallo cae al vectorial
            imagen = None

        if not imagen:
            semilla = f"{empresa_id}:{sucursal_id}:{estilo_n}:{cara_n}:{prompt_n}:{usadas}"
            imagen = _svg_procedural(estilo_n, cara_n, semilla)

        with self.c.transaction():
            self.c.execute(
                "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                (
                    empresa_id,
                    sucursal_id,
                    actor.usuario_id,
                    "generar_arte_atril",
                    "plantilla_atril_qr",
                    sucursal_id,
                    "arte atril QR",
                    json.dumps(
                        {"estilo": estilo_n, "cara": cara_n, "origen": origen, "prompt_len": len(prompt_n)},
                        ensure_ascii=False,
                    ),
                ),
            )

        out: dict[str, Any] = {
            "imagen_data_url": imagen,
            "origen": origen,
            "estilo": estilo_n,
            "cara": cara_n,
            "restantes_hoy": max(0, MAX_GENERACIONES_DIA - usadas - 1),
        }
        if aviso:
            out["aviso"] = aviso
        return out
