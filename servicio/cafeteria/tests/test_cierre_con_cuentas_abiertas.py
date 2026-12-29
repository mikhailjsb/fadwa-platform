"""#384, primer corte: no se cierra el turno ni el día con cuentas abiertas (con saldo, con consumo pendiente o vacías).

Al cobrarlas o anularlas (las vacías), sí cierra. Fuera de este corte: cobros offline por hora de ocurrencia, reversas de otro turno y propinas."""
from __future__ import annotations

import pytest

from servicio.cafeteria import lotes
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_caja import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, cobrar, cuenta_con, k, n, sucursal, url,
)

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def test_turno_con_una_cuenta_con_saldo_no_cierra_y_al_cobrarla_si(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    turno = n.abrir_turno(caja, EMP, sucursal, 10000, clave=k())
    cuenta = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}])
    with pytest.raises(TransicionInvalida, match="hay 1 cuenta") as e:
        n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())
    assert cuenta in str(e.value) and "Cóbralas" in str(e.value)
    assert c.execute("SELECT estado FROM caja_turnos WHERE id = %s", (turno["turno_id"],)).fetchone()[0] == "abierto"
    cobrar(n, c, cuenta, "tarjeta", 4000)
    assert n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())["diferencia_clp"] == 0


def test_turno_con_una_cuenta_vacia_no_cierra_y_al_anularla_si(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    turno = n.abrir_turno(caja, EMP, sucursal, 10000, clave=k())
    vacia = n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id="M2", clave=k())["cuenta_id"]
    with pytest.raises(TransicionInvalida, match="anula las 1 vacía"):
        n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())
    n.anular_cuenta(caja, EMP, vacia, "Cliente se fue sin pedir", clave=k())
    assert n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())["diferencia_clp"] == 0


def test_la_lista_dice_cual_cuenta_es_cobrable_y_cual_vacia(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    n.abrir_turno(caja, EMP, sucursal, 0, clave=k())
    con_saldo = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 2}], mesa="M1")
    vacia = n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id="M2", clave=k())["cuenta_id"]
    por_id = {x["cuenta_id"]: x for x in n.estado(caja, EMP, sucursal)["cuentas_por_cerrar"]}
    assert por_id[con_saldo]["saldo_clp"] == 8000 and not por_id[con_saldo]["vacia"] and por_id[con_saldo]["mesa_id"] == "M1"
    assert por_id[vacia]["vacia"] and por_id[vacia]["saldo_clp"] == 0
    assert {x["cuenta_id"] for x in n.resumen_dia(actor(c, "u-admin"), EMP, sucursal, lotes.hoy())["cuentas_por_cerrar"]} == {con_saldo, vacia}


def test_el_dia_no_cierra_con_cuentas_abiertas_ni_siquiera_con_observacion(n, c, sucursal):  # noqa: F811
    caja, adm = actor(c, "u-caja"), actor(c, "u-admin")
    turno = n.abrir_turno(caja, EMP, sucursal, 10000, clave=k())
    cuenta = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}])
    cobrar(n, c, cuenta, "tarjeta", 4000)
    pendiente = cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}], mesa="M2")
    # el turno ya no cierra con la cuenta abierta: se corta antes
    with pytest.raises(TransicionInvalida):
        n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())
    # fuerza el escenario de «turno cerrado y cuenta abierta» (cuenta abierta después del cierre) para probar el cierre del día
    cobrar(n, c, pendiente, "tarjeta", 4000)
    n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())
    olvidada = n.abrir_cuenta(caja, EMP, sucursal, "ordinaria", mesa_id="M1", clave=k())["cuenta_id"]
    with pytest.raises(TransicionInvalida, match="no se puede cerrar el día"):
        n.cerrar_dia(adm, EMP, sucursal, lotes.hoy(), observacion="Se cierra igual, lo explico aquí abajo", clave=k())
    n.anular_cuenta(caja, EMP, olvidada, "Cuenta abierta por error", clave=k())
    assert n.cerrar_dia(adm, EMP, sucursal, lotes.hoy(), observacion="Sin turnos extra; todo cobrado", clave=k())["estado"] == "cerrado"


def test_las_cuentas_de_credito_no_bloquean_el_cierre_de_caja(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    turno = n.abrir_turno(caja, EMP, sucursal, 10000, clave=k())
    c.execute("INSERT INTO clientes_credito VALUES (%s, 'CLI-384', '77000001-1', 'Empresa Uno', 'empresa', true) ON CONFLICT DO NOTHING", (EMP,))
    cuenta = n.abrir_cuenta(actor(c, "u-admin"), EMP, sucursal, "credito", cliente_id="CLI-384", clave=k())["cuenta_id"]
    assert cuenta not in {x["cuenta_id"] for x in n.cuentas_por_cerrar(EMP, sucursal)}
    n.cerrar_turno(caja, EMP, turno["turno_id"], {"10000": 1}, clave=k())
