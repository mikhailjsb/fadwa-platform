"""Radar Comercial Fase 1: migración 0154, historial de precios, emparejamientos y cruce con costos/POS."""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.radar_comercial import RadarComercial, _parsear_csv_carta
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)

pytestmark = [pytest.mark.postgres,
              pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _carta_fadwa(c, suc, *, nombre="Latte", precio=3200, costo_leche=2):
    """Producto en carta con receta y un precio de compra para costear."""
    pid = f"P-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, %s)", (EMP, pid, nombre))
    c.execute(
        "INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
        "VALUES (%s, %s, 1, %s, 'barra', 'u-admin')",
        (EMP, pid, precio),
    )
    c.execute(
        "INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) VALUES (%s, %s, 1, 'leche', %s)",
        (EMP, pid, Decimal(costo_leche * 100)),  # ml
    )
    c.execute(
        "INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia) "
        "VALUES (%s, 'leche', %s, 'cotizacion', %s)",
        (EMP, Decimal("1.5"), f"ref-{pid}"),
    )
    c.execute(
        "INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible) VALUES (%s, %s, %s, 1, true)",
        (EMP, suc, pid),
    )
    return pid


def _fuente_aprobada(mi, admin, ger, *, nombre="Café Rival"):
    comp = mi.registrar_competidor(admin, EMP, f"{nombre} {uuid.uuid4().hex[:4]}", "cafeteria", "Chillán",
                                   url_publica="https://rival.example/carta", clave=k())
    fuente = mi.registrar_fuente(
        admin, EMP, comp["competidor_id"], f"https://rival-{uuid.uuid4().hex[:6]}.example/carta",
        "manual", "Admin", "licencia prueba", uso_comercial=True,
        vigencia_hasta=date.today() + timedelta(days=365), clave=k(),
    )
    mi.aprobar_fuente(ger, EMP, fuente["fuente_id"], "revisión de prueba del radar")
    return comp["competidor_id"], fuente["fuente_id"]


def test_migracion_0154_crea_tablas_radar(c, sucursal):  # noqa: F811
    for tabla in (
        "mi_catalogo_canonico", "mi_sinonimos", "mi_emparejamientos",
        "mi_precios_observados", "mi_competidor_perfil", "mi_alertas_comerciales",
        "mi_vigilancia_corridas",
    ):
        assert c.execute("SELECT to_regclass(%s)", (f"public.{tabla}",)).fetchone()[0] == tabla


def test_historial_inmune_a_precio_repetido(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    cid, fid = _fuente_aprobada(mi, admin, ger)
    items1 = [{"referencia_externa": "a", "texto": "Latte grande · $3500 CLP", "fecha_publicacion": "2026-12-01T12:00:00+00:00"}]
    r1 = mi.ejecutar_recoleccion(admin, EMP, fid, items=items1)
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=r1["recoleccion_id"],
        observacion_id=r1["observaciones"][0], producto_nombre="Latte", precio_clp=3500,
        tipo_precio="regular", confianza=0.8, variante_tamano="grande",
    )
    # cambio y vuelta al precio anterior: tres filas (historia completa)
    items2 = [{"referencia_externa": "b", "texto": "Latte grande · $3900 CLP", "fecha_publicacion": "2026-12-02T12:00:00+00:00"}]
    r2 = mi.ejecutar_recoleccion(admin, EMP, fid, items=items2)
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=r2["recoleccion_id"],
        observacion_id=r2["observaciones"][0], producto_nombre="Latte", precio_clp=3900,
        tipo_precio="regular", confianza=0.8, variante_tamano="grande",
    )
    items3 = [{"referencia_externa": "c", "texto": "Latte grande · $3500 CLP otra vez", "fecha_publicacion": "2026-12-03T12:00:00+00:00"}]
    r3 = mi.ejecutar_recoleccion(admin, EMP, fid, items=items3)
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=r3["recoleccion_id"],
        observacion_id=r3["observaciones"][0], producto_nombre="Latte", precio_clp=3500,
        tipo_precio="regular", confianza=0.8, variante_tamano="grande",
    )
    precios = [p[0] for p in c.execute(
        "SELECT precio_clp FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s ORDER BY observado_en, id",
        (EMP, cid),
    ).fetchall()]
    assert precios == [3500, 3900, 3500], "repetir un precio no borra la historia"
    hist = radar.historial_competidor(admin, EMP, cid)
    assert len(hist["serie"]) == 3


def test_emparejamientos_sugeridos_y_confirmacion(c, sucursal):  # noqa: F811
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    _carta_fadwa(c, sucursal, nombre="Capuccino")
    lista = radar.listar_emparejamientos(admin, EMP)
    pares = [
        e for e in lista["emparejamientos"]
        if e["catalogo"] == "Capuccino" and e["estado"] in ("sugerido", "confirmado")
    ]
    assert pares, "debe emparejar Capuccino ↔ Capuccino de la carta"
    # Coincidencia exacta puede auto-confirmarse; si sigue sugerido, se confirma a mano.
    if pares[0]["estado"] == "sugerido":
        conf = radar.confirmar_emparejamiento(ger, EMP, pares[0]["emparejamiento_id"], aprobar=True, motivo="match exacto")
    else:
        conf = radar.confirmar_emparejamiento(ger, EMP, pares[0]["emparejamiento_id"], aprobar=True, motivo="idempotente")
    assert conf["estado"] == "confirmado"


def test_paridad_y_oportunidades_con_costo_y_pos(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    # Flat white: evita contaminar la mediana con precios «Latte» de otras pruebas del módulo.
    pid = _carta_fadwa(c, sucursal, nombre="Flat white", precio=4000)
    cuenta = f"CU-{uuid.uuid4().hex[:6]}"
    c.execute(
        "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, abierta_por, liquidada_en) "
        "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', 4000, 4000, 'u-caja', now())",
        (EMP, sucursal, cuenta),
    )
    lid = f"L-{uuid.uuid4().hex[:6]}"
    c.execute(
        "INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, "
        "precio_unitario_clp, cantidad, creado_por) VALUES (%s, %s, %s, %s, %s, 1, 4000, 3, 'u-caja')",
        (EMP, lid, sucursal, cuenta, pid),
    )
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="Mercado Flat")
    rec = mi.ejecutar_recoleccion(admin, EMP, fid, items=[
        {"referencia_externa": "1", "texto": "Flat white · $3200", "fecha_publicacion": "2026-12-20T10:00:00+00:00"},
    ])
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"],
        observacion_id=rec["observaciones"][0], producto_nombre="Flat white", precio_clp=3200,
        tipo_precio="regular", confianza=0.9,
    )
    emp = radar.listar_emparejamientos(admin, EMP)
    match = [e for e in emp["emparejamientos"] if e["producto_id"] == pid and e["catalogo"] == "Flat white"]
    assert match
    radar.confirmar_emparejamiento(ger, EMP, match[0]["emparejamiento_id"], aprobar=True)

    par = radar.paridad(admin, EMP, sucursal)
    fila = next(f for f in par["filas"] if f["producto_id"] == pid)
    assert fila["mediana_mercado_clp"] == 3200
    assert fila["precio_fadwa_clp"] == 4000
    assert fila["unidades_vendidas"] == 3
    assert fila["diferencia_vs_mercado_pct"] > 0
    assert any(x["competidor_id"] == cid and x["precio_clp"] == 3200 for x in fila["competidores"])

    opp = radar.oportunidades(admin, EMP, sucursal)
    o = next(f for f in opp["filas"] if f["producto_id"] == pid)
    assert o["costo_receta_clp"] is not None and o["rango_sugerido_clp"]["desde"] >= o["costo_receta_clp"]
    assert o["modifica_precios"] is False

    res = radar.resumen(admin, EMP, sucursal)
    assert res["kpis"]["productos_con_paridad"] >= 1
    assert res["modifica_precios"] is False


def test_csv_carta_competidora(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="CSV Cafe")
    csv_txt = "producto,precio,tamaño,tipo\nLatte,3500,grande,regular\nTorta de chocolate,4500,,regular\n"
    r = radar.cargar_csv_carta(mi, admin, EMP, fid, csv_txt)
    assert r["filas_csv"] == 2 and r["precios_observados"] == 2
    hist = radar.historial_competidor(admin, EMP, cid)
    nombres = {p["producto"] for p in hist["serie"]}
    assert "Latte" in nombres and ("Torta" in nombres or any("Torta" in (p["nombre_original"] or "") for p in hist["serie"]))


def test_colector_ida_y_vuelta_de_precio_actualiza_paridad(c, sucursal):  # noqa: F811
    """3.500 → 3.900 → 3.500 pasando por el colector: la paridad vuelve al último precio leído."""
    from servicio.cafeteria.colector_mercado import sincronizar_fuente_oficial

    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    pid = _carta_fadwa(c, sucursal, nombre="Mocaccino radar", precio=4000)
    comp = mi.registrar_competidor(admin, EMP, f"Web Ida {uuid.uuid4().hex[:4]}", "cafeteria", "Chillán", clave=k())
    fuente = mi.registrar_fuente(
        admin, EMP, comp["competidor_id"], f"https://ida-{uuid.uuid4().hex[:6]}.example/carta",
        "web_publica", "Admin", "carta pública", uso_comercial=True,
        vigencia_hasta=date.today() + timedelta(days=90), cuota_diaria_items=400, clave=k(),
    )
    mi.aprobar_fuente(ger, EMP, fuente["fuente_id"], "fuente de prueba del colector")
    paginas = {
        3500: "<ul><li>Mocaccino $3.500</li></ul>",
        3900: "<ul><li>Mocaccino $3.900</li></ul>",
    }
    for precio in (3500, 3900, 3500):
        html = paginas[precio]
        sincronizar_fuente_oficial(mi, admin, EMP, fuente["fuente_id"], fetcher=lambda u, b, h=html: (200, h))
    precios = [p[0] for p in c.execute(
        "SELECT precio_clp FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s ORDER BY observado_en, id",
        (EMP, comp["competidor_id"]),
    ).fetchall()]
    assert precios == [3500, 3900, 3500]
    emp = radar.listar_emparejamientos(admin, EMP)
    match = [
        e for e in emp["emparejamientos"]
        if e["producto_id"] == pid and e["estado"] in ("sugerido", "confirmado")
        and e["catalogo"] in ("Mocaccino", "Mocaccino radar")
    ]
    assert match, "debe emparejar Mocaccino con la carta"
    # Confirmar de nuevo no debe chocar con el auto-emparejamiento ya confirmado.
    radar.confirmar_emparejamiento(ger, EMP, match[0]["emparejamiento_id"], aprobar=True)
    par = radar.paridad(admin, EMP, sucursal)
    fila = next(f for f in par["filas"] if f["producto_id"] == pid)
    vigente = next(x for x in fila["competidores"] if x["competidor_id"] == comp["competidor_id"])
    assert vigente["precio_clp"] == 3500
    assert fila["mediana_mercado_clp"] == 3500


def test_csv_repetido_y_vuelta_de_precio(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="CSV Vuelta")
    for cuerpo in (
        "producto,precio,tamaño,tipo\nCortado,3500,grande,regular\n",
        "producto,precio,tamaño,tipo\nCortado,3900,grande,regular\n",
        "producto,precio,tamaño,tipo\nCortado,3500,grande,regular\n",
    ):
        r = radar.cargar_csv_carta(mi, admin, EMP, fid, cuerpo)
        assert r["precios_observados"] == 1
    precios = [p[0] for p in c.execute(
        "SELECT precio_clp FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s ORDER BY observado_en, id",
        (EMP, cid),
    ).fetchall()]
    assert precios == [3500, 3900, 3500]


def test_latte_no_se_sugiere_como_te(c, sucursal):  # noqa: F811
    radar = RadarComercial(c)
    admin = actor(c, "u-admin")
    _carta_fadwa(c, sucursal, nombre="Latte")
    lista = radar.listar_emparejamientos(admin, EMP)
    malos = [e for e in lista["emparejamientos"] if e["producto"] == "Latte" and e["catalogo"] == "Té / infusión"]
    assert malos == [], "«te» no debe coincidir como subcadena de «latte»"
    buenos = [e for e in lista["emparejamientos"] if e["producto"] == "Latte" and e["catalogo"] == "Latte"]
    assert buenos


def test_matriz_no_cruza_te_envasado_ni_sandwich_generico(c, sucursal):  # noqa: F811
    """Cajas Para Llevar ≠ taza de té; Sándwich avocado ≠ Sándwich pizza."""
    from servicio.cafeteria.radar_comercial import _cruce_comparable

    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")

    existente = c.execute(
        "SELECT id FROM carta_categorias WHERE empresa_id = %s AND title = %s",
        (EMP, "Para Llevar"),
    ).fetchone()
    if existente:
        cat_para_llevar = existente[0]
    else:
        cat_para_llevar = f"CAT-{uuid.uuid4().hex[:6]}"
        c.execute(
            "INSERT INTO carta_categorias (empresa_id, id, title, position) VALUES (%s, %s, %s, 90)",
            (EMP, cat_para_llevar, "Para Llevar"),
        )

    cajas = []
    for nom, precio in (
        ("Caja Té Dogus de Cereza", 4250),
        ("Caja Akbar Té Verde", 6000),
        ("Caja de Té akbar de Limón y Lima", 6000),
    ):
        pid = _carta_fadwa(c, sucursal, nombre=nom, precio=precio)
        c.execute(
            "UPDATE productos_venta SET categoria_comercial_id = %s WHERE empresa_id = %s AND id = %s",
            (cat_para_llevar, EMP, pid),
        )
        cajas.append(pid)

    pid_avo = _carta_fadwa(c, sucursal, nombre="Sándwich avocado", precio=3500)
    pid_cap = _carta_fadwa(c, sucursal, nombre="Capuccino", precio=3200)
    pid_emp = _carta_fadwa(c, sucursal, nombre="Empanada árabe", precio=2200)
    pid_cafe = _carta_fadwa(c, sucursal, nombre="Café en grano 250g", precio=8900)

    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="Rival Matriz")
    for texto, nombre, precio in (
        ("Té · $2490", "Té", 2490),
        ("Té / infusión · $2700", "Té / infusión", 2700),
        ("Sándwich pizza · $4500", "Sándwich pizza", 4500),
        ("Sándwich avocado · $3800", "Sándwich avocado", 3800),
        ("Cappuccino · $3100", "Cappuccino", 3100),
        ("Empanada árabe · $2100", "Empanada árabe", 2100),
        ("Café en grano 250g · $8700", "Café en grano 250g", 8700),
    ):
        rec = mi.ejecutar_recoleccion(admin, EMP, fid, items=[
            {"referencia_externa": f"{nombre}-{precio}", "texto": texto,
             "fecha_publicacion": "2026-12-20T10:00:00+00:00"},
        ])
        radar.registrar_precio_observado(
            EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"],
            observacion_id=rec["observaciones"][0], producto_nombre=nombre, precio_clp=precio,
            tipo_precio="regular", confianza=0.9,
            categoria="Otras bebidas" if "Té" in nombre or "infusión" in nombre else "",
        )

    # Defensa en profundidad: el helper de cruce ya debe rechazar los pares sucios.
    for caja in ("Caja Té Dogus de Cereza", "Caja Akbar Té Verde", "Caja de Té akbar de Limón y Lima"):
        assert not _cruce_comparable(caja, "Té", categoria_a="Para Llevar")
        assert not _cruce_comparable(caja, "Té / infusión", categoria_a="Para Llevar")
    assert not _cruce_comparable("Sándwich avocado", "Sándwich pizza")

    par = radar.paridad(admin, EMP, sucursal)
    por_id = {f["producto_id"]: f for f in par["filas"]}

    for pid in cajas:
        fila = por_id[pid]
        assert fila["mediana_mercado_clp"] is None, (
            f"{fila['producto']} no debe cruzar con tazas de té ({fila.get('competidores')})"
        )
        assert fila.get("diferencia_vs_mercado_pct") is None

    fila_avo = por_id[pid_avo]
    assert all(x["precio_clp"] != 4500 for x in fila_avo["competidores"])
    if fila_avo["mediana_mercado_clp"] is not None:
        assert fila_avo["mediana_mercado_clp"] == 3800

    assert por_id[pid_cap]["mediana_mercado_clp"] == 3100
    assert por_id[pid_emp]["mediana_mercado_clp"] == 2100
    assert por_id[pid_cafe]["mediana_mercado_clp"] == 8700

    malos_emp = [
        e for e in radar.listar_emparejamientos(admin, EMP)["emparejamientos"]
        if e["producto_id"] == pid_avo and e["catalogo"] in ("Sándwich", "Sándwich pizza")
        and e["estado"] in ("sugerido", "confirmado")
    ]
    assert malos_emp == [], "Sándwich avocado no debe emparejarse al genérico ni a pizza"


def test_parsear_csv_exige_producto_y_precio():
    with pytest.raises(TransicionInvalida):
        _parsear_csv_carta("foo,bar\n1,2")
    items = _parsear_csv_carta("producto;precio\nAmericano;2500")
    assert items[0]["producto_canonico"] == "Americano" and items[0]["precio_clp"] == 2500


def test_alerta_de_margen_cuando_sube_el_costo_de_un_insumo(c, sucursal):  # noqa: F811
    from datetime import datetime, timezone
    from servicio.cafeteria.alerta_margen import AlertaMargen
    ins = f"ins-{uuid.uuid4().hex[:6]}"
    c.execute("INSERT INTO insumos VALUES (%s, %s, 'Café grano prueba', 'g', NULL)", (EMP, ins))
    pid = f"P-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, 'Espresso alerta')", (EMP, pid))
    c.execute("INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) VALUES (%s, %s, 1, 2380, 'barra', 'u-admin')", (EMP, pid))
    c.execute("INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) VALUES (%s, %s, 1, %s, 100)", (EMP, pid, ins))
    c.execute("INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible) VALUES (%s, %s, %s, 1, true)", (EMP, sucursal, pid))
    hace_60 = datetime.now(timezone.utc) - timedelta(days=60)
    c.execute("INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia, vigente_desde) VALUES (%s, %s, 5, 'factura', 'f1', %s)", (EMP, ins, hace_60))
    ger, am = actor(c, "u-ger"), AlertaMargen(c)
    assert not [a for a in am.alertas_de_costo(ger, EMP, sucursal)["alertas"] if a["producto_id"] == pid]       # sin cambio de costo: nada
    c.execute("INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia) VALUES (%s, %s, 8, 'factura', 'f2')", (EMP, ins))
    r = am.alertas_de_costo(ger, EMP, sucursal)
    (a,) = [x for x in r["alertas"] if x["producto_id"] == pid]
    assert (a["costo_antes_clp"], a["costo_ahora_clp"]) == (500, 800) and a["caida_pp"] > 10
    assert a["insumos"][0]["variacion_pct"] == 60.0
    assert a["precio_sugerido_clp"] > 2380 and a["margen_antes_pct"] > a["margen_ahora_pct"]
    assert r["modifica_precios"] is False
    # insumo sin precio anterior a la ventana: no se inventa una base
    nuevo = f"ins-{uuid.uuid4().hex[:6]}"
    c.execute("INSERT INTO insumos VALUES (%s, %s, 'Nuevo', 'g', NULL)", (EMP, nuevo))
    c.execute("INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia) VALUES (%s, %s, 9, 'factura', 'f3')", (EMP, nuevo))
    assert nuevo not in str(am.alertas_de_costo(ger, EMP, sucursal))


def test_la_sincronizacion_del_catalogo_se_salta_si_nada_cambio_y_se_repite_si_cambia(c, sucursal):  # noqa: F811
    """#356: la huella (carta, catálogo, emparejamientos) evita repetir la sincronización; un producto nuevo la invalida."""
    radar = RadarComercial(c)
    radar.asegurar_catalogo_base(EMP)
    consultas = []
    real = c.execute
    class Espia:
        def __init__(self, conn): self._c = conn
        def execute(self, *a, **k): consultas.append(1); return self._c.execute(*a, **k)
        def __getattr__(self, x): return getattr(self._c, x)
    r2 = RadarComercial(Espia(c))
    assert r2.asegurar_catalogo_base(EMP) == 0 and len(consultas) <= 2          # una consulta de huella, sin recorrer la carta
    _carta_fadwa(c, sucursal, nombre=f"Producto nuevo {uuid.uuid4().hex[:5]}")
    consultas.clear()
    r2.asegurar_catalogo_base(EMP)
    assert len(consultas) > 5                                                   # la carta cambió: se sincroniza de verdad
