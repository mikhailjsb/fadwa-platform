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
    assert p["cantidad_compra_base"] == 1000.0


def test_palta_costo_pack_comercial_nunca_1089():
    """Regresión: Palta 200 g × $5,445/g no debe costear $1.089 (receta),
    sino el pack comercial 1 kg = 1000 g → $5.445."""
    from decimal import Decimal, ROUND_HALF_UP

    item = enriquecer_item_compra({
        "nombre": "Palta",
        "cantidad_sugerida": 200,
        "unidad": "g",
        "rubro_compra": "frescos_vega",
        "mejor_precio_unitario_clp": 5.445,
    })
    assert item["cantidad_compra_texto"] == "1 kg"
    assert item["cantidad_compra_base"] == 1000.0
    costo = (Decimal(str(item["mejor_precio_unitario_clp"]))
             * Decimal(str(item["cantidad_compra_base"]))).to_integral_value(
        rounding=ROUND_HALF_UP,
    )
    assert int(costo) == 5445
    assert int(costo) != 1089
    # Simula el campo que expone el panel / PDF
    item["costo_reposicion_estimado_clp"] = int(costo)
    assert item["costo_reposicion_estimado_clp"] == 5445


def test_zatar_frasco_500():
    p = presentacion_compra("Zatar", 15, "g")
    assert p["cantidad_compra_texto"] == "1 frasco (500 g)"
    assert p["cantidad_compra_base"] == 500.0


def test_unidades_envase_se_conservan():
    p = presentacion_compra("Aceitunas grilladas 600 g", 2, "u")
    assert p["cantidad_compra_texto"] == "2 u"
    assert p["cantidad_compra_base"] == 2.0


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
    assert item["cantidad_compra_base"] == 500.0
    assert item["insumo_id"] == "tahini"


def test_huevo_bandeja_cantidad_compra_base():
    p = presentacion_compra("Huevo", 2, "u")
    assert p["cantidad_compra_texto"] == "1 bandeja (30 u)"
    assert p["cantidad_compra_base"] == 30.0


def test_botella_ml_cantidad_compra_base():
    p = presentacion_compra("Aceite de oliva", 10, "ml")
    assert p["cantidad_compra_texto"] == "1 botella (1 L)"
    assert p["cantidad_compra_base"] == 1000.0


def test_ml_grandes_botellas():
    p = presentacion_compra("Leche entera", 2500, "ml")
    assert "botella" in p["cantidad_compra_texto"].lower() or "L" in p["cantidad_compra_texto"]
    assert p["cantidad_compra"] >= 2
    assert p["cantidad_compra_base"] == float(p["cantidad_compra"] * 1000)
