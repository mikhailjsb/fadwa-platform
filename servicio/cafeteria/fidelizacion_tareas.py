"""Barrido diario de vencimientos del Club Fadwa.

Descuenta los puntos de los lotes que ya vencieron (movimiento inmutable `vencimiento` por lote). `expirar_vencidos` es
idempotente, así que repetirlo o pisarse entre instancias no duplica nada; el candado de PostgreSQL solo evita trabajo doble.
Apagado por defecto: cambia saldos de socios, y se enciende con `FIDELIZACION_BARRIDO=1`.
"""
from __future__ import annotations

import logging
import os
import threading
import time
import zlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from ..core.permisos import Actor, Membresia
from .fidelizacion_ledger import FidelizacionLedger

_log = logging.getLogger("servicio.fidelizacion_tareas")
ZONA_CHILE = ZoneInfo("America/Santiago")
SISTEMA = "sistema:fidelizacion-vencimientos"
HORA_POR_DEFECTO = "03:30"  # de madrugada, hora de Chile: sin ventas en curso
_CANDADO = zlib.crc32(b"fadwa.fidelizacion_barrido")


def barrer(conexion: psycopg.Connection, empresa_id: str) -> dict | None:
    """Un barrido. None si otra instancia lo está haciendo."""
    if not conexion.execute("SELECT pg_try_advisory_lock(%s)", (_CANDADO,)).fetchone()[0]:
        return None
    try:
        actor = Actor(SISTEMA, (Membresia(empresa_id, None, "gerencia"),))
        return FidelizacionLedger(conexion).expirar_vencidos(actor, empresa_id)
    finally:
        conexion.execute("SELECT pg_advisory_unlock(%s)", (_CANDADO,))


def segundos_hasta(ahora: datetime, hora: str) -> float:
    """Segundos hasta la próxima `hora` («03:30», hora de Chile), estrictamente posterior a `ahora`."""
    ahora = ahora.astimezone(ZONA_CHILE)
    destino = datetime.combine(ahora.date(), datetime.strptime(hora, "%H:%M").time(), tzinfo=ZONA_CHILE)
    if destino <= ahora:
        destino = datetime.combine(ahora.date() + timedelta(days=1), destino.timetz().replace(tzinfo=None), tzinfo=ZONA_CHILE)
    return (destino - ahora).total_seconds()


def configuracion_desde_entorno() -> dict | None:
    if os.environ.get("FIDELIZACION_BARRIDO") != "1":
        return None
    hora = os.environ.get("FIDELIZACION_BARRIDO_HORA", HORA_POR_DEFECTO).strip()
    return {"hora": hora if len(hora) == 5 and hora[2] == ":" else HORA_POR_DEFECTO}


def iniciar_hilo(database_url: str, empresa_id: str, *, hora: str = HORA_POR_DEFECTO,
                 espera_inicial_segundos: int = 120) -> threading.Thread:
    """Un barrido al arrancar (pone al día si se perdió la noche) y luego uno cada día a `hora` de Chile."""
    def bucle():
        time.sleep(espera_inicial_segundos)
        while True:
            try:
                with psycopg.connect(database_url, autocommit=True) as conexion:
                    r = barrer(conexion, empresa_id)
                    if r and r["puntos_vencidos"]:
                        _log.info("barrido_vencimientos puntos=%s lotes=%s", r["puntos_vencidos"], r["lotes"])
                time.sleep(max(1.0, segundos_hasta(datetime.now(ZONA_CHILE), hora)))
            except Exception:  # noqa: BLE001 — el hilo no debe morir
                _log.exception("barrido de vencimientos")
                time.sleep(900)

    hilo = threading.Thread(target=bucle, name="fidelizacion-barrido", daemon=True)
    hilo.start()
    return hilo
