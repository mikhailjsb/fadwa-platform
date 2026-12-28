"""Regresión del motor de cruce de la Matriz de precios.

Sin Postgres: valida que envasado/Para Llevar no cruce con taza/porción, y que
sándwiches/empanadas exijan el tipo (avocado≠pizza) en vez de colapsar al genérico.
"""
from __future__ import annotations

import pytest

from servicio.cafeteria import extractor_cafeteria as ex
from servicio.cafeteria.radar_comercial import RadarComercial, _cruce_comparable


def _comparable(a: str, b: str, *, cat_a: str = "", cat_b: str = "") -> bool:
    return _cruce_comparable(a, b, categoria_a=cat_a, categoria_b=cat_b)


@pytest.mark.parametrize("nombre", [
    "Caja Té Dogus de Cereza",
    "Caja Akbar Té Verde",
    "Caja de Té akbar de Limón y Lima",
    "Café en grano 250g",
    "Café molido 500g",
    "Bolsa de café 1kg",
])
def test_extractor_marca_envasados_retail(nombre):
    assert ex.es_envasado(nombre) or ex.es_envasado(nombre, "Para Llevar")
    canon, cat = ex._producto(ex._plano(nombre))
    assert canon in ("Té envasado", "Café en grano (bolsa)")
    assert cat in ("Para Llevar", "Venta de café")


@pytest.mark.parametrize("caja", [
    "Caja Té Dogus de Cereza",
    "Caja Akbar Té Verde",
    "Caja de Té akbar de Limón y Lima",
])
@pytest.mark.parametrize("taza", [
    "Té",
    "Te",
    "Té / infusión",
    "Infusión",
])
def test_caja_te_para_llevar_no_cruza_taza_de_te(caja, taza):
    assert not _comparable(caja, taza, cat_a="Para Llevar", cat_b="Otras bebidas")
    assert not _comparable(caja, taza, cat_a="Para Llevar")
    assert not _comparable(caja, taza)


def test_sandwich_avocado_no_cruza_pizza_ni_generico():
    assert not _comparable("Sándwich avocado", "Sándwich pizza")
    assert not _comparable("Sándwich avocado", "Sándwich")
    assert not _comparable("Sándwich avocado", "Sandwich")
    assert not _comparable("Sándwich avocado", "Sánguche")
    assert _comparable("Sándwich avocado", "Sándwich avocado")
    assert _comparable("Sándwich avocado", "Sándwich palta")


@pytest.mark.parametrize("a,b", [
    ("Empanada árabe", "Empanada árabe"),
    ("Empanada árabe", "Empanada arabe"),
    ("Cappuccino", "Capuccino"),
    ("Capuccino", "Capuchino"),
    ("Café en grano 250g", "Café en grano 250g"),
    ("Café en grano 250g", "Café molido 250g"),
    ("Latte", "Café con leche"),
    ("Flat white", "Flat white"),
])
def test_cruces_legitimos_siguen_comparables(a, b):
    assert _comparable(a, b), f"{a!r} debería cruzar con {b!r}"


def test_empanada_arabe_no_cruza_otras_ni_generica():
    assert not _comparable("Empanada árabe", "Empanada")
    assert not _comparable("Empanada árabe", "Empanada de queso")
    assert not _comparable("Empanada árabe", "Empanada de pino")


def test_kuchen_manzana_no_cruza_frambuesa():
    assert not _comparable("Kuchen de manzana", "Kuchen de frambuesa")
    assert _comparable("Kuchen de manzana", "Kuchen manzana")


def test_precios_para_cruce_filtra_te_envasado_y_sandwich():
    """Simula el filtrado de `_precios_para_cruce` sin base de datos."""
    mercado = {
        "nom:caja te dogus de cereza": [],
        "CAT-TE-INF": [
            {
                "precio_id": "p1", "competidor_id": "c1", "catalogo_id": "CAT-TE-INF",
                "producto_nombre": "Té", "precio_clp": 2490, "categoria": "Otras bebidas",
                "variante_tamano": None, "confianza": 0.9, "enlace": None, "observado_en": None,
            },
            {
                "precio_id": "p2", "competidor_id": "c2", "catalogo_id": "CAT-TE-INF",
                "producto_nombre": "Té / infusión", "precio_clp": 2700, "categoria": "Otras bebidas",
                "variante_tamano": None, "confianza": 0.9, "enlace": None, "observado_en": None,
            },
        ],
        "CAT-SAND": [
            {
                "precio_id": "p3", "competidor_id": "c1", "catalogo_id": "CAT-SAND",
                "producto_nombre": "Sándwich pizza", "precio_clp": 4500, "categoria": "Salados",
                "variante_tamano": None, "confianza": 0.9, "enlace": None, "observado_en": None,
            },
        ],
        "CAT-AVO": [
            {
                "precio_id": "p4", "competidor_id": "c1", "catalogo_id": "CAT-AVO",
                "producto_nombre": "Sándwich avocado", "precio_clp": 3800, "categoria": "Salados",
                "variante_tamano": None, "confianza": 0.9, "enlace": None, "observado_en": None,
            },
        ],
        "CAT-CAP": [
            {
                "precio_id": "p5", "competidor_id": "c1", "catalogo_id": "CAT-CAP",
                "producto_nombre": "Cappuccino", "precio_clp": 3200, "categoria": "Cafés",
                "variante_tamano": "grande", "confianza": 0.9, "enlace": None, "observado_en": None,
            },
        ],
        "CAT-EMP": [
            {
                "precio_id": "p6", "competidor_id": "c1", "catalogo_id": "CAT-EMP",
                "producto_nombre": "Empanada árabe", "precio_clp": 2200, "categoria": "Salados",
                "variante_tamano": None, "confianza": 0.9, "enlace": None, "observado_en": None,
            },
        ],
        "CAT-CAFE250": [
            {
                "precio_id": "p7", "competidor_id": "c1", "catalogo_id": "CAT-CAFE250",
                "producto_nombre": "Café en grano 250g", "precio_clp": 8900, "categoria": "Venta de café",
                "variante_tamano": None, "confianza": 0.9, "enlace": None, "observado_en": None,
            },
        ],
    }
    cats = {
        "CAT-TE-INF": {"nombre": "Té / infusión", "categoria": "Otras bebidas"},
        "CAT-SAND": {"nombre": "Sándwich", "categoria": "Salados"},
        "CAT-AVO": {"nombre": "Sándwich avocado", "categoria": "Salados"},
        "CAT-CAP": {"nombre": "Capuccino", "categoria": "Cafés"},
        "CAT-EMP": {"nombre": "Empanada árabe", "categoria": "Salados"},
        "CAT-CAFE250": {"nombre": "Café en grano 250g", "categoria": "Venta de café"},
    }
    sinonimos = [
        ("CAT-TE-INF", "Té"),
        ("CAT-TE-INF", "Te"),
        ("CAT-SAND", "Sandwich"),
        ("CAT-CAP", "Cappuccino"),
    ]

    class _FakeCursor:
        def execute(self, *_a, **_k):
            return self

        def fetchall(self):
            return list(sinonimos)

    radar = RadarComercial.__new__(RadarComercial)
    radar.c = _FakeCursor()

    te_caja = RadarComercial._precios_para_cruce(
        radar, "emp", mercado, cats,
        catalogo_id=None, clave_producto="Caja Té Dogus de Cereza",
        categoria_producto="Para Llevar",
    )
    assert te_caja == [], "cajas de té no deben heredar precios de taza de té"

    avo = RadarComercial._precios_para_cruce(
        radar, "emp", mercado, cats,
        catalogo_id="CAT-AVO", clave_producto="Sándwich avocado",
        categoria_producto="Salados",
    )
    assert [x["precio_clp"] for x in avo] == [3800]
    assert all(x["producto_nombre"] != "Sándwich pizza" for x in avo)

    avo_via_generico = RadarComercial._precios_para_cruce(
        radar, "emp", mercado, cats,
        catalogo_id="CAT-SAND", clave_producto="Sándwich avocado",
        categoria_producto="Salados",
    )
    assert all(x["producto_nombre"] != "Sándwich pizza" for x in avo_via_generico)
    assert all(x["precio_clp"] != 4500 for x in avo_via_generico), (
        "no heredar precios del sándwich pizza vía catálogo genérico"
    )

    cap = RadarComercial._precios_para_cruce(
        radar, "emp", mercado, cats,
        catalogo_id="CAT-CAP", clave_producto="Capuccino",
        categoria_producto="Cafés",
    )
    assert [x["precio_clp"] for x in cap] == [3200]

    emp = RadarComercial._precios_para_cruce(
        radar, "emp", mercado, cats,
        catalogo_id="CAT-EMP", clave_producto="Empanada árabe",
        categoria_producto="Salados",
    )
    assert [x["precio_clp"] for x in emp] == [2200]

    cafe = RadarComercial._precios_para_cruce(
        radar, "emp", mercado, cats,
        catalogo_id="CAT-CAFE250", clave_producto="Café en grano 250g",
        categoria_producto="Venta de café",
    )
    assert [x["precio_clp"] for x in cafe] == [8900]


def test_funciones_de_cruce_son_puras_y_cacheadas():
    """El cruce carta × competencia llama a estas funciones millones de veces: van con caché y devuelven valores inmutables."""
    from servicio.cafeteria import radar_comercial as rc
    assert isinstance(rc._alias_planos("latte grande"), frozenset) and isinstance(rc._tokens_tipo("te verde"), frozenset)
    assert rc._plano("Café  Mocha") == rc._plano("café mocha") == "cafe mocha"
    antes = rc._alias_planos.cache_info().hits
    rc._alias_planos("latte grande"); rc._alias_planos("latte grande")
    assert rc._alias_planos.cache_info().hits >= antes + 2
    assert rc._familia_generica("torta de chocolate") == rc._familia_generica("torta de chocolate")
