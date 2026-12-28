"""Instagram de las cafeterías vía proveedor OSINT con llave (#267): descubre la cuenta, registra la fuente pendiente y lee métricas."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from servicio.cafeteria import colector_mercado as cm, descubrimiento_mercado as dm, vigilancia_mercado as vm
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import EMP, URL_SERVIDOR, actor, c, sucursal, url  # noqa: F401


def test_handle_instagram_desde_osm():
    assert dm.handle_instagram("https://www.instagram.com/Fadwa.Cafe/?hl=es") == "fadwa.cafe"
    assert dm.handle_instagram("@cafe_x") == "cafe_x" and dm.handle_instagram("cafe_x") == "cafe_x"
    assert dm.handle_instagram("https://instagram.com/p/ABC123/") is None
    assert dm.handle_instagram("no es una cuenta!") is None and dm.handle_instagram(None) is None
    n = dm.parsear_overpass({"elements": [{"type": "node", "id": 1, "tags": {"name": "Café Uno", "contact:instagram": "https://instagram.com/cafe.uno"}}]})
    assert n[0]["instagram"] == "cafe.uno"


def test_payload_de_hikerapi_trae_reels_con_metricas():
    medios = [{"pk": 111, "code": "Cabc", "caption_text": "Café en la arena ☕ #chillan", "taken_at": 1_766_000_000, "like_count": 120, "comment_count": 8,
               "play_count": 108000, "product_type": "clips", "coauthor_producers": [{"username": "alguien"}]},
              {"pk": 222, "code": "Cdef", "caption": {"text": "Foto del patio"}, "taken_at": 1_765_000_000, "like_count": 30, "comment_count": 1, "product_type": "feed"}]
    for payload in (medios, [medios, "cursor"], {"response": {"items": medios}}):
        a, b = cm.parsear_payload_oficial("https://api.hikerapi.com/x", payload)
        assert a["enlace"] == "https://www.instagram.com/reel/Cabc/" and a["vistas"] == 108000 and a["es_reel"] and a["es_colaboracion"]
        assert a["interacciones_proxy"] == 128 and a["fecha_publicacion"].startswith("2025-")
        assert b["enlace"] == "https://www.instagram.com/p/Cdef/" and b["vistas"] is None and not b["es_reel"] and b["texto"] == "Foto del patio"
        assert "alguien" not in str(a)


def test_hiker_resuelve_la_cuenta_y_pide_sus_publicaciones_sin_insistir_ante_429():
    pedidos = []

    def ok(u, b):
        pedidos.append(u)
        return (200, {"pk": "4455"}) if "by/username" in u else (200, [[{"pk": 1, "code": "C1", "caption_text": "x", "taken_at": 1_766_000_000}], "c"])
    estado, payload = cm._leer_hiker("https://api.hikerapi.com/v1/user/by/username?username=cafe", "k", ok)
    assert estado == 200 and pedidos[1] == "https://api.hikerapi.com/v1/user/medias/chunk?user_id=4455"
    pedidos.clear()
    assert cm._leer_hiker("https://api.hikerapi.com/v1/user/by/username?username=cafe", "k", lambda u, b: (429, None)) == (429, None)
    assert cm._leer_hiker("https://api.hikerapi.com/v2/user/medias?user_id=9", "k", ok)[0] == 200 and len(pedidos) == 1


pytestmark_db = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_ciclo_registra_la_fuente_social_pendiente_y_tras_aprobar_guarda_metricas(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OSINTGRAM_EXPERIMENTAL_HABILITADO", "1")
    monkeypatch.setenv("HIKERAPI_KEY", "llave-de-prueba")
    mi, admin, ger = InteligenciaMercado(c), actor(c, "u-admin"), actor(c, "u-ger")
    sistema = vm.actor_sistema(EMP)
    comp = mi.registrar_competidor(admin, EMP, f"Café Redes {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", cuenta_profesional="cafe.redes",
                                   clave=f"k-{uuid.uuid4().hex}")
    assert vm.registrar_fuentes_sociales(mi, sistema, EMP) >= 1
    assert vm.registrar_fuentes_sociales(mi, sistema, EMP) == 0                       # idempotente
    fid, estado, por = c.execute("SELECT id, estado, registrado_por FROM mi_fuentes WHERE empresa_id = %s AND competidor_id = %s AND metodo = 'osintgram_experimental'",
                                 (EMP, comp["competidor_id"])).fetchone()
    assert estado == "pendiente" and por == vm.SISTEMA                                   # nunca se aprueba sola
    assert fid not in vm.fuentes_vencidas_de_revision(mi, EMP, 1)
    mi.aprobar_fuente(ger, EMP, fid, "cuenta comercial aprobada")
    assert fid in vm.fuentes_vencidas_de_revision(mi, EMP, 1)

    def hiker(u, b):
        assert b == "llave-de-prueba"
        if "by/username" in u:
            return 200, {"pk": "77"}
        return 200, [[{"pk": 9, "code": "CREEL", "caption_text": "Café en la arena", "taken_at": 1_766_000_000, "like_count": 50,
                       "comment_count": 5, "play_count": 9000, "product_type": "clips"}], "fin"]
    res = cm.sincronizar_fuente_oficial(mi, sistema, EMP, fid, fetcher=hiker)
    assert res["items_recibidos"] == 1
    vistas, reel = c.execute("SELECT vistas, es_reel FROM mi_observaciones WHERE empresa_id = %s AND fuente_id = %s", (EMP, fid)).fetchone()
    assert (vistas, reel) == (9000, True)
