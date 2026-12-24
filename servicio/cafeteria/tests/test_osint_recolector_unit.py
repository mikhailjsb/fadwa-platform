"""Recolector OSINT público: parseo RSS/OG y circuit-breaker (sin red real)."""
from __future__ import annotations

from servicio.cafeteria import osint_recolector as ox


RSS = """<?xml version="1.0"?><rss version="2.0"><channel>
<title>Noticias</title>
<item><title>Cafetería Fadwa abre terraza en Chillán</title>
<link>https://example.com/fadwa</link>
<description>Clientes elogian el café</description></item>
<item><title>Otro tema irrelevante de fútbol</title>
<link>https://example.com/futbol</link>
<description>gol</description></item>
</channel></rss>"""

HTML_OG = """
<html><head>
<meta property="og:title" content="Café Norte Chillán"/>
<meta property="og:description" content="Nuevo menú de invierno"/>
<meta property="og:url" content="https://example.com/norte"/>
<title>Ignorado</title>
</head><body></body></html>
"""


def test_parsear_rss_extrae_items():
    items = ox.parsear_rss(RSS)
    assert len(items) == 2
    assert "Fadwa" in items[0]["titulo"]
    assert items[0]["enlace"].endswith("/fadwa")


def test_parsear_opengraph():
    og = ox.parsear_opengraph(HTML_OG, "https://example.com/")
    assert og["titulo"] == "Café Norte Chillán"
    assert "invierno" in og["texto"]
    assert og["enlace"] == "https://example.com/norte"


def test_relevante_local():
    assert ox._relevante_local("La cafetería del centro en Chillán")
    assert ox._relevante_local("Fadwa abre terraza")
    assert not ox._relevante_local("Hospital de Chillán recibe donaciones")
    assert not ox._relevante_local("Resultado del partido de fútbol")


def test_recolectar_fuente_con_fetcher():
    def fake(url: str):
        return 200, RSS, {}

    res = ox.recolectar_fuente(ox.FUENTES_RSS[0], fetcher=fake)
    assert res["estado"] == "ok"
    assert len(res["items"]) >= 1


def test_recolectar_fuente_omitida_por_http():
    def fake(url: str):
        return 403, None, {}

    res = ox.recolectar_fuente(ox.FUENTES_RSS[0], fetcher=fake)
    assert res["estado"] == "omitida"
    assert "403" in res["motivo"]


def test_simulador_estacional_no_inventa_ventas():
    from servicio.cafeteria.ciencia_datos_mercado import simulador_estacional_chillan

    s = simulador_estacional_chillan(temporada="verano", mediana_mercado_clp=3500)
    assert s["inventa_ventas_pasadas"] is False
    assert "Modelo estacional Chillán" in s["etiqueta_modelo"]
    assert any("Cold Brew" in p["producto"] or "frío" in p["categoria"].casefold() or "Frías" in p["categoria"]
               for p in s["productos_empujar"])
