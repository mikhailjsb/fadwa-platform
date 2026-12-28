"""Persistencia de eventos de seguridad del canal público, bloqueo de IP y tasa en PostgreSQL.

Nunca debe tumbar la petición: todo fallido se registra en log y se continúa.
Incluye auto-bloqueo progresivo de IP (`sistema:autoban`) sin intervención manual.
"""
from __future__ import annotations

import logging
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any

_log = logging.getLogger("servicio.seguridad")

TIPOS_VALIDOS = frozenset({
    "pin_invalido", "pin_bloqueado_ip", "mesa_bloqueada", "limite_tasa",
    "ip_bloqueada", "origen_invalido", "mesa_inactiva", "monto_excedido",
    "qr_invalido", "geo_fuera_zona", "escaner", "alerta_umbral",
    "pin_incorrecto", "mesa_ocupada", "qr_cerrado",
    "autoban_ip", "geo_bloqueado", "circuit_breaker_mesa", "saturacion_sucursal",
})

# Eventos abusivos que alimentan el auto-ban progresivo (puntaje 10 min).
TIPOS_AUTOBAN = frozenset({
    "pin_invalido", "pin_bloqueado_ip", "limite_tasa", "origen_invalido",
    "qr_invalido", "escaner", "geo_bloqueado", "monto_excedido",
})

TIPOS_ACCION_AUTONOMA = frozenset({
    "autoban_ip", "geo_bloqueado", "circuit_breaker_mesa", "saturacion_sucursal",
})

_LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost", "::ffff:127.0.0.1"})

_SEVERIDAD_POR_TIPO = {
    "mesa_bloqueada": "critica",
    "circuit_breaker_mesa": "critica",
    "saturacion_sucursal": "critica",
    "autoban_ip": "alta",
    "geo_bloqueado": "alta",
    "pin_bloqueado_ip": "alta",
    "ip_bloqueada": "alta",
    "origen_invalido": "alta",
    "limite_tasa": "media",
    "monto_excedido": "media",
    "mesa_inactiva": "media",
    "qr_invalido": "media",
    "pin_invalido": "media",
    "pin_incorrecto": "media",
    "alerta_umbral": "alta",
    "geo_fuera_zona": "baja",
    "escaner": "baja",
    "mesa_ocupada": "baja",
    "qr_cerrado": "baja",
}

# Regiones chilenas cercanas a Fadwa (Ñuble / Biobío) — telemetría no bloqueante.
_REGIONES_LOCALES = frozenset({
    "ñuble", "nuble", "biobío", "biobio", "bío-bío", "bio-bio",
    "08", "16", "viii", "xvi",
})


def severidad_de(tipo: str, *, override: str | None = None) -> str:
    if override in ("baja", "media", "alta", "critica"):
        return override
    return _SEVERIDAD_POR_TIPO.get(tipo, "media")


def es_loopback(ip: str | None) -> bool:
    """True para localhost / loopback — nunca se auto-bloquean."""
    if not ip:
        return False
    v = ip.strip().lower()
    if v in _LOOPBACK:
        return True
    if v.startswith("127."):
        return True
    return False


def ip_elegible_autoban(ip: str | None) -> bool:
    """Solo IPs reales (v4/v6) no-loopback; ignora peers de prueba (`testclient`)."""
    if not ip or es_loopback(ip):
        return False
    import ipaddress
    try:
        ipaddress.ip_address(ip.strip())
        return True
    except ValueError:
        return False


def autoban_activo() -> bool:
    return (os.environ.get("PUBLIC_AUTOBAN_ACTIVO") or "1").strip() not in ("0", "false", "False", "no", "off")


def autoban_puntaje_umbral() -> int:
    try:
        return max(1, int(os.environ.get("PUBLIC_AUTOBAN_PUNTAJE") or "12"))
    except ValueError:
        return 12


def paises_permitidos() -> list[str] | None:
    """Lista ISO-2 permitidos; None = política desactivada (cadena vacía)."""
    raw = os.environ.get("PUBLIC_GEO_PAISES_PERMITIDOS")
    if raw is None:
        return ["CL"]
    texto = raw.strip()
    if texto == "":
        return None
    return [p.strip().upper() for p in texto.split(",") if p.strip()]


def pais_permitido(pais: str | None) -> bool:
    """False solo si hay país no vacío fuera de la lista permitida."""
    permitidos = paises_permitidos()
    if permitidos is None:
        return True
    if not pais or not str(pais).strip():
        return True
    return str(pais).strip().upper() in permitidos


def max_abiertos_sucursal() -> int:
    try:
        return max(0, int(os.environ.get("PUBLIC_QR_MAX_ABIERTOS_SUCURSAL") or "30"))
    except ValueError:
        return 30


def minutos_autoban_por_reincidencias(reincidencias: int) -> int:
    """0 → 30 min; 1 → 6 h; 2+ → 24 h."""
    if reincidencias <= 0:
        return 30
    if reincidencias == 1:
        return 6 * 60
    return 24 * 60


def geo_fuera_zona(pais: str | None, region: str | None) -> tuple[bool, str]:
    """True si el origen parece fuera de Ñuble/Biobío/CL. Devuelve (fuera, severidad)."""
    if not pais:
        return False, "baja"
    p = pais.strip().upper()
    if p and p not in ("CL", "CHL", "CHILE"):
        return True, "media"
    if p in ("CL", "CHL", "CHILE") and region:
        r = region.strip().lower()
        if r and r not in _REGIONES_LOCALES and not any(x in r for x in ("ñuble", "nuble", "biob", "bío")):
            return True, "baja"
    return False, "baja"


def limpiar_ips_expiradas(conexion) -> int:
    """Desactiva bloqueos cuyo `bloqueada_hasta` ya pasó. Ignora fallos."""
    if not conexion:
        return 0
    try:
        filas = conexion.execute(
            "UPDATE ips_bloqueadas_publico SET activa = FALSE "
            "WHERE activa = TRUE AND bloqueada_hasta IS NOT NULL AND bloqueada_hasta <= NOW() "
            "RETURNING id"
        ).fetchall()
        if hasattr(conexion, "commit"):
            try:
                conexion.commit()
            except Exception:
                pass
        return len(filas or [])
    except Exception as exc:  # noqa: BLE001
        _log.warning("fallo_limpiar_ips_expiradas err=%s", exc)
        return 0


def registrar_evento(
    conexion,
    *,
    tipo: str,
    ip: str,
    sucursal_id: str | None = None,
    pais: str | None = None,
    region: str | None = None,
    ciudad: str | None = None,
    ruta: str | None = None,
    mesa_id: str | None = None,
    mesa_etiqueta: str | None = None,
    detalle: str | None = None,
    puntaje: int = 1,
    bloqueado: bool = False,
    user_agent: str | None = None,
    severidad: str | None = None,
    evaluar_autoban: bool = True,
) -> None:
    """Inserta un evento; si falla, solo loguea. Tras abuso, evalúa auto-ban."""
    try:
        sev = severidad_de(tipo, override=severidad)
        conexion.execute(
            "INSERT INTO eventos_seguridad_publica "
            "(sucursal_id, tipo, severidad, ip, pais, region, ciudad, ruta, mesa_id, "
            "mesa_etiqueta, detalle, puntaje, bloqueado, user_agent) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                sucursal_id, tipo, sev, (ip or "desconocida")[:64],
                (pais or None), (region or None), (ciudad or None),
                (ruta or None) and ruta[:200],
                mesa_id, mesa_etiqueta,
                (detalle or None) and str(detalle)[:500],
                int(puntaje), bool(bloqueado),
                (user_agent or None) and user_agent[:300],
            ),
        )
        if hasattr(conexion, "commit"):
            try:
                conexion.commit()
            except Exception:
                pass
        if sev in ("alta", "critica"):
            _webhook_alerta({
                "tipo": tipo, "severidad": sev, "ip": ip, "pais": pais,
                "region": region, "ciudad": ciudad, "ruta": ruta,
                "mesa_id": mesa_id, "bloqueado": bloqueado, "detalle": detalle,
            })
        if evaluar_autoban and tipo in TIPOS_AUTOBAN:
            intentar_autoban(
                conexion,
                ip=ip,
                sucursal_id=sucursal_id,
                pais=pais,
                region=region,
                ciudad=ciudad,
                ruta=ruta,
                user_agent=user_agent,
            )
    except Exception as exc:  # noqa: BLE001 — nunca tumbar la petición
        _log.warning("fallo_persistir_evento_seguridad tipo=%s ip=%s err=%s", tipo, ip, exc)


def intentar_autoban(
    conexion,
    *,
    ip: str,
    sucursal_id: str | None = None,
    pais: str | None = None,
    region: str | None = None,
    ciudad: str | None = None,
    ruta: str | None = None,
    user_agent: str | None = None,
) -> dict | None:
    """Si el puntaje 10m supera el umbral, bloquea la IP de forma progresiva.

    Nunca bloquea loopback. Limpia bloqueos vencidos antes de decidir.
    """
    if not conexion or not autoban_activo():
        return None
    ip_k = (ip or "").strip()
    if not ip_elegible_autoban(ip_k):
        return None
    try:
        limpiar_ips_expiradas(conexion)
        if ip_esta_bloqueada(conexion, ip_k):
            return None
        umbral = autoban_puntaje_umbral()
        tipos = tuple(sorted(TIPOS_AUTOBAN))
        fila = conexion.execute(
            "SELECT COALESCE(SUM(puntaje), 0) FROM eventos_seguridad_publica "
            "WHERE ip = %s AND tipo = ANY(%s) "
            "AND creado_en >= NOW() - interval '10 minutes'",
            (ip_k[:64], list(tipos)),
        ).fetchone()
        puntaje_10m = int(fila[0]) if fila else 0
        if puntaje_10m < umbral:
            return None
        prev = conexion.execute(
            "SELECT COUNT(*) FROM eventos_seguridad_publica "
            "WHERE ip = %s AND tipo = 'autoban_ip' "
            "AND creado_en >= NOW() - interval '24 hours'",
            (ip_k[:64],),
        ).fetchone()
        reincidencias = int(prev[0]) if prev else 0
        minutos = minutos_autoban_por_reincidencias(reincidencias)
        motivo = f"Auto-bloqueo progresivo ({minutos} min, puntaje {puntaje_10m}/10m)"
        resultado = bloquear_ip(
            conexion,
            ip_k,
            motivo=motivo,
            creado_por="sistema:autoban",
            minutos=minutos,
        )
        sev = "critica" if reincidencias >= 2 else "alta"
        registrar_evento(
            conexion,
            tipo="autoban_ip",
            ip=ip_k,
            sucursal_id=sucursal_id,
            pais=pais,
            region=region,
            ciudad=ciudad,
            ruta=ruta,
            detalle=motivo,
            puntaje=puntaje_10m,
            bloqueado=True,
            severidad=sev,
            user_agent=user_agent,
            evaluar_autoban=False,
        )
        _log.warning(
            "autoban_ip ip=%s minutos=%s puntaje_10m=%s reincidencias=%s",
            ip_k, minutos, puntaje_10m, reincidencias,
        )
        return {**resultado, "minutos": minutos, "puntaje_10m": puntaje_10m, "reincidencias": reincidencias}
    except Exception as exc:  # noqa: BLE001
        _log.warning("fallo_autoban ip=%s err=%s", ip, exc)
        return None


def ip_esta_bloqueada(conexion, ip: str) -> bool:
    if not ip or not conexion:
        return False
    try:
        limpiar_ips_expiradas(conexion)
        fila = conexion.execute(
            "SELECT 1 FROM ips_bloqueadas_publico "
            "WHERE ip = %s AND activa = TRUE "
            "AND (bloqueada_hasta IS NULL OR bloqueada_hasta > NOW()) "
            "LIMIT 1",
            (ip,),
        ).fetchone()
        return fila is not None
    except Exception as exc:  # noqa: BLE001
        _log.warning("fallo_consulta_ip_bloqueada ip=%s err=%s", ip, exc)
        return False


def bloquear_ip(
    conexion,
    ip: str,
    *,
    motivo: str,
    creado_por: str,
    minutos: int | None = None,
) -> dict:
    hasta = None
    if minutos and int(minutos) > 0:
        hasta_fila = conexion.execute(
            "SELECT NOW() + make_interval(mins => %s)", (int(minutos),)
        ).fetchone()
        hasta = hasta_fila[0] if hasta_fila else None
    conexion.execute(
        "INSERT INTO ips_bloqueadas_publico (ip, motivo, bloqueada_hasta, creado_por, activa) "
        "VALUES (%s, %s, %s, %s, TRUE) "
        "ON CONFLICT (ip) DO UPDATE SET "
        "motivo = EXCLUDED.motivo, bloqueada_hasta = EXCLUDED.bloqueada_hasta, "
        "creado_por = EXCLUDED.creado_por, creado_en = NOW(), activa = TRUE",
        (ip[:64], motivo[:500], hasta, creado_por[:120]),
    )
    return {"ip": ip, "motivo": motivo, "bloqueada_hasta": hasta.isoformat() if hasta else None, "activa": True}


def desbloquear_ip(conexion, ip: str) -> bool:
    fila = conexion.execute(
        "UPDATE ips_bloqueadas_publico SET activa = FALSE "
        "WHERE ip = %s AND activa = TRUE RETURNING id",
        (ip,),
    ).fetchone()
    return fila is not None


def _webhook_alerta(payload: dict) -> None:
    url = (os.environ.get("SECURITY_ALERT_WEBHOOK_URL") or "").strip()
    if not url:
        return

    def _enviar() -> None:
        try:
            import json
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                url, data=data, method="POST",
                headers={"Content-Type": "application/json", "User-Agent": "fadwa-seguridad/1"},
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                resp.read()
        except Exception as exc:  # noqa: BLE001
            _log.warning("fallo_webhook_alerta_seguridad err=%s", exc)

    threading.Thread(target=_enviar, name="sec-webhook", daemon=True).start()


# ---------------------------------------------------------------------------
# Rate limit persistente (PostgreSQL) con fallback en memoria
# ---------------------------------------------------------------------------

_memoria_tasa: dict[tuple[str, int], int] = {}
_memoria_lock = threading.Lock()


def incrementar_tasa(
    conexion,
    clave: str,
    *,
    ventana_s: int = 60,
    maximo: int,
    ahora: float | None = None,
) -> tuple[bool, int]:
    """Incrementa el contador de la clave en el bucket actual.

    Devuelve (permitido, segundos_de_espera). Si maximo <= 0, siempre permite.
    Sin conexión usable, cae a memoria (pruebas unitarias).
    """
    if maximo <= 0:
        return True, 0
    ahora_f = time.time() if ahora is None else float(ahora)
    bucket = int(ahora_f) // int(ventana_s)
    espera = max(1, int(ventana_s) - (int(ahora_f) % int(ventana_s)))

    if conexion is not None:
        try:
            fila = conexion.execute(
                "INSERT INTO limites_tasa_publico (clave, ventana_inicio, conteo, actualizado_en) "
                "VALUES (%s, %s, 1, NOW()) "
                "ON CONFLICT (clave, ventana_inicio) DO UPDATE SET "
                "conteo = limites_tasa_publico.conteo + 1, actualizado_en = NOW() "
                "RETURNING conteo",
                (clave[:200], bucket),
            ).fetchone()
            conteo = int(fila[0]) if fila else 1
            if hasattr(conexion, "commit"):
                try:
                    conexion.commit()
                except Exception:
                    pass
            if conteo > maximo:
                return False, espera
            return True, 0
        except Exception as exc:  # noqa: BLE001
            _log.warning("fallo_tasa_persistente clave=%s err=%s; fallback memoria", clave, exc)

    with _memoria_lock:
        k = (clave, bucket)
        _memoria_tasa[k] = _memoria_tasa.get(k, 0) + 1
        # Limpieza simple
        if len(_memoria_tasa) > 20000:
            viejos = [kk for kk in _memoria_tasa if kk[1] < bucket - 2]
            for kk in viejos:
                del _memoria_tasa[kk]
        if _memoria_tasa[k] > maximo:
            return False, espera
        return True, 0


def leer_conteo_tasa(conexion, clave: str, *, ventana_s: int = 600, ahora: float | None = None) -> int:
    """Suma conteos de la clave en la ventana deslizante aproximada por buckets."""
    ahora_f = time.time() if ahora is None else float(ahora)
    bucket = int(ahora_f) // int(ventana_s)
    if conexion is not None:
        try:
            fila = conexion.execute(
                "SELECT COALESCE(SUM(conteo), 0) FROM limites_tasa_publico "
                "WHERE clave = %s AND ventana_inicio >= %s",
                (clave[:200], bucket - 1),
            ).fetchone()
            return int(fila[0]) if fila else 0
        except Exception:
            pass
    with _memoria_lock:
        return sum(v for (k, b), v in _memoria_tasa.items() if k == clave and b >= bucket - 1)


def capas_proteccion() -> dict[str, Any]:
    permitidos = paises_permitidos()
    return {
        "edge_lockdown_activo": bool((os.environ.get("EDGE_SHARED_SECRET") or "").strip()),
        "rate_limit_persistente": True,
        "max_monto_qr_clp": int(os.environ.get("PUBLIC_QR_MAX_MONTO_CLP") or "150000"),
        "expiracion_qr_min": int(os.environ.get("PUBLIC_QR_EXPIRA_MINUTOS") or "20"),
        "webhook_alertas_activo": bool((os.environ.get("SECURITY_ALERT_WEBHOOK_URL") or "").strip()),
        "autoban_activo": autoban_activo(),
        "autoban_puntaje": autoban_puntaje_umbral(),
        "autoban_progresion": "30m → 6h → 24h",
        "paises_permitidos": permitidos if permitidos is not None else [],
        "geo_enforcement_activo": permitidos is not None,
        "max_abiertos_sucursal": max_abiertos_sucursal(),
    }
