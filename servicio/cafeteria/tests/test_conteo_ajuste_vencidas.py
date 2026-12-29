"""#386 (solo este defecto): un ajuste de conteo NEGATIVO no puede dejar intacto lo vencido y comerse lo vigente.

Caso del issue: 5 unidades en un lote vencido y 5 en uno vigente; conteo de 8 → falta 2. Antes se descontaban del vigente (vencido 5, vigente 3).
Supuesto que se deja explícito: las unidades que faltan en un conteo se atribuyen primero a lo vencido (lo que más probablemente se botó sin
registrar la baja), después a lo vigente. Sin vencidos, nada cambia."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from servicio.cafeteria import lotes
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401  (fixtures y ayudantes del módulo de abastecimiento)
    EMP, URL_SERVIDOR, a, actor, c, sucursal, url,
)

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _lote(c, sucursal, limite, cantidad):  # noqa: F811
    ayer = lotes.hoy() - timedelta(days=1)
    lote, _ = lotes.crear_lote(c, EMP, sucursal, "leche", fecha_recepcion=ayer, vencimiento=limite)
    c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
              "VALUES (%s, %s, 'leche', %s, 'inventario_inicial', %s, 'u-bodega', 'COCINA')", (EMP, sucursal, cantidad, lote))
    return lote


def _saldo_lote(c, lote):  # noqa: F811
    return c.execute("SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex WHERE lote_id = %s", (lote,)).fetchone()[0]


def _contar_y_aprobar(a, c, sucursal, fisica):  # noqa: F811
    conteo = a.registrar_conteo(actor(c, "u-bodega"), EMP, sucursal, "leche", fisica, "conteo semanal")["conteo_id"]
    return a.resolver_conteo(actor(c, "u-admin"), EMP, conteo, "aprobado", "Faltaban unidades en el conteo")


def test_conteo_8_con_5_vencidas_y_5_vigentes_descuenta_de_lo_vencido_y_no_del_vigente(a, c, sucursal):  # noqa: F811
    vencido = _lote(c, sucursal, lotes.hoy() - timedelta(days=1), 5)
    vigente = _lote(c, sucursal, None, 5)
    r = _contar_y_aprobar(a, c, sucursal, 8)
    assert Decimal(r["cantidad"]) == -2
    assert _saldo_lote(c, vencido) == 3, "los 2 que faltan salen de lo vencido"
    assert _saldo_lote(c, vigente) == 5, "lo vigente queda intacto"
    assert _saldo_lote(c, vencido) + _saldo_lote(c, vigente) == 8, "el kardex coincide con lo contado"


def test_si_falta_mas_de_lo_vencido_el_resto_sale_de_lo_vigente_en_orden_fefo(a, c, sucursal):  # noqa: F811
    vencido = _lote(c, sucursal, lotes.hoy() - timedelta(days=1), 5)
    vigente = _lote(c, sucursal, None, 5)
    _contar_y_aprobar(a, c, sucursal, 3)          # faltan 7: 5 vencidas y 2 vigentes
    assert _saldo_lote(c, vencido) == 0 and _saldo_lote(c, vigente) == 3
    assert c.execute("SELECT count(*) FROM movimientos_kardex WHERE sucursal_id = %s AND insumo_id = 'leche' AND sin_lote", (sucursal,)).fetchone()[0] == 0, \
        "nada queda como «sin lote»: todo se atribuye a lotes reales"


def test_sin_lotes_vencidos_el_ajuste_se_comporta_como_siempre(a, c, sucursal):  # noqa: F811
    uno = _lote(c, sucursal, lotes.hoy() + timedelta(days=5), 6)
    dos = _lote(c, sucursal, None, 4)
    _contar_y_aprobar(a, c, sucursal, 8)
    assert (_saldo_lote(c, uno), _saldo_lote(c, dos)) == (4, 4), "FEFO: primero el que vence antes"


def test_un_ajuste_positivo_no_se_toca(a, c, sucursal):  # noqa: F811
    _lote(c, sucursal, lotes.hoy() - timedelta(days=1), 5)
    _lote(c, sucursal, None, 5)
    r = _contar_y_aprobar(a, c, sucursal, 12)
    assert Decimal(r["cantidad"]) == 2


def test_descontar_lo_vencido_no_dispara_avisos_de_stock_bajo(a, c, sucursal):  # noqa: F811
    _lote(c, sucursal, lotes.hoy() - timedelta(days=1), 5)
    _lote(c, sucursal, None, 5)
    _contar_y_aprobar(a, c, sucursal, 8)    # 2 salen de lo vencido: lo vendible no cambia, así que no hay aviso de «queda poco»
    titulos = [t for (t,) in c.execute("SELECT titulo FROM notificaciones WHERE empresa_id = %s AND sucursal_id = %s "
                                       "AND titulo LIKE 'Queda poco%%'", (EMP, sucursal)).fetchall()]
    assert titulos == []
