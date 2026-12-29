"""#385 (solo esto): una cuenta abierta sin consumo ni cobros se anula con motivo, libera la mesa y queda auditada.

Antes no existía: abrir una cuenta, agregar un café y cancelarlo dejaba la cuenta `abierta` con total 0, y la mesa quedaba bloqueada
(«la mesa ya tiene una cuenta abierta»). No hay propinas, cortesía ni descuento por rol en este cambio."""
from __future__ import annotations

import pytest

from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_caja import (  # noqa: F401  (fixtures y ayudantes del módulo de caja)
    EMP, URL_SERVIDOR, actor, c, cobrar, cuenta_con, k, n, sucursal, url,
)

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _cuenta_con_cafe_cancelado(n, c, sucursal, mesa="M1"):  # noqa: F811
    caja = actor(c, "u-caja")
    cuenta = n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id=mesa, clave=k())["cuenta_id"]
    unidad = n.agregar_lineas(caja, EMP, cuenta, [{"producto_id": "cafe", "cantidad": 1}], clave=k())["unidades"][0]
    n.cancelar_unidad(caja, EMP, unidad, "el cliente se arrepintió", clave=k())
    return cuenta


def test_la_cuenta_en_cero_bloqueaba_la_mesa_y_ahora_se_anula_con_motivo(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    cuenta = _cuenta_con_cafe_cancelado(n, c, sucursal)
    # el síntoma original: cuenta abierta en 0 que impide abrir otra en la misma mesa
    assert n.ver_cuenta(caja, EMP, cuenta)["total_clp"] == 0
    with pytest.raises(TransicionInvalida, match="la mesa ya tiene una cuenta abierta"):
        n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id="M1", clave=k())

    r = n.anular_cuenta(caja, EMP, cuenta, "Cliente se fue sin consumir", clave=k())
    assert r["estado"] == "anulada"
    assert c.execute("SELECT estado FROM cuentas WHERE empresa_id = %s AND id = %s", (EMP, cuenta)).fetchone()[0] == "anulada"
    nueva = n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id="M1", clave=k())   # la mesa quedó libre
    assert nueva["cuenta_id"] != cuenta
    auditada = c.execute("SELECT actor, motivo FROM auditoria_operaciones WHERE accion = 'anular_cuenta' AND entidad_id = %s", (cuenta,)).fetchall()
    assert auditada == [("u-caja", "Cliente se fue sin consumir")]


@pytest.mark.parametrize("motivo", ["", "   ", "no", None])
def test_sin_motivo_se_rechaza_y_la_cuenta_sigue_abierta(n, c, sucursal, motivo):  # noqa: F811
    caja = actor(c, "u-caja")
    cuenta = _cuenta_con_cafe_cancelado(n, c, sucursal, mesa="M2")
    with pytest.raises(TransicionInvalida, match="motivo"):
        n.anular_cuenta(caja, EMP, cuenta, motivo, clave=k())
    assert c.execute("SELECT estado FROM cuentas WHERE empresa_id = %s AND id = %s", (EMP, cuenta)).fetchone()[0] == "abierta"


def test_no_se_anula_una_cuenta_con_consumo_ni_con_cobros(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    con_consumo = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}], mesa="M2")
    with pytest.raises(TransicionInvalida, match="consumo|saldo|total"):
        n.anular_cuenta(caja, EMP, con_consumo, "Intento anular con consumo", clave=k())
    cobrada = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}], mesa="M1")
    cobrar(n, c, cobrada, "efectivo", 4000)   # liquidada: ya no es una cuenta abierta
    with pytest.raises(TransicionInvalida):
        n.anular_cuenta(caja, EMP, cobrada, "Intento anular una cobrada", clave=k())
    assert c.execute("SELECT estado FROM cuentas WHERE empresa_id = %s AND id = %s", (EMP, con_consumo)).fetchone()[0] == "abierta"


def test_repetir_la_misma_peticion_no_duplica_la_auditoria(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    cuenta = _cuenta_con_cafe_cancelado(n, c, sucursal, mesa="M2")
    clave = k()
    a = n.anular_cuenta(caja, EMP, cuenta, "Cliente se fue sin consumir", clave=clave)
    b = n.anular_cuenta(caja, EMP, cuenta, "Cliente se fue sin consumir", clave=clave)
    assert a == b
    assert c.execute("SELECT count(*) FROM auditoria_operaciones WHERE accion = 'anular_cuenta' AND entidad_id = %s", (cuenta,)).fetchone()[0] == 1



def test_la_cuenta_anulada_no_figura_como_abierta_en_salon_ni_en_caja_y_la_mesa_se_abre_de_nuevo(n, c, sucursal):  # noqa: F811
    from servicio.cafeteria import rutas_salon
    caja = actor(c, "u-caja")
    cuenta = _cuenta_con_cafe_cancelado(n, c, sucursal, mesa="M1")
    assert cuenta in [x["cuenta_id"] for x in n.cuentas_abiertas(caja, EMP, sucursal)]   # antes de anular sí figuraba
    n.anular_cuenta(caja, EMP, cuenta, "Cliente se fue sin consumir", clave=k())

    assert cuenta not in [x["cuenta_id"] for x in n.cuentas_abiertas(caja, EMP, sucursal)], "caja: lista de cuentas abiertas"
    m1 = next(m for m in n.mesas(caja, EMP, sucursal) if m["mesa_id"] == "M1")
    assert m1["cuenta_id"] is None and m1["saldo_clp"] is None, "mesas de caja: M1 libre"
    plano = next(m for m in rutas_salon._mesas(c, EMP, sucursal) if m["mesa_id"] == "M1")
    assert plano["cuenta_id"] is None, "salón: M1 sin cuenta abierta"
    assert c.execute("SELECT count(*) FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'abierta' AND (total_clp - pagado_clp) = 0 "
                     "AND id = %s", (EMP, sucursal, cuenta)).fetchone()[0] == 0
    nueva = n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id="M1", clave=k())["cuenta_id"]
    assert next(m for m in n.mesas(caja, EMP, sucursal) if m["mesa_id"] == "M1")["cuenta_id"] == nueva


def test_el_salon_vivo_muestra_libre_la_mesa_de_una_cuenta_anulada(n, c, sucursal):  # noqa: F811
    from servicio.cafeteria import rutas_salon
    from servicio.cafeteria.salon_vivo import SalonVivo
    caja = actor(c, "u-caja")
    cuenta = _cuenta_con_cafe_cancelado(n, c, sucursal, mesa="M1")
    n.anular_cuenta(caja, EMP, cuenta, "Cliente se fue sin consumir", clave=k())
    sv = SalonVivo(c)
    vivas = sv.enriquecer_mesas(caja, EMP, sucursal, rutas_salon._mesas(c, EMP, sucursal))
    m1 = next(m for m in vivas if m["mesa_id"] == "M1")
    assert m1["cuenta_id"] is None and not m1.get("cuenta_abierta") and m1.get("estado_operativo") in (None, "libre"), m1
    resumen = sv.resumen_vivo(caja, EMP, sucursal, vivas)
    assert cuenta not in str(resumen), resumen
