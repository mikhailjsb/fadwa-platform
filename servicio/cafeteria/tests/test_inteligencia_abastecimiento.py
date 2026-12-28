"""Stock, recetas (preparados), producto directo, lista-compra y tope de borradores."""
from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from fastapi import HTTPException

from servicio.cafeteria.abastecimiento import Abastecimiento
from servicio.cafeteria.donde_comprar import (
    DondeComprar, construir_consulta_tiendas_chillan, limpiar_cache_osm, parsear_tiendas_overpass,
)
from servicio.cafeteria.inteligencia_abastecimiento import (
    MAX_BORRADORES_RADAR_DIA, InteligenciaAbastecimiento,
)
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


def _insumo(c, iid, nombre, unidad="u", *, costo_ref=None):
    c.execute(
        "INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        (EMP, iid, nombre, unidad, costo_ref),
    )


def _producto_con_receta(c, suc, nombre, receta, *, precio=3500):
    """receta: lista de (insumo_id, cantidad). Vacía = sin receta."""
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


def test_producto_directo_sin_stock_es_sin_conteo(c, sucursal):  # noqa: F811
    _insumo(c, "botella-agua", "Agua embotellada", "u")
    pid = _producto_con_receta(c, sucursal, "Agua 500 ml", [("botella-agua", 1)])
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Agua 500 ml",
        unidades_30d=30, dias_cobertura=14,
    )
    assert ev["tipo"] == "directo"
    assert ev["origen_evaluacion"] == "receta"
    assert ev["estado"] == "sin_conteo"
    assert ev["porciones_disponibles"] == 0
    assert ev["tiene_alerta"] is True
    assert "Sin conteo inicial" in ev["etiqueta"]
    assert any(x["insumo_id"] == "botella-agua" for x in ev["compra_sugerida"])


def test_producto_directo_para_llevar_sin_receta_homonimo(c, sucursal):  # noqa: F811
    """Para Llevar / envasado: sin receta_lineas → insumo homónimo."""
    nombre = "Caja Té Dogus de Cereza"
    _insumo(c, "te-dogus-cereza", nombre, "u")
    pid = _producto_con_receta(c, sucursal, nombre, [])  # sin receta
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre=nombre,
        unidades_30d=10, dias_cobertura=14,
    )
    assert ev["origen_evaluacion"] == "producto_directo"
    assert ev["tipo"] == "directo"
    assert ev["estado"] == "sin_conteo"
    assert "Sin receta" not in ev["etiqueta"]
    assert "Sin conteo inicial" in ev["etiqueta"]
    assert ev["compra_sugerida"]
    assert ev["compra_sugerida"][0]["insumo_id"] == "te-dogus-cereza"


def test_agotado_con_historial_real(c, sucursal):  # noqa: F811
    _insumo(c, "jugo-n", "Jugo naranja", "u")
    _recibir(c, sucursal, [("jugo-n", 2, 500)])
    fila = c.execute(
        "SELECT ubicacion_id, COALESCE(sum(cantidad),0) FROM movimientos_kardex "
        "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s "
        "GROUP BY ubicacion_id ORDER BY 2 DESC LIMIT 1",
        (EMP, sucursal, "jugo-n"),
    ).fetchone()
    assert fila and Decimal(fila[1]) > 0
    ubic, saldo = fila[0], Decimal(fila[1])
    c.execute(
        "INSERT INTO movimientos_kardex "
        "(empresa_id, sucursal_id, insumo_id, cantidad, causa, actor, ubicacion_id, sin_lote) "
        "VALUES (%s, %s, %s, %s, 'merma', 'u-bodega', %s, true)",
        (EMP, sucursal, "jugo-n", -saldo, ubic or "BODEGA"),
    )
    pid = _producto_con_receta(c, sucursal, "Jugo vaso", [("jugo-n", 1)])
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Jugo vaso",
        unidades_30d=20, dias_cobertura=14,
    )
    assert ev["estado"] == "agotado"
    assert "Agotado" in ev["etiqueta"]
    assert "Sin conteo" not in ev["etiqueta"]


def test_quiebre_sin_ventas_usa_minimo_base(c, sucursal):  # noqa: F811
    _insumo(c, "jarabe", "Jarabe vainilla", "ml")
    pid = _producto_con_receta(c, sucursal, "Latte vainilla", [("jarabe", 20)])
    ia = InteligenciaAbastecimiento(c)
    ev = ia.evaluar_producto(
        EMP, sucursal, producto_id=pid, version=1, nombre="Latte vainilla",
        unidades_30d=0, dias_cobertura=14,
    )
    assert ev["estado"] == "sin_conteo"
    assert ev["base_demanda"] == "minimo_base"
    assert ev["origen_calculo"] == "minimo_base"
    assert ev["porciones_objetivo"] == 2  # cold start 1–2, nunca 14×BOM
    assert ev["compra_sugerida"][0]["cantidad_sugerida"] == 40  # 2 × 20 ml
    assert ev["compra_sugerida"][0]["base_calculo"] == "minimo_base"
    assert ev["compra_sugerida"][0]["cantidad_sugerida"] < 56


def test_preparado_con_receta_falta_un_insumo(c, sucursal):  # noqa: F811
    _insumo(c, "leche-avena", "Leche de avena", "ml")
    _insumo(c, "espresso", "Espresso", "ml")
    _recibir(c, sucursal, [("espresso", 2000, 1)])  # suficiente
    # leche de avena: 0 → cuello; sin historial → sin_conteo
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
    assert ev["estado"] == "sin_conteo"
    assert ev["porciones_disponibles"] == 0
    assert "Leche de avena" in ev["insumos_faltantes"]
    compra_leche = [x for x in ev["compra_sugerida"] if x["insumo_id"] == "leche-avena"]
    assert compra_leche, "debe sugerir comprar el insumo faltante"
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
    _precio_compra(c, "azucar", p_barato, 14)

    ia = InteligenciaAbastecimiento(c)
    rank = ia.ranking_proveedores(EMP, "azucar")
    assert len(rank["comparativa"]) == 3
    assert rank["comparativa"][0]["proveedor_id"] == p_barato
    assert rank["mejor_precio_unitario_clp"] == 14.0
    assert rank["mejor_proveedor"]["proveedor"] == "Proveedor Barato"
    assert rank["ahorro_pct_vs_promedio"] > 0
    assert rank["ahorro_vs_segundo_clp"] == 6.0  # 20 - 14
    assert "Mejor precio" in (rank["etiqueta_mejor"] or "")


def test_ranking_incluye_cotizacion_y_referencia_interna(c, sucursal):  # noqa: F811
    a = Abastecimiento(c)
    adm = actor(c, "u-admin")
    from datetime import date
    _insumo(c, "miel-r", "Miel", "g", costo_ref=12)
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Cotiza Bien")["proveedor_id"]
    c.execute(
        "INSERT INTO cotizaciones_proveedor "
        "(empresa_id, id, proveedor_id, insumo_id, precio_clp, contenido, fecha, actor) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'u-admin')",
        (EMP, f"COT-{uuid.uuid4().hex[:8]}", p1, "miel-r", Decimal(1000), Decimal(100), date.today()),
    )
    ia = InteligenciaAbastecimiento(c)
    rank = ia.ranking_proveedores(EMP, "miel-r")
    assert rank["mejor_proveedor"]["proveedor_id"] == p1
    assert rank["mejor_precio_unitario_clp"] == 10.0  # 1000/100
    assert rank["comparativa"][0]["fuente_precio"] == "cotizaciones_proveedor"

    _insumo(c, "solo-ref", "Solo referencia", "u", costo_ref=99)
    rank2 = ia.ranking_proveedores(EMP, "solo-ref")
    assert rank2["mejor_proveedor"] is None
    assert rank2["referencia_interna"]["precio_unitario_clp"] == 99.0
    assert "no es un proveedor" in (rank2["referencia_interna"]["nota"] or "").casefold()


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
    assert item["donde_comprar"]["tiene_proveedor_interno"] is True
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


def test_lista_compra_consolidada_agrupa_sin_proveedor(c, sucursal):  # noqa: F811
    a = Abastecimiento(c)
    adm, ger = actor(c, "u-admin"), actor(c, "u-ger")
    _insumo(c, "con-prov", "Con proveedor", "u")
    _insumo(c, "sin-prov", "Sin proveedor", "u")
    pid1 = _producto_con_receta(c, sucursal, "Prod A", [("con-prov", 1)])
    pid2 = _producto_con_receta(c, sucursal, "Prod B", [("sin-prov", 1)])
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Prov Uno")["proveedor_id"]
    _precio_compra(c, "con-prov", p1, 500)

    ia = InteligenciaAbastecimiento(c)
    lista = ia.lista_compra_consolidada(ger, EMP, sucursal, dias_cobertura=14)
    assert lista["resumen"]["insumos_a_comprar"] >= 2
    assert lista["resumen"]["con_proveedor"] >= 1
    assert lista["resumen"]["sin_proveedor"] >= 1
    assert any(g["sin_proveedor_registrado"] for g in lista["grupos"])
    assert any(not g["sin_proveedor_registrado"] for g in lista["grupos"])
    item_sin = next(x for x in lista["items"] if x["insumo_id"] == "sin-prov")
    assert item_sin["estado_stock"] == "sin_conteo"
    assert item_sin["donde_comprar"]["nivel2_canales_externos"]
    assert any(
        x.get("fuente") == "busqueda_comercial"
        for x in item_sin["donde_comprar"]["nivel2_canales_externos"]
    )
    # ids de productos en desbloquea
    assert {pid1, pid2} <= {
        d["producto_id"] for it in lista["items"] for d in it["desbloquea"]
    }


def test_donde_comprar_osm_mock(c, sucursal):  # noqa: F811
    limpiar_cache_osm()
    _insumo(c, "pan-m", "Pan molde", "u")
    ger = actor(c, "u-ger")
    payload = {
        "elements": [
            {
                "type": "node", "id": 1, "lat": -36.6129, "lon": -72.0974,
                "tags": {"name": "Jumbo Chillán", "shop": "supermarket", "addr:street": "Libertad"},
            },
            {
                "type": "node", "id": 2, "lat": -36.6135, "lon": -72.0980,
                "tags": {"name": "Mayorista Centro", "shop": "wholesale"},
            },
        ]
    }
    assert "supermarket" in construir_consulta_tiendas_chillan()
    hallados = parsear_tiendas_overpass(payload)
    assert len(hallados) == 2
    assert hallados[0]["nombre"] == "Jumbo Chillán"

    def fetcher(_consulta: str):
        return 200, __import__("json").dumps(payload).encode("utf-8")

    dc = DondeComprar(c)
    r = dc.buscar(
        ger, EMP, sucursal, q="Pan molde", incluir_osm=True, fetcher=fetcher,
    )
    assert r["insumo_id"] == "pan-m"
    assert r["tiene_proveedor_interno"] is False
    assert any(t["nombre"] == "Jumbo Chillán" for t in r["tiendas_chillan_osm"])
    assert any(x["nombre"] == "Mercado Libre Chile" for x in r["nivel2_canales_externos"])
    assert r["nivel3_accion"]["puede_registrar_proveedor"] is True


def test_tope_borradores_radar_409(c, sucursal, monkeypatch):  # noqa: F811
    a = Abastecimiento(c)
    adm = actor(c, "u-admin")
    _insumo(c, "tope-i", "Insumo tope", "u")
    _producto_con_receta(c, sucursal, "Prod tope", [("tope-i", 1)])
    p1 = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Prov Tope")["proveedor_id"]
    _precio_compra(c, "tope-i", p1, 100)

    # Tope bajo para el test
    monkeypatch.setattr(
        "servicio.cafeteria.inteligencia_abastecimiento.MAX_BORRADORES_RADAR_DIA", 2,
    )
    ia = InteligenciaAbastecimiento(c)
    for i in range(2):
        r = ia.preparar_orden_compra(
            adm, EMP, sucursal,
            proveedor_id=p1,
            lineas=[{"insumo_id": "tope-i", "cantidad": 1, "precio_unitario_clp": 100}],
            clave=k(),
        )
        assert r["estado"] == "borrador"

    with pytest.raises(HTTPException) as ei:
        ia.preparar_orden_compra(
            adm, EMP, sucursal,
            proveedor_id=p1,
            lineas=[{"insumo_id": "tope-i", "cantidad": 1, "precio_unitario_clp": 100}],
            clave=k(),
        )
    assert ei.value.status_code == 409
    assert "máximo" in str(ei.value.detail).casefold() or "2" in str(ei.value.detail)


def test_lista_compras_incluye_sin_conteo_requerido(c, sucursal):  # noqa: F811
    from servicio.cafeteria.lista_compras import ListaCompras
    _insumo(c, "req-sin", "Requerido sin historial", "u")
    _producto_con_receta(c, sucursal, "Prod req", [("req-sin", 1)])
    ger = actor(c, "u-ger")
    lc = ListaCompras(c)
    foto = lc.calcular(ger, EMP, sucursal)
    fila = next((l for l in foto["lineas"] if l["insumo_id"] == "req-sin"), None)
    assert fila is not None, "insumo requerido en quiebre no debe excluirse por falta de movimientos"
    assert fila["estado"] == "sin_conteo"
    assert fila["etiqueta_estado"] == "Sin conteo inicial"
