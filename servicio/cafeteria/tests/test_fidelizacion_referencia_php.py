"""Las reglas de puntos coinciden con la referencia PHP (`fadwa-fidelizacion`, Puntos.php): #256.

PHP: PESOS_POR_PUNTO = 100 (se gana 1 punto por cada $100), VALOR_PUNTO = 5 ($5 por punto al canjear),
CANJE_MINIMO = 200 puntos, MESES_VIGENCIA = 12. Si alguien cambia estos valores, esta prueba obliga a decidirlo a propósito."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from servicio import fidelizacion as fid
from servicio.cafeteria import fidelizacion_ledger as fl_mod
from servicio.cafeteria.fidelizacion_ledger import FidelizacionLedger
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)

MIERCOLES = datetime(2026, 12, 23, 12, 0, tzinfo=ZoneInfo("America/Santiago"))  # fuera de los días de doble puntos


def test_reglas_numericas_iguales_a_la_referencia_php():
    r = fid.REGLAS_INICIALES
    assert r["clp_por_punto"] == 100, "PHP: 1 punto por cada $100"
    assert fl_mod.PESOS_POR_PUNTO == 5, "PHP: cada punto vale $5 al canjear"
    assert fl_mod.MIN_PUNTOS_CANJE_PESOS == 200, "PHP: canje mínimo de 200 puntos"
    assert r["meses_expiracion_puntos"] == 12, "PHP: los puntos vencen a los 12 meses"


@pytest.mark.parametrize("monto,puntos", [(99, 0), (100, 1), (5000, 50), (12_345, 123)])
def test_puntos_por_compra_nivel_base(monto, puntos):
    assert fid.calcular_puntos_compra(fid.REGLAS_INICIALES, monto, "bronce", MIERCOLES)["puntos"] == puntos


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_canje_en_pesos_del_pos_rechaza_bajo_el_minimo_y_acepta_el_minimo(c, sucursal):  # noqa: F811
    """El mínimo vive en el canje en cuenta del POS (`canjear_fidelizacion_cuenta`); el canje genérico de recompensas del catálogo
    (p. ej. un té por 150 puntos) no lo lleva por diseño."""
    import uuid
    from servicio.cafeteria.clientes import Clientes
    from servicio.cafeteria.operacion import Nucleo
    from servicio.cafeteria.tests.test_clientes_fidelizacion_integral import _producto_y_cuenta, _publicar_reglas

    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    n, cli, fl = Nucleo(c), Clientes(c), FidelizacionLedger(c)
    _publicar_reglas(c, EMP)
    ficha = cli.alta_rapida(caja, EMP, "Mínimo Test", telefono=f"+5694{uuid.uuid4().int % 10_000_000:07d}", clave=k(), sucursal_id=sucursal)
    sid = ficha["cliente_id"]
    fl.acumular(adm, EMP, sid, 500, f"R-{k()}", clave=k())
    cuenta, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=50_000)
    cli.vincular_cuenta(caja, EMP, cuenta, socio_id=sid, clave=k())
    with pytest.raises(TransicionInvalida, match="al menos 200"):
        n.canjear_fidelizacion_cuenta(caja, EMP, cuenta, None, puntos_pesos=199, clave=k())
    ok = n.canjear_fidelizacion_cuenta(caja, EMP, cuenta, None, puntos_pesos=200, clave=k())
    assert ok["descuento_clp"] == 1000, "200 puntos × $5"
    # el canje genérico de catálogo sí admite menos de 200 (té en sobre = 150 puntos)
    antes = c.execute("SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s", (EMP, sid)).fetchone()[0]
    assert fl.canjear(adm, EMP, sid, 150, "te-sobre", clave=k())["saldo_puntos"] == antes - 150
