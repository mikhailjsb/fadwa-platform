"""Fidelización: saldo vigente entre barridos, barrido diario idempotente y CSV de socios sin datos personales completos.
Datos sintéticos. Corre solo con DATABASE_URL_TEST."""
from __future__ import annotations

import pytest

from servicio.cafeteria import exportaciones, fidelizacion_tareas as ft
from servicio.cafeteria.clientes import Clientes
from servicio.cafeteria.fidelizacion_ledger import FidelizacionLedger
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.core.permisos import Denegado

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def _socio(fl, adm, nombre="Socio Prueba", ident=None):
    return fl.registrar_socio(adm, EMP, ident or f"b-{k()[:8]}@example.invalid", nombre, clave=k())["socio_id"]


def _vencer(c, sid, solo_el_primero=False):  # noqa: F811
    filtro = "AND id = (SELECT id FROM fidelizacion_lotes_puntos WHERE empresa_id = %s AND socio_id = %s ORDER BY creado_en LIMIT 1)" \
        if solo_el_primero else ""
    c.execute(
        f"UPDATE fidelizacion_lotes_puntos SET vence_en = clock_timestamp() - interval '1 day' "
        f"WHERE empresa_id = %s AND socio_id = %s {filtro}",
        (EMP, sid) + ((EMP, sid) if solo_el_primero else ()),
    )


def _guardado(c, sid):  # noqa: F811
    return c.execute("SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s", (EMP, sid)).fetchone()[0]


def test_las_lecturas_no_muestran_puntos_vencidos_antes_del_barrido(c, sucursal):  # noqa: F811
    adm, fl = actor(c, "u-admin"), None
    fl = FidelizacionLedger(c)
    sid = _socio(fl, adm)
    fl.acumular(adm, EMP, sid, 300, f"V-{k()}", clave=k())
    fl.acumular(adm, EMP, sid, 100, f"V-{k()}", clave=k())
    _vencer(c, sid, solo_el_primero=True)
    assert _guardado(c, sid) == 400, "el saldo almacenado aún no se barrió"
    fila = [s for s in fl.listar_socios(adm, EMP) if s["socio_id"] == sid][0]
    assert fila["saldo_puntos"] == 100 and fila["equivalente_pesos_clp"] == 100 * 5
    assert Clientes(c)._ficha(EMP, sid)["club"]["saldo_puntos"] == 100


def test_el_barrido_descuenta_una_vez_y_es_idempotente(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(fl, adm)
    fl.acumular(adm, EMP, sid, 300, f"V-{k()}", clave=k())
    _vencer(c, sid)
    r1 = ft.barrer(c, EMP)
    assert r1 is not None and r1["puntos_vencidos"] >= 300 and _guardado(c, sid) == 0
    r2 = ft.barrer(c, EMP)
    assert r2["puntos_vencidos"] == 0, "un segundo barrido no vuelve a descontar"
    movs = c.execute("SELECT count(*), sum(puntos) FROM fidelizacion_movimientos WHERE empresa_id = %s AND socio_id = %s "
                     "AND tipo = 'vencimiento'", (EMP, sid)).fetchone()
    assert movs == (1, -300)


def test_barrido_respeta_el_candado_entre_instancias(c, url, sucursal):  # noqa: F811
    import psycopg
    with psycopg.connect(url[0], autocommit=True) as otra:
        assert otra.execute("SELECT pg_try_advisory_lock(%s)", (ft._CANDADO,)).fetchone()[0]
        try:
            assert ft.barrer(c, EMP) is None, "si otra instancia barre, esta no hace nada"
        finally:
            otra.execute("SELECT pg_advisory_unlock(%s)", (ft._CANDADO,))


def test_csv_enmascara_datos_personales_exige_permiso_y_audita(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(fl, adm, nombre="=HYPERLINK(\"http://x\")", ident="+56912345678")
    fl.acumular(adm, EMP, sid, 500, f"V-{k()}", clave=k())
    c.execute("UPDATE fidelizacion_socios SET telefono_e164 = '+56912345678', run_normalizado = '12345678-5' "
              "WHERE empresa_id = %s AND id = %s", (EMP, sid))
    with pytest.raises(Denegado):
        fl.exportar_socios(actor(c, "u-caja"), EMP)
    enc, filas = fl.exportar_socios(adm, EMP)
    assert "teléfono" in enc and "puntos vigentes" in enc
    mia = [f for f in filas if f[3] == 500 and f[8].startswith("****")]
    assert mia and mia[0][8] == "****5678" and mia[0][9] == "****6785", "teléfono y RUN: solo los últimos 4"
    assert not any("12345678" in str(x) for f in filas for x in f), "el teléfono completo no sale en el CSV"
    nombre = [f[1] for f in filas if f[3] == 500][0]
    assert exportaciones.celda(nombre).startswith("'="), "fórmulas neutralizadas (CSV injection)"
    assert c.execute("SELECT count(*) FROM auditoria_operaciones WHERE empresa_id = %s AND accion = 'exportar_fidelizacion'",
                     (EMP,)).fetchone()[0] >= 1


def test_la_exportacion_usa_saldo_vigente_y_por_vencer(c, sucursal):  # noqa: F811
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(fl, adm, nombre="Vigente CSV")
    fl.acumular(adm, EMP, sid, 200, f"V-{k()}", clave=k())
    fl.acumular(adm, EMP, sid, 50, f"V-{k()}", clave=k())
    _vencer(c, sid, solo_el_primero=True)
    c.execute("UPDATE fidelizacion_lotes_puntos SET vence_en = clock_timestamp() + interval '10 days' "
              "WHERE empresa_id = %s AND socio_id = %s AND puntos_disponibles = 50", (EMP, sid))
    fila = [f for f in fl.exportar_socios(adm, EMP)[1] if f[1] == "Vigente CSV"][0]
    assert fila[3] == 50 and fila[5] == 50, "vigentes 50 (el lote de 200 ya venció) y los 50 vencen en 10 días"


def test_configuracion_y_espera_del_barrido(monkeypatch):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    monkeypatch.delenv("FIDELIZACION_BARRIDO", raising=False)
    assert ft.configuracion_desde_entorno() is None
    monkeypatch.setenv("FIDELIZACION_BARRIDO", "1")
    assert ft.configuracion_desde_entorno() == {"hora": "03:30"}
    monkeypatch.setenv("FIDELIZACION_BARRIDO_HORA", "02:15")
    assert ft.configuracion_desde_entorno() == {"hora": "02:15"}
    z = ZoneInfo("America/Santiago")
    assert ft.segundos_hasta(datetime(2026, 12, 23, 3, 0, tzinfo=z), "03:30") == 1800
    assert ft.segundos_hasta(datetime(2026, 12, 23, 4, 0, tzinfo=z), "03:30") == 23.5 * 3600


def test_estado_del_barrido_muestra_lo_vencido_sin_descontar_y_lo_descontado(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.setenv("FIDELIZACION_BARRIDO", "1")
    adm = actor(c, "u-admin")
    fl = FidelizacionLedger(c)
    sid = _socio(fl, adm)
    fl.acumular(adm, EMP, sid, 300, f"V-{k()}", clave=k())
    _vencer(c, sid)
    antes = ft.estado(c, EMP)
    assert antes["habilitado"] and antes["hora"] == "03:30" and antes["proxima"]
    assert antes["puntos_vencidos_sin_descontar"] >= 300
    ft.barrer(c, EMP)
    despues = ft.estado(c, EMP)
    assert despues["puntos_vencidos_24h"] >= 300 and despues["ultimo_vencimiento"] and despues["movimientos_24h"] >= 1
    assert despues["puntos_vencidos_sin_descontar"] == 0


def test_estado_del_barrido_apagado(c, sucursal, monkeypatch):  # noqa: F811
    monkeypatch.delenv("FIDELIZACION_BARRIDO", raising=False)
    e = ft.estado(c, EMP)
    assert e["habilitado"] is False and e["proxima"] is None
