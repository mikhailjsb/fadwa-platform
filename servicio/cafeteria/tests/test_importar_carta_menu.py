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
