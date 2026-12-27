"""Extractor propio para cartas de cafetería (RF-078, CA-14.03): sin red, sin base de datos."""
from __future__ import annotations

import json

import pytest

from servicio.cafeteria import extractor_cafeteria as ex
from servicio.cafeteria.inteligencia_mercado import validar_salida_ia

URL = "https://cafe-ejemplo.cl/carta"

CARTA = """
<html><head><script>var precio='$9.999';</script></head><body>
<h2>Cafés</h2>
<ul>
  <li>Espresso doble $2.200</li>
  <li>Cappuccino Chico $2.800 · Grande $3.600</li>
  <li>Latte 12 oz .... $3.500</li>
  <li>Flat White
      $3.300</li>
</ul>
<h2>Pastelería</h2>
<ul><li>Kuchen de nuez $3.200</li><li>Brownie con helado $3.900</li></ul>
<h3>Promociones</h3>
<p>2 cafés + kuchen $7.500 hasta el domingo</p>
<p>Camiseta del local $12.000</p>
</body></html>
"""


def _por(items, canon, tam=None, tipo="regular"):
    return [i for i in items if i["producto_canonico"] == canon and i["variante_tamano"] == tam and i["tipo_precio"] == tipo]


def test_precio_clp_formatos_chilenos_y_rechazo_de_absurdos():
    assert ex.precio_clp("Latte $3.500") == 3500
    assert ex.precio_clp("Latte $ 3500") == 3500
    assert ex.precio_clp("Torta 12.900 CLP") == 12900
    assert ex.precio_clp("$12") is None and ex.precio_clp("$9.999.999") is None and ex.precio_clp("sin precio") is None


@pytest.mark.parametrize("nombre,canon", [
    ("Desayuno americano", "Brunch / desayuno"),
    ("Desayuno americano con huevos", "Brunch / desayuno"),
    ("Sándwich americano", "Sándwich"),
    ("Americano", "Americano"),
    ("Queque de chocolate", "Queque"),
    ("Tarta de chocolate", "Tarta"),
    ("Panqueques con chocolate", "Brunch / desayuno"),
    ("Waffle con chocolate", "Brunch / desayuno"),
    ("Chocolate caliente", "Chocolate caliente"),
])
def test_americano_y_chocolate_no_se_comen_desayunos_ni_pasteleria(nombre, canon):
    assert ex.clasificar(nombre)[0] == canon


@pytest.mark.parametrize("nombre,canon,categoria", [
    ("Caja Té Dogus de Cereza", "Té envasado", "Para Llevar"),
    ("Caja Akbar Té Verde", "Té envasado", "Para Llevar"),
    ("Caja de Té akbar de Limón y Lima", "Té envasado", "Para Llevar"),
    ("Café en grano 250g", "Café en grano (bolsa)", "Venta de café"),
    ("Café molido 500 gr", "Café en grano (bolsa)", "Venta de café"),
    ("Té", "Té / infusión", "Otras bebidas"),
    ("Capuccino", "Capuccino", "Cafés"),
])
def test_te_y_cafe_envasado_no_colapsan_a_bebida_de_carta(nombre, canon, categoria):
    assert ex.clasificar(nombre)[:2] == (canon, categoria)
    if categoria in ("Para Llevar", "Venta de café"):
        assert ex.es_envasado(nombre, categoria)


def test_torta_de_chocolate_no_cae_en_chocolate_caliente():
    """Orden de patrones: pastelería antes de bebida «chocolate» genérica."""
    items = ex.extraer_items("<h2>Pastelería</h2><li>Torta de chocolate $4.500</li><li>Chocolate caliente $2.800</li>", URL)
    torta = [i for i in items if "Torta" in (i["producto_canonico"] or "")]
    choco = [i for i in items if i["producto_canonico"] == "Chocolate caliente"]
    assert torta and torta[0]["producto_canonico"] == "Torta" and torta[0]["precio_clp"] == 4500
    assert torta[0]["nombre_original"].lower().startswith("torta")
    assert choco and choco[0]["precio_clp"] == 2800
    assert torta[0]["variante_tamano"] is None  # sin tamaño → no comparable en benchmark


def test_carta_html_categorias_tamanos_y_equivalencias():
    items = ex.extraer_items(CARTA, URL)
    cap = _por(items, "Capuccino", "chico") + _por(items, "Capuccino", "grande")
    assert sorted(i["precio_clp"] for i in cap) == [2800, 3600], "dos tamaños en la misma línea"
    assert _por(items, "Capuccino", "chico")[0]["categoria"] == "Cafés"
    assert _por(items, "Latte", "12 oz")[0]["precio_clp"] == 3500
    assert _por(items, "Flat white")[0]["precio_clp"] == 3300, "nombre y precio en líneas separadas"
    assert _por(items, "Espresso", "doble")[0]["precio_clp"] == 2200
    assert _por(items, "Kuchen")[0]["categoria"] == "Pastelería"
    assert all(i["precio_clp"] != 9999 for i in items), "el precio dentro de <script> se ignora"


def test_combo_con_vigencia_y_producto_fuera_del_rubro_va_a_revision():
    items = ex.extraer_items(CARTA, URL)
    combo = [i for i in items if i["tipo_precio"] == "combo"][0]
    assert combo["precio_clp"] == 7500 and combo["vigencia_texto"].startswith("hasta")
    assert combo["confianza"] >= 0.75
    ajeno = [i for i in items if "Camiseta" in i["nombre_original"]][0]
    assert ajeno["en_rubro"] is False and ajeno["confianza"] < 0.75, "fuera de la cafetería: revisión humana"


def test_jsonld_menu_tiene_mayor_confianza_y_se_deduplica_con_el_html():
    ld = {"@context": "https://schema.org", "@type": "Menu", "hasMenuSection": [
        {"@type": "MenuSection", "name": "Cafés", "hasMenuItem": [
            {"@type": "MenuItem", "name": "Cappuccino grande", "offers": {"@type": "Offer", "price": "3600", "priceCurrency": "CLP"}}]}]}
    html = f'<script type="application/ld+json">{json.dumps(ld)}</script>' + CARTA
    items = ex.extraer_items(html, URL)
    grande = _por(items, "Capuccino", "grande")
    assert len(grande) == 1 and grande[0]["fuente"] == "jsonld" and grande[0]["confianza"] == 0.9


def test_texto_estable_y_cambio_de_precio_genera_otra_observacion():
    a = ex.extraer_items("<h2>Cafés</h2><li>Latte grande $3.500</li>", URL)[0]
    b = ex.extraer_items("<h2>Cafés</h2><li>Latte grande $3.500</li>", URL)[0]
    c = ex.extraer_items("<h2>Cafés</h2><li>Latte grande $3.800</li>", URL)[0]
    assert a["texto"] == b["texto"] and a["texto"] != c["texto"], "la historia de precios queda en observaciones distintas"


def test_la_senal_cumple_el_esquema_cerrado_y_sin_tamano_no_es_comparable():
    for it in ex.extraer_items(CARTA, URL):
        validar_salida_ia(ex.a_senal(it))
    sin_tamano = ex.a_senal(_por(ex.extraer_items(CARTA, URL), "Kuchen")[0])
    assert "variante_tamano" not in sin_tamano


def test_candidatas_carta_solo_mismo_dominio_https_y_acotadas():
    html = ('<a href="/menu">Nuestra carta</a><a href="https://otro.cl/menu">ajeno</a><a href="/contacto">Contacto</a>'
            '<a href="/promociones-diciembre">Promos</a><a href="/foto-carta.jpg">foto</a><a href="http://cafe-ejemplo.cl/carta2">http</a>')
    assert ex.candidatas_carta("https://cafe-ejemplo.cl/", html) == ["https://cafe-ejemplo.cl/menu", "https://cafe-ejemplo.cl/promociones-diciembre"]


@pytest.mark.parametrize("html", ["", "<html></html>", "<p>Sin precios aquí</p>", None])
def test_paginas_sin_carta_no_fallan(html):
    assert ex.extraer_items(html or "", URL) == []


def test_variante_de_un_producto_desconocido_no_gana_confianza_por_heredar():
    """Visto en una carta real: un plato fuera del catálogo seguido de su versión «Grande»."""
    items = ex.extraer_items("<h2>Platos</h2><li>Lasaña boloñesa $9.900</li><li>Lasaña boloñesa Grande $12.900</li><li>Cortado $3.100</li><li>Cortado Grande $4.200</li>", URL)
    por = {(i["producto_canonico"], i["variante_tamano"]): i for i in items}
    assert por[("Lasaña boloñesa", None)]["confianza"] < 0.75 and por[("Lasaña boloñesa", "grande")]["confianza"] < 0.75
    assert not por[("Lasaña boloñesa", "grande")]["en_rubro"]
    assert por[("Cortado", None)]["confianza"] >= 0.75 and por[("Cortado", "grande")]["confianza"] >= 0.75


def test_cafe_instantaneo_y_bolleria_chilena_se_reconocen():
    items = ex.extraer_items("<h2>Cafetería</h2><li>Nescafé con Leche $2.900</li><li>Express Grande $4.100</li><li>Berlín casero $1.900</li><li>Alfajores $1.500</li><li>Churros $3.200</li>", URL)
    assert len(items) == 5 and all(i["en_rubro"] for i in items)


def test_brunch_de_cafeteria_se_reconoce():
    html = "<h2>Brunch</h2><li>Avocado on Toast $12.900</li><li>Eggs Benedict $18.900</li><li>Wonder bowl $9.900</li><li>Pancakes con frutas $8.500</li>"
    items = ex.extraer_items(html, URL)
    assert len(items) == 4 and all(i["en_rubro"] and i["confianza"] >= 0.75 for i in items)
    assert {i["categoria"] for i in items} == {"Desayunos y combos"}


@pytest.mark.parametrize("html,esperado", [
    ("<title>Carta - Carta Fuente alemana</title>", "Fuente alemana"),
    ("<title>Casa Chocolatée | Carta</title>", "Casa Chocolatée"),
    ('<meta property="og:site_name" content="Café Alma Ata"><title>Menú</title>', "Café Alma Ata"),
    ('<script type="application/ld+json">{"@type": "CafeOrCoffeeShop", "name": "La Cafetería"}</script><title>x</title>', "La Cafetería"),
    ("<title>Menú digital</title>", "host.cl"),
    ("", "host.cl"),
])
def test_nombre_comercial_desde_la_propia_pagina(html, esperado):
    assert ex.nombre_comercial(html, "host.cl") == esperado
