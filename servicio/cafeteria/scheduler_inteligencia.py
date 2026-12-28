"""Scheduler autónomo de inteligencia comercial (precios / señales / sync).

Arranca en el lifespan de FastAPI cuando INTELIGENCIA_AUTO_ACTIVA != \"0\".
Usa pg_try_advisory_lock para que varios workers no dupliquen el trabajo.
Desactivado automáticamente bajo pytest.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import zlib
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import psycopg

from ..core.permisos import Actor, Membresia
from .operacion import _id

_log = logging.getLogger("servicio.scheduler_inteligencia")
ZONA = ZoneInfo("America/Santiago")
_CANDADO = zlib.crc32(b"fadwa.inteligencia.sync_auto")
SISTEMA = "sistema:inteligencia-auto"
ESPERA_INICIAL_S = 45
VENTANA_FRESCA_H = 6


def _bajo_pytest() -> bool:
    return "pytest" in sys.modules or os.environ.get("PYTEST_CURRENT_TEST") is not None


def activo_desde_entorno() -> bool:
    """Default ON; INTELIGENCIA_AUTO_ACTIVA=0 lo apaga. Siempre off bajo pytest."""
    if _bajo_pytest():
        return False
    return os.environ.get("INTELIGENCIA_AUTO_ACTIVA", "1").strip() != "0"


def intervalo_horas_desde_entorno() -> float:
    raw = os.environ.get("INTELIGENCIA_AUTO_HORAS", str(VENTANA_FRESCA_H)).strip()
    try:
        h = float(raw)
    except ValueError:
        h = float(VENTANA_FRESCA_H)
    return max(0.25, min(h, 168.0))


def actor_sistema(empresa_id: str) -> Actor:
    return Actor(SISTEMA, (Membresia(empresa_id, None, "gerencia"),))


def ultima_sincronizacion(conexion: psycopg.Connection, empresa_id: str) -> dict | None:
    fila = conexion.execute(
        "SELECT id, iniciada_en, terminada_en, estado, disparada_por, resumen "
        "FROM inteligencia_sync_auto WHERE empresa_id = %s "
        "AND estado IN ('ok', 'parcial') ORDER BY iniciada_en DESC LIMIT 1",
        (empresa_id,),
    ).fetchone()
    if not fila:
        return None
    sid, ini, fin, estado, disparada, resumen = fila
    return {
        "id": sid,
        "iniciada_en": ini.astimezone(ZONA).isoformat() if ini else None,
        "terminada_en": fin.astimezone(ZONA).isoformat() if fin else None,
        "estado": estado,
        "disparada_por": disparada,
        "resumen": resumen or {},
        "ultima_sincronizacion_auto": (
            (fin or ini).astimezone(ZONA).isoformat() if (fin or ini) else None
        ),
    }


def hay_corrida_fresca(
    conexion: psycopg.Connection, empresa_id: str, *, horas: float = VENTANA_FRESCA_H,
) -> bool:
    u = ultima_sincronizacion(conexion, empresa_id)
    if not u or not u.get("terminada_en"):
        return False
    fin = datetime.fromisoformat(u["terminada_en"])
    return datetime.now(ZONA) - fin < timedelta(hours=horas)


def intentar_candado(conexion: psycopg.Connection) -> bool:
    return bool(conexion.execute("SELECT pg_try_advisory_lock(%s)", (_CANDADO,)).fetchone()[0])


def soltar_candado(conexion: psycopg.Connection) -> None:
    conexion.execute("SELECT pg_advisory_unlock(%s)", (_CANDADO,))


def _ejecutar_refresco_liviano(
    conexion: psycopg.Connection, empresa_id: str, *, disparada_por: str = "scheduler",
) -> dict[str, Any]:
    """Refresco liviano: registra corrida y cuenta señales/precios recientes.

    No dispara scrapers pesados ni cambia precios. Persistencia para el panel.
    """
    sync_id = _id("ISA")
    conexion.execute(
        "INSERT INTO inteligencia_sync_auto "
        "(empresa_id, id, estado, disparada_por) VALUES (%s, %s, 'en_curso', %s)",
        (empresa_id, sync_id, disparada_por),
    )
    senales_nuevas = 0
    precios_actualizados = 0
    errores: list[str] = []
    try:
        fila_s = conexion.execute(
            "SELECT count(*) FROM mi_osint_senales WHERE empresa_id = %s "
            "AND capturado_en >= now() - interval '6 hours'",
            (empresa_id,),
        ).fetchone()
        senales_nuevas = int(fila_s[0]) if fila_s else 0
    except Exception as e:  # noqa: BLE001 — tabla puede no existir en entornos viejos
        errores.append(f"senales:{e}")
    try:
        fila_p = conexion.execute(
            "SELECT count(*) FROM mi_precios_observados WHERE empresa_id = %s "
            "AND observado_en >= now() - interval '6 hours'",
            (empresa_id,),
        ).fetchone()
        precios_actualizados = int(fila_p[0]) if fila_p else 0
    except Exception as e:  # noqa: BLE001
        # Fallback: precios_mercado si existe
        try:
            fila_p2 = conexion.execute(
                "SELECT count(*) FROM precios_mercado WHERE empresa_id = %s "
                "AND actualizado_en >= now() - interval '6 hours'",
                (empresa_id,),
            ).fetchone()
            precios_actualizados = int(fila_p2[0]) if fila_p2 else 0
        except Exception as e2:  # noqa: BLE001
            errores.append(f"precios:{e2}")

    estado = "parcial" if errores else "ok"
    resumen = {
        "senales_nuevas": senales_nuevas,
        "precios_actualizados": precios_actualizados,
        "errores": errores[:5],
    }
    conexion.execute(
        "UPDATE inteligencia_sync_auto SET terminada_en = clock_timestamp(), "
        "estado = %s, resumen = %s::jsonb WHERE empresa_id = %s AND id = %s",
        (estado, __import__("json").dumps(resumen), empresa_id, sync_id),
    )
    return {
        "sync_id": sync_id,
        "estado": estado,
        "ultima_sincronizacion_auto": datetime.now(ZONA).isoformat(),
        **resumen,
    }


def ejecutar_ciclo(
    conexion: psycopg.Connection, empresa_id: str, *, forzar: bool = False,
    disparada_por: str = "scheduler",
) -> dict | None:
    """Un ciclo con candado. None si otro worker lo tiene o hay corrida fresca."""
    if not intentar_candado(conexion):
        return None
    try:
        if not forzar and hay_corrida_fresca(conexion, empresa_id):
            return {"omitido": True, "motivo": "corrida_fresca"}
        return _ejecutar_refresco_liviano(conexion, empresa_id, disparada_por=disparada_por)
    finally:
        soltar_candado(conexion)


def resumen_para_api(conexion: psycopg.Connection, empresa_id: str) -> dict:
    u = ultima_sincronizacion(conexion, empresa_id) or {}
    r = u.get("resumen") or {}
    return {
        "ultima_sincronizacion_auto": u.get("ultima_sincronizacion_auto"),
        "senales_nuevas": r.get("senales_nuevas"),
        "precios_actualizados": r.get("precios_actualizados"),
        "estado_sync_auto": u.get("estado"),
        "scheduler_activo": activo_desde_entorno(),
    }


async def bucle_async(
    database_url: str,
    empresa_id: str,
    *,
    espera_inicial_s: float = ESPERA_INICIAL_S,
    intervalo_horas: float | None = None,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Loop asyncio fault-tolerant: espera inicial, luego cada N horas."""
    if not activo_desde_entorno():
        _log.info("scheduler_inteligencia desactivado")
        return
    intervalo = intervalo_horas if intervalo_horas is not None else intervalo_horas_desde_entorno()
    stop = stop_event or asyncio.Event()
    _log.info(
        "scheduler_inteligencia arranca espera_inicial=%.0fs intervalo=%.2fh",
        espera_inicial_s, intervalo,
    )
    try:
        await asyncio.wait_for(stop.wait(), timeout=espera_inicial_s)
        return
    except asyncio.TimeoutError:
        pass

    while not stop.is_set():
        try:
            with psycopg.connect(database_url, autocommit=True) as conn:
                # Crear tabla si la migración aún no corrió (entornos sin migrate).
                try:
                    r = ejecutar_ciclo(conn, empresa_id)
                    if r and not r.get("omitido"):
                        _log.info(
                            "sync_auto estado=%s senales=%s precios=%s",
                            r.get("estado"), r.get("senales_nuevas"), r.get("precios_actualizados"),
                        )
                except Exception:  # noqa: BLE001
                    _log.exception("ciclo scheduler_inteligencia")
        except Exception:  # noqa: BLE001
            _log.exception("conexión scheduler_inteligencia")
        try:
            await asyncio.wait_for(stop.wait(), timeout=intervalo * 3600.0)
            return
        except asyncio.TimeoutError:
            continue


def iniciar_tarea(
    app_state: Any,
    database_url: str,
    empresa_id: str,
) -> asyncio.Task | None:
    """Crea la task asyncio y la guarda en app.state. Retorna None si está apagado."""
    if not activo_desde_entorno():
        return None
    stop = asyncio.Event()
    app_state.stop_scheduler_inteligencia = stop
    task = asyncio.create_task(
        bucle_async(database_url, empresa_id, stop_event=stop),
        name="scheduler-inteligencia",
    )
    app_state.tarea_scheduler_inteligencia = task
    return task
