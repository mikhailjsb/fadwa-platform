"""Lectores de respaldo para cartas que el HTML no entrega (#265, #266): navegador sin cabeza y OCR.

Se usan solo cuando la lectura normal no encontró ningún ítem, y solo si el binario existe en el servidor
(`chromium`/`google-chrome` y `tesseract`; variables MERCADO_NAVEGADOR y MERCADO_OCR=0 para apagar).

Aislamiento: el navegador solo puede resolver el host de la fuente (el resto del DNS se bloquea, así que la página no
llega a redes internas ni a terceros), corre sin perfil persistente, con tiempo máximo y en un proceso aparte.
El OCR lee las imágenes en memoria (no se guardan) y TODO lo leído queda con confianza baja: pasa por revisión humana.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
from html import unescape
from typing import Any, Callable
from urllib.parse import urljoin, urlparse

from . import extractor_cafeteria

_log = logging.getLogger("servicio.lectores_carta")
TIEMPO_NAVEGADOR_S = 25
TIEMPO_OCR_S = 30
MAX_IMAGENES = 12
CONFIANZA_MAXIMA_OCR = 0.6      # por debajo del umbral de revisión (0,75): el OCR se equivoca con los precios
_PRECIO = re.compile(r"\$\s?\d{1,3}(?:[.,]\d{3})+|\$\s?\d{3,6}|\b\d{1,3}\.\d{3}\b")
_IMG = re.compile(r"<img\b[^>]*?(?:data-src|src)=[\"']([^\"']+)[\"']", re.I)


def navegador_disponible() -> str | None:
    if os.environ.get("MERCADO_RENDER") == "0":
        return None
    for nombre in (os.environ.get("MERCADO_NAVEGADOR"), "chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if nombre and shutil.which(nombre):
            return shutil.which(nombre)
    return None


def ocr_disponible() -> str | None:
    return None if os.environ.get("MERCADO_OCR") == "0" else shutil.which("tesseract")


def renderizar_html(url: str, *, permitir_local: bool = False) -> str | None:
    """DOM ya pintado por JavaScript. Solo el host de la fuente resuelve; sin perfil, con tiempo máximo."""
    exe = navegador_disponible()
    p = urlparse(url)
    if not exe or p.scheme not in ("https", "http") or not p.hostname or (p.scheme != "https" and not permitir_local):
        return None
    reglas = f"MAP * ~NOTFOUND , EXCLUDE {p.hostname}"
    with tempfile.TemporaryDirectory(prefix="mercado-nav-") as perfil:
        orden = [exe, "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-extensions", "--disable-dev-shm-usage",
                 "--no-first-run", "--mute-audio", f"--user-data-dir={perfil}", f"--host-resolver-rules={reglas}",
                 "--virtual-time-budget=8000", "--dump-dom", url]
        try:
            r = subprocess.run(orden, capture_output=True, timeout=TIEMPO_NAVEGADOR_S, check=False)
        except (subprocess.TimeoutExpired, OSError) as e:
            _log.warning("navegador sin cabeza falló en %s: %s", p.hostname, type(e).__name__)
            return None
    html = r.stdout.decode("utf-8", "replace")
    return html if r.returncode == 0 and len(html) > 200 else None


def ocr_lineas(imagen: bytes) -> list[tuple[str, float]]:
    """[(texto de la línea, confianza 0-100)] con Tesseract (español). La imagen no se escribe en disco."""
    exe = ocr_disponible()
    if not exe or not imagen:
        return []
    try:
        r = subprocess.run([exe, "stdin", "stdout", "-l", "spa+eng", "--psm", "6", "tsv"], input=imagen,
                           capture_output=True, timeout=TIEMPO_OCR_S, check=False)
    except (subprocess.TimeoutExpired, OSError):
        return []
    lineas: dict[tuple, list[tuple[str, float]]] = {}
    for fila in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
        c = fila.split("\t")
        if len(c) < 12 or not c[11].strip():
            continue
        try:
            conf = float(c[10])
        except ValueError:
            continue
        if conf >= 0:
            lineas.setdefault((c[1], c[2], c[3], c[4]), []).append((c[11].strip(), conf))
    salida = []
    for palabras in lineas.values():
        texto = " ".join(w for w, _ in palabras)
        salida.append((texto, sum(cf for _, cf in palabras) / len(palabras)))
    return salida


def items_de_ocr(lineas: list[tuple[str, float]], url: str) -> list[dict[str, Any]]:
    """Cada línea con precio → ítem. Confianza acotada a 0,6: siempre queda en revisión humana."""
    items, previo = [], None
    for texto, conf in lineas:
        m = _PRECIO.search(texto)
        if not m:
            continue
        precio = extractor_cafeteria.precio_clp(m.group(0).replace(",", "."))
        etiqueta = (texto[:m.start()] + " " + texto[m.end():]).strip(" -–—·:|•*.")
        if not precio or len(etiqueta) < 3:
            continue
        it = extractor_cafeteria._item(etiqueta, precio, "", url, fuente="ocr", previo=previo)
        if it is None:
            continue
        it["confianza"] = round(min(CONFIANZA_MAXIMA_OCR, conf / 100 * 0.7), 3)
        it["referencia_externa"] = f"ocr-{len(items) + 1}"
        it["texto"] = extractor_cafeteria.texto_observacion(it)
        items.append(it)
        previo = it
    return items


def urls_de_imagenes(html: str, base_url: str, *, maximo: int = MAX_IMAGENES) -> list[str]:
    """Imágenes del mismo sitio que parecen carta (no logos ni íconos)."""
    base, salida = urlparse(base_url), []
    for src in _IMG.findall(html or ""):
        u = urljoin(base_url, unescape(src).strip())
        p = urlparse(u)
        nombre = p.path.lower()
        if p.scheme != "https" or p.hostname != base.hostname or not nombre.endswith((".jpg", ".jpeg", ".png", ".webp")):
            continue
        if re.search(r"logo|icon|favicon|avatar|sprite|banner-?redes|whatsapp", nombre) or u in salida:
            continue
        salida.append(u)
        if len(salida) >= maximo:
            break
    return salida


def items_desde_imagenes(url: str, html: str, descargar: Callable[[str], bytes | None]) -> list[dict[str, Any]]:
    if not ocr_disponible():
        return []
    items: list[dict[str, Any]] = []
    for img in urls_de_imagenes(html, url):
        cuerpo = descargar(img)
        if cuerpo:
            items += items_de_ocr(ocr_lineas(cuerpo), img)
    vistos, unicos = set(), []
    for it in items:
        clave = (it["producto_canonico"], it["variante_tamano"], it["tipo_precio"], it["precio_clp"])
        if clave not in vistos:
            vistos.add(clave)
            unicos.append({**it, "referencia_externa": f"ocr-{len(unicos) + 1}"})
    return unicos
