"""Vigilancia de mercado automática y propia (RF-076..079, SDD-14): descubrir -> aprobar -> recolectar sin captura manual."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from servicio.cafeteria import vigilancia_mercado as vm
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401 - fixtures compartidas
    EMP, URL_SERVIDOR, actor, c, sucursal, url,
)
from servicio.core.permisos import Denegado

pytestmark = [pytest.mark.postgres,
              pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

HTML = "<ul><li>Latte $3.500</li><li>Promo 2x1 cappuccino $5.900</li></ul>"


def _overpass(sufijo: str, n: int = 2) -> dict:
    return {"elements": [
        {"type": "node", "id": int(uuid.uuid4().int % 10**9), "tags": {
            "name": f"Café {sufijo} {i}", "website": f"https://cafe-{sufijo}-{i}.example/carta", "addr:city": "Chillán"}}
        for i in range(n)
    ]}


def _ciclo(mi, payload, *, html=HTML, intervalo=20, descubrir=True, categorias=("cafeteria",)):
    llamadas = []

    def fuente(u, b):
        llamadas.append(u)
        return (200, html(u) if callable(html) else html)

    r = vm.ejecutar_ciclo(mi, EMP, zona="Chillán", categorias=categorias, intervalo_horas=intervalo, descubrir=descubrir,
                          fetcher_descubrimiento=lambda q: (200, payload), fetcher_fuente=fuente)
    return r, llamadas


@pytest.mark.rf("RF-076", "RF-077")
def test_descubre_y_registra_con_el_sistema_sin_sincronizar_lo_no_aprobado(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    r, llamadas = _ciclo(mi, _overpass(suf))
    assert r["descubrimiento"][0]["competidores_nuevos"] == 2 and r["descubrimiento"][0]["fuentes_pendientes"] == 2
    assert llamadas == [] and r["fuentes_sincronizadas"] == 0, "fuente pendiente no se recolecta (CA-14.01)"
    reg = c.execute("SELECT DISTINCT registrado_por FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()
    assert reg == [(vm.SISTEMA,)]


@pytest.mark.rf("RF-076", "RF-085")
def test_el_actor_del_sistema_no_puede_aprobar_y_la_persona_si(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    _ciclo(mi, _overpass(uuid.uuid4().hex[:6], 1))
    fid = c.execute("SELECT id FROM mi_fuentes WHERE estado = 'pendiente' AND registrado_por = %s LIMIT 1", (vm.SISTEMA,)).fetchone()[0]
    with pytest.raises(Denegado):
        mi.aprobar_fuente(vm.actor_sistema(EMP), EMP, fid, "intento del worker")
    r = vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "revisadas: sitios comerciales públicos", [fid])
    assert r["aprobadas"] == 1 and r["fuente_ids"] == [fid]
    assert c.execute("SELECT estado, aprobado_por FROM mi_fuentes WHERE id = %s", (fid,)).fetchone() == ("aprobada", "u-ger")


def test_aprobar_en_bloque_exige_permiso_y_motivo(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    with pytest.raises(Denegado):
        vm.aprobar_descubiertas(mi, actor(c, "u-caja"), EMP, "motivo suficiente")
    with pytest.raises(TransicionInvalida):
        vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "   ")


@pytest.mark.rf("RF-077", "RF-078")
def test_ciclo_completo_recolecta_precios_deduplica_y_respeta_el_intervalo(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    _ciclo(mi, _overpass(suf))
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)

    r1, llamadas1 = _ciclo(mi, _overpass(suf), descubrir=False)
    assert sorted(llamadas1) == sorted(u for (u,) in c.execute("SELECT url FROM mi_fuentes WHERE id = ANY(%s)", (ids,)).fetchall())
    assert r1["fuentes_sincronizadas"] == 2 and not r1["errores"]
    obs = c.execute("SELECT count(*) FROM mi_observaciones WHERE fuente_id = ANY(%s)", (ids,)).fetchone()[0]
    assert obs == 4, "2 líneas con precio por fuente, extraídas sin captura manual"

    r2, llamadas2 = _ciclo(mi, _overpass(suf), descubrir=False)
    assert llamadas2 == [] and r2["fuentes_sincronizadas"] == 0, "dentro del intervalo no se vuelve a pedir la página"

    # fuerza la revisión: el contenido idéntico no genera observaciones nuevas (CA-14.02: una sola observación)
    c.execute("UPDATE mi_recolecciones SET creado_en = now() - interval '2 days' WHERE fuente_id = ANY(%s)", (ids,))
    r3, _ = _ciclo(mi, _overpass(suf), descubrir=False)
    assert r3["fuentes_sincronizadas"] == 2
    assert c.execute("SELECT count(*) FROM mi_observaciones WHERE fuente_id = ANY(%s)", (ids,)).fetchone()[0] == 4


@pytest.mark.rf("RF-077")
def test_una_fuente_caida_no_detiene_a_las_demas(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    _ciclo(mi, _overpass(suf))
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)

    def falla_la_primera(u):
        if f"cafe-{suf}-0" in u:
            raise OSError("conector caído")
        return HTML

    r, _ = _ciclo(mi, _overpass(suf), html=falla_la_primera, descubrir=False)
    assert r["fuentes_sincronizadas"] == 1 and len(r["errores"]) == 1 and "conector caído" in r["errores"][0]


@pytest.mark.rf("RF-078", "RF-079")
def test_el_ciclo_llega_hasta_senales_de_precio_y_comparativa(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    carta = ("<h2>Cafés</h2><ul><li>Cappuccino Chico $2.800 · Grande $3.600</li><li>Latte $3.500</li></ul>"
             "<h2>Promociones</h2><p>2 cafés + kuchen $7.500 hasta el domingo</p>")
    _ciclo(mi, _overpass(suf, 1))
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)
    r, _ = _ciclo(mi, _overpass(suf, 1), html=carta, descubrir=False)
    assert r["fuentes_sincronizadas"] == 1 and not r["errores"]

    señales = c.execute("SELECT producto_nombre, variante_tamano, precio_clp, tipo_precio, comparable_equivalente, requiere_revision "
                        "FROM mi_senales WHERE fuente_id = ANY(%s) ORDER BY precio_clp", (ids,)).fetchall()
    assert len(señales) == 4
    chico = [s for s in señales if s[1] == "chico"][0]
    assert chico[0] == "Capuccino" and chico[2] == 2800 and chico[3] == "regular" and chico[4] and not chico[5]
    latte = [s for s in señales if s[0] == "Latte"][0]
    assert latte[4] is False, "sin tamaño no entra al benchmark equivalente (CA-14.03)"
    combo = [s for s in señales if s[3] == "combo"][0]
    assert combo[2] == 7500

    # cambio de precio en la siguiente corrida: nueva observación y señal, queda la historia
    c.execute("UPDATE mi_recolecciones SET creado_en = now() - interval '1 day' WHERE fuente_id = ANY(%s)", (ids,))
    _ciclo(mi, _overpass(suf, 1), html=carta.replace("$3.600", "$3.900"), descubrir=False)
    precios = sorted(p for (p,) in c.execute("SELECT precio_clp FROM mi_senales WHERE fuente_id = ANY(%s) AND variante_tamano = 'grande'", (ids,)))
    assert precios == [3600, 3900]


@pytest.mark.rf("RF-076")
def test_redes_sociales_se_descubren_pero_no_se_registran_como_fuente_web(c, sucursal):  # noqa: F811
    from servicio.cafeteria.descubrimiento_mercado import es_sitio_propio
    assert es_sitio_propio("https://cafe-propio.cl/carta") and es_sitio_propio("https://www.lacafeteria.cl")
    assert not es_sitio_propio("https://m.facebook.com/almaata.organico") and not es_sitio_propio("https://www.instagram.com/x")
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    payload = {"elements": [
        {"type": "node", "id": int(uuid.uuid4().int % 10**9), "tags": {"name": f"Con web {suf}", "website": f"https://web-{suf}.example/"}},
        {"type": "node", "id": int(uuid.uuid4().int % 10**9), "tags": {"name": f"Solo FB {suf}", "website": f"https://facebook.com/solo{suf}"}}]}
    r, _ = _ciclo(mi, payload)
    assert r["descubrimiento"][0]["competidores_nuevos"] == 2 and r["descubrimiento"][0]["fuentes_pendientes"] == 1


@pytest.mark.rf("RF-076")
def test_sitios_semilla_quedan_pendientes_y_no_se_duplican(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    urls = (f"https://semilla-{suf}.example/carta", "https://instagram.com/no_web", "http://sin-https.example/")
    r = vm.ejecutar_ciclo(mi, EMP, zona="Chillán", urls_semilla=urls, descubrir=False)
    assert r["semillas_nuevas"] == 1, "solo https y sitios propios"
    assert c.execute("SELECT estado, registrado_por FROM mi_fuentes WHERE url = %s", (urls[0],)).fetchone() == ("pendiente", vm.SISTEMA)
    assert vm.ejecutar_ciclo(mi, EMP, zona="Chillán", urls_semilla=urls, descubrir=False)["semillas_nuevas"] == 0


def test_horarios_manana_y_tarde_en_hora_de_chile():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    z = ZoneInfo("America/Santiago")
    h = vm.parsear_horarios("16:00, 9:00, xx, 09:00, 25:99")
    assert h == ("09:00", "16:00") and vm.parsear_horarios(None) == vm.HORARIOS_POR_DEFECTO
    assert vm.proximo_horario(datetime(2026, 12, 23, 8, 0, tzinfo=z), h) == datetime(2026, 12, 23, 9, 0, tzinfo=z)
    assert vm.proximo_horario(datetime(2026, 12, 23, 9, 0, tzinfo=z), h) == datetime(2026, 12, 23, 16, 0, tzinfo=z)
    assert vm.proximo_horario(datetime(2026, 12, 23, 17, 0, tzinfo=z), h) == datetime(2026, 12, 24, 9, 0, tzinfo=z)
    assert vm.ultimo_horario(datetime(2026, 12, 23, 8, 0, tzinfo=z), h) == datetime(2026, 12, 22, 16, 0, tzinfo=z)
    assert vm.ultimo_horario(datetime(2026, 12, 23, 12, 0, tzinfo=z), h) == datetime(2026, 12, 23, 9, 0, tzinfo=z)
    # la hora UTC no corre el día: 23:30 UTC del 23 en verano chileno ya es 20:30 del mismo día
    assert vm.proximo_horario(datetime(2026, 12, 23, 23, 30, tzinfo=ZoneInfo("UTC")), h).day == 24


def test_configuracion_desde_entorno(monkeypatch):
    monkeypatch.delenv("MERCADO_VIGILANCIA", raising=False)
    assert vm.configuracion_desde_entorno() is None
    monkeypatch.setenv("MERCADO_VIGILANCIA", "1")
    assert vm.configuracion_desde_entorno() == {"zona": "Chillán", "categorias": vm.CATEGORIAS_POR_DEFECTO,
                                                "horarios": ("09:00", "16:00"), "urls_semilla": vm.cargar_semillas_archivo()}
    monkeypatch.setenv("MERCADO_ZONA", "Concepción")
    monkeypatch.setenv("MERCADO_CATEGORIAS", "bar, heladeria")
    monkeypatch.setenv("MERCADO_HORARIOS", "07:30,13:00,18:30")
    monkeypatch.setenv("MERCADO_URLS_SEMILLA", "https://a.cl/carta, http://inseguro.cl , https://b.cl")
    assert vm.configuracion_desde_entorno() == {"zona": "Concepción", "categorias": ("bar", "heladeria"),
                                                "horarios": ("07:30", "13:00", "18:30"),
                                                "urls_semilla": vm.cargar_semillas_archivo() + ("https://a.cl/carta", "https://b.cl")}


@pytest.mark.rf("RF-077")
def test_una_carta_grande_cabe_en_la_cuota_de_las_fuentes_del_sistema(c, sucursal):  # noqa: F811
    """Caso real (Fuente Alemana, Chillán): 150 ítems con precio en una sola página."""
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    _ciclo(mi, _overpass(suf, 1))
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    assert c.execute("SELECT cuota_diaria_items FROM mi_fuentes WHERE id = ANY(%s)", (ids,)).fetchone()[0] >= 300
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)
    carta = "<h2>Cafés</h2><ul>" + "".join(f"<li>Café especial {i} $ {3000 + i}</li>" for i in range(150)) + "</ul>"
    r, _ = _ciclo(mi, _overpass(suf, 1), html=carta, descubrir=False)
    assert not r["errores"] and r["fuentes_sincronizadas"] == 1 and r["fuentes"][0]["items_recibidos"] == 150


@pytest.mark.rf("RF-078")
def test_lo_fuera_del_rubro_se_guarda_como_observacion_pero_no_genera_senal(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    _ciclo(mi, _overpass(suf, 1))
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)
    carta = "<h2>Carta</h2><ul><li>Nescafé grande $2.700</li><li>Churros $3.200</li><li>Pollo asado pobre $9.900</li><li>Cazuela de vacuno $8.900</li></ul>"
    _ciclo(mi, _overpass(suf, 1), html=carta, descubrir=False)
    obs = c.execute("SELECT count(*) FROM mi_observaciones WHERE fuente_id = ANY(%s)", (ids,)).fetchone()[0]
    nombres = sorted(n for (n,) in c.execute("SELECT producto_nombre FROM mi_senales WHERE fuente_id = ANY(%s)", (ids,)).fetchall())
    assert obs == 4, "las cuatro líneas quedan guardadas"
    assert len(nombres) == 2 and not any("Pollo" in n or "Cazuela" in n for n in nombres), "solo cafetería genera señal"


@pytest.mark.rf("RF-076")
def test_el_competidor_toma_el_nombre_de_su_pagina_pero_no_pisa_uno_puesto_por_una_persona(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    u1, u2 = f"https://menu.auto-{suf}.example/carta", f"https://manual-{suf}.example/carta"
    vm.ejecutar_ciclo(mi, EMP, zona="Chillán", urls_semilla=(u1,), descubrir=False)
    admin = actor(c, "u-admin")
    comp = mi.registrar_competidor(admin, EMP, f"Nombre puesto a mano {suf}", "cafeteria", "Chillán", url_publica=u2, clave=k_())
    f2 = mi.registrar_fuente(admin, EMP, comp["competidor_id"], u2, "web_publica", "Equipo", "Carta pública", uso_comercial=True,
                             vigencia_hasta=__import__("datetime").date.today() + __import__("datetime").timedelta(days=90), clave=k_())
    fid1 = c.execute("SELECT id FROM mi_fuentes WHERE url = %s", (u1,)).fetchone()[0]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", [fid1])
    mi.aprobar_fuente(actor(c, "u-ger"), EMP, f2["fuente_id"], "carta pública aprobada")
    html = f"<title>Café Auto {suf} | Carta</title><h2>Cafés</h2><li>Latte grande $3.500</li>"
    _ciclo(mi, _overpass(suf, 0), html=html, descubrir=False)
    nombres = dict(c.execute("SELECT f.url, comp.nombre FROM mi_fuentes f JOIN mi_competidores comp ON comp.id = f.competidor_id "
                             "AND comp.empresa_id = f.empresa_id WHERE f.url = ANY(%s)", ([u1, u2],)).fetchall())
    assert nombres[u1] == f"Café Auto {suf}", "el dominio se reemplaza por el nombre comercial"
    assert nombres[u2] == f"Nombre puesto a mano {suf}", "un nombre puesto por una persona no se pisa"


def k_():
    return uuid.uuid4().hex





@pytest.mark.rf("RF-077")
def test_estado_de_la_vigilancia_resume_fuentes_recolecciones_y_senales(c, sucursal, monkeypatch):  # noqa: F811
    from servicio.core.permisos import Denegado
    monkeypatch.setenv("MERCADO_VIGILANCIA", "1")
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    _ciclo(mi, _overpass(suf, 2))
    antes = vm.estado(mi, actor(c, "u-ger"), EMP)
    assert antes["habilitada"] and antes["fuentes"]["pendientes"] >= 2 and antes["proxima_franja"]
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)
    _ciclo(mi, _overpass(suf, 2), html="<h2>Cafés</h2><li>Latte grande $3.500</li>", descubrir=False)
    ahora = vm.estado(mi, actor(c, "u-ger"), EMP)
    assert ahora["fuentes"]["aprobadas"] >= 2 and ahora["recolecciones_24h"]["ejecutada"] >= 2
    assert ahora["ultima_recoleccion"] and ahora["senales"]["total"] >= 2
    with pytest.raises(Denegado):
        vm.estado(mi, actor(c, "u-caja"), EMP)


def test_estado_apagado_cuando_no_esta_habilitada(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.delenv("MERCADO_VIGILANCIA", raising=False)
    e = vm.estado(InteligenciaMercado(c), actor(c, "u-ger"), EMP)
    assert e["habilitada"] is False and e["proxima_franja"] is None


@pytest.mark.rf("RF-076")
def test_varias_urls_de_un_mismo_negocio_comparten_competidor(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    u1, u2 = f"https://carta-{suf}.example/", f"https://tienda-{suf}.example/pasteleria"
    n = vm.registrar_semillas(mi, vm.actor_sistema(EMP), EMP, ((f"Negocio {suf}", u1), (f"Negocio {suf}", u2)), "Chillán")
    assert n == 2
    comps = c.execute("SELECT count(DISTINCT competidor_id), count(*) FROM mi_fuentes WHERE url = ANY(%s)", ([u.lower().rstrip("/") for u in (u1, u2)],)).fetchone()
    assert comps == (1, 2), "un negocio con dos sitios no cuenta doble en las estadísticas de mercado"
    assert vm.registrar_semillas(mi, vm.actor_sistema(EMP), EMP, ((f"Negocio {suf}", u1),), "Chillán") == 0


def test_el_archivo_de_fuentes_certificadas_es_consistente():
    import csv
    filas = list(csv.DictReader(vm.ARCHIVO_SEMILLAS.open(encoding="utf-8", newline="")))
    assert len(filas) >= 10 and len({f["url"] for f in filas}) == len(filas), "sin URLs repetidas"
    for f in filas:
        assert f["url"].startswith("https://") and f["registrar"] in ("si", "no") and f["negocio"] and f["observacion"]
        assert f["precios_cafeteria"].isdigit() and f["comparables"].isdigit()
        if f["registrar"] == "si":
            assert int(f["precios_cafeteria"]) >= 5, f"{f['negocio']}: solo se registra lo que entrega precios de cafetería"
    registradas = vm.cargar_semillas_archivo()
    assert len(registradas) == sum(1 for f in filas if f["registrar"] == "si") >= 4
    assert not any("facebook" in u or "instagram" in u for _, u in registradas)


def test_la_url_de_la_fuente_conserva_las_mayusculas_de_la_ruta_y_no_duplica(c, sucursal):  # noqa: F811
    """#268: antes toda la URL pasaba a minúsculas y la ruta de una carta podía dejar de existir."""
    from servicio.cafeteria.inteligencia_mercado import normalizar_url_fuente
    assert normalizar_url_fuente("https://Ejemplo.CL/Carta/Menu/?x=Y#frag") == "https://ejemplo.cl/Carta/Menu?x=Y"
    assert normalizar_url_fuente("HTTPS://A.cl/") == "https://a.cl" and normalizar_url_fuente("  https://a.cl/B  ") == "https://a.cl/B"
    mi = InteligenciaMercado(c)
    suf = uuid.uuid4().hex[:6]
    admin = actor(c, "u-admin")
    comp = mi.registrar_competidor(admin, EMP, f"Mayúsculas {suf}", "cafeteria", "Chillán", clave=uuid.uuid4().hex)
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://Sitio-{suf}.CL/Carta/Desayunos/", "web_publica", "Equipo", "Carta pública",
                            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), clave=uuid.uuid4().hex)
    assert f["url"] == f"https://sitio-{suf}.cl/Carta/Desayunos"
    with pytest.raises(TransicionInvalida, match="duplicada"):
        mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://sitio-{suf}.cl/carta/desayunos", "web_publica", "Equipo", "Carta pública",
                            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), clave=uuid.uuid4().hex)
    assert vm.registrar_semillas(mi, vm.actor_sistema(EMP), EMP, ((f"Mayúsculas {suf}", f"https://SITIO-{suf}.cl/Carta/Desayunos/"),), "Chillán") == 0


def test_el_arranque_registra_las_semillas_aunque_hoy_ya_hubiera_lecturas(c, sucursal, url, monkeypatch):  # noqa: F811
    """Una versión nueva puede traer fuentes certificadas nuevas: no deben esperar a la próxima franja."""
    import threading
    suf = uuid.uuid4().hex[:6]
    nueva = f"https://semilla-arranque-{suf}.example/carta"
    mi = InteligenciaMercado(c)
    # simula «hoy ya hubo una lectura»: se aprueba y lee una fuente cualquiera
    _ciclo(mi, _overpass(suf, 1))
    ids = [f[0] for f in c.execute("SELECT id FROM mi_fuentes WHERE url LIKE %s", (f"%cafe-{suf}-%",)).fetchall()]
    vm.aprobar_descubiertas(mi, actor(c, "u-ger"), EMP, "sitios comerciales públicos revisados", ids)
    _ciclo(mi, _overpass(suf, 1), html="<h2>Cafés</h2><li>Latte grande $3.500</li>", descubrir=False)
    assert vm._hay_recoleccion_desde(c, EMP, vm.ultimo_horario(__import__("datetime").datetime.now(vm.ZONA_CHILE), ("00:00",)))
    listo = threading.Event()
    real = vm.registrar_semillas

    def espiar(*a, **k):
        r = real(*a, **k)
        listo.set()
        return r

    monkeypatch.setattr(vm, "registrar_semillas", espiar)
    monkeypatch.setattr(vm, "_correr", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no debía correr el ciclo completo")))
    hilo = vm.iniciar_hilo(url[0], EMP, zona="Chillán", categorias=(), horarios=("00:00",), urls_semilla=(("Negocio Arranque", nueva),), espera_inicial_segundos=0)
    assert listo.wait(15), "el hilo no registró las semillas al arrancar"
    assert c.execute("SELECT estado FROM mi_fuentes WHERE url = %s", (nueva,)).fetchone() == ("pendiente",)
    assert hilo.daemon
