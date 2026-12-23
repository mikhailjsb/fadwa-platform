"""Vista previa de una fuente antes de aprobarla (#258): qué leería el colector, sin guardar nada."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from servicio.cafeteria import colector_mercado as cm
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.core.permisos import Denegado, NoEncontrado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

CARTA = ("<title>Café Luna | Carta</title><h2>Cafés</h2><ul><li>Espresso doble $2.200</li><li>Capuccino Chico $2.800 · Grande $3.600</li>"
         "<li>Latte 12 oz $3.500</li><li>Flat White $3.300</li></ul><h2>Pastelería</h2><ul><li>Kuchen de nuez $3.200</li><li>Brownie $3.900</li></ul>")


def _fuente(c, metodo="web_publica", estado="pendiente"):  # noqa: F811
    mi = InteligenciaMercado(c)
    admin = actor(c, "u-admin")
    comp = mi.registrar_competidor(admin, EMP, f"Previa {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://previa-{uuid.uuid4().hex[:6]}.example/carta", metodo, "Equipo", "Carta pública",
                            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), clave=k())
    if estado == "revocada":
        mi.revocar_fuente(actor(c, "u-ger"), EMP, f["fuente_id"], "rechazada en la revisión")
    return mi, f["fuente_id"]


def test_la_vista_previa_muestra_que_leeria_y_no_guarda_nada(c, sucursal):  # noqa: F811
    mi, fid = _fuente(c)
    r = cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, fid, fetcher=lambda u, b: (200, CARTA))
    assert r["leida"] is True and r["guardado"] is False and r["estado"] == "pendiente"
    assert r["nombre_comercial"] == "Café Luna" and r["de_cafeteria"] >= 6 and r["comparables"] >= 3 and r["veredicto"] == "util"
    assert {"producto": "Capuccino", "variante": "chico", "precio_clp": 2800, "tipo_precio": "regular", "categoria": "Cafés"} in r["ejemplos"]
    assert len(r["ejemplos"]) <= 8 and "Leería" in r["mensaje"]
    assert c.execute("SELECT count(*) FROM mi_observaciones WHERE fuente_id = %s", (fid,)).fetchone()[0] == 0, "no se guarda nada"
    assert c.execute("SELECT count(*) FROM mi_recolecciones WHERE fuente_id = %s", (fid,)).fetchone()[0] == 0
    assert c.execute("SELECT count(*) FROM mi_fuentes WHERE id = %s AND estado = 'pendiente'", (fid,)).fetchone()[0] == 1, "sigue pendiente"
    assert c.execute("SELECT count(*) FROM auditoria_operaciones WHERE accion = 'vista_previa_fuente_mercado' AND entidad_id = %s", (fid,)).fetchone()[0] == 1


def test_un_sitio_con_poca_carta_legible_se_avisa(c, sucursal):  # noqa: F811
    mi, fid = _fuente(c)
    r = cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, fid, fetcher=lambda u, b: (200, "<p>Carta disponible en nuestras redes</p>"))
    assert r["leida"] is True and r["veredicto"] == "pocos_datos" and "poco" in r["mensaje"].lower() and r["ejemplos"] == []


@pytest.mark.parametrize("status", [401, 403, 429])
def test_si_el_sitio_no_deja_leer_se_dice_y_no_se_evade(c, sucursal, status):  # noqa: F811
    mi, fid = _fuente(c)
    r = cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, fid, fetcher=lambda u, b: (status, None))
    assert r["leida"] is False and str(status) in r["motivo"] and "no se evade" in r["motivo"]


def test_robots_o_ssrf_no_son_error_sino_motivo(c, sucursal):  # noqa: F811
    mi, fid = _fuente(c)

    def robots(u, b):
        raise TransicionInvalida("robots.txt de la fuente no permite la consulta automática")

    r = cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, fid, fetcher=robots)
    assert r["leida"] is False and "robots.txt" in r["motivo"]
    mi.c.execute("UPDATE mi_fuentes SET url = 'https://127.0.0.1/carta' WHERE id = %s", (fid,))
    r2 = cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, fid, fetcher=lambda u, b: (200, CARTA))
    assert r2["leida"] is False, "una dirección local se rechaza aunque haya un lector de prueba"


def test_solo_sitios_web_y_solo_pendientes_o_aprobadas(c, sucursal):  # noqa: F811
    mi, fid = _fuente(c, metodo="api_oficial")
    assert "solo existe para sitios web" in cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, fid)["motivo"]
    mi2, fid2 = _fuente(c, estado="revocada")
    r = cm.vista_previa_fuente(mi2, actor(c, "u-ger"), EMP, fid2, fetcher=lambda u, b: (200, CARTA))
    assert r["leida"] is False and "revocada" in r["motivo"]


def test_permisos_y_fuente_inexistente(c, sucursal):  # noqa: F811
    mi, fid = _fuente(c)
    with pytest.raises(Denegado):
        cm.vista_previa_fuente(mi, actor(c, "u-caja"), EMP, fid, fetcher=lambda u, b: (200, CARTA))
    with pytest.raises(NoEncontrado):
        cm.vista_previa_fuente(mi, actor(c, "u-ger"), EMP, "FNT-NO-EXISTE")
