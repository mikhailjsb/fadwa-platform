"""Vigilancia de mercado automática y propia (RF-076..079, SDD-14): descubrir -> aprobar -> recolectar sin captura manual."""
from __future__ import annotations

import uuid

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
                                                "horarios": ("09:00", "16:00")}
    monkeypatch.setenv("MERCADO_ZONA", "Concepción")
    monkeypatch.setenv("MERCADO_CATEGORIAS", "bar, heladeria")
    monkeypatch.setenv("MERCADO_HORARIOS", "07:30,13:00,18:30")
    assert vm.configuracion_desde_entorno() == {"zona": "Concepción", "categorias": ("bar", "heladeria"),
                                                "horarios": ("07:30", "13:00", "18:30")}
