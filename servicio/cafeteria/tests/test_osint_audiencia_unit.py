"""Pruebas unitarias del pulso OSINT de audiencia Fadwa (sin PostgreSQL)."""
from __future__ import annotations

from servicio.cafeteria.osint_nlp import (
    severidad_de,
    sentimiento_de,
    temas_audiencia_de,
)


def test_temas_audiencia_detecta_atencion_cafe_espera_precio():
    texto = "La atención fue lenta, el café rico pero caro y la espera larga"
    temas = temas_audiencia_de(texto)
    assert "atencion" in temas
    assert "cafe" in temas
    assert "espera" in temas
    assert "precio" in temas


def test_temas_audiencia_ambiente_y_productos():
    assert "ambiente" in temas_audiencia_de("Local limpio y terraza con wifi")
    assert "productos" in temas_audiencia_de("El kuchen de manzana estaba perfecto")


def test_temas_audiencia_vacio():
    assert temas_audiencia_de("") == []
    assert temas_audiencia_de("hola") == []


def test_severidad_audiencia_reclamo_es_alta():
    assert severidad_de(
        tipo="resena", sentimiento="negativo", precios=[], descuentos=[],
        productos_clave=[], alcance="audiencia_fadwa",
    ) == "alta"


def test_severidad_audiencia_elogio_es_oportunidad():
    assert severidad_de(
        tipo="comentario", sentimiento="positivo", precios=[], descuentos=[],
        productos_clave=[], alcance="audiencia_fadwa",
    ) == "oportunidad"


def test_severidad_competencia_queja_sigue_oportunidad():
    assert severidad_de(
        tipo="resena", sentimiento="negativo", precios=[], descuentos=[],
        productos_clave=[], alcance="competencia",
    ) == "oportunidad"


def test_sentimiento_basico_espanol():
    assert sentimiento_de("Excelente café, amable y delicioso") == "positivo"
    assert sentimiento_de("Horrible demora y caro") == "negativo"


def test_sentimiento_con_negacion_palabra_completa_y_emojis():
    assert sentimiento_de("No es nada malo, rico") == "positivo"
    assert sentimiento_de("No es caro y es rico") == "positivo"
    assert sentimiento_de("Sin demora, nada de espera") != "negativo"
    assert sentimiento_de("Nunca más vuelvo, pésimo") == "negativo"
    assert sentimiento_de("Los cafés americanos") == "neutro"        # «rica» ya no se detecta dentro de «americanos»
    assert sentimiento_de("Ricos los dulces") == "positivo"           # plural
    assert sentimiento_de("😍🤎") == "positivo" and sentimiento_de("🤢") == "negativo"
    assert sentimiento_de("") == "neutro" and sentimiento_de(None) == "neutro"
