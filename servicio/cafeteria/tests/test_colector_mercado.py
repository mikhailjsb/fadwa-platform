"""Pruebas del colector oficial autorizado y listados de mercado (RF-077, RF-085, SDD-14)."""
from __future__ import annotations

from datetime import date, timedelta

import json
import pytest

from servicio.cafeteria.colector_mercado import (
    parsear_html_publico,
    robots_permite,
    parsear_payload_oficial,
    sincronizar_fuente_oficial,
    validar_url_publica_https,
)
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401 - fixtures compartidas
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)


def test_parseo_graph_api_y_catalogo_publico():
    graph = {
        "data": [
            {
                "id": "ig-1001",
                "caption": "Nuevo cold brew vainilla $3.900",
                "permalink": "https://graph.example/p/1001",
                "like_count": 42,
                "comments_count": 5,
            }
        ]
    }
    res_g = parsear_payload_oficial("https://graph.example/feed", graph)
    assert len(res_g) == 1
    assert res_g[0]["referencia_externa"] == "ig-1001"
    assert res_g[0]["interacciones_proxy"] == 47
    assert "cold brew" in res_g[0]["texto"]

    catalogo = {
        "categories": [
            {"title": "Cafés", "items": [{"id": "esp", "title": "Espresso", "price": 2400, "description": "Doble"}]}
        ]
    }
    res_c = parsear_payload_oficial("https://cafe.example/api/menu", catalogo)
    assert len(res_c) == 1
    assert "[Cafés] Espresso · $2400 CLP" in res_c[0]["texto"]


def test_ssrf_rechaza_http_y_direcciones_locales_o_privadas():
    for mala in (
        "http://cafe.example/api/menu",
        "https://localhost/api",
        "https://127.0.0.1/api",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/internal",
        "https://192.168.1.10/admin",
    ):
        with pytest.raises(TransicionInvalida):
            validar_url_publica_https(mala)


def test_ssrf_con_fetcher_sigue_bloqueando_ip_literal_privada():
    """Fetcher de prueba omite DNS, pero no admite IP literal privada (sin bypass SSRF)."""
    from unittest.mock import MagicMock

    mi = MagicMock()
    mi.c.execute.return_value.fetchone.return_value = (
        "https://127.0.0.1/secreto", "api_oficial", "aprobada", True,
    )
    actor = MagicMock()
    with pytest.raises(TransicionInvalida):
        sincronizar_fuente_oficial(
            mi, actor=actor, empresa_id="EMP-X", fuente_id="f1",
            fetcher=lambda url, bearer: (200, {}),
        )
    actor.exigir.assert_called_once()


def test_validar_url_sin_dns_bloquea_literales_y_permite_hostname():
    with pytest.raises(TransicionInvalida):
        validar_url_publica_https("https://10.0.0.5/x", resolver_dns=False)
    assert validar_url_publica_https("https://example.com/carta", resolver_dns=False).startswith("https://")


def test_redirect_ssrf_rechaza_destinos_privados(monkeypatch):
    """Una fuente pública que redirige a loopback/metadata/privada no debe seguirse."""
    from servicio.cafeteria import colector_mercado as cm

    class _FakeResp:
        def __init__(self, status=200, body=b"{}"):
            self.status = status
            self._body = body

        def read(self, _n=-1):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class _FakeOpener:
        def __init__(self, destino: str):
            self.destino = destino
            self.visto = None

        def open(self, req, timeout=None):
            self.visto = req
            # Simula el handler: revalida el Location como haría _RedirectSeguro.
            cm.validar_url_publica_https(self.destino)
            return _FakeResp()

    for destino in (
        "https://127.0.0.1/secreto",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.1/interno",
    ):
        opener = _FakeOpener(destino)
        monkeypatch.setattr(cm, "_opener_seguro", lambda o=opener: o)
        with pytest.raises(TransicionInvalida):
            cm._fetch_https_json("https://example.com/ok")

    # El handler de redirección también rechaza en el salto (sin abrir la red).
    handler = cm._RedirectSeguro()
    req = __import__("urllib.request").request.Request("https://example.com/inicio")
    for destino in (
        "https://127.0.0.1/x",
        "https://169.254.169.254/y",
        "https://10.0.0.1/z",
        "http://example.com/downgrade",
    ):
        with pytest.raises(TransicionInvalida):
            handler.redirect_request(req, None, 302, "Found", {}, destino)


def test_redirect_otro_host_no_reenvia_cabeceras_sensibles():
    """Si el 3xx apunta a otro origen, Authorization/Cookie/Proxy-Authorization no viajan."""
    from urllib.request import Request

    from servicio.cafeteria import colector_mercado as cm

    handler = cm._RedirectSeguro()
    req = Request(
        "https://1.1.1.1/menu.json",
        headers={
            "Authorization": "Bearer token-comercial",
            "Proxy-Authorization": "Basic abc",
            "Cookie": "sid=secreto",
            "Accept": "application/json",
            "User-Agent": "FadwaMarketCollector/1.0",
        },
        method="GET",
    )
    otro = handler.redirect_request(req, None, 302, "Found", {}, "https://8.8.8.8/menu.json")
    assert otro is not None
    cab = {k.lower(): v for k, v in otro.header_items()}
    assert "authorization" not in cab
    assert "proxy-authorization" not in cab
    assert "cookie" not in cab
    assert cab.get("accept") == "application/json"
    mismo = handler.redirect_request(req, None, 302, "Found", {}, "https://1.1.1.1/otro.json")
    cab_mismo = {k.lower(): v for k, v in mismo.header_items()}
    assert cab_mismo.get("authorization") == "Bearer token-comercial"
    assert cab_mismo.get("cookie") == "sid=secreto"


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
@pytest.mark.rf("RF-077", "RF-085", "CA-14.02", "CA-14.10")
def test_sincronizar_api_oficial_bloquea_osintgram_y_maneja_200_429_403(c, sucursal, monkeypatch):  # noqa: F811
    mi = InteligenciaMercado(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    vig = date.today() + timedelta(days=90)

    comp = mi.registrar_competidor(admin, EMP, f"Café Vecino {sucursal}", "cafeteria", "Chillán", clave=k())

    # 1. Fuente osintgram_experimental bloqueada para ejecución automática (RF-085)
    f_osint = mi.registrar_fuente(
        admin, EMP, comp["competidor_id"], f"https://example.com/osint/{sucursal}", "osintgram_experimental",
        "Equipo", "Interna", uso_comercial=True, vigencia_hasta=vig, clave=k(),
    )
    mi.aprobar_fuente(ger, EMP, f_osint["fuente_id"], "solo prueba de bloqueo")
    with pytest.raises(TransicionInvalida, match="osintgram_experimental está bloqueado"):
        sincronizar_fuente_oficial(mi, admin, EMP, f_osint["fuente_id"], fetcher=lambda u, b: (200, {"data": []}))

    # 1b. Con indicador y clave corre, y solo guarda métricas agregadas (sin ubicación ni personas)
    monkeypatch.setenv("OSINTGRAM_EXPERIMENTAL_HABILITADO", "1")
    with pytest.raises(TransicionInvalida, match="HIKERAPI_KEY"):
        sincronizar_fuente_oficial(mi, admin, EMP, f_osint["fuente_id"], fetcher=lambda u, b: (200, {"data": []}))
    monkeypatch.setenv("HIKERAPI_KEY", "clave-prueba")
    post = {"data": [{"id": "p1", "caption": "Promo 2x1 en latte #cafe", "permalink": "https://example.com/p/1",
                      "like_count": 5, "comments_count": 1, "timestamp": "2026-12-01T10:00:00+0000",
                      "location": {"name": "Casa de alguien", "lat": -36.6, "lng": -72.1}}]}
    visto = {}
    r0 = sincronizar_fuente_oficial(
        mi, admin, EMP, f_osint["fuente_id"], fetcher=lambda u, b: (visto.setdefault("b", b), (200, post))[1],
    )
    assert visto["b"] == "clave-prueba" and r0["adaptador_ejecutado"] == "osintgram_experimental"
    assert r0["items_nuevos"] == 1
    assert "Casa de alguien" not in str(mi.listar_observaciones(admin, EMP, fuente_id=f_osint["fuente_id"]))
    monkeypatch.delenv("OSINTGRAM_EXPERIMENTAL_HABILITADO")

    # 2. Fuente api_oficial aprobada: 200 guarda y deduplica, 429 difiere, 403 suspende
    f_api = mi.registrar_fuente(
        admin, EMP, comp["competidor_id"], f"https://example.com/api/{sucursal}/menu.json", "api_oficial",
        "Equipo", "API comercial", uso_comercial=True, vigencia_hasta=vig, clave=k(),
    )
    mi.aprobar_fuente(ger, EMP, f_api["fuente_id"], "fuente comercial oficial aprobada")

    payload = {"categories": [{"title": "Fríos", "items": [{"id": "iced-1", "title": "Iced Latte", "price": 3800}]}]}
    r1 = sincronizar_fuente_oficial(mi, admin, EMP, f_api["fuente_id"], fetcher=lambda u, b: (200, payload))
    assert r1["estado"] == "ejecutada" and r1["items_nuevos"] == 1 and r1["adaptador_ejecutado"] == "api_oficial"

    r2 = sincronizar_fuente_oficial(mi, admin, EMP, f_api["fuente_id"], fetcher=lambda u, b: (200, payload))
    assert r2["items_nuevos"] == 0 and r2["items_duplicados"] == 1

    obs = mi.listar_observaciones(admin, EMP, fuente_id=f_api["fuente_id"])
    assert len(obs) == 1 and "Iced Latte" in obs[0]["texto_minimo"]

    sen = mi.registrar_senal(
        admin, EMP, obs[0]["observacion_id"],
        {
            "categoria": "frios", "producto_nombre": "Iced Latte", "variante_tamano": "grande",
            "precio_clp": 3800, "moneda": "CLP", "impuestos_incluidos": True, "canal": "carta_web",
            "tipo_precio": "regular", "vigencia_texto": None, "vigencia_verificable": False,
            "fecha_senal": date.today().isoformat(), "enlace": obs[0]["enlace"],
            "extractor_version": "manual-1.0", "confianza": 0.65,
        },
    )
    senales = mi.listar_senales(admin, EMP, estado="pendiente")
    assert any(s["senal_id"] == sen["senal_id"] for s in senales)

    r429 = sincronizar_fuente_oficial(mi, admin, EMP, f_api["fuente_id"], fetcher=lambda u, b: (429, None))
    assert r429["estado"] == "diferida" and r429["pos_afectado"] is False

    r403 = sincronizar_fuente_oficial(mi, admin, EMP, f_api["fuente_id"], fetcher=lambda u, b: (403, None))
    assert r403["estado"] == "suspendida" and r403["fuente_estado"] == "suspendida"


@pytest.mark.rf("RF-077", "CA-14.02")
def test_web_publica_extrae_precios_y_respeta_robots():
    html = ("<html><head><script>var x='$9.999';</script></head><body><h1>Carta</h1>"
            "<ul><li>Iced Latte grande $3.800</li><li>Iced Latte grande $3.800</li><li>Combo desayuno $4500</li>"
            "<li>Sin precio aquí</li></ul></body></html>")
    items = parsear_html_publico("https://example.com/carta", html)
    assert [i["texto"] for i in items] == ["Iced Latte grande $3.800", "Combo desayuno $4500"]
    assert robots_permite("User-agent: *" + chr(10) + "Disallow: /privado", "https://example.com/carta")
    assert not robots_permite("User-agent: *" + chr(10) + "Disallow: /carta", "https://example.com/carta")


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
@pytest.mark.rf("RF-077", "CA-14.02")
def test_sincronizar_web_publica_guarda_precios_y_ofertas(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    comp = mi.registrar_competidor(admin, EMP, f"Tienda Web {sucursal}", "cafeteria", "Chillán", clave=k())
    f = mi.registrar_fuente(
        admin, EMP, comp["competidor_id"], f"https://example.com/web/{sucursal}/carta", "web_publica",
        "Equipo", "Carta pública", uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), clave=k(),
    )
    mi.aprobar_fuente(ger, EMP, f["fuente_id"], "carta pública aprobada")
    html = "<ul><li>Latte $3.500</li><li>Promo 2x1 cappuccino $5.900</li></ul>"
    r = sincronizar_fuente_oficial(mi, admin, EMP, f["fuente_id"], fetcher=lambda u, b: (200, html))
    assert r["adaptador_ejecutado"] == "web_publica" and r["items_nuevos"] == 2
    r2 = sincronizar_fuente_oficial(mi, admin, EMP, f["fuente_id"], fetcher=lambda u, b: (200, html))
    assert r2["items_nuevos"] == 0 and r2["items_duplicados"] == 2


def test_payload_oficial_trae_metricas_de_reels_sin_identidades():
    from servicio.cafeteria.colector_mercado import parsear_payload_oficial
    items = parsear_payload_oficial("https://instagram.example/x", {"data": [
        {"id": "1", "caption": "Café en la arena", "permalink": "https://i/p/1", "like_count": 10, "comments_count": 2,
         "media_product_type": "REELS", "views": 108000, "shares": 3524, "saved": 400, "video_duration": 60,
         "collaborators": [{"username": "alguien"}]},
        {"id": "2", "caption": "Post", "like_count": 1, "views": "-5", "shares": True}]})
    a, b = items
    assert (a["vistas"], a["compartidos"], a["guardados"], a["duracion_s"], a["es_reel"], a["es_colaboracion"]) == (108000, 3524, 400, 60, True, True)
    assert "alguien" not in str(a)                         # solo si hubo colaboración, nunca con quién
    assert b["vistas"] is None and b["compartidos"] is None and not b["es_reel"] and not b["es_colaboracion"]


def test_carta_pintada_con_javascript_se_lee_del_json_publico_del_mismo_sitio():
    """#266: la página no trae precios, pero su script consulta /api/menu (público). Se leen solo rutas del mismo sitio y no las privadas."""
    from servicio.cafeteria import colector_mercado as cm, extractor_cafeteria as ex
    js = "fetch('/api/menu'); fetch('/api/admin/pedidos'); fetch('/api/cuenta'); fetch('/api/menu');"
    assert ex.rutas_api_publicas(js) == ["/api/menu"]
    menu = {"categorias": [{"id": "cafes", "nombre": "Cafés"}],
            "productos": [{"nombre": "Latte grande", "precio": 3500, "categoria": "cafes", "disponible": True, "extras": []},
                          {"nombre": "Agotado", "precio": 2000, "categoria": "cafes", "disponible": False},
                          {"nombre": "Sin precio", "precio": None}]}
    pedidos: list[str] = []

    def llamar(u, _b):
        pedidos.append(u)
        if u.endswith("/app.js"):
            return 200, js
        if u.endswith("/api/menu"):
            return 200, json.dumps(menu)
        return 404, None

    html = '<html><body><div id="menu"></div><script src="/app.js"></script><script src="https://otro-sitio.example/x.js"></script></body></html>'
    items = cm._items_cafeteria("https://ama.example/cafes", html, llamar, None, resolver_dns=False)
    assert [(i["precio_clp"], i["categoria"]) for i in items] == [(3500, "Cafés")]
    assert all("otro-sitio" not in u and "admin" not in u and "cuenta" not in u for u in pedidos)
