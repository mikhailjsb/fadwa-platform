"""Unidades comerciales de compra: nunca 2 g / 10 ml en la lista."""
from __future__ import annotations

from servicio.cafeteria.presentacion_compra import (
    enriquecer_item_compra,
    presentacion_compra,
)


def test_tahini_nunca_2_g():
    p = presentacion_compra("Tahini", 2, "g", rubro_compra="especialidad_arabe")
    assert p["cantidad_base"] == 2
    assert p["unidad_base"] == "g"
    assert "2 g" not in p["cantidad_compra_texto"]
    assert p["cantidad_compra_texto"] == "1 frasco (500 g)"
    assert p["presentacion_compra"] == "frasco_500g"


def test_aceite_oliva_nunca_10_ml():
    p = presentacion_compra("Aceite de oliva", 10, "ml")
    assert p["unidad_base"] == "ml"
    assert "10 ml" not in p["cantidad_compra_texto"]
    assert p["cantidad_compra_texto"] == "1 botella (1 L)"


def test_huevo_bandeja_30():
    p = presentacion_compra("Huevo", 2, "u")
    assert p["cantidad_compra_texto"] == "1 bandeja (30 u)"
    assert p["unidad_compra"] == "bandeja"


def test_palta_1_kg():
    p = presentacion_compra("Palta", 200, "g", rubro_compra="frescos_vega")
    assert p["cantidad_compra_texto"] == "1 kg"


def test_zatar_frasco_500():
    p = presentacion_compra("Zatar", 15, "g")
    assert p["cantidad_compra_texto"] == "1 frasco (500 g)"


def test_unidades_envase_se_conservan():
    p = presentacion_compra("Aceitunas grilladas 600 g", 2, "u")
    assert p["cantidad_compra_texto"] == "2 u"


def test_enriquecer_item_compra():
    item = enriquecer_item_compra({
        "nombre": "Tahini",
        "cantidad_sugerida": 2,
        "unidad": "g",
        "rubro_compra": "especialidad_arabe",
        "insumo_id": "tahini",
    })
    assert item["cantidad_compra_texto"] == "1 frasco (500 g)"
    assert item["cantidad_base"] == 2.0
    assert item["insumo_id"] == "tahini"


def test_ml_grandes_botellas():
    p = presentacion_compra("Leche entera", 2500, "ml")
    assert "botella" in p["cantidad_compra_texto"].lower() or "L" in p["cantidad_compra_texto"]
    assert p["cantidad_compra"] >= 2
