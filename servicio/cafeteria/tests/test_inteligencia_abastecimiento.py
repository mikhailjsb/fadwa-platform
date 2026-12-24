"""Stock, recetas (preparados) y ranking de mejor proveedor para Inteligencia Comercial."""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from servicio.cafeteria.abastecimiento import Abastecimiento
from servicio.cafeteria.inteligencia_abastecimiento import InteligenciaAbastecimiento
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, proveedor, rut_nuevo, sucursal, url,
)


def _recibir(c, suc, lineas):
    """Recepción directa (sin orden): crea ubicaciones y kardex válidos."""
    a = Abastecimiento(c)
    adm, bod = actor(c, "u-admin"), actor(c, "u-bodega")
    prv = proveedor(a, c, rut_nuevo())
    payload = [
        {"insumo_id": iid, "recibida": cant, "costo_unitario_clp": costo}
        for iid, cant, costo in lineas
    ]
    a.registrar_recepcion(bod, EMP, suc, prv, payload)
    return prv

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def _insumo(c, iid, nombre, unidad="u"):
    c.execute(
        "INSERT INTO insumos (empresa_id, id, nombre, unidad) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        (EMP, iid, nombre, unidad),
    )


def _producto_con_receta(c, suc, nombre, receta, *, precio=3500):
    """receta: lista de (insumo_id, cantidad)."""
    pid = f"P-{uuid.uuid4().hex[:8]}"
    c.execute(
        "INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, %s)",
        (EMP, pid, nombre),
    )
    c.execute(
        "INSERT INTO producto_versiones "
        "(empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
        "VALUES (%s, %s, 1, %s, 'barra', 'u-admin')",
        (EMP, pid, precio),
    )
    for ins, cant in receta:
        c.execute(
            "INSERT INTO receta_lineas "
            "(empresa_id, producto_id, version, insumo_id, cantidad) "
            "VALUES (%s, %s, 1, %s, %s)",
            (EMP, pid, ins, Decimal(cant)),
        )
    c.execute(
        "INSERT INTO carta_sucursal "
        "(empresa_id, sucursal_id, producto_id, version, disponible) "
        "VALUES (%s, %s, %s, 1, true)",
        (EMP, suc, pid),
    )
    return pid


def _precio_compra(c, insumo, proveedor_id, costo, *, origen="recepcion"):
    c.execute(
        "INSERT INTO precios_compra "
        "(empresa_id, insumo_id, proveedor_id, costo_unitario_clp, origen, referencia) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (EMP, insumo, proveedor_id, Decimal(costo), origen, f"ref-{uuid.uuid4().hex[:6]}"),
    )


def test_producto_directo_sin_stock(c, sucursal):  # noqa: F811
    _insumo(c, "botella-agua", "Agua embotellada", "u")
    pid = _producto_con_receta(c, sucursal, "Agua 500 ml", [("botella-agua", 1)])
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Agua 500 ml",
        unidades_30d=30, dias_cobertura=14,
    )
    assert ev["tipo"] == "directo"
    assert ev["estado"] == "sin_stock"
    assert ev["porciones_disponibles"] == 0
    assert ev["tiene_alerta"] is True
    assert "Sin stock" in ev["etiqueta"]
    assert any(x["insumo_id"] == "botella-agua" for x in ev["compra_sugerida"])


def test_quiebre_sin_ventas_usa_piso_operativo(c, sucursal):  # noqa: F811
    _insumo(c, "jarabe", "Jarabe vainilla", "ml")
    pid = _producto_con_receta(c, sucursal, "Latte vainilla", [("jarabe", 20)])
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Latte vainilla",
        unidades_30d=0, dias_cobertura=14,
    )
    assert ev["estado"] == "sin_stock"
    assert ev["base_demanda"] == "piso_operativo"
    assert ev["porciones_objetivo"] == 14
    assert ev["compra_sugerida"][0]["cantidad_sugerida"] == 280  # 14 × 20 ml
    assert ev["compra_sugerida"][0]["base_calculo"] == "piso_operativo"


def test_preparado_con_receta_falta_un_insumo(c, sucursal):  # noqa: F811
    _insumo(c, "leche-avena", "Leche de avena", "ml")
    _insumo(c, "espresso", "Espresso", "ml")
    _recibir(c, sucursal, [("espresso", 2000, 1)])  # suficiente
    # leche de avena: 0 → cuello de botella
    pid = _producto_con_receta(
        c, sucursal, "Latte avena",
        [("leche-avena", 200), ("espresso", 30)],
    )
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Latte avena",
        unidades_30d=60, dias_cobertura=14,
    )
    assert ev["tipo"] == "preparado"
    assert ev["estado"] == "sin_stock"
    assert ev["porciones_disponibles"] == 0
    assert "Leche de avena" in ev["insumos_faltantes"]
    assert "falta Leche de avena" in ev["etiqueta"] or "faltan" in ev["etiqueta"]
    compra_leche = [x for x in ev["compra_sugerida"] if x["insumo_id"] == "leche-avena"]
    assert compra_leche, "debe sugerir comprar el insumo faltante"
    # 60 u / 30 d = 2/día × 14 d = 28 porciones × 200 ml = 5600 ml
    assert compra_leche[0]["cantidad_sugerida"] >= 5600


def test_preparado_stock_ok_con_porciones(c, sucursal):  # noqa: F811
    _insumo(c, "leche", "Leche", "ml")
    _insumo(c, "cafe-g", "Café molido", "g")
    _recibir(c, sucursal, [("leche", 10000, 1), ("cafe-g", 500, 2)])
    pid = _producto_con_receta(
        c, sucursal, "Cappuccino",
        [("leche", 150), ("cafe-g", 10)],
    )
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Cappuccino",
        unidades_30d=30, dias_cobertura=14,
    )
    assert ev["tipo"] == "preparado"
    assert ev["estado"] == "ok"
    assert ev["porciones_disponibles"] == 50  # min(10000/150, 500/10) = min(66, 50)
    assert "Stock OK" in ev["etiqueta"]
    assert "50 porciones" in ev["etiqueta"]


def test_ranking_mejor_proveedor_multiples_precios(c, sucursal):  # noqa: F811
    a = Abastecimiento(c)
    adm = actor(c, "u-admin")
    _insumo(c, "azucar", "Azúcar", "g")
    p_barato = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Proveedor Barato")["proveedor_id"]
    p_caro = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Proveedor Caro")["proveedor_id"]
    p_medio = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Proveedor Medio")["proveedor_id"]
    _precio_compra(c, "azucar", p_caro, 25)
    _precio_compra(c, "azucar", p_medio, 20)
    _precio_compra(c, "azucar", p_barato, 15)
    # Precio viejo más caro del barato: el ranking usa el último por proveedor.
    _precio_compra(c, "azucar", p_barato, 14)

    ia = InteligenciaAbastecimiento(c)
    rank = ia.ranking_proveedores(EMP, "azucar")
    assert len(rank["comparativa"]) == 3
    assert rank["comparativa"][0]["proveedor_id"] == p_barato
    assert rank["mejor_precio_unitario_clp"] == 14.0
    assert rank["mejor_proveedor"]["proveedor"] == "Proveedor Barato"
    assert rank["ahorro_pct_vs_promedio"] > 0
    assert "Mejor precio" in (rank["etiqueta_mejor"] or "")
    assert all("proveedor" in x and "precio_unitario_clp" in x for x in rank["comparativa"])


def test_panel_compra_y_preparar_orden_borrador(c, sucursal):  # noqa: F811
    a = Abastecimiento(c)
    adm, ger = actor(c, "u-admin"), actor(c, "u-ger")
    _insumo(c, "avena-l", "Leche de avena", "ml")
    _insumo(c, "shot", "Espresso", "ml")
    _recibir(c, sucursal, [("shot", 100, 1)])
    pid = _producto_con_receta(
        c, sucursal, "Flat white avena",
        [("avena-l", 180), ("shot", 40)],
    )
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Lácteos Sur")["proveedor_id"]
    p2 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Insumos Norte")["proveedor_id"]
    _precio_compra(c, "avena-l", p1, 2.5)
    _precio_compra(c, "avena-l", p2, 3.2)

    ia = InteligenciaAbastecimiento(c)
    panel = ia.panel_compra(
        ger, EMP, sucursal, dias_cobertura=14,
        productos_contexto=[{
            "producto_id": pid, "nombre": "Flat white avena", "version": 1,
            "unidades_vendidas_30d": 90,
        }],
    )
    assert panel["resumen"]["productos_en_alerta"] >= 1
    assert panel["resumen"]["insumos_a_comprar"] >= 1
    item = next(x for x in panel["items"] if x["insumo_id"] == "avena-l")
    assert item["mejor_proveedor"]["proveedor_id"] == p1
    assert item["puede_preparar_orden"] is True
    assert len(item["comparativa"]) == 2
    assert item["barra_precios"]
    assert any(d["producto_id"] == pid for d in item["desbloquea"])

    r = ia.preparar_orden_compra(
        adm, EMP, sucursal,
        proveedor_id=p1,
        lineas=[{
            "insumo_id": "avena-l",
            "cantidad": item["cantidad_sugerida"],
            "precio_unitario_clp": item["mejor_precio_unitario_clp"],
        }],
        clave=k(),
    )
    assert r["estado"] == "borrador"
    assert r["orden_id"]
    assert "Bodega" in r["redirigir"] or "bodega" in r["redirigir"]
    estado = c.execute(
        "SELECT estado, origen FROM ordenes_compra WHERE empresa_id = %s AND id = %s",
        (EMP, r["orden_id"]),
    ).fetchone()
    assert estado == ("borrador", "sugerida")

    # Gerencia (ve inteligencia + aprueba) también deja borrador, sin emitir sola.
    r2 = ia.preparar_orden_compra(
        ger, EMP, sucursal,
        proveedor_id=p1,
        lineas=[{
            "insumo_id": "avena-l",
            "cantidad": 100,
            "precio_unitario_clp": item["mejor_precio_unitario_clp"],
        }],
        clave=k(),
    )
    assert r2["estado"] == "borrador"
    assert r2["orden_id"] != r["orden_id"]
