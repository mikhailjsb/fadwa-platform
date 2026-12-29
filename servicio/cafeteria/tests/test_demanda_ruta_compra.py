"""Demanda real 14d × BOM, dedupe carta/interludio, rubro, Maps y scheduler."""
from __future__ import annotations

import urllib.parse

import pytest

from servicio.cafeteria import scheduler_inteligencia as sch
from servicio.cafeteria.inteligencia_abastecimiento import (
    PISO_MINIMO_BASE_U, InteligenciaAbastecimiento,
)
from servicio.cafeteria.rutas_compra import (
    DIRECCION_FADWA_MAPS, MOTIVO_SIN_DIRECCION, asignar_parada_item,
    clasificar_rubro_compra, construir_ruta_compra, orden_vecino_mas_cercano,
    tiendas_para_rubro, url_google_maps_ruta,
)
from servicio.cafeteria.abastecimiento import Abastecimiento
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, proveedor, rut_nuevo, sucursal, url,
)
from servicio.cafeteria.tests.test_inteligencia_abastecimiento import (
    _insumo, _precio_compra, _producto_con_receta, _recibir,
)

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def test_clasificar_rubro_arabe_nunca_verduleria_ni_minimarket():
    assert clasificar_rubro_compra("Tahini 500 g") == "especialidad_arabe"
    assert clasificar_rubro_compra("Burma 16 u.") == "pasteleria_produccion"
    assert clasificar_rubro_compra("Aceitunas grilladas 600 g") == "especialidad_arabe"
    assert clasificar_rubro_compra("Halawa") == "especialidad_arabe"
    assert clasificar_rubro_compra("Menta fresca") == "frescos_vega"
    assert clasificar_rubro_compra("Leche entera") == "supermercado"
    assert clasificar_rubro_compra("Vasos PET") == "empaques_aseo"
    tiendas = tiendas_para_rubro("especialidad_arabe")
    nombres = " ".join(t["nombre"].casefold() for t in tiendas)
    assert "verduler" not in nombres
    assert "minimarket" not in nombres
    assert "justyn" not in nombres
    assert any("árabe" in t["nombre"].casefold() or "arabe" in t["nombre"].casefold() for t in tiendas)
    assert all(t["en_ruta"] is False for t in tiendas)
    assert all(t["lat"] is None and t["lon"] is None for t in tiendas)
    supers = tiendas_para_rubro("supermercado")
    assert len(supers) <= 4
    assert all(t["nombre"] in {"Cugat", "Tottus", "Lider", "Jumbo", "Santa Isabel", "Acuenta"} for t in supers)
    assert all(t["en_ruta"] and t["maps_query"] and "Chillán" in t["maps_query"] for t in supers)
    assert all(t["lat"] is None and t["lon"] is None for t in supers)


def test_google_maps_multistop_nearest_neighbor():
    paradas = [
        {"parada_id": "a", "nombre": "A", "lat": -36.620, "lon": -72.110, "items": []},
        {"parada_id": "b", "nombre": "B", "lat": -36.605, "lon": -72.100, "items": []},
        {"parada_id": "c", "nombre": "C", "lat": -36.615, "lon": -72.090, "items": []},
    ]
    orden = orden_vecino_mas_cercano(paradas)
    assert len(orden) == 3
    # URL solo con texto verificado (nunca lat/lon crudos)
    con_maps = [
        {
            "parada_id": "cugat", "nombre": "Cugat", "en_ruta": True,
            "maps_query": "Supermercado Cugat, Chillán, Chile", "items": [],
        },
        {
            "parada_id": "tottus", "nombre": "Tottus", "en_ruta": True,
            "maps_query": "Supermercado Tottus, Chillán, Chile", "items": [],
        },
        {
            "parada_id": "arabe", "nombre": "Proveedor Especialidad Árabe",
            "en_ruta": False, "maps_query": None, "lat": None, "lon": None, "items": [],
        },
    ]
    url = url_google_maps_ruta(con_maps)
    assert url.startswith("https://www.google.com/maps/dir/?")
    assert "Arturo+Prat+430" in url or "Arturo%20Prat%20430" in url
    assert "-36.612842" not in url
    assert "waypoints=" in url
    assert "travelmode=driving" in url
    assert "Proveedor" not in urllib.parse.unquote(url)
    assert "Especialidad" not in urllib.parse.unquote(url)
    # Máximo 8 waypoints
    muchas = [
        {
            "parada_id": f"p{i}", "nombre": f"P{i}", "en_ruta": True,
            "maps_query": f"Tienda {i}, Chillán, Chile", "items": [],
        }
        for i in range(12)
    ]
    url2 = url_google_maps_ruta(muchas)
    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(url2).query)
    wps = parsed.get("waypoints", [""])[0]
    assert wps.count("|") <= 7


def test_construir_ruta_agrupa_por_parada_arabe():
    items = [
        {
            "insumo_id": "tahini", "nombre": "Tahini", "cantidad_sugerida": 2, "unidad": "u",
            "rubro_compra": "especialidad_arabe", "mejor_proveedor": None,
            "costo_reposicion_estimado_clp": 5000,
        },
        {
            "insumo_id": "aceitunas", "nombre": "Aceitunas grilladas", "cantidad_sugerida": 4, "unidad": "u",
            "rubro_compra": "especialidad_arabe", "mejor_proveedor": None,
            "costo_reposicion_estimado_clp": 8000,
        },
        {
            "insumo_id": "leche", "nombre": "Leche", "cantidad_sugerida": 10, "unidad": "u",
            "rubro_compra": "supermercado", "mejor_proveedor": None,
            "costo_reposicion_estimado_clp": 12000,
        },
    ]
    ruta = construir_ruta_compra(items)
    assert ruta["total_paradas"] == 2
    assert ruta["paradas_en_ruta"] == 1
    assert ruta["paradas_fuera_ruta"] == 1
    assert ruta["google_maps_url"]
    assert "Arturo+Prat+430" in ruta["google_maps_url"] or "Arturo%20Prat%20430" in ruta["google_maps_url"]
    assert "-36." not in ruta["google_maps_url"]
    nombres = [p["nombre"] for p in ruta["paradas"]]
    assert any("Árabe" in n or "Arabe" in n for n in nombres)
    assert any(n in {"Cugat", "Tottus", "Lider", "Jumbo", "Santa Isabel", "Acuenta"} for n in nombres)
    arabe = next(p for p in ruta["paradas"] if "Árabe" in p["nombre"] or "Arabe" in p["nombre"])
    assert len(arabe["items"]) == 2
    assert arabe["en_ruta"] is False
    assert arabe["lat"] is None and arabe["lon"] is None
    assert arabe["distancia_m"] is None
    assert arabe["motivo_sin_ruta"] == MOTIVO_SIN_DIRECCION
    decoded = urllib.parse.unquote(ruta["google_maps_url"])
    assert "Especialidad Árabe" not in decoded and "Especialidad Arabe" not in decoded
    assert "Supermercado" in decoded or "Cugat" in decoded or "Tottus" in decoded


def test_ruta_maps_origen_fadwa_y_sin_coords_fabricadas(c, sucursal):  # noqa: F811
    """T-85: origin/dest = Arturo Prat 430; placeholder árabe fuera de waypoints;
    proveedor con dirección real sí entra en waypoints."""
    ger = actor(c, "u-ger")
    adm = actor(c, "u-admin")
    a = Abastecimiento(c)
    _insumo(c, "tahini-t85", "Tahini", "u")
    _insumo(c, "leche-t85", "Leche entera", "u")
    _producto_con_receta(c, sucursal, "Hummus T85", [("tahini-t85", 1)])
    _producto_con_receta(c, sucursal, "Latte T85", [("leche-t85", 1)])

    # Proveedor registrado CON dirección real → entra en ruta
    pid = a.registrar_proveedor(adm, EMP, rut_nuevo(), "Lácteos Sur Chillán")["proveedor_id"]
    c.execute(
        "UPDATE proveedores SET direccion = %s WHERE empresa_id = %s AND id = %s",
        ("Isabel Riquelme 520", EMP, pid),
    )
    _precio_compra(c, "leche-t85", pid, 1200)

    ia = InteligenciaAbastecimiento(c)
    lista = ia.lista_compra_consolidada(ger, EMP, sucursal, dias_cobertura=7)
    ruta = lista["ruta_compra"]
    url_maps = lista.get("google_maps_url") or ruta.get("google_maps_url")
    assert url_maps
    assert "Arturo+Prat+430" in url_maps or "Arturo%20Prat%20430" in url_maps
    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(url_maps).query)
    assert DIRECCION_FADWA_MAPS in parsed.get("origin", [])
    assert DIRECCION_FADWA_MAPS in parsed.get("destination", [])
    assert "-36.612842" not in url_maps
    assert "-72.097311" not in url_maps

    arabe = next(
        (p for p in ruta["paradas"] if "Árabe" in p["nombre"] or "Arabe" in p["nombre"]),
        None,
    )
    assert arabe is not None
    assert arabe["en_ruta"] is False
    assert arabe["lat"] is None
    assert arabe["lon"] is None
    assert arabe["distancia_m"] is None
    assert arabe["motivo_sin_ruta"] == MOTIVO_SIN_DIRECCION
    wps = urllib.parse.unquote(parsed.get("waypoints", [""])[0])
    assert "Especialidad Árabe" not in wps
    assert "Especialidad Arabe" not in wps
    assert "Isabel Riquelme 520" in wps
    assert "Chillán" in wps

    # Parada del proveedor registrado con dirección
    prov = next(p for p in ruta["paradas"] if p.get("es_proveedor_registrado"))
    assert prov["en_ruta"] is True
    assert "Isabel Riquelme 520" in (prov.get("maps_query") or "")
    assert prov["lat"] is None and prov["lon"] is None


def test_asignar_parada_proveedor_sin_direccion_fuera_de_ruta():
    parada = asignar_parada_item({
        "nombre": "Leche",
        "rubro_compra": "supermercado",
        "mejor_proveedor": {"proveedor_id": "PRV-1", "proveedor": "Sin Dir", "direccion": None},
    })
    assert parada["en_ruta"] is False
    assert parada["lat"] is None and parada["lon"] is None
    assert parada["maps_query"] is None
    assert parada["motivo_sin_ruta"] == MOTIVO_SIN_DIRECCION


def test_dedupe_carta_interludio_no_infla_cantidad(c, sucursal):  # noqa: F811
    _insumo(c, "aceitunas-g", "Aceitunas grilladas 600 g", "u")
    pid1 = _producto_con_receta(c, sucursal, "Aceitunas Grilladas", [("aceitunas-g", 1)])
    pid2 = _producto_con_receta(c, sucursal, "Aceitunas grilladas", [("aceitunas-g", 1)])
    # Simular interludio: mismo nombre normalizado, otro id
    assert pid1 != pid2
    ia = InteligenciaAbastecimiento(c)
    ctx = [
        {"producto_id": pid1, "nombre": "Aceitunas Grilladas", "version": 1, "unidades_vendidas_30d": 0},
        {"producto_id": pid2, "nombre": "Aceitunas grilladas", "version": 1, "unidades_vendidas_30d": 0},
    ]
    dedup = ia._deduplicar_productos_contexto(ctx)
    assert len(dedup) == 1
    panel = ia.panel_compra(actor(c, "u-ger"), EMP, sucursal, dias_cobertura=7, productos_contexto=ctx)
    item = next(x for x in panel["items"] if x["insumo_id"] == "aceitunas-g")
    assert item["cantidad_sugerida"] <= PISO_MINIMO_BASE_U
    assert item["origen_calculo"] == "minimo_base"
    nombres = [d["producto"] for d in item["desbloquea"]]
    assert len(nombres) == len({n.casefold() for n in nombres})  # sin Burma, Burma
    assert item["cantidad_sugerida"] != 56


def test_demanda_ventas_reales_14d_bom_cobertura(c, sucursal):  # noqa: F811
    _insumo(c, "leche-r", "Leche", "ml")
    _recibir(c, sucursal, [("leche-r", 1400, 1)])  # 1400 ml
    pid = _producto_con_receta(c, sucursal, "Latte leche", [("leche-r", 200)])
    # 28 u en 14 d → 2/día → consumo 400 ml/día → cobertura 3.5 d → pedir 1400
    ia = InteligenciaAbastecimiento(c)
    ia._dias_ventana_ventas = 14
    panel = ia.panel_compra(
        actor(c, "u-ger"), EMP, sucursal, dias_cobertura=7,
        productos_contexto=[{
            "producto_id": pid, "nombre": "Latte leche", "version": 1,
            "unidades_vendidas_30d": 28,
        }],
    )
    item = next(x for x in panel["items"] if x["insumo_id"] == "leche-r")
    assert item["origen_calculo"] == "ventas_reales_14d"
    assert item["consumo_diario_real"] == pytest.approx(400.0, rel=0.05)
    assert item["dias_cobertura"] == pytest.approx(3.5, rel=0.1)
    assert item["cantidad_sugerida"] == pytest.approx(1400, rel=0.05)
    assert item["urgencia"] in ("critico", "reponer")


def test_lista_compra_incluye_ruta_y_maps(c, sucursal):  # noqa: F811
    ger = actor(c, "u-ger")
    _insumo(c, "tahini-x", "Tahini", "u")
    _insumo(c, "menta-x", "Menta fresca", "u")
    _producto_con_receta(c, sucursal, "Hummus", [("tahini-x", 1)])
    _producto_con_receta(c, sucursal, "Té menta", [("menta-x", 1)])
    ia = InteligenciaAbastecimiento(c)
    lista = ia.lista_compra_consolidada(ger, EMP, sucursal, dias_cobertura=7)
    assert lista.get("ruta_compra")
    assert lista["ruta_compra"]["paradas"]
    assert lista.get("google_maps_url")  # menta → Mercado Municipal en ruta
    tahini = next(x for x in lista["items"] if x["insumo_id"] == "tahini-x")
    assert tahini["rubro_compra"] == "especialidad_arabe"
    assert "verduler" not in (tahini.get("parada") or {}).get("nombre", "").casefold()
    assert (tahini.get("parada") or {}).get("en_ruta") is False
    assert tahini.get("cantidad_compra_texto")
    assert "2 g" not in str(tahini.get("cantidad_compra_texto"))
    menta = next(x for x in lista["items"] if x["insumo_id"] == "menta-x")
    assert (menta.get("parada") or {}).get("en_ruta") is True
    url_maps = lista["google_maps_url"]
    assert "Arturo+Prat+430" in url_maps or "Arturo%20Prat%20430" in url_maps
    assert "Mercado" in urllib.parse.unquote(url_maps)


def test_scheduler_advisory_lock_y_persistencia(c, sucursal):  # noqa: F811
    # Tabla de sync (migración 0174 o create defensivo)
    c.execute(
        "CREATE TABLE IF NOT EXISTS inteligencia_sync_auto ("
        "empresa_id TEXT NOT NULL, id TEXT NOT NULL, "
        "iniciada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(), "
        "terminada_en TIMESTAMPTZ, estado TEXT NOT NULL DEFAULT 'en_curso', "
        "disparada_por TEXT NOT NULL DEFAULT 'scheduler', "
        "resumen JSONB NOT NULL DEFAULT '{}'::jsonb, "
        "PRIMARY KEY (empresa_id, id))"
    )
    assert sch.intentar_candado(c) is True
    # Segundo intento en la misma conexión: PostgreSQL advisory locks son reentrantes
    # por sesión, así que probamos soltar y el flujo completo.
    sch.soltar_candado(c)
    r = sch.ejecutar_ciclo(c, EMP, forzar=True, disparada_por="test")
    assert r is not None
    assert r.get("omitido") is not True
    assert r["estado"] in ("ok", "parcial")
    assert r.get("ultima_sincronizacion_auto")
    u = sch.ultima_sincronizacion(c, EMP)
    assert u and u["estado"] in ("ok", "parcial")
    resumen = sch.resumen_para_api(c, EMP)
    assert "ultima_sincronizacion_auto" in resumen
    # Corrida fresca omite
    omit = sch.ejecutar_ciclo(c, EMP, forzar=False)
    assert omit and omit.get("omitido") is True
    # Bajo pytest el scheduler está apagado
    assert sch.activo_desde_entorno() is False
