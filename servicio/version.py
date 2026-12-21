"""Versión del producto: una sola fuente, el archivo `VERSION` de la raíz del repositorio (semver; mientras sea < 1.0 es pre-release).

La leen la API (`/version`, metadatos de OpenAPI) y las pruebas que impiden que el README, el frontend o el CHANGELOG se desalineen.
No es la versión del contrato público de la API (`contracts/public-api.yaml`), que se versiona aparte."""
from __future__ import annotations

from pathlib import Path

ARCHIVO = Path(__file__).resolve().parents[1] / "VERSION"


def leer() -> str:
    try:
        return ARCHIVO.read_text(encoding="utf-8").strip() or "desconocida"
    except OSError:
        return "desconocida"


VERSION = leer()
