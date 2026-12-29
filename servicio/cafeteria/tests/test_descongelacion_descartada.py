"""#386 (solo este defecto): descartar una descongelación mueve el kardex; esas porciones no vuelven a figurar como congeladas.

Caso del issue: 10 porciones congeladas, se descongelan 4 y se descartan. Antes el estado volvía a «10 congeladas» (saldo 10), porque `descartada`
solo cerraba el registro. Además `int(Decimal(saldo))` truncaba un saldo fraccionario."""
from __future__ import annotations

from decimal import Decimal

import pytest

from servicio.cafeteria.descongelacion import Descongelacion
from servicio.cafeteria.tests.test_abastecimiento import EMP, URL_SERVIDOR, actor, c, sucursal, url  # noqa: F401
from servicio.cafeteria.tests.test_descongelacion import ahora, des, torta  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _estado(des, c, sucursal):  # noqa: F811
    (e,) = des.estado(actor(c, "u-prod"), EMP, sucursal, "torta")
    return e


def test_descartar_lo_descongelado_baja_el_saldo_y_no_vuelve_a_congeladas(des, c, sucursal):  # noqa: F811
    lote = torta(des, sucursal, 10)
    r = des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 4, 4)
    assert (_estado(des, c, sucursal)["saldo"], _estado(des, c, sucursal)["congeladas"]) == (10, 6)
    des.cerrar(actor(c, "u-prod"), EMP, r["descongelacion_id"], "descartada", "se echó a perder en la vitrina")
    e = _estado(des, c, sucursal)
    assert (e["saldo"], e["congeladas"], e["asignadas_aptas"]) == (6, 6, 0), "las 4 descartadas salieron del stock; no vuelven a ser congeladas"
    mov = c.execute("SELECT cantidad, causa, baja_id IS NOT NULL FROM movimientos_kardex WHERE lote_id = %s AND causa = 'merma'", (lote,)).fetchall()
    assert mov == [(Decimal(-4), "merma", True)], "queda como merma, con su baja y su motivo"
    assert c.execute("SELECT tipo, cantidad, motivo FROM bajas_inventario WHERE insumo_id = 'torta' AND sucursal_id = %s", (sucursal,)).fetchall() \
        == [("danado", Decimal(4), "Descarte de descongelación: se echó a perder en la vitrina")]


def test_no_se_pueden_descongelar_de_nuevo_las_porciones_descartadas(des, c, sucursal):  # noqa: F811
    lote = torta(des, sucursal, 10)
    r = des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 4, 4)
    des.cerrar(actor(c, "u-prod"), EMP, r["descongelacion_id"], "descartada", "se echó a perder en la vitrina")
    from servicio.cafeteria.operacion import TransicionInvalida
    with pytest.raises(TransicionInvalida, match="solo quedan 6"):
        des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 7, 4)
    assert des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 6, 4)["congeladas"] == 0


def test_marcar_usada_no_mueve_el_kardex_porque_la_venta_ya_lo_movio(des, c, sucursal):  # noqa: F811
    lote = torta(des, sucursal, 10)
    r = des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 3, 4)
    des.cerrar(actor(c, "u-prod"), EMP, r["descongelacion_id"], "usada")
    assert c.execute("SELECT count(*) FROM movimientos_kardex WHERE lote_id = %s AND causa = 'merma'", (lote,)).fetchone()[0] == 0
    assert _estado(des, c, sucursal)["saldo"] == 10


def test_un_saldo_fraccionario_no_se_trunca_con_int(des, c, sucursal):  # noqa: F811
    lote = torta(des, sucursal, 10)
    c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
              "SELECT empresa_id, sucursal_id, insumo_id, -0.5, 'merma', id, 'u-bodega', "
              "(SELECT ubicacion_id FROM movimientos_kardex WHERE lote_id = %s LIMIT 1) FROM lotes WHERE id = %s", (lote, lote))
    e = _estado(des, c, sucursal)
    assert e["saldo"] == 9.5 and e["congeladas"] == 9.5, "antes mostraba 9 y 9"


# ---------------------------------------------------------------- C2: una baja manual no repite lo que el descarte ya dio de baja
def _descartar_4_de_10(des, c, sucursal):  # noqa: F811
    lote = torta(des, sucursal, 10)
    r = des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 4, 4)
    des.cerrar(actor(c, "u-prod"), EMP, r["descongelacion_id"], "descartada", "se echó a perder en la vitrina")
    return lote


def _saldo_lote(c, lote):  # noqa: F811
    return c.execute("SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex WHERE lote_id = %s", (lote,)).fetchone()[0]


def _ubicacion(c, lote):  # noqa: F811
    return c.execute("SELECT ubicacion_id FROM movimientos_kardex WHERE lote_id = %s LIMIT 1", (lote,)).fetchone()[0]


def test_no_se_pueden_sacar_otra_vez_las_porciones_ya_descartadas(des, c, sucursal):  # noqa: F811
    """Las 4 descartadas ya salieron: pedir 10 cuando quedan 6 es intentar sacarlas de nuevo."""
    from servicio.cafeteria.operacion import TransicionInvalida
    from servicio.cafeteria.ubicaciones import Inventario
    lote = _descartar_4_de_10(des, c, sucursal)
    assert _saldo_lote(c, lote) == 6
    with pytest.raises(TransicionInvalida, match="no hay tanto"):
        Inventario(c).dar_de_baja(actor(c, "u-admin"), EMP, sucursal, _ubicacion(c, lote), "torta", 10, "danado",
                                 "intento de sacar otra vez lo descartado", clave="k-c2-1")
    assert _saldo_lote(c, lote) == 6, "el saldo sigue en 6"


def test_una_baja_distinta_de_menor_cantidad_posterior_al_descarte_se_acepta(des, c, sucursal):  # noqa: F811
    """Fase 1 (c): una pérdida distinta no se bloquea solo porque la cantidad sea menor que lo descartado."""
    from servicio.cafeteria.ubicaciones import Inventario
    lote = _descartar_4_de_10(des, c, sucursal)
    Inventario(c).dar_de_baja(actor(c, "u-admin"), EMP, sucursal, _ubicacion(c, lote), "torta", 2, "danado", "se cayeron dos al mover", clave="k-c2-5")
    assert _saldo_lote(c, lote) == 4


def test_una_baja_distinta_de_igual_cantidad_posterior_al_descarte_se_acepta(des, c, sucursal):  # noqa: F811
    """Fase 1 (c): las 4 descartadas ya no están; otras 4 de las 6 que quedan son otra pérdida y se aceptan."""
    from servicio.cafeteria.ubicaciones import Inventario
    lote = _descartar_4_de_10(des, c, sucursal)
    Inventario(c).dar_de_baja(actor(c, "u-admin"), EMP, sucursal, _ubicacion(c, lote), "torta", 4, "danado", "otra tanda distinta", clave="k-c2-6")
    assert _saldo_lote(c, lote) == 2


def test_el_descarte_baja_el_stock_de_la_ubicacion_de_la_descongelacion_no_la_de_mayor_saldo(des, c, sucursal):  # noqa: F811
    """Fase 1 (b): se descongela con el lote en una ubicación; después otra pasa a tener más saldo. El descarte sale de la primera."""
    lote = torta(des, sucursal, 10)
    origen = _ubicacion(c, lote)
    otra = "COCINA" if origen != "COCINA" else "BODEGA"
    r = des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 4, 4)
    for ubic, q in ((origen, -7), (otra, 7)):   # pasan 7 de las 10 a la otra ubicación: ahora tiene más saldo
        c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
                  "VALUES (%s, %s, 'torta', %s, 'inventario_inicial', %s, 'u-bodega', %s)", (EMP, sucursal, q, lote, ubic))
    des.cerrar(actor(c, "u-prod"), EMP, r["descongelacion_id"], "descartada", "se echó a perder en la vitrina")
    (ub_baja, cant) = c.execute("SELECT ubicacion_id, cantidad FROM bajas_inventario WHERE insumo_id = 'torta' AND sucursal_id = %s", (sucursal,)).fetchone()
    assert ub_baja == origen and cant == 3, "en la ubicación donde estaba, y solo lo que ahí quedaba (3)"
    por_ubic = dict(c.execute("SELECT ubicacion_id, sum(cantidad) FROM movimientos_kardex WHERE lote_id = %s GROUP BY 1", (lote,)).fetchall())
    assert por_ubic[otra] == 7 and por_ubic[origen] == 0


def test_si_el_lote_ya_estaba_repartido_el_descarte_no_elige_la_ubicacion_con_mas_saldo(des, c, sucursal):  # noqa: F811
    """Fase 1 (b): al descongelar el lote ya está partido. Cocina tiene menos, pero alcanza; no se toma bodega solo por tener más."""
    lote = torta(des, sucursal, 10)
    origen = _ubicacion(c, lote)
    assert origen == "COCINA", "en estas pruebas lo recibido entra donde se vende"
    c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
              "VALUES (%s, %s, 'torta', -6, 'inventario_inicial', %s, 'u-bodega', 'COCINA')", (EMP, sucursal, lote))
    c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
              "VALUES (%s, %s, 'torta', 6, 'inventario_inicial', %s, 'u-bodega', 'BODEGA')", (EMP, sucursal, lote))
    r = des.descongelar(actor(c, "u-prod"), EMP, sucursal, lote, 3, 4)
    des.cerrar(actor(c, "u-prod"), EMP, r["descongelacion_id"], "descartada", "se echó a perder en la vitrina")
    (ub_baja, cant) = c.execute("SELECT ubicacion_id, cantidad FROM bajas_inventario WHERE insumo_id = 'torta' AND sucursal_id = %s", (sucursal,)).fetchone()
    assert ub_baja == "COCINA" and cant == 3, "la descongelación ocurrió en cocina, no en la ubicación con más saldo"
    por_ubic = dict(c.execute("SELECT ubicacion_id, sum(cantidad) FROM movimientos_kardex WHERE lote_id = %s GROUP BY 1", (lote,)).fetchall())
    assert por_ubic["COCINA"] == 1 and por_ubic["BODEGA"] == 6


def test_una_baja_mayor_que_lo_descartado_si_se_acepta_porque_no_son_solo_esas_porciones(des, c, sucursal):  # noqa: F811
    from servicio.cafeteria.ubicaciones import Inventario
    lote = _descartar_4_de_10(des, c, sucursal)
    Inventario(c).dar_de_baja(actor(c, "u-admin"), EMP, sucursal, _ubicacion(c, lote), "torta", 5, "danado", "se cayó el estante", clave="k-c2-3")
    assert _saldo_lote(c, lote) == 1


def test_otro_insumo_u_otra_ubicacion_no_se_ven_afectados(des, c, sucursal):  # noqa: F811
    from servicio.cafeteria.ubicaciones import Inventario
    lote = _descartar_4_de_10(des, c, sucursal)
    donde = _ubicacion(c, lote)
    # el guard es por insumo y ubicación: una baja de leche en la misma ubicación no se rechaza por el descarte de la torta
    from servicio.cafeteria import lotes as _lotes
    ayer = _lotes.hoy()
    l2, _ = _lotes.crear_lote(c, EMP, sucursal, "leche", fecha_recepcion=ayer)
    c.execute("INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, actor, ubicacion_id) "
              "VALUES (%s, %s, 'leche', 10, 'inventario_inicial', %s, 'u-bodega', %s)", (EMP, sucursal, l2, donde))
    Inventario(c).dar_de_baja(actor(c, "u-admin"), EMP, sucursal, donde, "leche", 4, "danado", "se cortó", clave="k-c2-4")
    assert _saldo_lote(c, l2) == 6


def test_el_descarte_queda_marcado_en_la_baja_para_que_se_vea_que_fue_automatico(des, c, sucursal):  # noqa: F811
    _descartar_4_de_10(des, c, sucursal)
    (motivo,) = c.execute("SELECT motivo FROM bajas_inventario WHERE sucursal_id = %s AND insumo_id = 'torta'", (sucursal,)).fetchone()
    assert motivo.startswith("Descarte de descongelación: ") and motivo.endswith("se echó a perder en la vitrina")


def test_el_docstring_y_la_pantalla_dicen_que_el_descarte_saca_las_porciones_del_stock():
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[3]
    modulo = (raiz / "servicio/cafeteria/descongelacion.py").read_text(encoding="utf-8")
    assert "la baja de stock se hace con la baja de inventario" not in modulo, "el docstring ya no manda a hacer una baja aparte"
    assert "descartar saca las porciones del stock" in modulo.replace("\n", " ").lower() or "descartada` saca las porciones" in modulo
    pantalla = (raiz / "frontend/app/bodega/descongelacion.js").read_text(encoding="utf-8")
    assert "salen del stock" in pantalla and "no hace falta dar de baja aparte" in pantalla.lower()
    lotes_py = (raiz / "servicio/cafeteria/lotes.py").read_text(encoding="utf-8")
    assert "no incluye lo bloqueado o en cuarentena" not in lotes_py, "el docstring de vencidas_con_saldo decía algo que el código no hace"
