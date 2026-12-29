"""Medición por petición: cuántas consultas SQL hizo y cuánto tardó en la base.

Un cursor propio suma, en un contexto por petición, el número de sentencias y el tiempo dentro de PostgreSQL.
El middleware de observabilidad abre el contexto y escribe `consultas` y `db_ms` en el log de cada petición
(y, con `MEDIR_RESPUESTA=1`, en la cabecera estándar `Server-Timing`). Costo: dos lecturas de reloj por
sentencia. No guarda el texto de la consulta ni los parámetros (podrían ser datos personales).
"""
from __future__ import annotations

import time
from contextvars import ContextVar

import psycopg

_medida: ContextVar[dict | None] = ContextVar("medida_db", default=None)


def abrir() -> dict:
    """Empieza a medir la petición actual; devuelve el acumulador (mutable, compartido con los hilos hijos)."""
    medida = {"consultas": 0, "db_s": 0.0}
    _medida.set(medida)
    return medida


def _sumar(inicio: float, n: int = 1) -> None:
    medida = _medida.get()
    if medida is not None:
        medida["consultas"] += n
        medida["db_s"] += time.perf_counter() - inicio


class CursorMedido(psycopg.Cursor):
    def execute(self, *args, **kwargs):
        inicio = time.perf_counter()
        try:
            return super().execute(*args, **kwargs)
        finally:
            _sumar(inicio)

    def executemany(self, *args, **kwargs):
        inicio = time.perf_counter()
        try:
            return super().executemany(*args, **kwargs)
        finally:
            _sumar(inicio)
