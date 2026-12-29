"""Extras y modificadores en la caja: cobran su precio y descuentan su propio inventario (leche de avena, shot extra…).

Recorrido real: el extra suma o reemplaza un insumo de la receta del tamaño vendido, la línea congela lo que se pidió, y la cocina lo lee."""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from servicio.cafeteria.operacion import TransicionInvalida, aplicar_modificadores
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, proveedor, rut_nuevo, saldo, sucursal, url,
)
from servicio.cafeteria.ubicaciones import Inventario
from servicio.core.permisos import Denegado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


@pytest.fixture
def inv(c):  # noqa: F811
    return Inventario(c)


# ------------------------------------------------------------------ función pura
def test_aplicar_modificadores_suma_y_reemplaza_en_proporcion_sin_tocar_la_receta():
    chico, grande = {"cafe": 18, "leche": 150, "vasoc": 1}, {"cafe": 27, "leche": 250, "vasog": 1}
    avena = [{"modo": "reemplaza", "insumo_id": "avena", "cantidad": 1, "reemplaza_insumo_id": "leche"}]
    shot = [{"modo": "suma", "insumo_id": "cafe", "cantidad": 9, "reemplaza_insumo_id": None}]
    assert aplicar_modificadores(chico, avena) == {"cafe": 18, "vasoc": 1, "avena": 150}, "reemplaza la cantidad que lleva el chico"
    assert aplicar_modificadores(grande, avena) == {"cafe": 27, "vasog": 1, "avena": 250}, "y la que lleva el grande"
    assert aplicar_modificadores(aplicar_modificadores(grande, avena), shot)["cafe"] == 36
    assert aplicar_modificadores({"cafe": 18}, avena) == {"cafe": 18}, "si la receta no lleva el insumo reemplazado, no hace nada"
    media = [{"modo": "reemplaza", "insumo_id": "avena", "cantidad": Decimal("0.5"), "reemplaza_insumo_id": "leche"}]
    assert aplicar_modificadores(chico, media)["avena"] == 75, "la proporción permite «medio y medio»"
    assert chico == {"cafe": 18, "leche": 150, "vasoc": 1}, "la receta original no se modifica"


# ------------------------------------------------------------------ montaje
def _montar(inv, c, suc):  # noqa: F811
    s = uuid.uuid4().hex[:6]
    ids = {n: f"{n}-{s}" for n in ("cafe", "leche", "avena", "vasoc", "vasog")}
    for n, nombre, unidad in (("cafe", "Café", "g"), ("leche", "Leche", "ml"), ("avena", "Bebida de avena", "ml"), ("vasoc", "Vaso chico", "u"), ("vasog", "Vaso grande", "u")):
        c.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, %s, NULL)", (EMP, ids[n], nombre, unidad))
    inv.registrar_recepcion(actor(c, "u-bodega"), EMP, suc, proveedor(inv, c, rut_nuevo()), [
        {"insumo_id": ids["cafe"], "recibida": 2, "factor": 1000, "costo_unitario_clp": 24000},
        {"insumo_id": ids["leche"], "recibida": 12, "factor": 1000, "costo_unitario_clp": 1200},
        {"insumo_id": ids["avena"], "recibida": 6, "factor": 1000, "costo_unitario_clp": 2400},       # 6 L de bebida de avena a $2.400 el litro
        {"insumo_id": ids["vasoc"], "recibida": 100, "costo_unitario_clp": 50},
        {"insumo_id": ids["vasog"], "recibida": 100, "costo_unitario_clp": 80},
    ])
    for iid, cantidad in ((ids["cafe"], 2000), (ids["leche"], 12000), (ids["avena"], 6000), (ids["vasoc"], 100), (ids["vasog"], 100)):
        inv.trasladar(actor(c, "u-caja"), EMP, suc, iid, cantidad)
    producto = f"latte-{s}"
    ger = actor(c, "u-ger")
    inv.publicar_producto(ger, EMP, producto, "Latte", 2800, "barra", {ids["cafe"]: 18, ids["leche"]: 150, ids["vasoc"]: 1}, [suc])
    for vid, nombre, precio, orden in (("chico", "Chico", 2800, 1), ("grande", "Grande", 3600, 2)):
        c.execute("INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden) VALUES (%s, %s, %s, %s, %s, %s)", (EMP, producto, vid, nombre, precio, orden))
    inv.definir_receta_variante(ger, EMP, producto, "chico", {ids["cafe"]: 18, ids["leche"]: 150, ids["vasoc"]: 1})
    inv.definir_receta_variante(ger, EMP, producto, "grande", {ids["cafe"]: 27, ids["leche"]: 250, ids["vasog"]: 1})
    avena_id, shot_id = f"avena-{s}", f"shot-{s}"
    inv.definir_modificador(ger, EMP, avena_id, "Leche de avena", 500, productos=[producto],
                            receta=[{"modo": "reemplaza", "insumo_id": ids["avena"], "cantidad": 1, "reemplaza_insumo_id": ids["leche"]}])
    inv.definir_modificador(ger, EMP, shot_id, "Shot extra", 800, productos=[producto],
                            receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": 9}])
    return ids, producto, avena_id, shot_id


def _cobrar(inv, c, suc, items):  # noqa: F811
    caja = actor(c, "u-caja")
    cuenta = inv.abrir_cuenta(caja, EMP, suc, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta, items)
    inv.enviar_comanda(caja, EMP, cuenta)
    total = inv.ver_cuenta(caja, EMP, cuenta)["total_clp"]
    inv.registrar_pago(caja, EMP, cuenta, "efectivo", total, f"EF-{k()}")
    return cuenta, total


# ------------------------------------------------------------------ con base de datos
def test_los_extras_cobran_su_precio_y_descuentan_su_propio_inventario(inv, c, sucursal):  # noqa: F811
    ids, producto, avena, shot = _montar(inv, c, sucursal)
    # 1 grande con avena y shot extra  +  2 chicos solo con avena
    cuenta, total = _cobrar(inv, c, sucursal, [
        {"producto_id": producto, "variante_id": "grande", "modificadores": [avena, shot], "cantidad": 1},
        {"producto_id": producto, "variante_id": "chico", "modificadores": [avena], "cantidad": 2},
    ])
    assert total == (3600 + 500 + 800) + 2 * (2800 + 500) == 4900 + 6600 == 11500, "cada extra suma su precio por cada unidad"
    assert saldo(c, sucursal, ids["cafe"]) == Decimal(2000 - (27 + 9) - 2 * 18) == Decimal(1928), "el shot suma 9 g solo a la unidad que lo pidió"
    assert saldo(c, sucursal, ids["leche"]) == Decimal(12000), "con avena no se descuenta leche"
    assert saldo(c, sucursal, ids["avena"]) == Decimal(6000 - 250 - 2 * 150) == Decimal(5450), "la avena reemplaza lo que lleva cada tamaño: 250 ml el grande, 150 el chico"
    assert saldo(c, sucursal, ids["vasog"]) == 99 and saldo(c, sucursal, ids["vasoc"]) == 98
    costo_avena = c.execute("SELECT sum(-cantidad * costo_unitario_clp) FROM movimientos_kardex WHERE insumo_id = %s AND causa = 'venta'", (ids["avena"],)).fetchone()[0]
    assert costo_avena == Decimal(550) * Decimal("2.4"), "la avena sale al costo por mililitro de su lote ($2.400 por litro = $2,4 por ml)"
    precios = sorted(p for (p,) in c.execute("SELECT precio_unitario_clp FROM lineas_cuenta WHERE cuenta_id = %s", (cuenta,)).fetchall())
    assert precios == [3300, 4900], "el precio de la línea ya incluye los extras (tamaño + extras)"


def test_la_cocina_y_la_cuenta_leen_los_extras(inv, c, sucursal):  # noqa: F811
    _, producto, avena, shot = _montar(inv, c, sucursal)
    caja = actor(c, "u-caja")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "grande", "modificadores": [shot, avena], "cantidad": 1}])
    inv.enviar_comanda(caja, EMP, cuenta)
    assert "Latte · Grande + Leche de avena + Shot extra" in str(inv.pendientes_estacion(actor(c, "u-prod"), EMP, sucursal, "barra")), "el barista lee todo lo que se pidió"
    assert [u["producto"] for u in inv.detalle_cuenta(caja, EMP, cuenta)["unidades"]] == ["Latte · Grande + Leche de avena + Shot extra"]


def test_un_extra_solo_se_puede_pedir_donde_esta_habilitado_y_activo(inv, c, sucursal):  # noqa: F811
    ids, producto, avena, shot = _montar(inv, c, sucursal)
    caja, ger = actor(c, "u-caja"), actor(c, "u-ger")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    with pytest.raises(TransicionInvalida, match="extra no disponible"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "chico", "modificadores": ["no-existe"], "cantidad": 1}])
    inv.definir_modificador(ger, EMP, avena, "Leche de avena", 500, activo=False)
    with pytest.raises(TransicionInvalida, match="extra no disponible"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "chico", "modificadores": [avena], "cantidad": 1}])
    inv.definir_modificador(ger, EMP, shot, "Shot extra", 800, productos=[])      # ya no se ofrece en ningún producto
    with pytest.raises(TransicionInvalida, match="extra no disponible"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "chico", "modificadores": [shot], "cantidad": 1}])
    with pytest.raises(TransicionInvalida, match="lista de identificadores"):
        inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "chico", "modificadores": "shot", "cantidad": 1}])
    assert inv.ver_cuenta(caja, EMP, cuenta)["total_clp"] == 0, "lo rechazado no deja nada en la cuenta"


def test_repetir_un_extra_no_lo_cobra_dos_veces(inv, c, sucursal):  # noqa: F811
    _, producto, _, shot = _montar(inv, c, sucursal)
    _, total = _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "chico", "modificadores": [shot, shot], "cantidad": 1}])
    assert total == 2800 + 800


def test_el_extra_queda_congelado_en_la_linea_aunque_cambie_despues(inv, c, sucursal):  # noqa: F811
    ids, producto, avena, shot = _montar(inv, c, sucursal)
    caja, ger = actor(c, "u-caja"), actor(c, "u-ger")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "chico", "modificadores": [shot], "cantidad": 1}])
    # después de pedirlo: el shot sube de precio y de receta
    inv.definir_modificador(ger, EMP, shot, "Shot doble", 1500, receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": 18}])
    inv.enviar_comanda(caja, EMP, cuenta)
    total = inv.ver_cuenta(caja, EMP, cuenta)["total_clp"]
    inv.registrar_pago(caja, EMP, cuenta, "efectivo", total, f"EF-{k()}")
    assert total == 2800 + 800, "se cobra lo que se mostró al pedir, no el precio nuevo"
    assert saldo(c, sucursal, ids["cafe"]) == 2000 - (18 + 9), "y descuenta la receta que tenía (9 g), no la nueva (18 g)"
    assert "Shot extra" in str(inv.detalle_cuenta(caja, EMP, cuenta)["unidades"]), "y se lee con el nombre que tenía"
    _, total2 = _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "chico", "modificadores": [shot], "cantidad": 1}])
    assert total2 == 2800 + 1500 and saldo(c, sucursal, ids["cafe"]) == 2000 - 27 - (18 + 18), "lo pedido después usa el precio y la receta nuevos"


def test_definir_un_extra_valida_es_idempotente_y_exige_permiso(inv, c, sucursal):  # noqa: F811
    ids, producto, avena, shot = _montar(inv, c, sucursal)
    ger = actor(c, "u-ger")
    mismo = inv.definir_modificador(ger, EMP, shot, "Shot extra", 800, productos=[producto], receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": 9}])
    assert mismo == {"modificador_id": shot, "rev": 1, "receta_sin_cambio": True}, "la misma receta no crea otra revisión"
    nuevo = inv.definir_modificador(ger, EMP, shot, "Shot extra", 800, receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": 10}])
    assert nuevo["rev"] == 2 and nuevo["receta_sin_cambio"] is False
    solo_precio = inv.definir_modificador(ger, EMP, shot, "Shot extra", 900)
    assert solo_precio["rev"] == 2, "cambiar solo el precio no toca la receta (receta=None)"
    casos = [
        (dict(nombre="", precio=0), "identificador y un nombre"),
        (dict(nombre="x", precio=-1), "cero o más"),
        (dict(nombre="x", precio=True), "cero o más"),
        (dict(nombre="x", precio=0, receta=[{"modo": "multiplica", "insumo_id": ids["cafe"], "cantidad": 1}]), "«suma» o «reemplaza»"),
        (dict(nombre="x", precio=0, receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": 0}]), "mayor que cero"),
        (dict(nombre="x", precio=0, receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": "abc"}]), "cantidad inválida"),
        (dict(nombre="x", precio=0, receta=[{"modo": "reemplaza", "insumo_id": ids["avena"], "cantidad": 1}]), "exige reemplaza_insumo_id"),
        (dict(nombre="x", precio=0, receta=[{"modo": "suma", "insumo_id": ids["cafe"], "cantidad": 1, "reemplaza_insumo_id": ids["leche"]}]), "«suma» no lo lleva"),
        (dict(nombre="x", precio=0, receta=[{"modo": "suma", "insumo_id": "no-existe", "cantidad": 1}]), "no existe"),
        (dict(nombre="x", precio=0, productos=["no-existe"]), "no existe"),
        (dict(nombre="Shot extra", precio=800, receta=[]), "no puede vaciarse"),
    ]
    for kw, motivo in casos:
        with pytest.raises(TransicionInvalida, match=motivo):
            inv.definir_modificador(ger, EMP, kw.get("id", shot), kw["nombre"], kw["precio"], receta=kw.get("receta"), productos=kw.get("productos"))
    with pytest.raises(Denegado):
        inv.definir_modificador(actor(c, "u-caja"), EMP, shot, "Shot extra", 0)
    listado = {m["modificador_id"]: m for m in inv.listar_modificadores(ger, EMP)}
    assert listado[shot]["rev"] == 2 and listado[shot]["precio_extra_clp"] == 900 and listado[shot]["productos"] == [producto]
    assert listado[avena]["receta"] == [{"modo": "reemplaza", "insumo_id": ids["avena"], "cantidad": "1.000000", "reemplaza_insumo_id": ids["leche"]}]
    with pytest.raises(Denegado):
        inv.listar_modificadores(actor(c, "u-caja"), EMP)


def test_la_carta_de_la_caja_trae_los_extras_de_cada_producto(inv, c, sucursal):  # noqa: F811
    _, producto, avena, shot = _montar(inv, c, sucursal)
    carta = {p["producto_id"]: p for p in inv.carta(actor(c, "u-caja"), EMP, sucursal)}
    assert carta[producto]["modificadores"] == [{"modificador_id": avena, "nombre": "Leche de avena", "precio_extra_clp": 500},
                                                {"modificador_id": shot, "nombre": "Shot extra", "precio_extra_clp": 800}] or \
        sorted(m["nombre"] for m in carta[producto]["modificadores"]) == ["Leche de avena", "Shot extra"]
    inv.definir_modificador(actor(c, "u-ger"), EMP, shot, "Shot extra", 800, activo=False)
    assert [m["nombre"] for m in {p["producto_id"]: p for p in inv.carta(actor(c, "u-caja"), EMP, sucursal)}[producto]["modificadores"]] == ["Leche de avena"], \
        "un extra desactivado deja de ofrecerse"


def test_un_extra_sin_receta_solo_cobra(inv, c, sucursal):  # noqa: F811
    """«Sin azúcar» o «para llevar»: cuesta lo que cuesta y no descuenta nada."""
    ids, producto, _, _ = _montar(inv, c, sucursal)
    inv.definir_modificador(actor(c, "u-ger"), EMP, f"llevar-{producto}", "Para llevar", 200, productos=[producto])
    _, total = _cobrar(inv, c, sucursal, [{"producto_id": producto, "variante_id": "chico", "modificadores": [f"llevar-{producto}"], "cantidad": 1}])
    assert total == 3000 and saldo(c, sucursal, ids["cafe"]) == 2000 - 18


def test_dos_pagos_iguales_sin_referencia_se_registran_ambos(inv, c, sucursal):  # noqa: F811
    """Hallazgo del QA: dos pagos de $1.000 en efectivo sin referencia se tomaban por repetición y el segundo se descartaba en silencio."""
    ids, producto, _, _ = _montar(inv, c, sucursal)
    caja = actor(c, "u-caja")
    cuenta = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta, [{"producto_id": producto, "variante_id": "chico", "cantidad": 1}])
    inv.enviar_comanda(caja, EMP, cuenta)
    total = inv.ver_cuenta(caja, EMP, cuenta)["total_clp"]
    mitad = total // 2
    a = inv.registrar_pago(caja, EMP, cuenta, "efectivo", mitad, "", clave=f"k-{k()}")
    b = inv.registrar_pago(caja, EMP, cuenta, "efectivo", mitad, "", clave=f"k-{k()}")
    assert a["pago_id"] != b["pago_id"] and not b.get("repetido")
    assert inv.ver_cuenta(caja, EMP, cuenta)["pagado_clp"] == 2 * mitad
    # la misma petición reenviada (misma Idempotency-Key) sí devuelve el mismo pago, sin duplicar
    clave = f"k-{k()}"
    cuenta2 = inv.abrir_cuenta(caja, EMP, sucursal, "ordinaria", responsable="test")["cuenta_id"]
    inv.agregar_lineas(caja, EMP, cuenta2, [{"producto_id": producto, "variante_id": "chico", "cantidad": 1}])
    inv.enviar_comanda(caja, EMP, cuenta2)
    p1 = inv.registrar_pago(caja, EMP, cuenta2, "efectivo", mitad, "", clave=clave)
    p2 = inv.registrar_pago(caja, EMP, cuenta2, "efectivo", mitad, "", clave=clave)
    assert p1["pago_id"] == p2["pago_id"]
    assert inv.ver_cuenta(caja, EMP, cuenta2)["pagado_clp"] == mitad
