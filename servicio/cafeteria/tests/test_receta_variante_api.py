"""Recetas por tamaño: por la API y por el importador de inventario, que es como Fadwa carga sus recetas reales."""
from __future__ import annotations

import uuid

import psycopg
import pytest

from servicio.cafeteria.importar_inventario import InventarioIn, RecetaIn, LineaIn, importar_inventario
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, a, actor, c, k, sucursal, url,
)
from servicio.cafeteria.tests.test_api_cortes_kardex import EMP as EMP_HTTP, clientes  # noqa: F401
from servicio.cafeteria.ubicaciones import Inventario

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


@pytest.fixture
def inv(c):  # noqa: F811
    return Inventario(c)


def test_el_importador_carga_la_receta_de_un_tamano_y_es_idempotente(inv, c, sucursal):  # noqa: F811
    s = uuid.uuid4().hex[:6]
    nombre = f"Latte imp {s}"
    for iid, n, u in ((f"ins-cafe-{s}", f"Café imp {s}", "g"), (f"ins-leche-{s}", f"Leche imp {s}", "ml")):
        c.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, %s, NULL)", (EMP, iid, n, u))
    inv.publicar_producto(actor(c, "u-ger"), EMP, f"p-{s}", nombre, 2800, "barra", {f"ins-cafe-{s}": 18}, [sucursal])
    c.execute("INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden) VALUES (%s, %s, 'grande', 'Grande', 3600, 1)", (EMP, f"p-{s}"))
    datos = InventarioIn(recetas=[RecetaIn(producto=nombre, variante="grande", lineas=[LineaIn(insumo=f"Café imp {s}", cantidad=27), LineaIn(insumo=f"Leche imp {s}", cantidad=250)])])
    ger = actor(c, "u-ger")
    informe = importar_inventario(inv, ger, c, EMP, sucursal, datos)
    assert informe["recetas"]["creadas"] == 1 and informe["recetas"]["rechazadas"] == []
    assert inv.receta_de_variante(ger, EMP, f"p-{s}", "grande") == {"rev": 1, "receta": {f"ins-cafe-{s}": "27.000000", f"ins-leche-{s}": "250.000000"}}
    assert importar_inventario(inv, ger, c, EMP, sucursal, datos)["recetas"]["sin_cambio"] == 1, "importar dos veces lo mismo no crea otra revisión"
    sin_tamano = InventarioIn(recetas=[RecetaIn(producto=nombre, variante="Gigante", lineas=[LineaIn(insumo=f"Café imp {s}", cantidad=40)])])
    rechazo = importar_inventario(inv, ger, c, EMP, sucursal, sin_tamano)["recetas"]["rechazadas"]
    assert rechazo and "no tiene un tamaño llamado «Gigante»" in rechazo[0]["motivo"]
    base = c.execute("SELECT count(*) FROM receta_lineas WHERE producto_id = %s", (f"p-{s}",)).fetchone()[0]
    assert base == 1, "la receta de un tamaño no toca la receta base del producto"


def test_las_rutas_de_la_receta_por_tamano(clientes):  # noqa: F811
    with psycopg.connect(clientes["url"], autocommit=True) as c2:
        c2.execute("INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden) VALUES (%s, 'cafe', 'doble', 'Doble', 5000, 1) ON CONFLICT DO NOTHING", (EMP_HTTP,))
    ruta = "/cafeteria/productos/cafe/variantes/doble/receta"
    ger, caja = clientes["gerente"], clientes["cajera-a"]
    assert ger.get(ruta).json() == {"rev": None, "receta": {}}, "sin receta propia usa la base del producto"
    r = ger.put(ruta, json={"receta": {"cafe": 36}})
    assert r.status_code == 200 and r.json()["rev"] == 1 and r.json()["sin_cambio"] is False, r.text
    assert ger.put(ruta, json={"receta": {"cafe": 36}}).json()["sin_cambio"] is True
    assert ger.put(ruta, json={"receta": {"cafe": 40}}).json()["rev"] == 2
    assert ger.get(ruta).json() == {"rev": 2, "receta": {"cafe": "40.000000"}}
    assert caja.put(ruta, json={"receta": {"cafe": 99}}).status_code == 403, "solo quien publica productos define recetas"
    assert caja.get(ruta).status_code == 403, "la receta es estructura de costos de la empresa: quien cobra no necesita leerla"
    assert ger.put(ruta, json={"receta": {"cafe": 0}}).status_code == 409, "cantidad cero: regla de negocio, no formato"
    assert ger.put(ruta, json={"otra": 1}).status_code == 422 and ger.put(ruta, json={"receta": [1]}).status_code == 422
    assert ger.put("/cafeteria/productos/cafe/variantes/no-existe/receta", json={"receta": {"cafe": 5}}).status_code == 404
    assert ger.get(ruta).json()["rev"] == 2, "lo rechazado no cambia la receta"


def test_las_rutas_de_extras(clientes):  # noqa: F811
    ger, caja = clientes["gerente"], clientes["cajera-a"]
    cuerpo = {"nombre": "Shot extra", "precio_extra_clp": 800, "productos": ["cafe"], "receta": [{"modo": "suma", "insumo_id": "cafe", "cantidad": 9}]}
    r = ger.put("/cafeteria/modificadores/shot-api", json=cuerpo)
    assert r.status_code == 200 and r.json()["rev"] == 1, r.text
    lista = {m["modificador_id"]: m for m in ger.get("/cafeteria/modificadores").json()}
    assert lista["shot-api"]["precio_extra_clp"] == 800 and lista["shot-api"]["productos"] == ["cafe"]
    assert caja.put("/cafeteria/modificadores/shot-api", json=cuerpo).status_code == 403
    assert caja.get("/cafeteria/modificadores").status_code == 403
    assert ger.put("/cafeteria/modificadores/x", json={"nombre": "x"}).status_code == 422, "falta el precio"
    assert ger.put("/cafeteria/modificadores/x", json={**cuerpo, "otra": 1}).status_code == 422
    assert ger.put("/cafeteria/modificadores/x", json={**cuerpo, "receta": [1]}).status_code == 422
    assert ger.put("/cafeteria/modificadores/x", json={**cuerpo, "activo": "si"}).status_code == 422
    assert ger.put("/cafeteria/modificadores/x", json={**cuerpo, "precio_extra_clp": -5}).status_code == 409, "regla de negocio"
