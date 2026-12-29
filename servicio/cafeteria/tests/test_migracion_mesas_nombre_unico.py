"""Migración 0177: repara los nombres de mesa repetidos de staging sin borrar mesas, y deja el índice único por local."""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio.migracion import aplicar_migraciones

URL = os.environ.get("DATABASE_URL_TEST")
pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]
SQL = (Path(__file__).resolve().parents[2] / "migraciones" / "0177_mesas_nombre_unico.sql").read_text(encoding="utf-8")


def _url(nombre: str) -> str:
    p = urlsplit(URL)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


def test_repara_duplicados_como_los_de_staging_y_deja_el_indice_unico():
    nombre = f"fadwa_mig177_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as a:
        a.execute(f'CREATE DATABASE "{nombre}"')
    try:
        url = _url(nombre)
        aplicar_migraciones(url)
        with psycopg.connect(url, autocommit=True) as c:
            c.execute("INSERT INTO empresas (id, rut, razon_social) VALUES ('E', '76000009-9', 'E') ON CONFLICT DO NOTHING")
            c.execute("INSERT INTO unidades_negocio VALUES ('E', 'CAFETERIA', 'F') ON CONFLICT DO NOTHING")
            c.execute("INSERT INTO sucursales (empresa_id, id, unidad_id, nombre) VALUES ('E', 'S', 'CAFETERIA', 'S')")
            c.execute("DROP INDEX mesas_nombre_local_uq")      # el estado de staging: sin índice y con copias
            # Mesa 1 en el plano (activa y ubicada), la misma guardada (inactiva), y «mesa 1 » con otra grafía.
            c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, activa, pos_x, pos_y) VALUES ('E','S','M1','Mesa 1',true,10,10)")
            c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, activa) VALUES ('E','S','M7','Mesa 1',false)")
            c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, activa) VALUES ('E','S','M8','  mesa   1 ',true)")
            c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, activa) VALUES ('E','S','M9','Mesa 2',true)")
            c.execute(SQL)
            filas = {i: n for i, n in c.execute("SELECT id, nombre FROM mesas WHERE empresa_id = 'E' ORDER BY id").fetchall()}
            assert len(filas) == 4, "no se borra ninguna mesa"
            assert filas["M1"] == "Mesa 1", "se conserva la mesa activa y ubicada"
            assert len({n.lower() for n in filas.values()}) == 4, f"nombres aún repetidos: {filas}"
            assert filas["M9"] == "Mesa 2"
            assert c.execute("SELECT 1 FROM pg_indexes WHERE indexname = 'mesas_nombre_local_uq'").fetchone()
            with pytest.raises(psycopg.errors.UniqueViolation):
                c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre) VALUES ('E','S','M99',' MESA 1')")
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as a:
            a.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_0178_elimina_las_mesas_sobre_la_11_pero_conserva_las_que_tienen_historial():
    sql = (Path(__file__).resolve().parents[2] / "migraciones" / "0178_depurar_mesas_sobre_11.sql").read_text(encoding="utf-8")
    nombre = f"fadwa_mig178_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as a:
        a.execute(f'CREATE DATABASE "{nombre}"')
    try:
        url = _url(nombre)
        aplicar_migraciones(url)
        with psycopg.connect(url, autocommit=True) as c:
            c.execute("INSERT INTO empresas (id, rut, razon_social) VALUES ('E', '76000009-9', 'E') ON CONFLICT DO NOTHING")
            c.execute("INSERT INTO unidades_negocio VALUES ('E', 'CAFETERIA', 'F') ON CONFLICT DO NOTHING")
            c.execute("INSERT INTO sucursales (empresa_id, id, unidad_id, nombre) VALUES ('E', 'S', 'CAFETERIA', 'S')")
            for i in (1, 8, 11, 12, 13, 26, 30):
                c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, activa) VALUES ('E','S',%s,%s,true)", (f"M{i}", f"Mesa {i}"))
            c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, activa) VALUES ('E','S','MX','Barra',true)")
            # la 13 tiene una cuenta cobrada (historial): se conserva, guardada
            c.execute("INSERT INTO usuarios (id, empresa_id, nombre, rol, clave_hash) VALUES ('u','E','u','caja','x')")
            c.execute("INSERT INTO cuentas (empresa_id, sucursal_id, id, mesa_id, estado, abierta_por, modalidad) VALUES ('E','S','C1','M13','liquidada','u','ordinaria')")
            c.execute(sql)
            quedan = {i: (n, a) for i, n, a in c.execute("SELECT id, nombre, activa FROM mesas WHERE empresa_id = 'E'").fetchall()}
        assert set(quedan) == {"M1", "M8", "M11", "M13", "MX"}, quedan
        assert quedan["M13"][1] is False, "la que tiene historial no se borra: queda guardada fuera del salón"
        assert quedan["M11"][1] is True and quedan["MX"][1] is True, "las ≤ 11 y las de otro nombre no se tocan"
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as a:
            a.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
