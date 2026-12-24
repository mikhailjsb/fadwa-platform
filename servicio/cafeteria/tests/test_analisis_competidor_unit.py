"""Análisis de ficha de competidor: helpers de clasificación sin Postgres."""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from servicio.cafeteria.ciencia_datos_mercado import detectar_cambios_precio

ZONA = ZoneInfo("America/Santiago")


def _semaforo(brecha_pct):
    if brecha_pct is None:
        return "sin_dato"
    if brecha_pct <= -5:
        return "rojo"
    if brecha_pct >= 5:
        return "verde"
    return "amarillo"


def test_semaforo_umbrales_ficha():
    assert _semaforo(-8) == "rojo"
    assert _semaforo(-2) == "amarillo"
    assert _semaforo(6) == "verde"
    assert _semaforo(None) == "sin_dato"


def test_movimientos_reales_separan_subidas_y_bajadas():
    base = datetime(2026, 11, 1, 12, 0, tzinfo=ZONA)
    obs = []
    # Latte sube entre días/recolecciones
    obs += [
        {"precio_id": "1", "competidor_id": "C", "producto_nombre": "Latte", "variante_tamano": "g",
         "tipo_precio": "regular", "precio_clp": 4000, "recoleccion_id": "R2",
         "observado_en": base + timedelta(days=10)},
        {"precio_id": "2", "competidor_id": "C", "producto_nombre": "Latte", "variante_tamano": "g",
         "tipo_precio": "regular", "precio_clp": 3200, "recoleccion_id": "R1",
         "observado_en": base},
    ]
    # Americano baja
    obs += [
        {"precio_id": "3", "competidor_id": "C", "producto_nombre": "Americano", "variante_tamano": "",
         "tipo_precio": "regular", "precio_clp": 2500, "recoleccion_id": "R4",
         "observado_en": base + timedelta(days=12)},
        {"precio_id": "4", "competidor_id": "C", "producto_nombre": "Americano", "variante_tamano": "",
         "tipo_precio": "regular", "precio_clp": 3000, "recoleccion_id": "R3",
         "observado_en": base + timedelta(days=2)},
    ]
    cambios = detectar_cambios_precio(obs)
    assert any(c["producto"] == "Latte" and c["variacion_pct"] > 0 for c in cambios)
    assert any(c["producto"] == "Americano" and c["variacion_pct"] < 0 for c in cambios)
