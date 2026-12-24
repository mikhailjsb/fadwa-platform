"""Caja real conectada con inventario: kilos y litros que entran, tamaños que se venden y gramos y mililitros que salen, con su costo.

Es el recorrido de un día de cafetería, de punta a punta: recepción (unidad de compra → unidad base), venta con tamaño, receta por tamaño, FEFO,
falta de stock sin bloquear la venta y lo que ve la cocina. Datos sintéticos. Corre solo con DATABASE_URL_TEST."""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from servicio.cafeteria import lotes
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, a, actor, c, k, proveedor, rut_nuevo, saldo, sucursal, url,
)
from servicio.cafeteria.tests.test_inventario import recibir  # noqa: F401
from servicio.cafeteria.ubicaciones import Inventario
from servicio.core.permisos import Denegado, NoEncontrado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


@pytest.fixture
def inv(c):  # noqa: F811
    return Inventario(c)


def _montar(inv, c, suc, *, trasladar=True):  # noqa: F811
    """Insumos en su unidad base, stock recibido en kg y L, y un latte con dos tamaños, cada uno con su receta."""
    s = uuid.uuid4().hex[:6]
    ids = {n: f"{n}-{s}" for n in ("cafe", "leche", "vasoc", "vasog")}
    for n, nombre, unidad in (("cafe", "Café en grano", "g"), ("leche", "Leche", "ml"), ("vasoc", "Vaso chico", "u"), ("vasog", "Vaso grande", "u")):
        c.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, %s, NULL)", (EMP, ids[n], nombre, unidad))
    prv = proveedor(inv, c, rut_nuevo())
    bod = actor(c, "u-bodega")
    inv.registrar_recepcion(bod, EMP, suc, prv, [
        {"insumo_id": ids["cafe"], "recibida": 2, "factor": 1000, "costo_unitario_clp": 24000},       # 2 kg a $24.000 el kilo
        {"insumo_id": ids["leche"], "recibida": 12, "factor": 1000, "costo_unitario_clp": 1200},      # 12 L a $1.200 el litro
        {"insumo_id": ids["vasoc"], "recibida": 100, "costo_unitario_clp": 50},
        {"insumo_id": ids["vasog"], "recibida": 100, "costo_unitario_clp": 80},
    ])
    if trasladar:   # la mercadería entra a la bodega; para venderla hay que pasarla a la cocina (rutina diaria, INV §3)
        for iid, cantidad in ((ids["cafe"], 2000), (ids["leche"], 12000), (ids["vasoc"], 100), (ids["vasog"], 100)):
            inv.trasladar(actor(c, "u-caja"), EMP, suc, iid, cantidad)
    producto = f"latte-{s}"
    inv.publicar_producto(actor(c, "u-ger"), EMP, producto, "Latte", 2800, "barra",
                          {ids["cafe"]: 18, ids["leche"]: 150, ids["vasoc"]: 1}, [suc])
    for vid, nombre, precio, orden in (("chico", "Chico", 2800, 1), ("grande", "Grande", 3600, 2)):
        c.execute("INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden) VALUES (%s, %s, %s, %s, %s, %s)",
                  (EMP, producto, vid, nombre, precio, orden))
    ger = actor(c, "u-ger")
    inv.definir_receta_variante(ger, EMP, producto, "chico", {ids["cafe"]: 18, ids["leche"]: 150, ids["vasoc"]: 1})
    inv.definir_receta_variante(ger, EMP, producto, "grande", {ids["cafe"]: 27, ids["leche"]: 250, ids["vasog"]: 1})
    return ids, producto


def _cobrar(inv, c, suc, items):  # noqa: F811
    caja = actor(c, "u-caja")
    cuenta = inv.abrir_cuenta(caja, EMP, suc, "ordinaria", responsable="test")["cuenta_id"]
    r = inv.agregar_lineas(caja, EMP, cuenta, items)
    inv.enviar_comanda(caja, EMP, cuenta)
    total = inv.ver_cuenta(caja, EMP, cuenta)["total_clp"]
    inv.registrar_pago(caja, EMP, cuenta, "efectivo", total, f"EF-{k()}")
    return cuenta, r, total


def test_kilos_y_litros_entran_como_gramos_y_mililitros_con_costo_por_unidad_base(inv, c, sucursal):  # noqa: F811
    ids, _ = _montar(inv, c, sucursal)
    assert saldo(c, sucursal, ids["cafe"]) == Decimal(2000), "2 kg entran como 2.000 g"
    assert saldo(c, sucursal, ids["leche"]) == Decimal(12000), "12 L entran como 12.000 ml"
    costo_cafe = c.execute("SELECT costo_unitario_clp FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'recepcion'", (ids["cafe"],)).fetchone()[0]
    costo_leche = c.execute("SELECT costo_unitario_clp FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'recepcion'", (ids["leche"],)).fetchone()[0]
    assert costo_cafe == Decimal(24) and costo_leche == Decimal("1.2"), "$24.000 por kg = $24 por gramo; $1.200 por litro = $1,2 por ml"
    lote = c.execute("SELECT unidades_compra, factor_conversion FROM lotes WHERE insumo_id = %s", (ids["cafe"],)).fetchone()
    assert (lote[0], lote[1]) == (Decimal(2), Decimal(1000)), "el lote recuerda que se compró en 2 unidades de compra de 1.000 g"


def test_la_venta_con_tamano_cobra_su_precio_y_descuenta_su_receta_al_gramo(inv, c, sucursal):  # noqa: F811
    ids, producto = _montar(inv, c, sucursal)
    cuenta, r, total = _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1},
                                                  {"producto_id": producto, "variante_id": "chico", "cantidad": 2}])
    assert total == 3600 + 2 * 2800 == 9200, "cada tamaño se cobra a su precio"
    assert saldo(c, sucursal, ids["cafe"]) == Decimal(2000 - 27 - 2 * 18) == Decimal(1937)
    assert saldo(c, sucursal, ids["leche"]) == Decimal(12000 - 250 - 2 * 150) == Decimal(11450)
    assert saldo(c, sucursal, ids["vasog"]) == 99 and saldo(c, sucursal, ids["vasoc"]) == 98, "el vaso grande y el chico salen cada uno de su stock"
    costo_cafe = c.execute("SELECT sum(-cantidad * costo_unitario_clp) FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'venta'", (ids["cafe"],)).fetchone()[0]
    assert costo_cafe == Decimal(63 * 24) == Decimal(1512), "el costo de lo vendido sale del lote al costo por gramo"
    assert c.execute("SELECT count(*) FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'venta' AND sin_lote", (ids["cafe"],)).fetchone()[0] == 0
    precios = sorted(p for (p,) in c.execute("SELECT precio_unitario_clp FROM lineas_cuenta WHERE cuenta_id = %s", (cuenta,)).fetchall())
    assert precios == [2800, 3600] and {v for (v,) in c.execute("SELECT variante_id FROM lineas_cuenta WHERE cuenta_id = %s", (cuenta,)).fetchall()} == {"chico", "grande"}


def test_hay_que_elegir_el_tamano_y_debe_ser_uno_de_ese_producto(inv, c, sucursal):  # noqa: F811
    _, producto = _montar(inv, c, sucursal)
    caja = actor(c, "u-caja")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    with pytest.raises(TransicionInvalida, match=r"elige el tamaño de Latte: Chico \(\$2800\), Grande \(\$3600\)"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "cantidad": 1}])
    with pytest.raises(TransicionInvalida, match="variante no disponible"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "gigante", "cantidad": 1}])
    c.execute("UPDATE producto_variantes SET activo = false WHERE producto_id = %s AND id = 'grande'", (producto,))
    with pytest.raises(TransicionInvalida, match="variante no disponible"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1}])
    assert inv.ver_cuenta(caja, EMP, cuenta)["total_clp"] == 0, "lo rechazado no deja nada en la cuenta"


def test_un_producto_sin_tamanos_se_vende_como_siempre(inv, c, sucursal):  # noqa: F811
    s = uuid.uuid4().hex[:6]
    c.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, 'Pan', 'u', NULL)", (EMP, f"pan-{s}"))
    recibir(inv, sucursal, 50, insumo=f"pan-{s}")
    inv.publicar_producto(actor(c, "u-ger"), EMP, f"croissant-{s}", "Croissant", 2500, "cocina", {f"pan-{s}": 1}, [sucursal])
    _, _, total = _cobrar(inv, c, sucursal, [{"producto_id": f"croissant-{s}", "cantidad": 3}])
    assert total == 7500 and saldo(c, sucursal, f"pan-{s}") == 47


def test_una_variante_sin_receta_propia_descuenta_la_receta_base(inv, c, sucursal):  # noqa: F811
    ids, producto = _montar(inv, c, sucursal)
    c.execute("INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden) VALUES (%s, %s, 'mini', 'Mini', 2000, 0)", (EMP, producto))
    _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "mini", "cantidad": 1}])
    assert saldo(c, sucursal, ids["cafe"]) == 2000 - 18, "sin receta de variante se usa la base (comportamiento anterior)"


def test_la_receta_de_la_variante_queda_congelada_en_la_linea_que_se_vendio(inv, c, sucursal):  # noqa: F811
    ids, producto = _montar(inv, c, sucursal)
    caja, ger = actor(c, "u-caja"), actor(c, "u-ger")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1}])      # se pide con la receta rev 1 (27 g)
    r = inv.definir_receta_variante(ger, EMP, producto, "grande", {ids["cafe"]: 30, ids["leche"]: 250, ids["vasog"]: 1})  # y después la receta sube a 30 g
    assert r["rev"] == 2 and r["sin_cambio"] is False
    inv.enviar_comanda(caja, EMP, cuenta)
    inv.registrar_pago(caja, EMP, cuenta, "efectivo", inv.ver_cuenta(caja, EMP, cuenta)["total_clp"], f"EF-{k()}")
    assert saldo(c, sucursal, ids["cafe"]) == 2000 - 27, "lo que ya estaba pedido se descuenta con la receta que tenía"
    _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1}])
    assert saldo(c, sucursal, ids["cafe"]) == 2000 - 27 - 30, "lo que se pide después usa la receta nueva"


def test_un_pedido_web_con_variante_descuenta_igual_que_el_mostrador(inv, c, sucursal):  # noqa: F811
    """La web inserta la línea con su variante por su cuenta: el consumo sale igual porque se decide al cobrar, no al agregar."""
    ids, producto = _montar(inv, c, sucursal)
    caja = actor(c, "u-caja")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="web")["cuenta_id"]
    version = c.execute("SELECT version FROM carta_sucursal WHERE sucursal_id = %s AND producto_id = %s", (sucursal, producto)).fetchone()[0]
    linea, unidad = f"LIN-{uuid.uuid4().hex[:8]}", f"UC-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, precio_unitario_clp, cantidad, creado_por, variante_id) "
              "VALUES (%s, %s, %s, %s, %s, %s, 3600, 1, 'web', 'grande')", (EMP, linea, sucursal, cuenta, producto, version))
    c.execute("INSERT INTO unidades_consumo (empresa_id, sucursal_id, id, cuenta_id, linea_id, estacion) VALUES (%s, %s, %s, %s, %s, 'barra')",
              (EMP, sucursal, unidad, cuenta, linea))
    c.execute("UPDATE cuentas SET total_clp = 3600 WHERE empresa_id = %s AND id = %s", (EMP, cuenta))
    inv.enviar_comanda(caja, EMP, cuenta)
    inv.registrar_pago(caja, EMP, cuenta, "efectivo", 3600, f"EF-{k()}")
    assert saldo(c, sucursal, ids["cafe"]) == 2000 - 27 and saldo(c, sucursal, ids["vasog"]) == 99


def test_si_falta_stock_la_venta_no_se_bloquea_y_la_diferencia_queda_a_la_vista(inv, c, sucursal):  # noqa: F811
    ids, producto = _montar(inv, c, sucursal)
    # 74 chicos × 18 g = 1.332 g: quedan 668 g
    _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "chico", "cantidad": 74}])
    assert saldo(c, sucursal, ids["cafe"]) == 2000 - 74 * 18 == 668
    _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "grande", "cantidad": 25}])     # 25 × 27 = 675 g > 668 g
    assert saldo(c, sucursal, ids["cafe"]) == Decimal(-7), "faltaron 7 g: se vendió igual y el saldo negativo lo muestra"
    sin_lote = c.execute("SELECT sum(-cantidad) FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'venta' AND sin_lote", (ids["cafe"],)).fetchone()[0]
    assert sin_lote == Decimal(7), "esos 7 g quedan marcados «sin lote» para que el conteo físico los explique"


def test_definir_receta_de_variante_valida_es_idempotente_y_exige_permiso(inv, c, sucursal):  # noqa: F811
    ids, producto = _montar(inv, c, sucursal)
    ger = actor(c, "u-ger")
    mismo = inv.definir_receta_variante(ger, EMP, producto, "grande", {ids["cafe"]: 27, ids["leche"]: 250, ids["vasog"]: 1})
    assert mismo == {"producto_id": producto, "variante_id": "grande", "rev": 1, "sin_cambio": True}, "la misma receta no crea otra revisión"
    assert inv.receta_de_variante(ger, EMP, producto, "grande") == {"rev": 1, "receta": {ids["cafe"]: "27.000000", ids["leche"]: "250.000000", ids["vasog"]: "1.000000"}}
    for receta, motivo in (({}, "al menos un insumo"), ({ids["cafe"]: 0}, "mayor que cero"), ({ids["cafe"]: -5}, "mayor que cero"),
                           ({ids["cafe"]: "abc"}, "cantidad inválida"), ({"no-existe": 5}, "insumos que no existen")):
        with pytest.raises(TransicionInvalida, match=motivo):
            inv.definir_receta_variante(ger, EMP, producto, "grande", receta)
    with pytest.raises(NoEncontrado):
        inv.definir_receta_variante(ger, EMP, producto, "gigante", {ids["cafe"]: 5})
    with pytest.raises(Denegado):
        inv.definir_receta_variante(actor(c, "u-caja"), EMP, producto, "grande", {ids["cafe"]: 5})
    assert inv.receta_de_variante(ger, EMP, producto, "grande")["rev"] == 1, "todo lo rechazado deja la receta como estaba"


def test_la_caja_recibe_los_tamanos_y_la_cocina_ve_cual_se_pidio(inv, c, sucursal):  # noqa: F811
    ids, producto = _montar(inv, c, sucursal)
    caja = actor(c, "u-caja")
    carta = {p["producto_id"]: p for p in inv.carta(caja, EMP, sucursal)}
    assert carta[producto]["variantes"] == [{"variante_id": "chico", "nombre": "Chico", "precio_clp": 2800},
                                            {"variante_id": "grande", "nombre": "Grande", "precio_clp": 3600}]
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1}])
    inv.enviar_comanda(caja, EMP, cuenta)
    barra = str(inv.pendientes_estacion(actor(c, "u-prod"), EMP, sucursal, "barra"))
    assert "Latte · Grande" in barra, "el barista tiene que leer el tamaño"
    assert [u["producto"] for u in inv.detalle_cuenta(caja, EMP, cuenta)["unidades"]] == ["Latte · Grande"]


def _por_ubicacion(c, suc, insumo):  # noqa: F811
    return {u: s for u, s in c.execute("SELECT ubicacion_id, sum(cantidad) FROM movimientos_kardex WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s "
                                       "GROUP BY ubicacion_id", (EMP, suc, insumo)).fetchall()}


def test_sin_traslado_la_venta_sale_igual_pero_la_cocina_queda_en_negativo_y_la_bodega_inflada(inv, c, sucursal):  # noqa: F811
    """Lo que verá el equipo el primer día si se olvida pasar la mercadería a la cocina: se vende, y el sistema lo deja a la vista."""
    ids, producto = _montar(inv, c, sucursal, trasladar=False)
    assert _por_ubicacion(c, sucursal, ids["cafe"]) == {"BODEGA": Decimal(2000)}
    _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "grande", "cantidad": 1}])
    por = _por_ubicacion(c, sucursal, ids["cafe"])
    assert por["COCINA"] == Decimal(-27) and por["BODEGA"] == Decimal(2000), "la cocina en negativo avisa; la bodega no se toca"
    assert c.execute("SELECT count(*) FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'venta' AND sin_lote", (ids["cafe"],)).fetchone()[0] == 1
    inv.trasladar(actor(c, "u-caja"), EMP, sucursal, ids["cafe"], 27)       # al anotar el traslado después, las dos ubicaciones cuadran
    por = _por_ubicacion(c, sucursal, ids["cafe"])
    assert por["COCINA"] == Decimal(0) and por["BODEGA"] == Decimal(1973)

