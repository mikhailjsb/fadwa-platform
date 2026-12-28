"""Persistencia de eventos de seguridad del canal público, bloqueo de IP y tasa en PostgreSQL.

Nunca debe tumbar la petición: todo fallido se registra en log y se continúa.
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
})

_SEVERIDAD_POR_TIPO = {
    "mesa_bloqueada": "critica",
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
) -> None:
    """Inserta un evento; si falla, solo loguea."""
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
    except Exception as exc:  # noqa: BLE001 — nunca tumbar la petición
        _log.warning("fallo_persistir_evento_seguridad tipo=%s ip=%s err=%s", tipo, ip, exc)


def ip_esta_bloqueada(conexion, ip: str) -> bool:
    if not ip or not conexion:
        return False
    try:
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
    return {
        "edge_lockdown_activo": bool((os.environ.get("EDGE_SHARED_SECRET") or "").strip()),
        "rate_limit_persistente": True,
        "max_monto_qr_clp": int(os.environ.get("PUBLIC_QR_MAX_MONTO_CLP") or "150000"),
        "expiracion_qr_min": int(os.environ.get("PUBLIC_QR_EXPIRA_MINUTOS") or "20"),
        "webhook_alertas_activo": bool((os.environ.get("SECURITY_ALERT_WEBHOOK_URL") or "").strip()),
    }
