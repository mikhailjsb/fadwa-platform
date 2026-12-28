"""Valoración pública de competidores: puntaje y reseñas agregadas, sin textos ni autores."""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import EMP, URL_SERVIDOR, actor, c, k, sucursal, url  # noqa: F401
from servicio.cafeteria.valoracion_competencia import ValoracionCompetencia, nombres_coinciden, parsear_lugar


def test_parsear_lugar_solo_agregados():
    p = parsear_lugar({"id": "ChIJx", "displayName": {"text": "Casa Chocolate"}, "rating": 4.63, "userRatingCount": 312,
                       "reviews": [{"text": "no se guarda", "authorAttribution": {"displayName": "Persona"}}]})
    assert p == {"place_id": "ChIJx", "nombre": "Casa Chocolate", "puntaje": Decimal("4.6"), "total_resenas": 312, "sitio_web": None}
    assert parsear_lugar({"id": "a", "rating": 9})["puntaje"] is None      # fuera de rango: nunca se inventa
    assert parsear_lugar({"rating": 4.5}) is None and parsear_lugar("x") is None


def test_nombres_coinciden_evita_el_local_equivocado():
    assert nombres_coinciden("Casa Chocolate", "Casa Chocolate Chillán")
    assert nombres_coinciden("Café Murano", "Murano")
    assert not nombres_coinciden("Casa Chocolate", "Chocolatería Don Pepe")


def _fetcher(respuestas, llamadas):
    def f(metodo, u, cab, cuerpo):
        llamadas.append((metodo, u, cuerpo))
        return respuestas(metodo, u, cuerpo)
    return f


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_sincroniza_guarda_place_id_y_no_consulta_de_mas(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("VALORACION_MAX_CONSULTAS_DIA", "1000")
    mi, vc, admin = InteligenciaMercado(c), ValoracionCompetencia(c), actor(c, "u-admin")
    nombre = f"Café Valorado {uuid.uuid4().hex[:6]}"
    cid = mi.registrar_competidor(admin, EMP, nombre, "cafeteria", "Chillán", clave=k())["competidor_id"]
    llamadas: list = []

    def resp(metodo, u, cuerpo):
        if metodo == "POST":
            return 200, {"places": [{"id": "PID1", "displayName": {"text": nombre}, "rating": 4.4, "userRatingCount": 120}]}
        return 200, {"id": "PID1", "displayName": {"text": nombre}, "rating": 4.5, "userRatingCount": 130}

    hoy = date.today()
    r1 = vc.sincronizar(admin, EMP, fetcher=_fetcher(resp, llamadas), hoy=hoy - timedelta(days=7))
    assert r1["guardados"] >= 1 and llamadas[0][0] == "POST"
    llamadas.clear()
    vc.sincronizar(admin, EMP, fetcher=_fetcher(resp, llamadas), hoy=hoy)
    assert all(m == "GET" for m, _, _ in llamadas)                      # con place_id ya no se busca de nuevo
    fila = next(f for f in vc.valoraciones(admin, EMP)["ranking"] if f["competidor_id"] == cid)
    assert fila["puntaje"] == 4.5 and fila["variacion_puntaje"] == 0.1 and fila["variacion_resenas"] == 10 and not fila["poco_fiable"]


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_429_corta_sin_insistir_y_sin_clave_se_rechaza(c, sucursal, monkeypatch):  # noqa: F811
    admin, vc = actor(c, "u-admin"), ValoracionCompetencia(c)
    monkeypatch.delenv("GOOGLE_PLACES_API_KEY", raising=False)
    with pytest.raises(Exception, match="GOOGLE_PLACES_API_KEY"):
        vc.sincronizar(admin, EMP)
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "x")
    InteligenciaMercado(c).registrar_competidor(admin, EMP, f"Café Límite {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    llamadas: list = []
    r = vc.sincronizar(admin, EMP, fetcher=_fetcher(lambda *a: (429, None), llamadas))
    assert r["errores"][0]["http_status"] == 429 and len(llamadas) == 1 and r["guardados"] == 0


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_tope_diario_no_consulta(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "x")
    monkeypatch.setenv("VALORACION_MAX_CONSULTAS_DIA", "0")
    admin, vc = actor(c, "u-admin"), ValoracionCompetencia(c)
    InteligenciaMercado(c).registrar_competidor(admin, EMP, f"Café Tope {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    llamadas: list = []
    r = vc.sincronizar(admin, EMP, fetcher=_fetcher(lambda *a: (200, {}), llamadas))
    assert llamadas == [] and r["omitidos_por_tope"] >= 1


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_places_trae_el_sitio_web_y_registra_la_fuente_pendiente(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "x")
    monkeypatch.setenv("VALORACION_MAX_CONSULTAS_DIA", "1000")
    mi, vc, admin = InteligenciaMercado(c), ValoracionCompetencia(c), actor(c, "u-admin")
    nombre = f"Café Sitio {uuid.uuid4().hex[:6]}"
    cid = mi.registrar_competidor(admin, EMP, nombre, "cafeteria", "Chillán", clave=k())["competidor_id"]
    sitio = f"https://{uuid.uuid4().hex[:8]}.example/carta"

    def resp(metodo, u, cuerpo):
        lugar = {"id": "PID9", "displayName": {"text": nombre}, "rating": 4.2, "userRatingCount": 50, "websiteUri": sitio}
        return 200, ({"places": [lugar]} if metodo == "POST" else lugar)
    r = vc.sincronizar(admin, EMP, fetcher=_fetcher(resp, []))
    assert r.get("sitios_nuevos", 0) >= 1
    fila = c.execute("SELECT f.estado, f.metodo, f.registrado_por FROM mi_fuentes f WHERE f.empresa_id = %s AND f.competidor_id = %s", (EMP, cid)).fetchone()
    assert fila[0] == "pendiente" and fila[1] == "web_publica"                  # nunca nace aprobada
    assert c.execute("SELECT url_publica FROM mi_competidores WHERE empresa_id = %s AND id = %s", (EMP, cid)).fetchone()[0] == sitio
    assert vc.sincronizar(admin, EMP, fetcher=_fetcher(resp, [])).get("sitios_nuevos", 0) == 0   # idempotente
    # redes sociales y agregadores no se registran como sitio propio
    assert vc._registrar_sitio(admin, EMP, cid, "https://www.instagram.com/x") == 0
