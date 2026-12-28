"""Vigilancia de mercado automática y propia (RF-076..079, SDD-14).

Encadena lo que antes había que hacer a mano, fuente por fuente:

1. Descubre competidores de la zona con datos abiertos (OpenStreetMap) y registra su sitio público como fuente.
2. Sincroniza cada fuente `aprobada` y vigente (web pública con robots.txt, API oficial o, solo si está habilitado,
   OSINTgram experimental), con cuota, deduplicación SHA-256 y backoff ya resueltos por `InteligenciaMercado`.

Quien registra las fuentes es un **actor del sistema**, no una persona: así la regla «quien registra no aprueba»
(`CHECK aprobado_por <> registrado_por`) deja de bloquear a la única persona administradora, que solo tiene que
aprobar. El actor del sistema nunca puede aprobar (ni por error) y no toca el POS.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import logging
import os
import re
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, time as hora_del_dia, timedelta
from pathlib import Path
from urllib.parse import urlparse
from typing import Any, Callable
from zoneinfo import ZoneInfo

import psycopg

from psycopg.types.json import Jsonb

from ..core.permisos import Actor, Denegado, Membresia
from . import colector_mercado, descubrimiento_mercado, mercado_jobs
from .inteligencia_mercado import InteligenciaMercado, normalizar_url_fuente
from .operacion import TransicionInvalida, _id

_log = logging.getLogger("servicio.vigilancia_mercado")

SISTEMA = "sistema:vigilancia-mercado"
ZONA_CHILE = ZoneInfo("America/Santiago")
HORARIOS_POR_DEFECTO = ("09:00", "16:00")  # mañana y tarde, hora de Chile
CATEGORIAS_POR_DEFECTO = ("cafeteria", "panaderia", "pasteleria", "tienda_cafe")
MAX_FUENTES_POR_CICLO = 25
MAX_WORKERS_FUENTES = 10
_CANDADO = zlib.crc32(b"fadwa.vigilancia_mercado")


class ActorSistema(Actor):
    """Actor del worker: puede registrar fuentes y recolectar, pero jamás aprobarlas ni revocarlas."""

    def exigir(self, accion: str, empresa_id: str, sucursal_id: str | None) -> None:
        if accion in ("aprobar_fuente_mercado", "aprobar_evento_mercado"):
            raise Denegado("el actor del sistema no puede aprobar: la aprobación es humana")
        super().exigir(accion, empresa_id, sucursal_id)


def actor_sistema(empresa_id: str) -> ActorSistema:
    return ActorSistema(SISTEMA, (Membresia(empresa_id, None, "gerencia"),))


def _metodos_habilitados() -> list[str]:
    metodos = ["api_oficial", "web_publica"]
    if os.environ.get("OSINTGRAM_EXPERIMENTAL_HABILITADO") == "1" and os.environ.get("HIKERAPI_KEY"):
        metodos.append("osintgram_experimental")
    return metodos


def fuentes_vencidas_de_revision(mi: InteligenciaMercado, empresa_id: str, intervalo_horas: int) -> list[str]:
    """Fuentes aprobadas y vigentes sin recolección reciente ni reintento diferido pendiente."""
    filas = mi.c.execute(
        "SELECT f.id FROM mi_fuentes f "
        "WHERE f.empresa_id = %s AND f.estado = 'aprobada' AND f.uso_comercial AND f.vigencia_hasta >= current_date "
        "AND f.metodo = ANY(%s) AND NOT EXISTS ("
        "  SELECT 1 FROM mi_recolecciones r WHERE r.empresa_id = f.empresa_id AND r.fuente_id = f.id "
        "  AND (r.creado_en > now() - make_interval(hours => %s) OR (r.proximo_intento_en IS NOT NULL AND r.proximo_intento_en > now()))"
        ") ORDER BY f.id LIMIT %s",
        (empresa_id, _metodos_habilitados(), int(intervalo_horas), MAX_FUENTES_POR_CICLO),
    ).fetchall()
    return [f[0] for f in filas]


ARCHIVO_SEMILLAS = Path(__file__).resolve().parents[2] / "specs" / "referencias" / "fuentes-cafeterias-chillan.csv"


def cargar_semillas_archivo(ruta: Path | None = None) -> tuple[tuple[str, str], ...]:
    """(negocio, url) de las filas certificadas (`registrar = si`) del archivo versionado en el repo. Cada fila se probó
    con el colector real antes de entrar; las que no se registran quedan documentadas con su motivo."""
    ruta = ruta or ARCHIVO_SEMILLAS
    if not ruta.exists():
        return ()
    with ruta.open(encoding="utf-8", newline="") as f:
        return tuple((fila["negocio"].strip(), fila["url"].strip()) for fila in csv.DictReader(f)
                     if (fila.get("registrar") or "").strip().lower() == "si" and fila.get("url", "").startswith("https://"))


HOST_HIKER = "https://api.hikerapi.com"


def redes_habilitadas() -> bool:
    return "osintgram_experimental" in _metodos_habilitados()


def registrar_fuentes_sociales(mi: InteligenciaMercado, actor: Actor, empresa_id: str) -> int:
    """Instagram de cada competidor con cuenta comercial conocida (la publica el propio negocio, p. ej. en OpenStreetMap):
    registra su fuente por el proveedor OSINT, PENDIENTE de aprobación humana. Solo si el proveedor está habilitado con llave."""
    if not redes_habilitadas():
        return 0
    filas = mi.c.execute(
        "SELECT c.id, c.cuenta_profesional FROM mi_competidores c WHERE c.empresa_id = %s AND c.activo "
        "AND c.cuenta_profesional IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mi_fuentes f WHERE f.empresa_id = c.empresa_id "
        "AND f.competidor_id = c.id AND f.metodo = 'osintgram_experimental') ORDER BY c.id LIMIT 50", (empresa_id,)).fetchall()
    nuevas = 0
    for cid, cuenta in filas:
        handle = descubrimiento_mercado.handle_instagram(cuenta)
        if not handle:
            continue
        try:
            mi.registrar_fuente(
                actor, empresa_id, cid, f"{HOST_HIKER}/v1/user/by/username?username={handle}", "osintgram_experimental",
                "Inteligencia de negocio", "Cuenta comercial pública de Instagram vía proveedor OSINT con llave; aprobación humana pendiente",
                uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=180), cuota_diaria_items=60,
                clave=f"social-{cid}")
            nuevas += 1
        except TransicionInvalida:
            continue                       # duplicada o inválida: no frena el ciclo
    return nuevas


def registrar_semillas(mi: InteligenciaMercado, actor: Actor, empresa_id: str, semillas: tuple, zona: str) -> int:
    """Sitios de cafeterías indicados por configuración o por el archivo certificado. Complementan al descubrimiento abierto, que en
    zonas chicas casi no trae sitio web. Quedan como fuente **pendiente**: nada se recolecta sin aprobar. Cada elemento es una URL o
    un par (negocio, url); varias URLs del mismo negocio comparten competidor, para que un negocio no cuente doble en el mercado."""
    nuevas = 0
    for item in semillas:
        negocio, url = item if isinstance(item, (tuple, list)) else (None, item)
        if not descubrimiento_mercado.es_sitio_propio(url) or not url.lower().startswith("https://"):
            continue
        if mi.c.execute("SELECT 1 FROM mi_fuentes WHERE empresa_id = %s AND lower(url) = lower(%s)", (empresa_id, normalizar_url_fuente(url))).fetchone():
            continue  # mismo criterio de normalización que `registrar_fuente`
        clave = hashlib.sha256(url.encode()).hexdigest()[:16]
        nombre = negocio or (urlparse(url).hostname or url).removeprefix("www.")
        try:
            existente = mi.c.execute("SELECT id FROM mi_competidores WHERE empresa_id = %s AND lower(nombre) = lower(%s) AND lower(zona) = lower(%s)",
                                     (empresa_id, nombre, zona)).fetchone()
            competidor_id = existente[0] if existente else mi.registrar_competidor(
                actor, empresa_id, nombre, "cafeteria", zona, url_publica=url, clave=f"semilla-{clave}")["competidor_id"]
            mi.registrar_fuente(actor, empresa_id, competidor_id, url, "web_publica", "Inteligencia de negocio",
                                "Sitio comercial público certificado con el colector; robots.txt respetado; aprobación humana pendiente",
                                uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=365),
                                cuota_diaria_items=descubrimiento_mercado.CUOTA_CARTA, clave=f"semilla-f-{clave}")
            nuevas += 1
        except TransicionInvalida:
            continue
    return nuevas


@contextlib.contextmanager
def candado(conexion: psycopg.Connection):
    """Candado de PostgreSQL compartido por el hilo y «Revisar ahora»: solo un ciclo a la vez en toda la plataforma.
    Entrega True si lo obtuvo; lo suelta al salir."""
    obtenido = bool(conexion.execute("SELECT pg_try_advisory_lock(%s)", (_CANDADO,)).fetchone()[0])
    try:
        yield obtenido
    finally:
        if obtenido:
            conexion.execute("SELECT pg_advisory_unlock(%s)", (_CANDADO,))


MINUTOS_CORRIDA_COLGADA = 30


def cerrar_corridas_colgadas(mi: InteligenciaMercado, empresa_id: str) -> int:
    """Una corrida «en curso» de hace más de 30 minutos es de un proceso que murió (reinicio, despliegue): se cierra como fallida
    e interrumpida para que el panel no muestre «en curso» para siempre."""
    try:
        return mi.c.execute(
            "UPDATE mi_vigilancia_corridas SET estado = 'fallida', terminada_en = clock_timestamp(), "
            "resumen = resumen || '{\"interrumpida\": true}'::jsonb "
            "WHERE empresa_id = %s AND estado = 'en_curso' AND iniciada_en < now() - make_interval(mins => %s)",
            (empresa_id, MINUTOS_CORRIDA_COLGADA)).rowcount
    except Exception:  # noqa: BLE001 — sin la tabla no hay nada que cerrar
        return 0


def purgar_retencion(mi: InteligenciaMercado, empresa_id: str) -> int:
    """Aplica `retencion_dias` de cada fuente: pasado el plazo se borra el texto de la observación y quedan el hash, el enlace y los
    datos derivados (precio, producto), que es lo que sirve para la historia. Idempotente."""
    return mi.c.execute(
        "UPDATE mi_observaciones o SET texto_minimo = NULL FROM mi_fuentes f "
        "WHERE o.empresa_id = %s AND f.empresa_id = o.empresa_id AND f.id = o.fuente_id AND o.texto_minimo IS NOT NULL "
        "AND o.capturado_en < now() - make_interval(days => f.retencion_dias)", (empresa_id,)).rowcount


def _sincronizar_fuente_aislada(
    database_url: str | None,
    empresa_id: str,
    fuente_id: str,
    *,
    conexion_compartida: psycopg.Connection | None = None,
    fetcher_fuente: Callable[[str, str | None], tuple[int, Any]] | None = None,
) -> dict[str, Any]:
    """Una fuente en su propia conexión (seguro para ThreadPool)."""
    def _correr(conn: psycopg.Connection) -> dict[str, Any]:
        mi = InteligenciaMercado(conn)
        actor = actor_sistema(empresa_id)
        res = colector_mercado.sincronizar_fuente_oficial(
            mi, actor, empresa_id, fuente_id, fetcher=fetcher_fuente,
        )
        return {
            "fuente_id": fuente_id,
            "estado": res.get("estado"),
            "items_recibidos": res.get("items_recibidos", 0),
            "desde_cache": bool(res.get("desde_cache")),
            "cache_motivo": res.get("cache_motivo"),
            "senales_creadas": res.get("senales_creadas", 0),
        }

    if conexion_compartida is not None and (fetcher_fuente is not None or not database_url):
        # Pruebas con fetcher inyectado: una sola conexión, sin hilos.
        return _correr(conexion_compartida)
    if not database_url:
        raise TransicionInvalida("se requiere database_url para sincronización concurrente")
    with psycopg.connect(database_url, autocommit=True) as conn:
        return _correr(conn)


def ejecutar_ciclo(
    mi: InteligenciaMercado, empresa_id: str, *, zona: str, categorias: tuple[str, ...] = CATEGORIAS_POR_DEFECTO,
    limite: int = 50, intervalo_horas: int = 20, descubrir: bool = True, urls_semilla: tuple = (),
    pausa_entre_categorias: float = 8.0,
    fetcher_descubrimiento: Callable[[str], tuple[int, Any]] | None = None,
    fetcher_fuente: Callable[[str, str | None], tuple[int, Any]] | None = None,
    disparada_por: str | None = None,
    database_url: str | None = None,
    max_workers: int = MAX_WORKERS_FUENTES,
    on_progreso: Callable[[dict[str, Any]], None] | None = None,
) -> dict:
    """Un ciclo completo. Fuentes en paralelo (lotes); una caída no detiene a las demás ni al POS."""
    actor = actor_sistema(empresa_id)
    quien = disparada_por or SISTEMA
    cerrar_corridas_colgadas(mi, empresa_id)
    corrida_id = _id("VIG")
    try:
        mi.c.execute(
            "INSERT INTO mi_vigilancia_corridas (empresa_id, id, disparada_por, estado) "
            "VALUES (%s, %s, %s, 'en_curso')",
            (empresa_id, corrida_id, quien),
        )
    except Exception:  # noqa: BLE001 — sin tabla aún o error: el ciclo igual corre
        corrida_id = None
    resumen: dict[str, Any] = {
        "descubrimiento": [], "fuentes": [], "errores": [], "corrida_id": corrida_id,
        "eficiencia": {"fuentes_total": 0, "desde_cache": 0, "actualizadas": 0, "segundos": 0.0},
    }
    t0 = time.monotonic()
    if urls_semilla:
        try:
            resumen["semillas_nuevas"] = registrar_semillas(mi, actor, empresa_id, urls_semilla, zona)
        except Exception as e:  # noqa: BLE001
            resumen["errores"].append(f"semillas: {e}")
    if descubrir:
        for n, categoria in enumerate(categorias):
            if n and pausa_entre_categorias:
                time.sleep(pausa_entre_categorias)  # el servidor público de mapas se satura con consultas seguidas
            try:
                resumen["descubrimiento"].append({"categoria": categoria, **descubrimiento_mercado.descubrir_competidores(
                    mi, actor, empresa_id, zona, categoria, limite=limite, fetcher=fetcher_descubrimiento)})
            except Exception as e:  # noqa: BLE001 — aislar por categoría
                resumen["errores"].append(f"descubrimiento {categoria}: {e}")

    try:
        resumen["fuentes_sociales_nuevas"] = registrar_fuentes_sociales(mi, actor, empresa_id)
    except Exception as e:  # noqa: BLE001
        resumen["errores"].append(f"fuentes sociales: {e}")
    pendientes = fuentes_vencidas_de_revision(mi, empresa_id, intervalo_horas)
    resumen["eficiencia"]["fuentes_total"] = len(pendientes)
    if on_progreso:
        on_progreso({
            "fase": "sincronizando",
            "fuentes_total": len(pendientes),
            "fuentes_hechas": 0,
            "desde_cache": 0,
            "actualizadas": 0,
        })

    # Concurrente solo en producción (database_url + sin fetcher de prueba).
    usar_pool = bool(database_url) and fetcher_fuente is None and len(pendientes) > 1
    if usar_pool:
        hechos = 0
        cache_n = 0
        act_n = 0
        with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(pendientes)))) as pool:
            futs = {
                pool.submit(
                    _sincronizar_fuente_aislada, database_url, empresa_id, fid,
                ): fid for fid in pendientes
            }
            for fut in as_completed(futs):
                fid = futs[fut]
                try:
                    fila = fut.result()
                    resumen["fuentes"].append(fila)
                    if fila.get("desde_cache"):
                        cache_n += 1
                    else:
                        act_n += 1
                except Exception as e:  # noqa: BLE001
                    resumen["errores"].append(f"fuente {fid}: {e}")
                hechos += 1
                if on_progreso:
                    on_progreso({
                        "fase": "sincronizando",
                        "fuentes_total": len(pendientes),
                        "fuentes_hechas": hechos,
                        "desde_cache": cache_n,
                        "actualizadas": act_n,
                    })
        resumen["eficiencia"]["desde_cache"] = cache_n
        resumen["eficiencia"]["actualizadas"] = act_n
    else:
        cache_n = act_n = 0
        for i, fuente_id in enumerate(pendientes):
            try:
                fila = _sincronizar_fuente_aislada(
                    database_url, empresa_id, fuente_id,
                    conexion_compartida=mi.c, fetcher_fuente=fetcher_fuente,
                )
                resumen["fuentes"].append(fila)
                if fila.get("desde_cache"):
                    cache_n += 1
                else:
                    act_n += 1
            except Exception as e:  # noqa: BLE001 — aislar por fuente
                resumen["errores"].append(f"fuente {fuente_id}: {e}")
            if on_progreso:
                on_progreso({
                    "fase": "sincronizando",
                    "fuentes_total": len(pendientes),
                    "fuentes_hechas": i + 1,
                    "desde_cache": cache_n,
                    "actualizadas": act_n,
                })
        resumen["eficiencia"]["desde_cache"] = cache_n
        resumen["eficiencia"]["actualizadas"] = act_n

    if os.environ.get("GOOGLE_PLACES_API_KEY"):
        try:                                       # valoración pública agregada; un fallo no tumba el ciclo
            from .valoracion_competencia import ValoracionCompetencia
            resumen["valoraciones"] = ValoracionCompetencia(mi.c).sincronizar(actor, empresa_id)
        except Exception as e:  # noqa: BLE001
            resumen["errores"].append(f"valoraciones: {e}")
    resumen["fuentes_sincronizadas"] = len(resumen["fuentes"])
    resumen["eficiencia"]["segundos"] = round(time.monotonic() - t0, 2)
    try:
        resumen["texto_purgado"] = purgar_retencion(mi, empresa_id)
    except Exception as e:  # noqa: BLE001 — la purga no debe tumbar el ciclo
        resumen["errores"].append(f"retención: {e}")
    resumen["fuentes_pendientes_de_aprobacion"] = mi.c.execute(
        "SELECT count(*) FROM mi_fuentes WHERE empresa_id = %s AND estado = 'pendiente'", (empresa_id,)).fetchone()[0]
    estado_final = "ok" if not resumen["errores"] else ("parcial" if resumen["fuentes_sincronizadas"] else "fallida")
    if corrida_id:
        try:
            mi.c.execute(
                "UPDATE mi_vigilancia_corridas SET terminada_en = clock_timestamp(), estado = %s, resumen = %s "
                "WHERE empresa_id = %s AND id = %s",
                (estado_final, Jsonb({k: v for k, v in resumen.items() if k != "corrida_id"}), empresa_id, corrida_id),
            )
        except Exception:  # noqa: BLE001
            _log.warning("no se pudo cerrar la corrida de vigilancia %s", corrida_id, exc_info=True)
    resumen["estado_corrida"] = estado_final
    return resumen


def encolar_vigilancia(
    conexion: psycopg.Connection,
    database_url: str,
    empresa_id: str,
    *,
    actor: Actor,
    zona: str,
    descubrir: bool = False,
    categorias: tuple[str, ...] = CATEGORIAS_POR_DEFECTO,
    urls_semilla: tuple = (),
    intervalo_horas: int = 1,
) -> dict[str, Any]:
    """Crea un job y lanza el ciclo en segundo plano. Respuesta inmediata (<100 ms)."""
    actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
    # Si el candado ya está tomado, 409 vía excepción de dominio.
    with candado(conexion) as libre:
        if not libre:
            raise TransicionInvalida(
                "Ya hay una revisión en curso (programada o de otra persona). Espera a que termine."
            )
        # Liberamos de inmediato: el hilo lo vuelve a tomar. Evita bloquear el request.
    job_id = mercado_jobs.crear_job(
        conexion, empresa_id, tipo="vigilancia", creado_por=actor.usuario_id,
        progreso={"fase": "en_cola", "fuentes_total": 0, "fuentes_hechas": 0},
    )

    def _worker() -> None:
        try:
            with psycopg.connect(database_url, autocommit=True) as conn:
                mercado_jobs.actualizar_job(
                    conn, empresa_id, job_id, estado="en_curso",
                    progreso={"fase": "iniciando", "fuentes_total": 0, "fuentes_hechas": 0},
                )
                with candado(conn) as libre2:
                    if not libre2:
                        mercado_jobs.actualizar_job(
                            conn, empresa_id, job_id, estado="fallida",
                            resumen={"error": "candado ocupado"}, terminar=True,
                        )
                        return

                    def _prog(p: dict) -> None:
                        mercado_jobs.actualizar_job(conn, empresa_id, job_id, progreso=p)

                    resumen = ejecutar_ciclo(
                        InteligenciaMercado(conn), empresa_id,
                        zona=zona, categorias=categorias, intervalo_horas=intervalo_horas,
                        descubrir=descubrir, urls_semilla=urls_semilla,
                        database_url=database_url, disparada_por=actor.usuario_id,
                        on_progreso=_prog,
                    )
                    mercado_jobs.actualizar_job(
                        conn, empresa_id, job_id,
                        estado=resumen.get("estado_corrida") or "ok",
                        progreso={
                            "fase": "listo",
                            "fuentes_total": resumen.get("eficiencia", {}).get("fuentes_total", 0),
                            "fuentes_hechas": resumen.get("fuentes_sincronizadas", 0),
                            "desde_cache": resumen.get("eficiencia", {}).get("desde_cache", 0),
                            "actualizadas": resumen.get("eficiencia", {}).get("actualizadas", 0),
                        },
                        resumen={k: v for k, v in resumen.items() if k != "corrida_id"},
                        terminar=True,
                    )
        except Exception as exc:  # noqa: BLE001
            _log.exception("job vigilancia %s", job_id)
            try:
                with psycopg.connect(database_url, autocommit=True) as conn:
                    mercado_jobs.actualizar_job(
                        conn, empresa_id, job_id, estado="fallida",
                        resumen={"error": str(exc)[:300]}, terminar=True,
                    )
            except Exception:  # noqa: BLE001
                mercado_jobs.actualizar_job(
                    None, empresa_id, job_id, estado="fallida",
                    resumen={"error": str(exc)[:300]}, terminar=True,
                )

    mercado_jobs.lanzar_en_hilo(f"vigilancia-job-{job_id}", _worker)
    return {
        "job_id": job_id,
        "estado": "en_cola",
        "aceptado": True,
        "modifica_precios": False,
        "mensaje": "Revisión en segundo plano. Consulta el progreso con el job_id.",
    }


def encolar_osint(
    conexion: psycopg.Connection,
    database_url: str,
    empresa_id: str,
    *,
    actor: Actor,
) -> dict[str, Any]:
    """Escaneo OSINT público en segundo plano."""
    actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
    job_id = mercado_jobs.crear_job(
        conexion, empresa_id, tipo="osint", creado_por=actor.usuario_id,
        progreso={"fase": "en_cola"},
    )
    usuario = actor.usuario_id

    def _worker() -> None:
        from .actividad_competencia import ActividadCompetencia
        from .osint_recolector import escanear_osint_publico
        try:
            with psycopg.connect(database_url, autocommit=True) as conn:
                mercado_jobs.actualizar_job(
                    conn, empresa_id, job_id, estado="en_curso",
                    progreso={"fase": "escaneando"},
                )
                # Actor de sistema: el hilo no reutiliza el Actor HTTP.
                sist = actor_sistema(empresa_id)
                resumen = escanear_osint_publico(
                    ActividadCompetencia(conn), sist, empresa_id,
                )
                resumen["disparada_por"] = usuario
                mercado_jobs.actualizar_job(
                    conn, empresa_id, job_id, estado="ok",
                    progreso={"fase": "listo", "senales": resumen.get("senales_creadas", 0)},
                    resumen=resumen, terminar=True,
                )
        except Exception as exc:  # noqa: BLE001
            _log.exception("job osint %s", job_id)
            try:
                with psycopg.connect(database_url, autocommit=True) as conn:
                    mercado_jobs.actualizar_job(
                        conn, empresa_id, job_id, estado="fallida",
                        resumen={"error": str(exc)[:300]}, terminar=True,
                    )
            except Exception:  # noqa: BLE001
                mercado_jobs.actualizar_job(
                    None, empresa_id, job_id, estado="fallida",
                    resumen={"error": str(exc)[:300]}, terminar=True,
                )

    mercado_jobs.lanzar_en_hilo(f"osint-job-{job_id}", _worker)
    return {
        "job_id": job_id,
        "estado": "en_cola",
        "aceptado": True,
        "modifica_precios": False,
        "mensaje": "Escaneo OSINT en segundo plano.",
    }


def estado_ultima_corrida(mi: InteligenciaMercado, actor: Actor, empresa_id: str) -> dict:
    """Última corrida de vigilancia (manual o programada) para el panel operativo."""
    actor.exigir("ver_inteligencia_mercado", empresa_id, None)
    fila = mi.c.execute(
        "SELECT id, iniciada_en, terminada_en, disparada_por, estado, resumen "
        "FROM mi_vigilancia_corridas WHERE empresa_id = %s ORDER BY iniciada_en DESC LIMIT 1",
        (empresa_id,),
    ).fetchone()
    if fila is None:
        return {"ultima": None, "vigilancia_habilitada": configuracion_desde_entorno() is not None}
    return {
        "ultima": {
            "corrida_id": fila[0],
            "iniciada_en": fila[1].isoformat(),
            "terminada_en": fila[2].isoformat() if fila[2] else None,
            "disparada_por": fila[3],
            "estado": fila[4],
            "resumen": fila[5],
        },
        "vigilancia_habilitada": configuracion_desde_entorno() is not None,
    }


def aprobar_descubiertas(mi: InteligenciaMercado, actor: Actor, empresa_id: str, motivo: str,
                         fuente_ids: list[str] | None = None) -> dict:
    """La persona autorizada aprueba en bloque las fuentes que registró el sistema (todas, o solo las indicadas)."""
    actor.exigir("aprobar_fuente_mercado", empresa_id, None)
    if not (motivo or "").strip():
        raise TransicionInvalida("indica el motivo de la aprobación")
    filas = mi.c.execute(
        "SELECT id FROM mi_fuentes WHERE empresa_id = %s AND estado = 'pendiente' AND registrado_por = %s ORDER BY id",
        (empresa_id, SISTEMA)).fetchall()
    candidatas = [f[0] for f in filas if fuente_ids is None or f[0] in set(fuente_ids)]
    aprobadas, rechazadas = [], []
    for fid in candidatas:
        try:
            mi.aprobar_fuente(actor, empresa_id, fid, motivo)
            aprobadas.append(fid)
        except TransicionInvalida as e:
            rechazadas.append({"fuente_id": fid, "motivo": str(e)})
    return {"aprobadas": len(aprobadas), "rechazadas": rechazadas, "fuente_ids": aprobadas}


def parsear_horarios(texto: str | None) -> tuple[str, ...]:
    """«09:00,16:00» → ('09:00', '16:00') ordenados y sin repetir; entradas inválidas se ignoran."""
    validos = set()
    for parte in (texto or "").split(","):
        m = re.fullmatch(r"\s*([01]?\d|2[0-3]):([0-5]\d)\s*", parte)
        if m:
            validos.add(f"{int(m.group(1)):02d}:{m.group(2)}")
    return tuple(sorted(validos)) or HORARIOS_POR_DEFECTO


def _momentos(dia: datetime, horarios: tuple[str, ...]) -> list[datetime]:
    return [datetime.combine(dia.date(), hora_del_dia(int(h[:2]), int(h[3:])), tzinfo=ZONA_CHILE) for h in horarios]


def proximo_horario(ahora: datetime, horarios: tuple[str, ...]) -> datetime:
    """Siguiente franja estrictamente posterior a `ahora` (hora de Chile)."""
    ahora = ahora.astimezone(ZONA_CHILE)
    for m in _momentos(ahora, horarios):
        if m > ahora:
            return m
    return _momentos(ahora + timedelta(days=1), horarios)[0]


def ultimo_horario(ahora: datetime, horarios: tuple[str, ...]) -> datetime:
    """Última franja ya cumplida (hoy o, si aún no llega ninguna, la de cierre de ayer)."""
    ahora = ahora.astimezone(ZONA_CHILE)
    pasados = [m for m in _momentos(ahora, horarios) if m <= ahora]
    return pasados[-1] if pasados else _momentos(ahora - timedelta(days=1), horarios)[-1]


def _hay_recoleccion_desde(conexion: psycopg.Connection, empresa_id: str, desde: datetime) -> bool:
    return bool(conexion.execute(
        "SELECT 1 FROM mi_recolecciones WHERE empresa_id = %s AND creado_en >= %s LIMIT 1", (empresa_id, desde)).fetchone())


def _correr(conexion: psycopg.Connection, empresa_id: str, zona: str, categorias: tuple[str, ...], descubrir: bool,
            urls_semilla: tuple = (), *, database_url: str | None = None) -> None:
    with candado(conexion) as libre:
        if not libre:
            return  # otra instancia o una revisión manual ya está en curso
        r = ejecutar_ciclo(
            InteligenciaMercado(conexion), empresa_id, zona=zona, categorias=categorias,
            intervalo_horas=0, descubrir=descubrir, urls_semilla=urls_semilla,
            database_url=database_url,
        )
        _log.info("vigilancia_mercado fuentes=%s errores=%s pendientes=%s", r["fuentes_sincronizadas"],
                  len(r["errores"]), r["fuentes_pendientes_de_aprobacion"])
        for detalle in r["errores"][:5]:
            _log.warning("vigilancia_mercado aviso: %s", detalle[:300])
        diferidas = [d["categoria"] for d in r["descubrimiento"] if d.get("estado") == "diferida"]
        if diferidas:
            _log.warning("vigilancia_mercado descubrimiento diferido (servidores de mapas saturados): %s", ", ".join(diferidas))


def iniciar_hilo(database_url: str, empresa_id: str, *, zona: str, categorias: tuple[str, ...],
                 horarios: tuple[str, ...] = HORARIOS_POR_DEFECTO, urls_semilla: tuple[str, ...] = (),
                 espera_inicial_segundos: int = 60) -> threading.Thread:
    """Hilo de fondo: corre en cada franja horaria (hora de Chile). Si al arrancar se perdió la última franja (despliegue,
    reinicio), se pone al día de inmediato. Un candado de PostgreSQL evita ciclos dobles entre instancias."""
    def bucle():
        time.sleep(espera_inicial_segundos)
        primera_vez = True
        while True:
            ahora = datetime.now(ZONA_CHILE)
            try:
                if primera_vez:
                    ultimo = ultimo_horario(ahora, horarios)
                    with psycopg.connect(database_url, autocommit=True) as conexion:
                        # Registrar las fuentes certificadas es barato (sin red) y no depende de si hoy ya hubo lecturas:
                        # una versión nueva puede traer fuentes nuevas y no deben esperar a la próxima franja.
                        if urls_semilla:
                            registrar_semillas(InteligenciaMercado(conexion), actor_sistema(empresa_id), empresa_id, urls_semilla, zona)
                        if not _hay_recoleccion_desde(conexion, empresa_id, ultimo):
                            _correr(
                                conexion, empresa_id, zona, categorias, descubrir=True,
                                urls_semilla=urls_semilla, database_url=database_url,
                            )
                primera_vez = False
                franja = proximo_horario(datetime.now(ZONA_CHILE), horarios)
                time.sleep(max(1.0, (franja - datetime.now(ZONA_CHILE)).total_seconds()))
                with psycopg.connect(database_url, autocommit=True) as conexion:
                    _correr(
                        conexion, empresa_id, zona, categorias,
                        descubrir=franja.strftime("%H:%M") == horarios[0],
                        urls_semilla=urls_semilla, database_url=database_url,
                    )
            except Exception:  # noqa: BLE001 — el hilo no debe morir; el siguiente ciclo reintenta
                _log.exception("vigilancia de mercado")
                primera_vez = False
                time.sleep(300)

    hilo = threading.Thread(target=bucle, name="vigilancia-mercado", daemon=True)
    hilo.start()
    return hilo


def estado(mi: InteligenciaMercado, actor: Actor, empresa_id: str, *, ahora: datetime | None = None) -> dict:
    """Qué hizo la vigilancia: lo deja visible sin mirar los logs del servidor. Se arma con lo ya guardado (sin tablas nuevas)."""
    actor.exigir("ver_inteligencia_mercado", empresa_id, None)
    ahora = (ahora or datetime.now(ZONA_CHILE)).astimezone(ZONA_CHILE)
    cfg = configuracion_desde_entorno()
    horarios = (cfg or {}).get("horarios") or HORARIOS_POR_DEFECTO
    por_estado = dict(mi.c.execute("SELECT estado, count(*) FROM mi_fuentes WHERE empresa_id = %s GROUP BY estado", (empresa_id,)).fetchall())
    rec = dict(mi.c.execute(
        "SELECT estado, count(*) FROM mi_recolecciones WHERE empresa_id = %s AND creado_en > now() - interval '24 hours' GROUP BY estado",
        (empresa_id,)).fetchall())
    ultima = mi.c.execute("SELECT max(creado_en) FROM mi_recolecciones WHERE empresa_id = %s", (empresa_id,)).fetchone()[0]
    error = mi.c.execute(
        "SELECT creado_en, error_detalle FROM mi_recolecciones WHERE empresa_id = %s AND error_detalle IS NOT NULL "
        "ORDER BY creado_en DESC LIMIT 1", (empresa_id,)).fetchone()
    senales = mi.c.execute("SELECT count(*), count(*) FILTER (WHERE requiere_revision AND estado_revision = 'pendiente') "
                           "FROM mi_senales WHERE empresa_id = %s", (empresa_id,)).fetchone()
    corrida = estado_ultima_corrida(mi, actor, empresa_id)
    return {
        "habilitada": cfg is not None, "horarios": list(horarios), "zona": (cfg or {}).get("zona"),
        "proxima_franja": proximo_horario(ahora, tuple(horarios)).isoformat() if cfg is not None else None,
        "ultima_recoleccion": ultima.astimezone(ZONA_CHILE).isoformat() if ultima else None,
        "fuentes": {"aprobadas": int(por_estado.get("aprobada", 0)), "pendientes": int(por_estado.get("pendiente", 0)),
                    "suspendidas": int(por_estado.get("suspendida", 0)), "revocadas": int(por_estado.get("revocada", 0))},
        "recolecciones_24h": {k: int(rec.get(k, 0)) for k in ("ejecutada", "diferida", "fallida", "suspendida")},
        "senales": {"total": int(senales[0]), "en_revision": int(senales[1])},
        "ultimo_error": None if error is None else {"en": error[0].astimezone(ZONA_CHILE).isoformat(), "detalle": (error[1] or "")[:200]},
        "ultima_corrida": corrida["ultima"],
        "vigilancia_habilitada": corrida["vigilancia_habilitada"],
    }


def configuracion_desde_entorno() -> dict | None:
    """None si no está habilitada (MERCADO_VIGILANCIA=1). Zona, categorías y franjas horarias (hora de Chile) vienen del entorno."""
    if os.environ.get("MERCADO_VIGILANCIA") != "1":
        return None
    cats = tuple(c.strip() for c in os.environ.get("MERCADO_CATEGORIAS", "").split(",") if c.strip()) or CATEGORIAS_POR_DEFECTO
    return {"zona": os.environ.get("MERCADO_ZONA", "Chillán").strip() or "Chillán", "categorias": cats,
            "horarios": parsear_horarios(os.environ.get("MERCADO_HORARIOS")),
            "urls_semilla": cargar_semillas_archivo() + tuple(u.strip() for u in os.environ.get("MERCADO_URLS_SEMILLA", "").split(",") if u.strip().startswith("https://"))}
