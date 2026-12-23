"""Vencimiento de puntos: fidelidad con la referencia funcional (fadwa-fidelizacion, PHP).

* El lote vence a 12 MESES de calendario (DATE_ADD), no a 360 días.
* Los puntos vencidos no se resucitan: un canje nunca crea un «lote puente» con lo que ya venció.
* El vencimiento queda como movimiento inmutable (`vencimiento`) y baja el saldo.
* Las campañas por WhatsApp exigen consentimiento explícito además de no estar en opt-out.
Datos sintéticos. Corre solo con DATABASE_URL_TEST."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from servicio.cafeteria.clientes import Clientes
from servicio.cafeteria.fidelizacion_ledger import FidelizacionLedger
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def _socio(c, fl, adm):  # noqa: F811
    return fl.registrar_socio(adm, EMP, f"v-{k()[:8]}@example.invalid", "Vence", clave=k())["socio_id"]


def _envejecer(c, sid, dias):  # noqa: F811
    c.execute(
        "UPDATE fidelizacion_lotes_puntos SET vence_en = clock_timestamp() - make_interval(days => %s) "
        "WHERE empresa_id = %s AND socio_id = %s",
        (dias, EMP, sid),
    )


def test_lote_vence_a_12_meses_de_calendario(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(c, fl, adm)
    fl.acumular(adm, EMP, sid, 100, f"V-{k()}", clave=k())
    dif = c.execute(
        "SELECT vence_en - (clock_timestamp() + interval '12 months') FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s", (EMP, sid),
    ).fetchone()[0]
    assert abs(dif.total_seconds()) < 60, f"el lote debe vencer a 12 meses de calendario, difiere {dif}"


def test_puntos_vencidos_no_resucitan_ni_alcanzan_para_canjear(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(c, fl, adm)
    fl.acumular(adm, EMP, sid, 300, f"V-{k()}", clave=k())
    _envejecer(c, sid, 1)
    with pytest.raises(TransicionInvalida):
        fl.canjear(adm, EMP, sid, 200, "pesos:descuento", clave=k())
    puentes = c.execute(
        "SELECT count(*) FROM fidelizacion_lotes_puntos WHERE empresa_id = %s AND socio_id = %s "
        "AND referencia_venta LIKE 'bridge-saldo:%%'", (EMP, sid),
    ).fetchone()[0]
    assert puentes == 0, "un canje no puede crear un lote puente con puntos ya vencidos"


def test_vencimiento_queda_como_movimiento_y_baja_el_saldo(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(c, fl, adm)
    fl.acumular(adm, EMP, sid, 300, f"V-{k()}", clave=k())
    fl.acumular(adm, EMP, sid, 50, f"V-{k()}", clave=k())
    c.execute(
        "UPDATE fidelizacion_lotes_puntos SET vence_en = clock_timestamp() - interval '1 day' "
        "WHERE empresa_id = %s AND socio_id = %s AND puntos_iniciales = 300", (EMP, sid),
    )
    r = fl.expirar_vencidos(adm, EMP)
    assert r["puntos_vencidos"] >= 300 and r["lotes"] >= 1   # el barrido es de toda la empresa (la base de prueba se comparte)
    assert c.execute("SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id=%s AND id=%s",
                     (EMP, sid)).fetchone()[0] == 50
    mov = c.execute("SELECT puntos FROM fidelizacion_movimientos WHERE empresa_id=%s AND socio_id=%s "
                    "AND tipo='vencimiento'", (EMP, sid)).fetchall()
    assert [int(m[0]) for m in mov] == [-300]
    # Idempotente: una segunda pasada no vuelve a descontar.
    assert fl.expirar_vencidos(adm, EMP)["puntos_vencidos"] == 0
    assert c.execute("SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id=%s AND id=%s",
                     (EMP, sid)).fetchone()[0] == 50


def test_canje_expira_primero_y_consume_solo_lo_vigente(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(c, fl, adm)
    fl.acumular(adm, EMP, sid, 250, f"V-{k()}", clave=k())
    fl.acumular(adm, EMP, sid, 250, f"V-{k()}", clave=k())
    c.execute(
        "UPDATE fidelizacion_lotes_puntos SET vence_en = clock_timestamp() - interval '1 day' "
        "WHERE id = (SELECT id FROM fidelizacion_lotes_puntos WHERE empresa_id=%s AND socio_id=%s "
        "ORDER BY creado_en LIMIT 1)", (EMP, sid),
    )
    with pytest.raises(TransicionInvalida):  # solo 250 vigentes
        fl.canjear(adm, EMP, sid, 251, "pesos:x", clave=k())
    ok = fl.canjear(adm, EMP, sid, 250, "pesos:x", clave=k())
    assert ok["saldo_puntos"] == 0


def test_campana_whatsapp_exige_consentimiento_explicito(c, sucursal):  # noqa: F811
    adm, caja = actor(c, "u-admin"), actor(c, "u-caja")
    cli, fl = Clientes(c), FidelizacionLedger(c)
    base = uuid.uuid4().int % 10_000_000
    si = cli.alta_rapida(caja, EMP, "Si WA", telefono=f"+5693{base:07d}", consentimiento_whatsapp=True,
                         clave=k(), sucursal_id=sucursal)["cliente_id"]
    no = cli.alta_rapida(caja, EMP, "No WA", telefono=f"+5692{base:07d}", clave=k(), sucursal_id=sucursal)["cliente_id"]
    general = {e["socio_id"] for e in fl.elegibles_campana(adm, EMP)}
    wa = {e["socio_id"] for e in fl.elegibles_campana(adm, EMP, canal="whatsapp")}
    assert si in general and no in general   # canal general: solo cuenta el opt-out
    assert si in wa and no not in wa          # WhatsApp: consentimiento explícito
    with pytest.raises(TransicionInvalida):
        fl.elegibles_campana(adm, EMP, canal="telegrama")
