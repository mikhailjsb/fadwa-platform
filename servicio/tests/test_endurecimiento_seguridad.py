"""Endurecimiento: SameSite=Lax, CSRF por Sec-Fetch-Site y pool de conexiones."""
from __future__ import annotations

import os
import time
import unittest
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import Response

from servicio.aplicacion import ErrorArranque, crear_app
from servicio.configuracion import Configuracion
from servicio.db_pool import cerrar_pool, crear_pool
from servicio.rutas import comun
from servicio.tests.base_desechable import URL_SERVIDOR, BaseDesechable

CLAVE = "ClaveSegura123!"


def _url(servidor: str, nombre: str) -> str:
    p = urlsplit(servidor)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
class CookieSameSiteTest(BaseDesechable, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crear_base("samesite")
        cls.app = crear_app(configuracion=Configuracion(
            host="127.0.0.1", puerto=0, database_url=cls.url, cookie_segura=True,
            cookie_samesite="lax", origen_front="https://front.example",
            admin_usuario="admin_ss", admin_clave=CLAVE,
        ))
        # https: con COOKIE_SEGURA=1 el cliente solo conserva la cookie Secure.
        cls.client = TestClient(cls.app, base_url="https://testserver")
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.soltar_base()

    def test_login_emite_sid_con_samesite_lax_y_secure(self):
        r = self.client.post("/sesion", json={"usuario": "admin_ss", "clave": CLAVE})
        self.assertEqual(r.status_code, 200, r.text)
        set_cookie = r.headers.get("set-cookie", "")
        self.assertIn("sid=", set_cookie)
        self.assertIn("HttpOnly", set_cookie)
        self.assertRegex(set_cookie, r"(?i)secure")
        self.assertRegex(set_cookie, r"(?i)samesite=lax")
        self.assertNotRegex(set_cookie, r"(?i)samesite=none")

    def test_logout_borra_sid_con_mismos_atributos(self):
        self.assertEqual(self.client.post("/sesion", json={"usuario": "admin_ss", "clave": CLAVE}).status_code, 200)
        r = self.client.delete("/sesion")
        self.assertEqual(r.status_code, 200, r.text)
        set_cookie = r.headers.get("set-cookie", "")
        self.assertRegex(set_cookie, r"(?i)samesite=lax")
        self.assertRegex(set_cookie, r"(?i)secure")

    def test_fijar_cookie_respeta_cookie_samesite_none_explicito(self):
        app = crear_app(configuracion=Configuracion(
            host="127.0.0.1", puerto=0, database_url=self.url, cookie_segura=True,
            cookie_samesite="none", origen_front="https://front.example",
            admin_usuario="admin_ss", admin_clave=CLAVE, migrar_al_arrancar=False,
        ))
        try:
            scope = {"type": "http", "app": app, "headers": [], "method": "GET", "path": "/",
                     "query_string": b"", "client": ("127.0.0.1", 123), "server": ("test", 80)}
            request = Request(scope)
            response = Response()
            comun.fijar_cookie_sesion(response, request, "sid-de-prueba")
            header = response.headers.get("set-cookie", "")
            self.assertRegex(header, r"(?i)samesite=none")
        finally:
            app.state.cerrar_recursos()


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
class CsrfSecFetchSiteTest(BaseDesechable, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crear_base("csrf")
        cls.origen = "http://127.0.0.1:3000"
        cls.app = crear_app(configuracion=Configuracion(
            host="127.0.0.1", puerto=0, database_url=cls.url, cookie_segura=False,
            origen_front=cls.origen, admin_usuario="admin_csrf", admin_clave=CLAVE,
        ))
        cls.client = TestClient(cls.app)
        cls.client.__enter__()
        assert cls.client.post("/sesion", json={"usuario": "admin_csrf", "clave": CLAVE}).status_code == 200

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.soltar_base()

    def test_mutacion_con_cookie_sin_origin_y_sec_fetch_cross_site_es_403(self):
        r = self.client.delete(
            "/sesion",
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.assertEqual(r.json()["detail"], "acceso denegado")

    def test_mutacion_sin_sec_fetch_ni_origin_pasa_cliente_programatico(self):
        # Reabre sesión: el test anterior pudo haber fallado antes del DELETE real.
        self.client.post("/sesion", json={"usuario": "admin_csrf", "clave": CLAVE})
        r = self.client.delete("/sesion")
        self.assertEqual(r.status_code, 200, r.text)

    def test_mutacion_con_origin_permitido_pasa_aunque_sec_fetch_sea_cross_site(self):
        self.assertEqual(
            self.client.post("/sesion", json={"usuario": "admin_csrf", "clave": CLAVE}).status_code, 200
        )
        r = self.client.delete(
            "/sesion",
            headers={"Origin": self.origen, "Sec-Fetch-Site": "cross-site"},
        )
        self.assertEqual(r.status_code, 200, r.text)

    def test_mutacion_con_referer_permitido_sin_origin_pasa(self):
        self.assertEqual(
            self.client.post("/sesion", json={"usuario": "admin_csrf", "clave": CLAVE}).status_code, 200
        )
        r = self.client.delete(
            "/sesion",
            headers={
                "Referer": f"{self.origen}/caja",
                "Sec-Fetch-Site": "cross-site",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_pool_reutiliza_y_cierra_sin_filtrar_conexiones():
    nombre = f"fadwa_pool_{uuid.uuid4().hex[:8]}_test"
    url = _url(URL_SERVIDOR, nombre)
    with psycopg.connect(_url(URL_SERVIDOR, "postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    prev = {k: os.environ.get(k) for k in ("DATABASE_POOL_MIN", "DATABASE_POOL_MAX", "DATABASE_POOL_MAX_IDLE")}
    os.environ["DATABASE_POOL_MIN"] = "1"
    os.environ["DATABASE_POOL_MAX"] = "4"
    os.environ["DATABASE_POOL_MAX_IDLE"] = "60"
    pool = None
    try:
        pool = crear_pool(url)
        pids = []
        for _ in range(5):
            with pool.connection() as conn:
                conn.execute("SELECT 1")
                pids.append(conn.info.backend_pid)
        # Con min_size=1 debe haber reutilización (menos PIDs únicos que checkouts).
        assert len(set(pids)) < len(pids), pids
        assert pool.get_stats()["pool_size"] >= 1
        cerrar_pool(pool)
        pool = None
        otras = -1
        for _ in range(40):
            with psycopg.connect(url) as probe:
                (otras,) = probe.execute(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND pid <> pg_backend_pid() AND state IS NOT NULL"
                ).fetchone()
            if otras == 0:
                break
            time.sleep(0.05)
        assert otras == 0, "el pool cerrado no debe dejar conexiones filtradas"
    finally:
        cerrar_pool(pool)
        for k, v in prev.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        with psycopg.connect(_url(URL_SERVIDOR, "postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_cookie_samesite_none_sin_secure_no_arranca():
    with pytest.raises(ErrorArranque):
        crear_app(configuracion=Configuracion(
            host="127.0.0.1", puerto=0, database_url=None, cookie_segura=False,
            cookie_samesite="none", origen_front=None, admin_usuario=None, admin_clave=None,
        ))
