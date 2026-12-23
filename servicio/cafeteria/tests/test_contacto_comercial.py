"""Contacto comercial público del competidor (IN-04, #201): solo el del negocio; lo que parece personal se descarta y se cuenta."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from servicio.cafeteria import colector_mercado as cm
from servicio.cafeteria import extractor_cafeteria as ex
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.cafeteria.vistas_mercado import VistasMercado

NEGOCIO = ('<script type="application/ld+json">{"@type":"CafeOrCoffeeShop","name":"Café Luna","telephone":"+56 42 221 2345",'
           '"email":"hola@cafeluna.cl","address":{"streetAddress":"Arauco 123","addressLocality":"Chillán"},'
           '"openingHours":["Mo-Fr 08:30-20:00","Sa 10:00-14:00"]}</script><h2>Cafés</h2><li>Latte grande $3.500</li>')


@pytest.mark.parametrize("crudo,esperado", [
    ("+56 9 8765 4321", "+56 9 8765 4321"), ("987654321", "+56 9 8765 4321"), ("56987654321", "+56 9 8765 4321"),
    ("(42) 2212345", "+56 42 2212345"), ("422212345", "+56 42 2212345"), ("+56 2 2345 6789", "+56 2 2345 6789"),
    ("12345", None), ("+54 11 2345 6789", None), ("", None), (None, None),
])
def test_telefonos_chilenos_normalizados(crudo, esperado):
    assert ex.normalizar_telefono_cl(crudo) == esperado


def test_contacto_del_negocio_desde_su_jsonld():
    r = ex.contacto_comercial(NEGOCIO)
    assert r == {"telefono": "+56 42 2212345", "email_comercial": "hola@cafeluna.cl", "direccion": "Arauco 123, Chillán",
                 "horarios": "Mo-Fr 08:30-20:00, Sa 10:00-14:00", "descartados": 0}


def test_los_correos_personales_se_descartan_y_se_cuentan_sin_repetir():
    html = ('<a href="mailto:dueno.personal@gmail.com">escríbeme</a><p>Escríbeme a dueno.personal@gmail.com o a maria@hotmail.com</p>'
            '<a href="mailto:ventas@cafeluna.cl">ventas</a>')
    r = ex.contacto_comercial(html)
    assert r["email_comercial"] == "ventas@cafeluna.cl", "se queda con el del dominio del negocio"
    assert r["descartados"] == 2, "gmail y hotmail, el repetido cuenta una vez"
    solo_personal = ex.contacto_comercial('<a href="mailto:yo@gmail.com">yo</a>')
    assert solo_personal["email_comercial"] is None and solo_personal["descartados"] == 1


def test_telefono_de_un_enlace_tel_o_junto_a_una_palabra_de_contacto():
    assert ex.contacto_comercial('<a href="tel:+56422212345">llamar</a>')["telefono"] == "+56 42 2212345"
    assert ex.contacto_comercial("<p>Reservas: +56 9 8765 4321</p>")["telefono"] == "+56 9 8765 4321"
    assert ex.contacto_comercial("<p>Pedido 987654321 entregado el 12345678</p>")["telefono"] is None, "un número suelto no es un teléfono de contacto"


def test_sin_datos_no_inventa_nada():
    assert ex.contacto_comercial("") == {"telefono": None, "email_comercial": None, "direccion": None, "horarios": None, "descartados": 0}
    assert ex.contacto_comercial("<h2>Cafés</h2><li>Latte $3.500</li>")["telefono"] is None


def _fuente(c):  # noqa: F811
    mi = InteligenciaMercado(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    comp = mi.registrar_competidor(admin, EMP, f"Contacto {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://contacto-{uuid.uuid4().hex[:6]}.example/carta", "web_publica", "Equipo", "Carta pública",
                            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), cuota_diaria_items=400, clave=k())
    mi.aprobar_fuente(ger, EMP, f["fuente_id"], "carta pública aprobada")
    return mi, comp["competidor_id"], f["fuente_id"]


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_al_sincronizar_se_guarda_el_contacto_y_aparece_en_el_informe(c, sucursal):  # noqa: F811
    mi, cid, fid = _fuente(c)
    html = NEGOCIO + '<a href="mailto:dueno@gmail.com">escribe</a>'
    cm.sincronizar_fuente_oficial(mi, actor(c, "u-admin"), EMP, fid, fetcher=lambda u, b: (200, html))
    informe = VistasMercado(c).informe_competidor(actor(c, "u-ger"), EMP, cid)
    ct = informe["contacto"]
    assert ct["telefono"] == "+56 42 2212345" and ct["email_comercial"] == "hola@cafeluna.cl"
    assert ct["direccion"] == "Arauco 123, Chillán" and ct["horarios"].startswith("Mo-Fr") and ct["capturado_en"]
    assert ct["sitio_web"].startswith("https://contacto-") and ct["fuente"].endswith("/carta")
    assert ct["descartados_por_parecer_personales"] == 1
    assert "gmail" not in str(ct), "el correo personal no se guarda ni se muestra"
    assert "personales" in informe["nota_contacto"]
    assert c.execute("SELECT count(*) FROM mi_competidor_perfil WHERE competidor_id = %s AND email_comercial LIKE '%%gmail%%'", (cid,)).fetchone()[0] == 0


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_no_pisa_la_direccion_de_openstreetmap_y_actualiza_el_telefono(c, sucursal):  # noqa: F811
    mi, cid, fid = _fuente(c)
    c.execute("INSERT INTO mi_competidor_perfil (empresa_id, competidor_id, direccion, horarios, fuente_perfil) VALUES (%s, %s, 'Av. OSM 1', 'Lu-Do 09-18', 'openstreetmap')", (EMP, cid))
    cm.sincronizar_fuente_oficial(mi, actor(c, "u-admin"), EMP, fid, fetcher=lambda u, b: (200, NEGOCIO))
    fila = c.execute("SELECT direccion, horarios, telefono, email_comercial FROM mi_competidor_perfil WHERE competidor_id = %s", (cid,)).fetchone()
    assert fila == ("Av. OSM 1", "Lu-Do 09-18", "+56 42 2212345", "hola@cafeluna.cl"), "lo de OpenStreetMap se respeta; el contacto del sitio se completa"
    cambiado = NEGOCIO.replace("+56 42 221 2345", "+56 42 299 9999")
    c.execute("UPDATE mi_recolecciones SET creado_en = now() - interval '2 days' WHERE fuente_id = %s", (fid,))
    cm.sincronizar_fuente_oficial(mi, actor(c, "u-admin"), EMP, fid, fetcher=lambda u, b: (200, cambiado))
    assert c.execute("SELECT telefono FROM mi_competidor_perfil WHERE competidor_id = %s", (cid,)).fetchone()[0] == "+56 42 2999999", "si el sitio cambia, se actualiza"


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_sin_contacto_el_informe_lo_dice_y_la_recoleccion_no_falla(c, sucursal):  # noqa: F811
    mi, cid, fid = _fuente(c)
    r = cm.sincronizar_fuente_oficial(mi, actor(c, "u-admin"), EMP, fid, fetcher=lambda u, b: (200, "<h2>Cafés</h2><li>Latte grande $3.500</li>"))
    assert r["items_nuevos"] >= 1
    assert VistasMercado(c).informe_competidor(actor(c, "u-ger"), EMP, cid)["contacto"] is None
