"""Consulta pública «Mis puntos» Club Fadwa (sin sesión de staff).

Identificación por celular E.164, RUN o código socio. Rate-limit vía IP del
middleware público cuando esté disponible; no expone PII más allá de la ficha
del propio socio consultado.
"""
from __future__ import annotations

import json
import re

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..public import limite as limite_publico
from ..rutas import comun
from .fidelizacion_ledger import PESOS_POR_PUNTO
from .operacion import TransicionInvalida, _id
from .run_cl import normalizar_run, parece_run
from .telefono_cl import es_telefono_cl, normalizar_telefono_cl

router = APIRouter(prefix="/publico/club")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConsentimientoBody(_Estricto):
    q: str = Field(min_length=2, max_length=80)
    consentimiento_whatsapp: StrictBool


def _limitador(request: Request) -> limite_publico.LimitadorPublico:
    lim = getattr(request.app.state, "limite_publico", None)
    if lim is None:
        lim = limite_publico.LimitadorPublico()
        request.app.state.limite_publico = lim
    return lim


def _monitor_abuso(request: Request) -> limite_publico.MonitorAbusoPublico:
    mon = getattr(request.app.state, "monitor_abuso_publico", None)
    if mon is None:
        mon = limite_publico.MonitorAbusoPublico()
        request.app.state.monitor_abuso_publico = mon
    return mon


def _limitar_lectura(request: Request) -> None:
    ctx = comun.contexto_cliente_publico(request)
    ip = ctx["ip"]
    permitido, espera = _limitador(request).permitir_lectura(ip)
    if not permitido:
        _monitor_abuso(request).registrar(
            ip, "limite_tasa", ruta=request.url.path,
            pais=ctx.get("pais"), region=ctx.get("region"), ciudad=ctx.get("ciudad"),
        )
        raise HTTPException(
            status_code=429,
            detail={"codigo": "limite_tasa", "detalle": "demasiadas solicitudes"},
            headers={"Retry-After": str(espera)},
        )


def _limitar_escritura(request: Request) -> None:
    ctx = comun.contexto_cliente_publico(request)
    ip = ctx["ip"]
    permitido, espera = _limitador(request).permitir_pedido(ip)
    if not permitido:
        _monitor_abuso(request).registrar(
            ip, "limite_tasa", ruta=request.url.path,
            pais=ctx.get("pais"), region=ctx.get("region"), ciudad=ctx.get("ciudad"),
        )
        raise HTTPException(
            status_code=429,
            detail={"codigo": "limite_tasa", "detalle": "demasiadas solicitudes"},
            headers={"Retry-After": str(espera)},
        )


def _empresa(request: Request) -> str:
    config = request.app.state.configuracion
    empresa_id = (getattr(config, "empresa_id", None) or "").strip()
    if not empresa_id:
        raise HTTPException(status_code=503, detail="EMPRESA_ID no configurada")
    return empresa_id


def _buscar_socio(cx, empresa_id: str, q: str):
    texto = (q or "").strip()
    if len(texto) < 2:
        raise TransicionInvalida("indica celular, RUN o código de socio")
    if es_telefono_cl(texto) or re.sub(r"\D", "", texto).startswith(("9", "56", "569")):
        try:
            e164 = normalizar_telefono_cl(texto)
        except TransicionInvalida:
            e164 = None
        if e164:
            fila = cx.execute(
                "SELECT id FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND telefono_e164 = %s",
                (empresa_id, e164),
            ).fetchone()
            if fila:
                return fila[0]
            fila = cx.execute(
                "SELECT id FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND identificador = %s",
                (empresa_id, e164.lower()),
            ).fetchone()
            if fila:
                return fila[0]
    if parece_run(texto):
        try:
            run = normalizar_run(texto)
            fila = cx.execute(
                "SELECT id FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND run_normalizado = %s",
                (empresa_id, run),
            ).fetchone()
            if fila:
                return fila[0]
        except TransicionInvalida:
            pass
    codigo = texto.upper()
    fila = cx.execute(
        "SELECT id FROM fidelizacion_socios "
        "WHERE empresa_id = %s AND upper(codigo_socio) = %s",
        (empresa_id, codigo),
    ).fetchone()
    if fila:
        return fila[0]
    return None


def _ficha_publica(cx, empresa_id: str, socio_id: str) -> dict:
    fila = cx.execute(
        """
        SELECT id, nombre, nivel, saldo_puntos, codigo_socio,
               consentimiento_whatsapp, telefono_e164
        FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s
        """,
        (empresa_id, socio_id),
    ).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="no encontramos esa ficha")
    saldo = int(fila[3] or 0)
    por_vencer = cx.execute(
        """
        SELECT COALESCE(SUM(puntos_disponibles), 0)
        FROM fidelizacion_lotes_puntos
        WHERE empresa_id = %s AND socio_id = %s
          AND puntos_disponibles > 0
          AND vence_en > clock_timestamp()
          AND vence_en <= clock_timestamp() + interval '30 days'
        """,
        (empresa_id, socio_id),
    ).fetchone()[0]
    movs = cx.execute(
        """
        SELECT tipo, puntos, motivo, creado_en
        FROM fidelizacion_movimientos
        WHERE empresa_id = %s AND socio_id = %s
        ORDER BY creado_en DESC LIMIT 30
        """,
        (empresa_id, socio_id),
    ).fetchall()
    tel = fila[6] or ""
    enmascarado = None
    if tel.startswith("+569") and len(tel) == 12:
        enmascarado = "+569****" + tel[-4:]
    return {
        "socio_id": fila[0],
        "nombre": fila[1],
        "nivel": fila[2],
        "saldo_puntos": saldo,
        "equivalente_pesos_clp": saldo * PESOS_POR_PUNTO,
        "puntos_por_vencer_30d": int(por_vencer or 0),
        "codigo_socio": fila[4],
        "consentimiento_whatsapp": bool(fila[5]),
        "telefono_enmascarado": enmascarado,
        "cartola": [
            {
                "tipo": m[0],
                "puntos": int(m[1]),
                "motivo": m[2],
                "fecha": m[3].isoformat() if m[3] else None,
            }
            for m in movs
        ],
    }


@router.get("/mis-puntos", dependencies=[Depends(_limitar_lectura)])
def mis_puntos(
    request: Request,
    q: str = Query(min_length=2, max_length=80),
    conexion=Depends(comun.conexion),
) -> dict:
    empresa_id = _empresa(request)
    try:
        with conexion.transaction():
            sid = _buscar_socio(conexion, empresa_id, q)
            if sid is None:
                raise HTTPException(status_code=404, detail="no encontramos esa ficha")
            return _ficha_publica(conexion, empresa_id, sid)
    except TransicionInvalida as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.post("/consentimiento", dependencies=[Depends(_limitar_escritura)])
def consentimiento(
    request: Request,
    datos: ConsentimientoBody,
    conexion=Depends(comun.conexion),
) -> dict:
    empresa_id = _empresa(request)
    try:
        with conexion.transaction():
            sid = _buscar_socio(conexion, empresa_id, datos.q)
            if sid is None:
                raise HTTPException(status_code=404, detail="no encontramos esa ficha")
            wa = bool(datos.consentimiento_whatsapp)
            fila = conexion.execute(
                """
                UPDATE fidelizacion_socios SET
                  consentimiento_whatsapp = %s,
                  consentimiento_whatsapp_en = CASE WHEN %s THEN clock_timestamp() ELSE NULL END,
                  actualizado_en = clock_timestamp()
                WHERE empresa_id = %s AND id = %s
                RETURNING id, consentimiento_whatsapp, consentimiento_whatsapp_en
                """,
                (wa, wa, empresa_id, sid),
            ).fetchone()
            conexion.execute(
                "INSERT INTO fidelizacion_identidad_eventos "
                "(empresa_id, id, tipo, socio_id, actor, datos) "
                "VALUES (%s, %s, 'consentimiento_whatsapp', %s, %s, %s::jsonb)",
                (empresa_id, _id("FIE"), sid, "publico",
                 json.dumps({"consentimiento": wa, "origen": "mis-puntos"})),
            )
            return {
                "socio_id": fila[0],
                "consentimiento_whatsapp": bool(fila[1]),
                "consentimiento_whatsapp_en": fila[2].isoformat() if fila[2] else None,
            }
    except TransicionInvalida as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
