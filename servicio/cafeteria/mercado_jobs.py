"""Jobs asíncronos de vigilancia y OSINT (respuesta 202 + polling)."""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb

from ..core.permisos import Actor
from .operacion import _id

_log = logging.getLogger("servicio.mercado_jobs")
ZONA = ZoneInfo("America/Santiago")

# Jobs en memoria para entornos sin migración aún (fallback de lectura).
_jobs_mem: dict[str, dict[str, Any]] = {}
_lock_mem = threading.Lock()


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZONA)
    return dt.astimezone(ZONA).isoformat()


def crear_job(
    conexion: psycopg.Connection,
    empresa_id: str,
    *,
    tipo: str,
    creado_por: str,
    progreso: dict | None = None,
) -> str:
    job_id = _id("JOB")
    prog = progreso or {"fase": "en_cola", "fuentes_total": 0, "fuentes_hechas": 0}
    try:
        conexion.execute(
            "INSERT INTO mi_mercado_jobs (empresa_id, id, tipo, estado, progreso, creado_por) "
            "VALUES (%s, %s, %s, 'en_cola', %s, %s)",
            (empresa_id, job_id, tipo, Jsonb(prog), creado_por),
        )
    except Exception:  # noqa: BLE001 — sin tabla: memoria
        _log.debug("mi_mercado_jobs no disponible; job en memoria", exc_info=True)
        with _lock_mem:
            _jobs_mem[f"{empresa_id}:{job_id}"] = {
                "empresa_id": empresa_id,
                "job_id": job_id,
                "tipo": tipo,
                "estado": "en_cola",
                "progreso": prog,
                "resumen": {},
                "creado_por": creado_por,
                "creado_en": datetime.now(ZONA),
                "terminado_en": None,
            }
    return job_id


def actualizar_job(
    conexion: psycopg.Connection | None,
    empresa_id: str,
    job_id: str,
    *,
    estado: str | None = None,
    progreso: dict | None = None,
    resumen: dict | None = None,
    terminar: bool = False,
) -> None:
    clave = f"{empresa_id}:{job_id}"
    with _lock_mem:
        mem = _jobs_mem.get(clave)
        if mem is not None:
            if estado:
                mem["estado"] = estado
            if progreso is not None:
                mem["progreso"] = progreso
            if resumen is not None:
                mem["resumen"] = resumen
            if terminar:
                mem["terminado_en"] = datetime.now(ZONA)
    if conexion is None:
        return
    sets = []
    args: list[Any] = []
    if estado:
        sets.append("estado = %s")
        args.append(estado)
    if progreso is not None:
        sets.append("progreso = %s")
        args.append(Jsonb(progreso))
    if resumen is not None:
        sets.append("resumen = %s")
        args.append(Jsonb(resumen))
    if terminar:
        sets.append("terminado_en = clock_timestamp()")
    if not sets:
        return
    args.extend([empresa_id, job_id])
    try:
        conexion.execute(
            f"UPDATE mi_mercado_jobs SET {', '.join(sets)} WHERE empresa_id = %s AND id = %s",
            tuple(args),
        )
    except Exception:  # noqa: BLE001
        _log.debug("no se pudo actualizar job %s", job_id, exc_info=True)


def obtener_job(conexion: psycopg.Connection, empresa_id: str, job_id: str) -> dict | None:
    try:
        fila = conexion.execute(
            "SELECT id, tipo, estado, progreso, resumen, creado_por, creado_en, terminado_en "
            "FROM mi_mercado_jobs WHERE empresa_id = %s AND id = %s",
            (empresa_id, job_id),
        ).fetchone()
        if fila:
            return {
                "job_id": fila[0],
                "tipo": fila[1],
                "estado": fila[2],
                "progreso": fila[3] or {},
                "resumen": fila[4] or {},
                "creado_por": fila[5],
                "creado_en": _iso(fila[6]),
                "terminado_en": _iso(fila[7]),
                "modifica_precios": False,
            }
    except Exception:  # noqa: BLE001
        pass
    with _lock_mem:
        mem = _jobs_mem.get(f"{empresa_id}:{job_id}")
        if not mem:
            return None
        return {
            "job_id": mem["job_id"],
            "tipo": mem["tipo"],
            "estado": mem["estado"],
            "progreso": mem.get("progreso") or {},
            "resumen": mem.get("resumen") or {},
            "creado_por": mem["creado_por"],
            "creado_en": _iso(mem.get("creado_en")),
            "terminado_en": _iso(mem.get("terminado_en")),
            "modifica_precios": False,
        }


def estado_job_para_actor(
    conexion: psycopg.Connection, actor: Actor, empresa_id: str, job_id: str,
) -> dict:
    actor.exigir("ver_inteligencia_mercado", empresa_id, None)
    job = obtener_job(conexion, empresa_id, job_id)
    if job is None:
        from ..core.permisos import NoEncontrado
        raise NoEncontrado("job no encontrado")
    return job


def lanzar_en_hilo(nombre: str, target, *args, **kwargs) -> threading.Thread:
    hilo = threading.Thread(target=target, name=nombre, args=args, kwargs=kwargs, daemon=True)
    hilo.start()
    return hilo
