"""Ciencia de datos del radar: IQR, falsos cambios de precio y temporadas (sin Postgres)."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from servicio.cafeteria.ciencia_datos_mercado import (
    confianza_estadistica,
    detectar_cambios_precio,
    escalon_precio,
    estadisticas_robustas,
    factor_estacional_categoria,
    prioridad_estacional_categoria,
    proyectar_demanda_30d,
    resumen_temporada,
    temporada_de,
)

ZONA = ZoneInfo("America/Santiago")


def test_dos_lineas_misma_recoleccion_no_son_cambio_de_precio():
    """Regresión Cristóbal: jarra $10.200 y vaso $3.600 el mismo scrape ≠ bajada 64 %."""
    mismo_dia = datetime(2026, 12, 20, 14, 0, tzinfo=ZONA)
    obs = [
        {
            "precio_id": "a", "competidor_id": "C1", "producto_nombre": "Jugo / limonada",
            "variante_tamano": "jarra", "tipo_precio": "regular", "precio_clp": 10200,
            "recoleccion_id": "REC-1", "observado_en": mismo_dia, "enlace": None,
        },
        {
            "precio_id": "b", "competidor_id": "C1", "producto_nombre": "Jugo / limonada",
            "variante_tamano": "vaso", "tipo_precio": "regular", "precio_clp": 3600,
            "recoleccion_id": "REC-1", "observado_en": mismo_dia, "enlace": None,
        },
        # Incluso si el bucket genérico colapsara variante vacía, misma recolección no cuenta:
        {
            "precio_id": "c", "competidor_id": "C1", "producto_nombre": "Americano",
            "variante_tamano": "", "tipo_precio": "regular", "precio_clp": 9990,
            "recoleccion_id": "REC-1", "observado_en": mismo_dia, "enlace": None,
        },
        {
            "precio_id": "d", "competidor_id": "C1", "producto_nombre": "Americano",
            "variante_tamano": "", "tipo_precio": "combo", "precio_clp": 7990,
            "recoleccion_id": "REC-1", "observado_en": mismo_dia, "enlace": None,
        },
    ]
    assert detectar_cambios_precio(obs) == []


def test_cambio_real_entre_recolecciones_y_dias_distintos():
    d1 = datetime(2026, 12, 10, 10, 0, tzinfo=ZONA)
    d2 = datetime(2026, 12, 18, 10, 0, tzinfo=ZONA)
    obs = [
        {
            "precio_id": "n", "competidor_id": "C1", "producto_nombre": "Latte",
            "variante_tamano": "grande", "tipo_precio": "regular", "precio_clp": 3900,
            "recoleccion_id": "REC-2", "observado_en": d2, "enlace": "https://x",
        },
        {
            "precio_id": "p", "competidor_id": "C1", "producto_nombre": "Latte",
            "variante_tamano": "grande", "tipo_precio": "regular", "precio_clp": 3200,
            "recoleccion_id": "REC-1", "observado_en": d1, "enlace": None,
        },
    ]
    cambios = detectar_cambios_precio(obs)
    assert len(cambios) == 1
    assert cambios[0]["precio_anterior_clp"] == 3200
    assert cambios[0]["precio_nuevo_clp"] == 3900
    assert cambios[0]["variacion_pct"] > 10


def test_mismo_dia_distinta_recoleccion_tampoco_genera_cambio():
    dia = datetime(2026, 12, 20, 9, 0, tzinfo=ZONA)
    tarde = datetime(2026, 12, 20, 18, 0, tzinfo=ZONA)
    obs = [
        {
            "precio_id": "1", "competidor_id": "C1", "producto_nombre": "Capuccino",
            "variante_tamano": "mediano", "tipo_precio": "regular", "precio_clp": 4500,
            "recoleccion_id": "R-AM", "observado_en": dia,
        },
        {
            "precio_id": "2", "competidor_id": "C1", "producto_nombre": "Capuccino",
            "variante_tamano": "mediano", "tipo_precio": "regular", "precio_clp": 3000,
            "recoleccion_id": "R-PM", "observado_en": tarde,
        },
    ]
    assert detectar_cambios_precio(obs) == []


def test_combo_no_se_compara_con_regular_mismo_nombre():
    d1 = datetime(2026, 11, 1, 10, 0, tzinfo=ZONA)
    d2 = datetime(2026, 12, 1, 10, 0, tzinfo=ZONA)
    obs = [
        {
            "precio_id": "1", "competidor_id": "C1", "producto_nombre": "Desayuno",
            "variante_tamano": "", "tipo_precio": "combo", "precio_clp": 9900,
            "recoleccion_id": "R2", "observado_en": d2,
        },
        {
            "precio_id": "2", "competidor_id": "C1", "producto_nombre": "Desayuno",
            "variante_tamano": "", "tipo_precio": "regular", "precio_clp": 4500,
            "recoleccion_id": "R1", "observado_en": d1,
        },
    ]
    assert detectar_cambios_precio(obs) == []


def test_iqr_excluye_outlier_tipo_jarra_en_jugos():
    # Tres vasos ~3.500–4.000 y una jarra 10.200
    est = estadisticas_robustas([3500, 3600, 3800, 4000, 10200])
    assert est["n"] == 5
    assert 10200 in est["outliers"]
    assert 10200 not in est["valores_filtrados"]
    assert est["mediana"] is not None
    assert est["mediana"] < 5000
    assert est["q1"] is not None and est["q3"] is not None
    assert est["iqr"] == est["q3"] - est["q1"]


def test_confianza_alta_media_baja():
    assert confianza_estadistica(n_comparables=3, iqr=200, mediana=3500, dias_desde_ultima=3) == "Alta"
    assert confianza_estadistica(n_comparables=2, iqr=400, mediana=3500, dias_desde_ultima=10) == "Media"
    assert confianza_estadistica(n_comparables=1, iqr=0, mediana=3500, dias_desde_ultima=3) == "Baja"
    assert confianza_estadistica(n_comparables=0, iqr=None, mediana=None) == "Baja"


def test_temporada_hemisferio_sur_y_prioridad():
    assert temporada_de(datetime(2026, 1, 15, tzinfo=ZONA)) == "verano"
    assert temporada_de(datetime(2026, 4, 2, tzinfo=ZONA)) == "otono"
    assert temporada_de(datetime(2026, 7, 1, tzinfo=ZONA)) == "invierno"
    assert temporada_de(datetime(2026, 10, 10, tzinfo=ZONA)) == "primavera"
    assert prioridad_estacional_categoria("Jugos y fríos", "verano") == "alta"
    assert prioridad_estacional_categoria("Chocolate caliente", "invierno") == "alta"
    assert prioridad_estacional_categoria("Jugos y fríos", "invierno") != "alta"


def test_resumen_temporada_sin_inventar_ventas():
    r = resumen_temporada(temporada="verano", ventas_por_mes={}, categorias_carta=["Jugos", "Cafés"])
    assert r["tiene_historial"] is False
    assert r["unidades_temporada"] is None
    assert r["nota"]
    assert any(p["prioridad"] == "alta" for p in r["prioridad_categorias"] if p["categoria"] == "Jugos")
    r2 = resumen_temporada(temporada="verano", ventas_por_mes={12: 10, 1: 20}, categorias_carta=[])
    assert r2["tiene_historial"] is True
    assert r2["unidades_temporada"] == 30


def test_proyeccion_sin_ventas_no_inventa():
    p = proyectar_demanda_30d(unidades_7d=0, unidades_30d=0, unidades_90d=0, factor_estacional=1.3)
    assert p["unidades_proyectadas"] is None
    assert p["base_calculo"] == "sin_ventas"


def test_proyeccion_con_historico_y_verano_frio():
    factor = factor_estacional_categoria("Bebidas frías", "verano")
    assert factor > 1.0
    p = proyectar_demanda_30d(unidades_7d=14, unidades_30d=50, unidades_90d=140, factor_estacional=factor)
    assert p["unidades_proyectadas"] is not None
    assert p["unidades_baja"] < p["unidades_proyectadas"] < p["unidades_alta"]
    assert "temporada" in p["base_calculo"]


def test_escalon_precio_no_salta_a_mediana():
    # 3000 × 1,08 = 3240 → múltiplo de 100 = 3200; nunca salta a la mediana 4500.
    sugerido = escalon_precio(3000, 4500)
    assert sugerido == 3200
    assert escalon_precio(4500, 4500) is None
    assert escalon_precio(5000, 4500) is None
