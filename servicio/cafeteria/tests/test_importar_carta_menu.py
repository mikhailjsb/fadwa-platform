"""Importación idempotente del snapshot real de carta (137 ítems, variantes, categorías comerciales)."""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio.cafeteria.importar_carta_menu import (
    SNAPSHOT_DEFAULT,
    importar_carta_menu,
    leer_snapshot,
)
from servicio.migracion import aplicar_migraciones

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-CARTA-MENU"
SUC = "CENTRO"
SNAPSHOT = SNAPSHOT_DEFAULT


def _url(nombre: str) -> str:
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture
def db_carta():
    nombre = f"fadwa_carta_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    url = _url(nombre)
    aplicar_migraciones(url)
    with psycopg.connect(url, autocommit=True) as c:
        c.execute("INSERT INTO empresas (id, rut, razon_social) VALUES (%s, '76000039-9', 'Carta') ON CONFLICT DO NOTHING", (EMP,))
        c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería') ON CONFLICT DO NOTHING", (EMP,))
        c.execute(
            "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) "
            "VALUES (%s, %s, 'CAFETERIA', 'Local', true)",
            (EMP, SUC),
        )
    try:
        yield url
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_snapshot_fechado_esta_versionado_en_el_repo():
    assert SNAPSHOT.is_file()
    datos = leer_snapshot(SNAPSHOT)
    assert len(datos["categories"]) == 14
    items = [i for c in datos["categories"] for i in c["items"] if i.get("active", True)]
    assert len(items) == 229  # 137 carta + 92 interludio
    carta = [c for c in datos["categories"] if c.get("menu") == "carta"]
    interludio = [c for c in datos["categories"] if c.get("menu") == "interludio"]
    assert len(carta) == 7 and len(interludio) == 7
    assert sum(1 for c in carta for i in c["items"] if i.get("active", True)) == 137
    assert sum(1 for c in interludio for i in c["items"] if i.get("active", True)) == 92
    con_var = [i for i in items if i.get("variants")]
    assert len(con_var) == 19
    assert sum(len(i["variants"]) for i in con_var) == 24


@pytest.mark.rf("RF-010")
def test_importacion_idempotente_carta_e_interludio(db_carta):
    with psycopg.connect(db_carta) as c:
        informe1 = importar_carta_menu(c, EMP, SUC, ruta_snapshot=SNAPSHOT, publicar=False)
        c.commit()
    assert informe1.categorias == 14
    assert informe1.items_activos == 229
    assert informe1.items_con_variantes == 19
    assert informe1.filas_variante == 24
    assert informe1.publicado is False
    assert len(informe1.uuids_frios_con_variantes) == 2
    assert informe1.creados["categorias"] == 14
    assert informe1.creados["productos"] == 235  # 143 carta (incl. inactivos) + 92 interludio
    assert informe1.creados["variantes"] == 24

    with psycopg.connect(db_carta) as c:
        cats = c.execute("SELECT count(*) FROM carta_categorias WHERE empresa_id = %s", (EMP,)).fetchone()[0]
        prods = c.execute("SELECT count(*) FROM productos_venta WHERE empresa_id = %s", (EMP,)).fetchone()[0]
        activos = c.execute(
            "SELECT count(*) FROM productos_venta WHERE empresa_id = %s AND activo", (EMP,)
        ).fetchone()[0]
        en_carta = c.execute(
            "SELECT count(*) FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s", (EMP, SUC),
        ).fetchone()[0]
        inter = c.execute(
            "SELECT count(*) FROM carta_categorias WHERE empresa_id = %s AND menu = 'interludio'", (EMP,)
        ).fetchone()[0]
        vars_ = c.execute(
            "SELECT count(*) FROM producto_variantes WHERE empresa_id = %s AND activo", (EMP,)
        ).fetchone()[0]
        pubs = c.execute("SELECT count(*) FROM catalogo_revisiones WHERE empresa_id = %s", (EMP,)).fetchone()[0]
        assert (cats, prods, activos, en_carta, inter, vars_, pubs) == (14, 235, 229, 229, 7, 24, 0)
        assert c.execute(
            "SELECT precio_clp FROM producto_versiones WHERE empresa_id = %s AND producto_id = 'salado-2' "
            "ORDER BY version DESC LIMIT 1", (EMP,),
        ).fetchone()[0] == 3500
        assert c.execute(
            "SELECT 1 FROM productos_venta WHERE empresa_id = %s AND id = %s AND activo",
            (EMP, "5793e5ce-4767-4086-b4c3-fe82bf87622e"),
        ).fetchone()
        assert c.execute(
            "SELECT activo FROM productos_venta WHERE empresa_id = %s AND id = 'salado-3'", (EMP,),
        ).fetchone()[0] is False
        assert c.execute(
            "SELECT 1 FROM carta_sucursal WHERE empresa_id = %s AND producto_id = 'salado-3'", (EMP,),
        ).fetchone() is None

        informe2 = importar_carta_menu(c, EMP, SUC, ruta_snapshot=SNAPSHOT, publicar=False)
        c.commit()
        cats2 = c.execute("SELECT count(*) FROM carta_categorias WHERE empresa_id = %s", (EMP,)).fetchone()[0]
        prods2 = c.execute("SELECT count(*) FROM productos_venta WHERE empresa_id = %s", (EMP,)).fetchone()[0]
        vars2 = c.execute(
            "SELECT count(*) FROM producto_variantes WHERE empresa_id = %s AND activo", (EMP,)
        ).fetchone()[0]
        assert (cats2, prods2, vars2) == (14, 235, 24)
        assert informe2.creados == {"categorias": 0, "productos": 0, "variantes": 0}
        assert informe2.sin_cambio["categorias"] == 14
        assert informe2.sin_cambio["productos"] == 235
        assert informe2.sin_cambio["variantes"] == 24
        assert informe2.cotejo["delta_vs_as_is"] == 91
        assert informe2.cotejo["delta_vs_adenda"] == 99


def test_importador_rechaza_autopublicar(db_carta):
    with psycopg.connect(db_carta) as c:
        with pytest.raises(ValueError, match="publicar"):
            importar_carta_menu(c, EMP, SUC, publicar=True)


def _chips_por_menu(filas: list[dict]) -> dict[str, list[str]]:
    """Misma regla que frontend/lib/carrito.categoriasCarta({menu}): un chip por categoria_id dentro del menú."""
    por_menu: dict[str, dict[str, str]] = {}
    for p in filas:
        if not p.get("disponible", True):
            continue
        menu = p.get("menu") or "carta"
        cid = p.get("categoria_id") or f"estacion:{p.get('estacion') or 'otros'}"
        titulo = p.get("categoria") or "Otros"
        por_menu.setdefault(menu, {})
        por_menu[menu].setdefault(cid, titulo)
    return {m: list(cats.values()) for m, cats in por_menu.items()}


@pytest.mark.rf("RF-010")
def test_salado_y_frios_homonimos_entre_menus_unicos_dentro_de_cada_uno(db_carta):
    """Contrato POS: Carta e Interludio comparten títulos (Salado, Fríos) con ids distintos;
    los chips de /caja deben filtrar por menú para no mostrar dos «Salado»."""
    with psycopg.connect(db_carta) as c:
        importar_carta_menu(c, EMP, SUC, ruta_snapshot=SNAPSHOT, publicar=False)
        c.commit()
        homonimos = c.execute(
            "SELECT title, array_agg(id ORDER BY menu), array_agg(menu ORDER BY menu) "
            "FROM carta_categorias WHERE empresa_id = %s "
            "GROUP BY title HAVING count(*) > 1 ORDER BY title",
            (EMP,),
        ).fetchall()
        assert [(r[0], list(r[1]), list(r[2])) for r in homonimos] == [
            ("Fríos", ["frios", "interludio-frios"], ["carta", "interludio"]),
            ("Salado", ["salado", "interludio-salado"], ["carta", "interludio"]),
        ]
        salado_inter = c.execute(
            "SELECT p.id, p.nombre FROM productos_venta p "
            "WHERE p.empresa_id = %s AND p.categoria_comercial_id = 'interludio-salado' AND p.activo "
            "ORDER BY p.orden, p.nombre",
            (EMP,),
        ).fetchall()
        assert [r[1] for r in salado_inter] == [
            "Sándwich pizza", "Selladito", "Sándwich árabe", "Sándwich Avocado",
            "Fadwich", "Fajita Fadwa", "Fajita palestina",
        ]
        salado_carta = c.execute(
            "SELECT p.nombre FROM productos_venta p "
            "WHERE p.empresa_id = %s AND p.categoria_comercial_id = 'salado' AND p.activo "
            "ORDER BY p.orden, p.nombre",
            (EMP,),
        ).fetchall()
        assert [r[0] for r in salado_carta] == [
            "Sopa del día", "Empanada árabe", "Hummus con galletas/ pan pita",
            "Shakshuka", "Hojas de Parra",
        ]
        # Simula la carta operativa que ve la caja (ambos menús, con campo menu).
        filas = c.execute(
            "SELECT p.id, p.nombre, c.disponible, p.categoria_comercial_id, "
            "COALESCE(cat.title, ''), COALESCE(cat.menu, 'carta'), COALESCE(v.estacion, 'cocina') "
            "FROM carta_sucursal c "
            "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
            "JOIN producto_versiones v ON v.empresa_id = c.empresa_id AND v.producto_id = c.producto_id "
            " AND v.version = c.version "
            "LEFT JOIN carta_categorias cat ON cat.empresa_id = p.empresa_id AND cat.id = p.categoria_comercial_id "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND c.disponible",
            (EMP, SUC),
        ).fetchall()
        carta = [
            {
                "producto_id": r[0], "nombre": r[1], "disponible": r[2],
                "categoria_id": r[3], "categoria": r[4], "menu": r[5], "estacion": r[6],
            }
            for r in filas
        ]
        assert {p["menu"] for p in carta} == {"carta", "interludio"}
        chips = _chips_por_menu(carta)
        for menu, titulos in chips.items():
            assert len(titulos) == len(set(titulos)), f"chips duplicados en {menu}: {titulos}"
        assert chips["carta"].count("Salado") == 1
        assert chips["interludio"].count("Salado") == 1
        assert chips["carta"].count("Fríos") == 1
        assert chips["interludio"].count("Fríos") == 1
        # Sin filtro de menú (bug previo de /caja): aparecen dos Salado y dos Fríos.
        sin_menu = _chips_por_menu([{**p, "menu": "_"} for p in carta])
        assert sin_menu["_"].count("Salado") == 2
        assert sin_menu["_"].count("Fríos") == 2


def test_chips_por_menu_agrupa_sin_homonimos_dentro_del_menu():
    filas = [
        {"disponible": True, "menu": "carta", "categoria_id": "salado", "categoria": "Salado"},
        {"disponible": True, "menu": "carta", "categoria_id": "sandwiches", "categoria": "Sándwiches"},
        {"disponible": True, "menu": "interludio", "categoria_id": "interludio-salado", "categoria": "Salado"},
        {"disponible": True, "menu": "interludio", "categoria_id": "interludio-frios", "categoria": "Fríos"},
        {"disponible": True, "menu": "carta", "categoria_id": "frios", "categoria": "Fríos"},
        {"disponible": False, "menu": "carta", "categoria_id": "dulces", "categoria": "Dulces"},
    ]
    chips = _chips_por_menu(filas)
    assert chips["carta"] == ["Salado", "Sándwiches", "Fríos"]
    assert chips["interludio"] == ["Salado", "Fríos"]
    assert len(chips["carta"]) == len(set(chips["carta"]))
    assert len(chips["interludio"]) == len(set(chips["interludio"]))


@pytest.mark.rf("RF-010")
def test_migracion_0137_se_revierte_y_se_vuelve_a_aplicar():
    from servicio.migracion import DIRECTORIO_MIGRACIONES

    nombre = f"fadwa_m137_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        rev = DIRECTORIO_MIGRACIONES / "reversiones"
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            # Revertir en orden inverso: 0166 → 0161 → 0160 → 0159 → 0158 → 0157 → 0156 → 0155 → 0154 → 0137.
            c.execute((rev / "0166_lectura_voucher.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0161_cierre_estructurado.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0160_extras_modificadores.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0159_receta_variantes.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0158_ingenieria_menu.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0157_ciclo_comercial.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0156_contacto_comercial.sql").read_text(encoding="utf-8"))
            # 0156 no borra schema_migrations; lo hacemos aquí para poder reaplicar.
            c.execute("DELETE FROM schema_migrations WHERE version = '0156_contacto_comercial'")
            c.execute((rev / "0155_salon_ciclo_analitica.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0154_radar_comercial.sql").read_text(encoding="utf-8"))
            c.execute((rev / "0137_carta_comercial_variantes.sql").read_text(encoding="utf-8"))
            assert c.execute(
                "SELECT to_regclass('carta_categorias')"
            ).fetchone()[0] is None
            assert c.execute(
                "SELECT to_regclass('mi_decisiones_comerciales')"
            ).fetchone()[0] is None
        assert aplicar_migraciones(_url(nombre)) == [
            "0137_carta_comercial_variantes",
            "0154_radar_comercial",
            "0155_salon_ciclo_analitica",
            "0156_contacto_comercial",
            "0157_ciclo_comercial",
            "0158_ingenieria_menu",
            "0159_receta_variantes",
            "0160_extras_modificadores",
            "0161_cierre_estructurado",
            "0166_lectura_voucher",
        ]
        # Idempotencia: reaplicar 0157 no falla.
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute((DIRECTORIO_MIGRACIONES / "0157_ciclo_comercial.sql").read_text(encoding="utf-8"))
            assert c.execute(
                "SELECT to_regclass('mi_decisiones_comerciales')"
            ).fetchone()[0] == "mi_decisiones_comerciales"
        with psycopg.connect(_url(nombre)) as c:
            assert c.execute("SELECT to_regclass('producto_variantes')").fetchone()[0] == "producto_variantes"
            assert c.execute("SELECT to_regclass('mi_emparejamientos')").fetchone()[0] == "mi_emparejamientos"
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


@pytest.mark.rf("RF-010")
def test_reimportar_no_pisa_precios_vigentes_salvo_orden_explicita(db_carta):
    """El precio es un dato de la base: un snapshot atrasado no puede revertir lo que se cambió en caja."""
    with psycopg.connect(db_carta) as c:
        importar_carta_menu(c, EMP, SUC, ruta_snapshot=SNAPSHOT, publicar=False)
        c.commit()
        snapshot_clp = c.execute(
            "SELECT precio_clp FROM producto_versiones WHERE empresa_id = %s AND producto_id = 'salado-2' "
            "ORDER BY version DESC LIMIT 1", (EMP,)).fetchone()[0]
        nuevo = snapshot_clp + 500
        # Un cambio de precio hecho en caja (nueva versión vigente) y otro en una variante.
        c.execute(
            "INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
            "SELECT empresa_id, producto_id, version + 1, %s, estacion, 'caja' FROM producto_versiones "
            "WHERE empresa_id = %s AND producto_id = 'salado-2' ORDER BY version DESC LIMIT 1", (nuevo, EMP))
        variante = c.execute(
            "SELECT producto_id, id, precio_clp FROM producto_variantes WHERE empresa_id = %s AND activo ORDER BY producto_id, id LIMIT 1",
            (EMP,)).fetchone()
        c.execute("UPDATE producto_variantes SET precio_clp = precio_clp + 100 WHERE empresa_id = %s AND producto_id = %s AND id = %s",
                  (EMP, variante[0], variante[1]))
        c.commit()

        informe = importar_carta_menu(c, EMP, SUC, ruta_snapshot=SNAPSHOT, publicar=False)
        c.commit()
        vigente = c.execute(
            "SELECT version, precio_clp FROM producto_versiones WHERE empresa_id = %s AND producto_id = 'salado-2' "
            "ORDER BY version DESC LIMIT 1", (EMP,)).fetchone()
        assert vigente[1] == nuevo, "el importador revirtió el precio vigente"
        assert c.execute("SELECT precio_clp FROM producto_variantes WHERE empresa_id = %s AND producto_id = %s AND id = %s",
                         (EMP, variante[0], variante[1])).fetchone()[0] == variante[2] + 100
        conservados = {x["producto"]: x for x in informe.precios_conservados}
        assert conservados["salado-2"]["vigente_clp"] == nuevo and conservados["salado-2"]["snapshot_clp"] == snapshot_clp
        assert any(x.get("variante") for x in informe.precios_conservados)

        informe2 = importar_carta_menu(c, EMP, SUC, ruta_snapshot=SNAPSHOT, publicar=False, actualizar_precios=True)
        c.commit()
        assert informe2.precios_conservados == []
        assert c.execute(
            "SELECT precio_clp FROM producto_versiones WHERE empresa_id = %s AND producto_id = 'salado-2' "
            "ORDER BY version DESC LIMIT 1", (EMP,)).fetchone()[0] == snapshot_clp
