"""Consultas de observabilidad y mutaciones de bloqueo IP para el canal público."""
from __future__ import annotations

import math
from typing import Any

from ..core.permisos import Actor
from . import eventos_seguridad

ACCION_VER = "ver_seguridad_publica"
ACCION_GESTIONAR = "gestionar_seguridad_publica"


def observabilidad(
    conexion,
    actor: Actor,
    empresa_id: str,
    *,
    horas: int = 24,
    tipo: str | None = None,
    severidad: str | None = None,
    buscar: str | None = None,
    pagina: int = 1,
    por_pagina: int = 20,
) -> dict:
    actor.exigir(ACCION_VER, empresa_id, None)
    horas = max(1, min(int(horas or 24), 168))
    pagina = max(1, int(pagina or 1))
    por_pagina = max(1, min(int(por_pagina or 20), 100))
    offset = (pagina - 1) * por_pagina

    filtros = ["creado_en >= NOW() - make_interval(hours => %s)"]
    params: list[Any] = [horas]
    if tipo:
        filtros.append("tipo = %s")
        params.append(tipo)
    if severidad:
        filtros.append("severidad = %s")
        params.append(severidad)
    if buscar:
        filtros.append("(ip ILIKE %s OR mesa_id ILIKE %s OR mesa_etiqueta ILIKE %s OR detalle ILIKE %s)")
        like = f"%{buscar.strip()}%"
        params.extend([like, like, like, like])
    where = " AND ".join(filtros)

    total = conexion.execute(
        f"SELECT COUNT(*) FROM eventos_seguridad_publica WHERE {where}", params,
    ).fetchone()[0]

    eventos = conexion.execute(
        f"SELECT id, creado_en, sucursal_id, tipo, severidad, ip, pais, region, ciudad, "
        f"ruta, mesa_id, mesa_etiqueta, detalle, puntaje, bloqueado, user_agent "
        f"FROM eventos_seguridad_publica WHERE {where} "
        f"ORDER BY creado_en DESC LIMIT %s OFFSET %s",
        [*params, por_pagina, offset],
    ).fetchall()

    resumen = _resumen(conexion, horas)
    top_ips = _top_ips(conexion, horas)
    origenes = _origenes_geo(conexion, horas)
    ips_bloq = _ips_bloqueadas(conexion)
    alertas = _alertas_activas(conexion)

    return {
        "resumen": {**resumen, "alertas_activas": alertas},
        "top_ips": top_ips,
        "origenes_geo": origenes,
        "ips_bloqueadas": ips_bloq,
        "eventos": {
            "items": [_fila_evento(e) for e in eventos],
            "total": total,
            "pagina": pagina,
            "paginas": max(1, math.ceil(total / por_pagina)),
            "por_pagina": por_pagina,
        },
        "capas": eventos_seguridad.capas_proteccion(),
    }


def _fila_evento(e) -> dict:
    return {
        "id": e[0],
        "creado_en": e[1].isoformat() if e[1] else None,
        "sucursal_id": e[2],
        "tipo": e[3],
        "severidad": e[4],
        "ip": e[5],
        "pais": e[6],
        "region": e[7],
        "ciudad": e[8],
        "ruta": e[9],
        "mesa_id": e[10],
        "mesa_etiqueta": e[11],
        "detalle": e[12],
        "puntaje": e[13],
        "bloqueado": e[14],
        "user_agent": e[15],
    }


def _resumen(conexion, horas: int) -> dict:
    tipos_auto = list(eventos_seguridad.TIPOS_ACCION_AUTONOMA)
    fila = conexion.execute(
        "SELECT "
        "COUNT(*) AS total, "
        "COUNT(*) FILTER (WHERE bloqueado) AS bloqueados, "
        "COUNT(*) FILTER (WHERE tipo IN ('pin_invalido', 'pin_incorrecto')) AS fallos_pin, "
        "COUNT(*) FILTER (WHERE tipo = 'limite_tasa') AS rate_limits, "
        "COUNT(*) FILTER (WHERE tipo = 'geo_fuera_zona') AS fuera_zona, "
        "COUNT(*) FILTER (WHERE tipo = ANY(%s)) AS acciones_autonomas "
        "FROM eventos_seguridad_publica "
        "WHERE creado_en >= NOW() - make_interval(hours => %s)",
        (tipos_auto, horas),
    ).fetchone()
    activas = conexion.execute(
        "SELECT COUNT(*) FROM ips_bloqueadas_publico "
        "WHERE activa AND (bloqueada_hasta IS NULL OR bloqueada_hasta > NOW())"
    ).fetchone()[0]
    ultima = conexion.execute(
        "SELECT id, creado_en, tipo, severidad, ip, detalle, mesa_id "
        "FROM eventos_seguridad_publica "
        "WHERE tipo = ANY(%s) "
        "ORDER BY creado_en DESC LIMIT 1",
        (tipos_auto,),
    ).fetchone()
    ultima_accion = None
    if ultima:
        ultima_accion = {
            "id": ultima[0],
            "creado_en": ultima[1].isoformat() if ultima[1] else None,
            "tipo": ultima[2],
            "severidad": ultima[3],
            "ip": ultima[4],
            "detalle": ultima[5],
            "mesa_id": ultima[6],
        }
    return {
        "total_eventos": fila[0] if fila else 0,
        "bloqueados_24h": fila[1] if fila else 0,
        "fallos_pin_24h": fila[2] if fila else 0,
        "rate_limits_24h": fila[3] if fila else 0,
        "ips_bloqueadas_activas": activas,
        "fuera_zona_24h": fila[4] if fila else 0,
        "acciones_autonomas_24h": fila[5] if fila else 0,
        "ultima_accion_autonoma": ultima_accion,
    }


def _top_ips(conexion, horas: int) -> list[dict]:
    filas = conexion.execute(
        "SELECT ip, COUNT(*) AS n, "
        "COUNT(*) FILTER (WHERE bloqueado) AS bloqueados, "
        "MAX(pais) AS pais, MAX(region) AS region, MAX(ciudad) AS ciudad, "
        "MAX(creado_en) AS ultimo "
        "FROM eventos_seguridad_publica "
        "WHERE creado_en >= NOW() - make_interval(hours => %s) "
        "GROUP BY ip ORDER BY n DESC LIMIT 10",
        (horas,),
    ).fetchall()
    bloqueadas = {
        r[0] for r in conexion.execute(
            "SELECT ip FROM ips_bloqueadas_publico "
            "WHERE activa AND (bloqueada_hasta IS NULL OR bloqueada_hasta > NOW())"
        ).fetchall()
    }
    return [
        {
            "ip": f[0],
            "conteo": f[1],
            "bloqueados": f[2],
            "pais": f[3],
            "region": f[4],
            "ciudad": f[5],
            "ultimo": f[6].isoformat() if f[6] else None,
            "is_blocked": f[0] in bloqueadas,
        }
        for f in filas
    ]


def _origenes_geo(conexion, horas: int) -> list[dict]:
    filas = conexion.execute(
        "SELECT COALESCE(pais, '—') AS pais, COALESCE(region, '—') AS region, "
        "COALESCE(ciudad, '—') AS ciudad, COUNT(*) AS n "
        "FROM eventos_seguridad_publica "
        "WHERE creado_en >= NOW() - make_interval(hours => %s) "
        "GROUP BY 1, 2, 3 ORDER BY n DESC LIMIT 30",
        (horas,),
    ).fetchall()
    return [{"pais": f[0], "region": f[1], "ciudad": f[2], "conteo": f[3]} for f in filas]


def _ips_bloqueadas(conexion) -> list[dict]:
    filas = conexion.execute(
        "SELECT ip, motivo, bloqueada_hasta, creado_por, creado_en "
        "FROM ips_bloqueadas_publico "
        "WHERE activa AND (bloqueada_hasta IS NULL OR bloqueada_hasta > NOW()) "
        "ORDER BY creado_en DESC LIMIT 100"
    ).fetchall()
    return [
        {
            "ip": f[0],
            "motivo": f[1],
            "bloqueada_hasta": f[2].isoformat() if f[2] else None,
            "creado_por": f[3],
            "creado_en": f[4].isoformat() if f[4] else None,
        }
        for f in filas
    ]


def _alertas_activas(conexion) -> list[dict]:
    filas = conexion.execute(
        "SELECT id, creado_en, tipo, severidad, ip, detalle, mesa_id "
        "FROM eventos_seguridad_publica "
        "WHERE severidad IN ('alta', 'critica') "
        "AND creado_en >= NOW() - interval '1 hour' "
        "ORDER BY creado_en DESC LIMIT 20"
    ).fetchall()
    return [
        {
            "id": f[0],
            "creado_en": f[1].isoformat() if f[1] else None,
            "tipo": f[2],
            "severidad": f[3],
            "ip": f[4],
            "detalle": f[5],
            "mesa_id": f[6],
        }
        for f in filas
    ]


def bloquear(
    conexion,
    actor: Actor,
    empresa_id: str,
    *,
    ip: str,
    motivo: str,
    minutos: int | None = None,
) -> dict:
    actor.exigir(ACCION_GESTIONAR, empresa_id, None)
    ip = (ip or "").strip()
    if not ip or len(ip) > 64:
        from ..cafeteria.operacion import TransicionInvalida
        raise TransicionInvalida("IP inválida")
    motivo = (motivo or "bloqueo manual").strip()[:500] or "bloqueo manual"
    mins = None if minutos in (None, 0, "0", "") else int(minutos)
    r = eventos_seguridad.bloquear_ip(
        conexion, ip, motivo=motivo, creado_por=actor.usuario_id, minutos=mins,
    )
    eventos_seguridad.registrar_evento(
        conexion,
        tipo="ip_bloqueada",
        ip=ip,
        detalle=motivo,
        bloqueado=True,
        severidad="alta",
    )
    return r


def desbloquear(conexion, actor: Actor, empresa_id: str, ip: str) -> dict:
    actor.exigir(ACCION_GESTIONAR, empresa_id, None)
    ok = eventos_seguridad.desbloquear_ip(conexion, ip.strip())
    return {"ip": ip, "desbloqueada": ok}
