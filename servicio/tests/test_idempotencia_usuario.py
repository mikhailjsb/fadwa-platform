"""Issue #225: el ámbito de idempotencia incluye usuario_id (sin colisión entre actores)."""
from __future__ import annotations

import os
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio import idempotencia, migracion

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def _url(nombre: str) -> str:
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture
def conn():
    import uuid

    nombre = f"fadwa_idem_uid_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    url = _url(nombre)
    migracion.aplicar_migraciones(url)
    with psycopg.connect(url, autocommit=True) as c:
        yield c
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_misma_clave_distintos_usuarios_no_colisionan(conn):
    cuerpo = {"comando": "pago", "monto": 1000}
    c1, r1 = idempotencia.ejecutar(
        conn, "EMP-X", "clave-compartida", cuerpo, lambda: (200, {"ok": 1}), usuario_id="u-1",
    )
    c2, r2 = idempotencia.ejecutar(
        conn, "EMP-X", "clave-compartida", cuerpo, lambda: (200, {"ok": 2}), usuario_id="u-2",
    )
    assert (c1, r1) == (200, {"ok": 1})
    assert (c2, r2) == (200, {"ok": 2})
    # Reintento del primero no ve la respuesta del segundo.
    c1b, r1b = idempotencia.ejecutar(
        conn, "EMP-X", "clave-compartida", cuerpo, lambda: (200, {"ok": 99}), usuario_id="u-1",
    )
    assert (c1b, r1b) == (200, {"ok": 1})


def test_misma_clave_mismo_usuario_otro_cuerpo_es_conflicto(conn):
    idempotencia.ejecutar(
        conn, "EMP-X", "k1", {"a": 1}, lambda: (201, {"creado": True}), usuario_id="u-1",
    )
    with pytest.raises(idempotencia.ConflictoIdempotencia):
        idempotencia.ejecutar(
            conn, "EMP-X", "k1", {"a": 2}, lambda: (201, {"creado": True}), usuario_id="u-1",
        )


def test_respuesta_previa_respeta_usuario(conn):
    idempotencia.ejecutar(
        conn, "EMP-X", "k2", {"x": 1}, lambda: (200, {"solo": "u1"}), usuario_id="u-1",
    )
    assert idempotencia.respuesta_previa(conn, "EMP-X", "k2", {"x": 1}, usuario_id="u-2") is None
    previa = idempotencia.respuesta_previa(conn, "EMP-X", "k2", {"x": 1}, usuario_id="u-1")
    assert previa == (200, {"solo": "u1"})
