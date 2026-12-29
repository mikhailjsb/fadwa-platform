"""Pool de conexiones PostgreSQL por aplicación (psycopg_pool).

Cada `crear_app` con DATABASE_URL obtiene su propio pool en `app.state.pool`,
aislado por DSN: las pruebas con bases temporales no comparten conexiones.
"""
from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

from psycopg_pool import ConnectionPool

from .medicion_db import CursorMedido

if TYPE_CHECKING:
    import psycopg

_log = logging.getLogger("servicio.db_pool")


def _entero_env(nombre: str, defecto: int) -> int:
    bruto = os.environ.get(nombre)
    if bruto is None or not str(bruto).strip():
        return defecto
    return int(bruto)


def _flotante_env(nombre: str, defecto: float) -> float:
    bruto = os.environ.get(nombre)
    if bruto is None or not str(bruto).strip():
        return defecto
    return float(bruto)


def preparar_devolucion(conn: "psycopg.Connection") -> None:
    """Antes de devolver al pool: desactiva autocommit de handlers (_nucleo) y limpia la tx.

    No se usa como `reset=` del ConnectionPool: cambiar autocommit ahí deja
    sesiones colgadas al cerrar el pool (psycopg_pool 3.3).
    """
    try:
        if conn.closed:
            return
        if getattr(conn, "autocommit", False):
            conn.autocommit = False
        conn.rollback()
    except Exception:
        _log.debug("no se pudo preparar la devolución al pool", exc_info=True)


def crear_pool(database_url: str) -> ConnectionPool | None:
    """Crea un ConnectionPool con tamaños configurables por entorno.

    Variables:
    - DATABASE_POOL_MIN (default 1; en pruebas el harness/conftest fija 0)
    - DATABASE_POOL_MAX (default 8; 0 desactiva el pool — connect-per-request)
    - DATABASE_POOL_ESPERA_SEGUNDOS (default 5): timeout de checkout
    - DATABASE_POOL_MAX_IDLE (default 300; 0 cierra al devolver si min=0)
    - DATABASE_CONNECT_TIMEOUT_SEGUNDOS (default 5)

    Con DATABASE_POOL_MAX=0 no se crea pool (compatibilidad con exigir_base_libre
    y bases desechables del harness).
    """
    max_cfg = _entero_env("DATABASE_POOL_MAX", 8)
    if max_cfg <= 0:
        return None
    min_size = max(0, _entero_env("DATABASE_POOL_MIN", 1))
    max_size = max(min_size or 1, max_cfg)
    timeout = _flotante_env("DATABASE_POOL_ESPERA_SEGUNDOS", 5.0)
    max_idle = _flotante_env("DATABASE_POOL_MAX_IDLE", 300.0)
    connect_timeout = _entero_env("DATABASE_CONNECT_TIMEOUT_SEGUNDOS", 5)
    pool = ConnectionPool(
        conninfo=database_url,
        min_size=min_size,
        max_size=max_size,
        timeout=timeout,
        max_idle=max_idle,
        kwargs={"connect_timeout": connect_timeout, "cursor_factory": CursorMedido},
        open=False,
        name="fadwa",
    )
    pool.open()
    return pool


def cerrar_pool(pool: ConnectionPool | None, timeout: float = 5.0) -> None:
    if pool is None:
        return
    try:
        pool.close(timeout=timeout)
    except Exception:
        _log.warning("error al cerrar el pool de conexiones", exc_info=True)
