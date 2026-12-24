"""Actividad de competidores (IN-01 a IN-03): frecuencia día × hora, hashtags e interacción agregada."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from servicio.cafeteria.actividad_competencia import ActividadCompetencia, hashtags_de
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.core.permisos import Denegado, NoEncontrado

Z = ZoneInfo("America/Santiago")


def test_hashtags_sin_distinguir_mayusculas_ni_tildes_y_sin_duplicar():
    assert hashtags_de("Nuevo #CaféDeTemporada y #cafedetemporada con #Kuchen! #2x1 # ") == ["cafedetemporada", "kuchen"]
    assert hashtags_de("") == [] and hashtags_de(None) == []


pytestmark_db = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _fuente(c, mi, metodo="api_oficial"):  # noqa: F811
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    comp = mi.registrar_competidor(admin, EMP, f"Café Actividad {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://actividad-{uuid.uuid4().hex[:6]}.example/{metodo}", metodo,
                            "Equipo", "Licencia comercial vigente", uso_comercial=True,
                            vigencia_hasta=date.today() + timedelta(days=90), clave=k())
    mi.aprobar_fuente(ger, EMP, f["fuente_id"], "fuente comercial aprobada para pruebas")
    return comp["competidor_id"], f["fuente_id"]


def _publicar(mi, c, fuente_id, items):  # noqa: F811
    return mi.ejecutar_recoleccion(actor(c, "u-admin"), EMP, fuente_id, items=items, http_status=200)


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
@pytest.mark.rf("RF-079")
def test_matriz_hashtags_e_interaccion(c, sucursal):  # noqa: F811
    mi, ac = InteligenciaMercado(c), ActividadCompetencia(c)
    cid, fid = _fuente(c, mi)
    hoy = datetime.now(Z).date()
    # el martes más reciente a las 10:15 hora de Chile (24 publicaciones con distinto texto) y 3 los sábados a las 18:00
    martes = hoy - timedelta(days=(hoy.weekday() - 1) % 7)
    base = datetime(martes.year, martes.month, martes.day, 10, 15, tzinfo=Z)
    items = [{"referencia_externa": f"p{i}", "texto": f"Promo {i} #CaféDelDía #cafedeldia" + (" #Kuchen" if i < 5 else ""),
              "interacciones_proxy": 10 + i, "fecha_publicacion": base + timedelta(minutes=i), "enlace": f"https://x.example/p{i}"}
             for i in range(24)]
    sab = hoy - timedelta(days=(hoy.weekday() - 5) % 7)
    items += [{"referencia_externa": f"s{i}", "texto": f"Finde {i} #Kuchen", "interacciones_proxy": None,
               "fecha_publicacion": datetime(sab.year, sab.month, sab.day, 18, i, tzinfo=Z)} for i in range(3)]
    _publicar(mi, c, fid, items)

    r = ac.actividad(actor(c, "u-ger"), EMP, cid, desde=hoy - timedelta(days=13), hasta=hoy)
    f = r["frecuencia"]
    assert f["publicaciones"] == 27 and not f["muestra_insuficiente"]
    assert f["mejores_tramos"][0] == {"dia": "martes", "hora": "10:00", "publicaciones": 24, "porcentaje": 88.9}
    assert f["mejores_tramos"][1]["dia"] == "sábado" and f["mejores_tramos"][1]["hora"] == "18:00"
    assert f["matriz"][1]["horas"][10] == 24 and f["matriz"][5]["horas"][18] == 3

    tags = {h["hashtag"]: h for h in r["hashtags"]}
    assert tags["#cafedeldia"]["conteo"] == 24, "mayúsculas, tildes y repeticiones cuentan como uno"
    assert tags["#kuchen"]["conteo"] == 8 and tags["#kuchen"]["variacion_pct"] is None
    assert r["hashtags"][0]["hashtag"] == "#cafedeldia"

    i = r["interaccion"]
    assert i["ranking"][0]["interaccion"] == 33 and i["publicaciones_con_dato"] == 24
    assert i["total"] == sum(10 + n for n in range(24)) and i["temas_comentarios"] is None
    assert i["nota_temas"] == (
        "No se guardan perfiles personales de quienes comentan: solo el total de interacción pública, "
        "que es un indicador y no ventas."
    )
    assert "RF-" not in i["nota_temas"]
    assert r["modifica_precios"] is False


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_muestra_insuficiente_y_web_publica_no_cuenta(c, sucursal):  # noqa: F811
    mi, ac = InteligenciaMercado(c), ActividadCompetencia(c)
    cid, fid = _fuente(c, mi)
    ahora = datetime.now(Z)
    _publicar(mi, c, fid, [{"referencia_externa": f"p{i}", "texto": f"Post {i}", "fecha_publicacion": ahora - timedelta(hours=i + 1)} for i in range(5)])
    r = ac.actividad(actor(c, "u-ger"), EMP, cid)
    assert r["frecuencia"]["publicaciones"] == 5 and r["frecuencia"]["muestra_insuficiente"] is True

    cid2, fid2 = _fuente(c, mi, metodo="web_publica")
    _publicar(mi, c, fid2, [{"referencia_externa": f"w{i}", "texto": f"[Cafés] Latte {i} · $3500 CLP #oferta"} for i in range(30)])
    r2 = ac.actividad(actor(c, "u-ger"), EMP, cid2)
    assert r2["frecuencia"]["publicaciones"] == 0 and r2["hashtags"] == [], "la fecha de captura no es fecha de publicación"


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_variacion_de_hashtags_contra_el_periodo_anterior(c, sucursal):  # noqa: F811
    mi, ac = InteligenciaMercado(c), ActividadCompetencia(c)
    cid, fid = _fuente(c, mi)
    ahora = datetime.now(Z).replace(hour=12, minute=0, second=0, microsecond=0)
    nuevos = [{"referencia_externa": f"n{i}", "texto": f"Hoy {i} #Navidad", "fecha_publicacion": ahora - timedelta(days=1, minutes=i)} for i in range(6)]
    viejos = [{"referencia_externa": f"v{i}", "texto": f"Antes {i} #navidad", "fecha_publicacion": ahora - timedelta(days=40, minutes=i)} for i in range(4)]
    _publicar(mi, c, fid, nuevos + viejos)
    t = ac.actividad(actor(c, "u-ger"), EMP, cid)["hashtags"][0]
    assert t["hashtag"] == "#navidad" and t["conteo"] == 6 and t["periodo_anterior"] == 4 and t["variacion_pct"] == 50.0


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_permiso_y_competidor_inexistente(c, sucursal):  # noqa: F811
    mi, ac = InteligenciaMercado(c), ActividadCompetencia(c)
    cid, _ = _fuente(c, mi)
    with pytest.raises(Denegado):
        ac.actividad(actor(c, "u-caja"), EMP, cid)
    with pytest.raises(NoEncontrado):
        ac.actividad(actor(c, "u-ger"), EMP, "COMP-NO-EXISTE")
