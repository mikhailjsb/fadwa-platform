"""Titulares de venta: la Fundación vende productos propios en la cafetería; se recauda aquí, se rinde aparte y no es venta de Fadwa."""
from __future__ import annotations

import pytest

from servicio.cafeteria.caja import DatoInvalido
from servicio.cafeteria.cierre_estructurado import CierreEstructurado
from servicio.cafeteria.inteligencia_interna import InteligenciaInterna
from servicio.cafeteria.tests.test_caja import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, cobrar, cuenta_con, k, sucursal, url,
)
from servicio.core.permisos import Denegado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


@pytest.fixture
def n(c):  # noqa: F811
    return CierreEstructurado(c)


def test_los_titulares_de_fabrica_y_sus_reglas(n, c, sucursal):  # noqa: F811
    ger, caja = actor(c, "u-ger"), actor(c, "u-caja")
    base = {t["titular_id"]: t for t in n.titulares(caja, EMP, sucursal)}
    assert base["fadwa"]["tipo"] == "propio" and base["fundacion"]["tipo"] == "tercero" and base["fundacion"]["afecta_iva"] is True
    with pytest.raises(Denegado):
        n.definir_titular(caja, EMP, "fundacion", "X")
    r = n.definir_titular(actor(c, "u-admin"), EMP, "fundacion", "Fundación Fadwa", afecta_iva=False, documento="Boleta de la Fundación")
    assert (r["nombre"], r["afecta_iva"], r["documento"], r["tipo"]) == ("Fundación Fadwa", False, "Boleta de la Fundación", "tercero")
    n.definir_titular(ger, EMP, "fundacion", "Fundación", afecta_iva=True, documento="")   # las demás pruebas parten de la configuración de fábrica
    with pytest.raises(DatoInvalido, match="de fábrica"):
        n.definir_titular(ger, EMP, "fundacion", "x", tipo="propio")
    with pytest.raises(DatoInvalido, match="no se desactiva"):
        n.definir_titular(ger, EMP, "fadwa", "Fadwa", activo=False)
    nuevo = n.definir_titular(ger, EMP, "panaderia_vecina", "Panadería vecina", tipo="tercero")
    assert nuevo["base"] is False and nuevo["afecta_iva"] is True
    for malo in ("Mal Id", "a", "x" * 41):
        with pytest.raises(DatoInvalido):
            n.definir_titular(ger, EMP, malo, "Algo", tipo="tercero")
    with pytest.raises(DatoInvalido, match="propio"):
        n.definir_titular(ger, EMP, "otro_titular", "Otro")
    n.asignar_titular(ger, EMP, "sandwich", "panaderia_vecina")
    with pytest.raises(DatoInvalido, match="pásalos"):
        n.definir_titular(ger, EMP, "panaderia_vecina", "Panadería vecina", activo=False)
    with pytest.raises(DatoInvalido):
        n.asignar_titular(ger, EMP, "sandwich", "no_existe")
    with pytest.raises(DatoInvalido):
        n.asignar_titular(ger, EMP, "producto_que_no_existe", "fadwa")
    with pytest.raises(Denegado):
        n.asignar_titular(caja, EMP, "cafe", "fundacion")


def test_cada_linea_congela_el_titular_del_momento(n, c, sucursal):  # noqa: F811
    ger = actor(c, "u-ger")
    n.asignar_titular(ger, EMP, "sandwich", "fundacion")
    cuenta = cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 1}, {"producto_id": "cafe", "cantidad": 1}])
    n.asignar_titular(ger, EMP, "sandwich", "fadwa")     # después cambia de dueño: lo ya pedido conserva el suyo
    titulares = dict(c.execute("SELECT producto_id, titular_id FROM lineas_cuenta WHERE cuenta_id = %s", (cuenta,)).fetchall())
    assert titulares == {"sandwich": "fundacion", "cafe": "fadwa"}
    c2 = cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 1}], mesa="M2")
    assert c.execute("SELECT titular_id FROM lineas_cuenta WHERE cuenta_id = %s", (c2,)).fetchone()[0] == "fadwa"


def test_el_cierre_separa_lo_de_la_fundacion_aunque_el_pago_sea_mixto(n, c, sucursal):  # noqa: F811
    ger, caja = actor(c, "u-ger"), actor(c, "u-caja")
    n.asignar_titular(ger, EMP, "sandwich", "fundacion")        # sándwich $6.000 de la Fundación; café $4.000 de Fadwa
    turno = n.abrir_turno(caja, EMP, sucursal, 10000, clave=k())["turno_id"]
    mixta = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}, {"producto_id": "sandwich", "cantidad": 1}], mesa="M1")
    cobrar(n, c, mixta, "efectivo", 5000)
    cobrar(n, c, mixta, "tarjeta", 5000)
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 1}], mesa="M2"), "efectivo", 6000)
    e = n.estado(caja, EMP, turno)
    (f,) = [t for t in e["terceros"] if t.get("titular_id") == "fundacion"]
    assert f["monto_clp"] == 12000 and f["por_medio_clp"] == {"efectivo": 9000, "tarjeta": 3000} and f["unidades"] == 2, \
        "la cuenta mixta reparte cada pago en proporción: 60 % del sándwich ($6.000 de $10.000)"
    p = e["planilla"]
    assert p["efectivo_clp"] == 11000 and p["venta_segun_caja_clp"] == 16000, "lo de la Fundación ya está dentro de efectivo y tarjeta: no se suma otra vez"
    assert (p["fundacion_clp"], p["terceros_en_pos_clp"], p["venta_propia_clp"]) == (12000, 12000, 4000), "la venta propia de Fadwa es solo el café"
    assert "fundacion_aparte" in [v["codigo"] for v in e["validaciones"]]
    # Una venta de la Fundación fuera del POS (anotada a mano) suma a la venta según caja y a lo que se rinde.
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "fundacion", "monto_clp": 3000}])
    p = n.estado(caja, EMP, turno)["planilla"]
    assert (p["venta_segun_caja_clp"], p["fundacion_clp"], p["venta_propia_clp"]) == (19000, 15000, 4000)


def test_las_ventas_de_terceros_salen_de_los_reportes_de_fadwa(n, c, sucursal):  # noqa: F811
    ger, caja = actor(c, "u-ger"), actor(c, "u-caja")
    n.asignar_titular(ger, EMP, "sandwich", "fundacion")
    n.abrir_turno(caja, EMP, sucursal, 0, clave=k())
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 2}, {"producto_id": "sandwich", "cantidad": 3}], mesa="M1"), "efectivo", 26000)
    rep = InteligenciaInterna(c).reporte_comercial(actor(c, "u-admin"), EMP, sucursal)
    nombres = str(rep)
    assert "Café" in nombres and "Sándwich" not in nombres, "el sándwich de la Fundación no aparece en ventas, márgenes ni catálogo de Fadwa"
    from servicio.cafeteria.radar_comercial import RadarComercial
    nombres_radar = [p["nombre"] for p in RadarComercial(c)._carta_y_ventas(EMP, sucursal)]
    assert "Café" in nombres_radar and "Sándwich" not in nombres_radar, "tampoco entra al Radar: no se le proponen precios a lo que no es de Fadwa"
    assert [p for p in rep["ranking"] if p["nombre"] == "Café"][0]["unidades_netas"] == 2 and rep["totales"]["ventas_netas_clp"] == 8000


def test_la_liquidacion_mensual_de_la_fundacion(n, c, sucursal):  # noqa: F811
    ger, caja = actor(c, "u-ger"), actor(c, "u-caja")
    n.asignar_titular(ger, EMP, "sandwich", "fundacion")
    turno = n.abrir_turno(caja, EMP, sucursal, 0, clave=k())["turno_id"]
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 2}], mesa="M1"), "tarjeta", 12000)
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}], mesa="M2"), "efectivo", 4000)
    mes = n.estado(caja, EMP, turno)["turno"]["fecha_negocio"][:7]
    r = n.liquidacion_mes(actor(c, "u-admin"), EMP, sucursal, mes, "fundacion")
    assert r["total_clp"] == 12000 and r["unidades"] == 2 and [p["nombre"] for p in r["productos"]] == ["Sándwich"]
    assert r["neto_clp"] + r["iva_clp"] == 12000 and r["iva_clp"] > 0, "con IVA: se informa la parte de IVA"
    assert r["por_dia"][0]["monto_clp"] == 12000
    n.definir_titular(ger, EMP, "fundacion", "Fundación", afecta_iva=False)
    assert "neto_clp" not in n.liquidacion_mes(actor(c, "u-admin"), EMP, sucursal, mes, "fundacion")
    with pytest.raises(DatoInvalido, match="no es de un tercero"):
        n.liquidacion_mes(actor(c, "u-admin"), EMP, sucursal, mes, "fadwa")
    with pytest.raises(DatoInvalido):
        n.liquidacion_mes(actor(c, "u-admin"), EMP, sucursal, "2026-13", "fundacion")
    assert n.liquidacion_mes(actor(c, "u-admin"), EMP, sucursal, "2020-01", "fundacion")["total_clp"] == 0
