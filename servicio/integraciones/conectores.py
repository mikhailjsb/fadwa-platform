"""Adaptadores de conectores externos y procesador de outbox transaccional."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ..core.permisos import Actor
from . import cliente_seguro as seg

_log = logging.getLogger("servicio.integraciones")

PROVEEDORES = ("getnet", "sii_dte", "nubox", "google_oauth", "eventos_web")
RUT_EMISOR_DEFAULT = "76000009-7"
IVA_RATE = Decimal("0.19")

NOMBRES_UI = {
    "getnet": "Getnet POS",
    "sii_dte": "SII / DTE Boleta",
    "nubox": "Nubox Contabilidad",
    "google_oauth": "Google OAuth",
    "eventos_web": "API Eventos Web",
}


class ErrorIntegracion(Exception):
    def __init__(self, mensaje: str, *, estado: int = 400):
        super().__init__(mensaje)
        self.estado = estado


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _asegurar_filas(c, empresa_id: str) -> None:
    for p in PROVEEDORES:
        c.execute(
            "INSERT INTO integraciones_config (empresa_id, proveedor) VALUES (%s, %s) "
            "ON CONFLICT (empresa_id, proveedor) DO NOTHING",
            (empresa_id, p),
        )


def _fila_config(c, empresa_id: str, proveedor: str) -> dict[str, Any] | None:
    row = c.execute(
        "SELECT id, empresa_id, proveedor, modo, endpoint_url, credenciales_cifradas, "
        "credenciales_huella, activo, circuito_estado, fallos_consecutivos, "
        "circuito_abierto_hasta, ultimo_check_en, ultimo_check_ok, ultimo_error, actualizado_en "
        "FROM integraciones_config WHERE empresa_id = %s AND proveedor = %s",
        (empresa_id, proveedor),
    ).fetchone()
    if not row:
        return None
    keys = (
        "id", "empresa_id", "proveedor", "modo", "endpoint_url", "credenciales_cifradas",
        "credenciales_huella", "activo", "circuito_estado", "fallos_consecutivos",
        "circuito_abierto_hasta", "ultimo_check_en", "ultimo_check_ok", "ultimo_error", "actualizado_en",
    )
    return dict(zip(keys, row))


def _publico_config(fila: dict[str, Any]) -> dict[str, Any]:
    """Vista segura: nunca incluye credenciales_cifradas ni secretos."""
    return {
        "proveedor": fila["proveedor"],
        "nombre": NOMBRES_UI.get(fila["proveedor"], fila["proveedor"]),
        "modo": fila["modo"],
        "endpoint_url": fila["endpoint_url"],
        "activo": bool(fila["activo"]),
        "tiene_credenciales": bool(fila.get("credenciales_cifradas")),
        "credenciales_mascara": seg.enmascarar_huella(fila.get("credenciales_huella")),
        "circuito_estado": fila["circuito_estado"],
        "fallos_consecutivos": fila["fallos_consecutivos"],
        "circuito_abierto_hasta": (
            fila["circuito_abierto_hasta"].isoformat()
            if fila.get("circuito_abierto_hasta") and hasattr(fila["circuito_abierto_hasta"], "isoformat")
            else fila.get("circuito_abierto_hasta")
        ),
        "ultimo_check_en": (
            fila["ultimo_check_en"].isoformat()
            if fila.get("ultimo_check_en") and hasattr(fila["ultimo_check_en"], "isoformat")
            else fila.get("ultimo_check_en")
        ),
        "ultimo_check_ok": fila.get("ultimo_check_ok"),
        "ultimo_error": fila.get("ultimo_error"),
        "actualizado_en": (
            fila["actualizado_en"].isoformat()
            if fila.get("actualizado_en") and hasattr(fila["actualizado_en"], "isoformat")
            else fila.get("actualizado_en")
        ),
    }


def estado_conectores(c, actor: Actor, empresa_id: str) -> dict:
    actor.exigir("ver_integraciones", empresa_id, None)
    _asegurar_filas(c, empresa_id)
    filas = []
    for p in PROVEEDORES:
        f = _fila_config(c, empresa_id, p)
        if f:
            filas.append(_publico_config(f))
    return {"conectores": filas}


def configurar(
    c, actor: Actor, empresa_id: str, proveedor: str, datos: dict[str, Any],
) -> dict:
    actor.exigir("configurar_integraciones", empresa_id, None)
    if proveedor not in PROVEEDORES:
        raise ErrorIntegracion("proveedor desconocido", estado=404)
    _asegurar_filas(c, empresa_id)
    modo = (datos.get("modo") or "simulado").strip().lower()
    if modo not in ("simulado", "sandbox", "produccion"):
        raise ErrorIntegracion("modo inválido")
    endpoint = (datos.get("endpoint_url") or "").strip() or None
    if endpoint:
        try:
            # DNS estricto solo en producción (sandboxes de CI a veces resuelven a 198.18/15).
            endpoint = seg.validar_url_externa(
                endpoint, proveedor=proveedor, modo=modo,
                resolver_dns=(modo == "produccion"),
            )
        except seg.UrlInsegura as exc:
            raise ErrorIntegracion(str(exc)) from exc

    creds = datos.get("credenciales")
    cifrado = None
    huella = None
    if creds:
        if not isinstance(creds, dict):
            raise ErrorIntegracion("credenciales debe ser un objeto")
        limpios = {str(k): str(v) for k, v in creds.items() if v not in (None, "")}
        if limpios:
            cifrado = seg.cifrar_credenciales(limpios)
            huella = seg.huella_credenciales(limpios)

    activo = datos.get("activo")
    sets = ["modo = %s", "actualizado_en = NOW()"]
    params: list[Any] = [modo]
    if endpoint is not None or "endpoint_url" in datos:
        sets.append("endpoint_url = %s")
        params.append(endpoint)
    if cifrado is not None:
        sets.append("credenciales_cifradas = %s")
        params.append(cifrado)
        sets.append("credenciales_huella = %s")
        params.append(huella)
    if activo is not None:
        sets.append("activo = %s")
        params.append(bool(activo))
    params.extend([empresa_id, proveedor])
    c.execute(
        f"UPDATE integraciones_config SET {', '.join(sets)} "
        "WHERE empresa_id = %s AND proveedor = %s",
        params,
    )
    return _publico_config(_fila_config(c, empresa_id, proveedor))  # type: ignore[arg-type]


def _persistir_circuito(c, empresa_id: str, proveedor: str, circ: dict) -> None:
    abierto_hasta = circ.get("circuito_abierto_hasta")
    if isinstance(abierto_hasta, (int, float)):
        abierto_hasta = datetime.fromtimestamp(abierto_hasta, tz=timezone.utc)
    c.execute(
        "UPDATE integraciones_config SET circuito_estado = %s, fallos_consecutivos = %s, "
        "circuito_abierto_hasta = %s, actualizado_en = NOW() "
        "WHERE empresa_id = %s AND proveedor = %s",
        (
            circ.get("circuito_estado", "cerrado"),
            int(circ.get("fallos_consecutivos") or 0),
            abierto_hasta,
            empresa_id, proveedor,
        ),
    )


def probar(c, actor: Actor, empresa_id: str, proveedor: str, *, transport=None) -> dict:
    actor.exigir("configurar_integraciones", empresa_id, None)
    if proveedor not in PROVEEDORES:
        raise ErrorIntegracion("proveedor desconocido", estado=404)
    _asegurar_filas(c, empresa_id)
    fila = _fila_config(c, empresa_id, proveedor)
    assert fila is not None
    circ = {
        "circuito_estado": fila["circuito_estado"],
        "fallos_consecutivos": fila["fallos_consecutivos"],
        "circuito_abierto_hasta": (
            fila["circuito_abierto_hasta"].timestamp()
            if fila.get("circuito_abierto_hasta") and hasattr(fila["circuito_abierto_hasta"], "timestamp")
            else fila.get("circuito_abierto_hasta")
        ),
    }
    ok = False
    detalle = ""
    try:
        if fila["modo"] == "simulado" or not fila["activo"]:
            # Contrato simulado: valida config local sin martillar al proveedor.
            if fila["modo"] == "produccion" and fila["endpoint_url"]:
                seg.validar_url_externa(fila["endpoint_url"], proveedor=proveedor, modo="produccion")
            ok = True
            detalle = "contrato simulado válido" if fila["modo"] == "simulado" else "configuración inactiva validada"
        else:
            url = fila["endpoint_url"]
            if not url:
                raise ErrorIntegracion("falta endpoint_url para healthcheck")
            seg.validar_url_externa(url, proveedor=proveedor, modo=fila["modo"])
            creds = seg.descifrar_credenciales(fila.get("credenciales_cifradas"))
            headers = {"Accept": "application/json", "User-Agent": "FadwaIntegraciones/1.0"}
            if creds.get("api_key"):
                headers["Authorization"] = f"Bearer {creds['api_key']}"
            resp = seg.solicitar_con_resiliencia(
                "GET", url, headers=headers, circuito=circ, transport=transport, max_reintentos=1,
            )
            ok = 200 <= resp.status_code < 500
            detalle = f"HTTP {resp.status_code}"
            _persistir_circuito(c, empresa_id, proveedor, circ)
    except seg.CircuitoAbierto as exc:
        detalle = str(exc)
        ok = False
    except (seg.UrlInsegura, ErrorIntegracion, Exception) as exc:  # noqa: BLE001
        detalle = str(exc)[:400]
        ok = False
        circ.update(seg.circuito_tras_fallo(circ.get("fallos_consecutivos", 0), circ.get("circuito_estado", "cerrado")))
        _persistir_circuito(c, empresa_id, proveedor, circ)

    c.execute(
        "UPDATE integraciones_config SET ultimo_check_en = NOW(), ultimo_check_ok = %s, "
        "ultimo_error = %s, actualizado_en = NOW() WHERE empresa_id = %s AND proveedor = %s",
        (ok, None if ok else detalle, empresa_id, proveedor),
    )
    return {"ok": ok, "proveedor": proveedor, "detalle": detalle, "circuito": circ}


def encolar_outbox(
    c, empresa_id: str, proveedor: str, tipo_evento: str,
    payload: dict, idempotency_key: str, *, max_intentos: int = 5,
) -> dict:
    """Inserta en outbox; si la clave ya existe, devuelve el registro existente (idempotente)."""
    existente = c.execute(
        "SELECT id, estado, intentos, creado_en FROM integraciones_outbox "
        "WHERE empresa_id = %s AND proveedor = %s AND idempotency_key = %s",
        (empresa_id, proveedor, idempotency_key),
    ).fetchone()
    if existente:
        return {
            "id": existente[0], "estado": existente[1], "intentos": existente[2],
            "duplicado": True, "idempotency_key": idempotency_key,
        }
    row = c.execute(
        "INSERT INTO integraciones_outbox "
        "(empresa_id, proveedor, tipo_evento, idempotency_key, payload, max_intentos) "
        "VALUES (%s, %s, %s, %s, %s::jsonb, %s) "
        "RETURNING id, estado, intentos, creado_en",
        (empresa_id, proveedor, tipo_evento, idempotency_key, json.dumps(payload, ensure_ascii=False), max_intentos),
    ).fetchone()
    return {
        "id": row[0], "estado": row[1], "intentos": row[2],
        "duplicado": False, "idempotency_key": idempotency_key,
    }


def intent_getnet(c, actor: Actor, empresa_id: str, datos: dict, *, idempotency_key: str) -> dict:
    actor.exigir("configurar_integraciones", empresa_id, None)
    _asegurar_filas(c, empresa_id)
    monto = datos.get("monto_clp")
    try:
        monto_i = int(monto)
    except (TypeError, ValueError) as exc:
        raise ErrorIntegracion("monto_clp inválido") from exc
    if monto_i <= 0:
        raise ErrorIntegracion("monto_clp debe ser positivo")
    referencia = (datos.get("referencia") or "").strip() or f"GTN-{uuid.uuid4().hex[:12]}"
    payload = {
        "monto_clp": monto_i,
        "referencia": referencia,
        "moneda": "CLP",
        "descripcion": (datos.get("descripcion") or "Cobro POS")[:200],
    }
    fila = _fila_config(c, empresa_id, "getnet")
    item = encolar_outbox(c, empresa_id, "getnet", "cobro_getnet", payload, idempotency_key)
    despachado = False
    if fila and fila["activo"] and fila["modo"] in ("sandbox", "produccion") and not item.get("duplicado"):
        # Despacho inmediato best-effort; si falla queda en cola.
        res = procesar_outbox(c, actor, empresa_id, limite=1, solo_id=item["id"])
        despachado = bool(res.get("completados"))
    return {"intent": item, "despachado": despachado, "payload": payload}


def boleta_dte(c, actor: Actor, empresa_id: str, datos: dict, *, idempotency_key: str) -> dict:
    """Arma boleta electrónica tipo 39 y la encola (POS no espera al SII)."""
    actor.exigir("configurar_integraciones", empresa_id, None)
    items = datos.get("items") or []
    if not isinstance(items, list) or not items:
        raise ErrorIntegracion("items requeridos")
    detalle = []
    neto = Decimal("0")
    for it in items:
        nombre = str(it.get("nombre") or it.get("glosa") or "Ítem")[:80]
        try:
            cantidad = Decimal(str(it.get("cantidad") or 1))
            precio = Decimal(str(it.get("precio_unitario_clp") or it.get("precio") or 0))
        except Exception as exc:
            raise ErrorIntegracion("ítem con cantidad/precio inválido") from exc
        if cantidad <= 0 or precio < 0:
            raise ErrorIntegracion("cantidad/precio inválidos")
        sub = (cantidad * precio).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        neto += sub
        detalle.append({
            "nombre": nombre,
            "cantidad": float(cantidad),
            "precio_unitario_clp": int(precio),
            "subtotal_clp": int(sub),
        })
    iva = (neto * IVA_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    total = neto + iva
    folio = datos.get("folio") or int(time.time()) % 10_000_000
    payload = {
        "tipo_dte": 39,
        "rut_emisor": (datos.get("rut_emisor") or RUT_EMISOR_DEFAULT),
        "folio": int(folio),
        "neto_clp": int(neto),
        "iva_clp": int(iva),
        "total_clp": int(total),
        "items": detalle,
        "referencia_venta": (datos.get("referencia_venta") or "")[:80] or None,
    }
    item = encolar_outbox(c, empresa_id, "sii_dte", "emitir_boleta_dte", payload, idempotency_key)
    return {"boleta": payload, "outbox": item}


def sincronizar_nubox(c, actor: Actor, empresa_id: str, datos: dict, *, idempotency_key: str) -> dict:
    actor.exigir("configurar_integraciones", empresa_id, None)
    tipo = (datos.get("tipo") or "venta").strip().lower()
    if tipo not in ("venta", "compra"):
        raise ErrorIntegracion("tipo debe ser venta o compra")
    try:
        monto = int(datos.get("monto_clp") or 0)
    except (TypeError, ValueError) as exc:
        raise ErrorIntegracion("monto_clp inválido") from exc
    if monto <= 0:
        raise ErrorIntegracion("monto_clp debe ser positivo")
    payload = {
        "tipo": tipo,
        "monto_clp": monto,
        "glosa": (datos.get("glosa") or f"Asiento {tipo}")[:200],
        "fecha": (datos.get("fecha") or _ahora().date().isoformat()),
        "referencia": (datos.get("referencia") or "")[:80] or None,
        "cuenta_debe": datos.get("cuenta_debe") or ("1110" if tipo == "venta" else "2100"),
        "cuenta_haber": datos.get("cuenta_haber") or ("4100" if tipo == "venta" else "1100"),
    }
    item = encolar_outbox(c, empresa_id, "nubox", "asiento_nubox", payload, idempotency_key)
    return {"comprobante": payload, "outbox": item}


def listar_outbox(
    c, actor: Actor, empresa_id: str, *, estado: str | None = None,
    proveedor: str | None = None, pagina: int = 1, por_pagina: int = 20,
) -> dict:
    actor.exigir("ver_integraciones", empresa_id, None)
    pagina = max(1, int(pagina or 1))
    por_pagina = min(100, max(1, int(por_pagina or 20)))
    where = ["empresa_id = %s"]
    params: list[Any] = [empresa_id]
    if estado:
        where.append("estado = %s")
        params.append(estado)
    if proveedor:
        where.append("proveedor = %s")
        params.append(proveedor)
    clause = " AND ".join(where)
    (total,) = c.execute(f"SELECT count(*) FROM integraciones_outbox WHERE {clause}", params).fetchone()
    offset = (pagina - 1) * por_pagina
    rows = c.execute(
        f"SELECT id, proveedor, tipo_evento, idempotency_key, estado, intentos, max_intentos, "
        f"proximo_intento_en, ultimo_error, creado_en, completado_en "
        f"FROM integraciones_outbox WHERE {clause} "
        f"ORDER BY creado_en DESC LIMIT %s OFFSET %s",
        params + [por_pagina, offset],
    ).fetchall()
    items = []
    for r in rows:
        items.append({
            "id": r[0], "proveedor": r[1], "tipo_evento": r[2], "idempotency_key": r[3],
            "estado": r[4], "intentos": r[5], "max_intentos": r[6],
            "proximo_intento_en": r[7].isoformat() if r[7] and hasattr(r[7], "isoformat") else r[7],
            "ultimo_error": r[8],
            "creado_en": r[9].isoformat() if r[9] and hasattr(r[9], "isoformat") else r[9],
            "completado_en": r[10].isoformat() if r[10] and hasattr(r[10], "isoformat") else r[10],
        })
    paginas = max(1, math.ceil(total / por_pagina)) if total else 1
    resumen = {
        "pendientes": c.execute(
            "SELECT count(*) FROM integraciones_outbox WHERE empresa_id = %s AND estado = 'pendiente'",
            (empresa_id,),
        ).fetchone()[0],
        "completados": c.execute(
            "SELECT count(*) FROM integraciones_outbox WHERE empresa_id = %s AND estado = 'completado'",
            (empresa_id,),
        ).fetchone()[0],
        "fallidos": c.execute(
            "SELECT count(*) FROM integraciones_outbox WHERE empresa_id = %s AND estado = 'fallo_permanente'",
            (empresa_id,),
        ).fetchone()[0],
    }
    return {
        "items": items,
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "paginas": paginas,
        "resumen": resumen,
    }


def _despachar_evento(c, fila_cfg: dict | None, item: dict, *, transport=None) -> dict:
    """Ejecuta el envío real o simulado según modo. Retorna respuesta JSON-serializable."""
    modo = (fila_cfg or {}).get("modo") or "simulado"
    if modo == "simulado" or not (fila_cfg or {}).get("activo"):
        return {
            "simulado": True,
            "proveedor": item["proveedor"],
            "tipo_evento": item["tipo_evento"],
            "ok": True,
            "recibido_en": _ahora().isoformat(),
        }
    url = (fila_cfg or {}).get("endpoint_url")
    if not url:
        raise ErrorIntegracion("sin endpoint_url para despacho en vivo")
    seg.validar_url_externa(url, proveedor=item["proveedor"], modo=modo)
    creds = seg.descifrar_credenciales((fila_cfg or {}).get("credenciales_cifradas"))
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "FadwaIntegraciones/1.0"}
    if creds.get("api_key"):
        headers["Authorization"] = f"Bearer {creds['api_key']}"
    circ = {
        "circuito_estado": (fila_cfg or {}).get("circuito_estado") or "cerrado",
        "fallos_consecutivos": (fila_cfg or {}).get("fallos_consecutivos") or 0,
        "circuito_abierto_hasta": None,
    }
    resp = seg.solicitar_con_resiliencia(
        "POST", url,
        headers=headers,
        json_body=item["payload"],
        idempotency_key=item["idempotency_key"],
        circuito=circ,
        transport=transport,
    )
    _persistir_circuito(c, item["empresa_id"], item["proveedor"], circ)
    if resp.status_code >= 500 or resp.status_code == 429:
        raise ErrorIntegracion(f"proveedor respondió HTTP {resp.status_code}", estado=502)
    try:
        cuerpo = resp.json()
    except Exception:
        cuerpo = {"raw": (resp.text or "")[:500]}
    return {"ok": True, "http": resp.status_code, "cuerpo": cuerpo}


def procesar_outbox(
    c, actor: Actor, empresa_id: str, *, limite: int = 20, solo_id: int | None = None, transport=None,
) -> dict:
    actor.exigir("procesar_outbox_integraciones", empresa_id, None)
    limite = min(100, max(1, int(limite or 20)))
    completados = fallidos = reintentos = 0
    procesados = 0

    # Transacción por lote: FOR UPDATE SKIP LOCKED solo es seguro dentro de una TX.
    with c.transaction():
        if solo_id:
            filas = c.execute(
                "SELECT id, empresa_id, proveedor, tipo_evento, idempotency_key, payload, "
                "estado, intentos, max_intentos "
                "FROM integraciones_outbox "
                "WHERE id = %s AND empresa_id = %s AND estado IN ('pendiente', 'en_proceso') "
                "FOR UPDATE SKIP LOCKED",
                (solo_id, empresa_id),
            ).fetchall()
        else:
            filas = c.execute(
                "SELECT id, empresa_id, proveedor, tipo_evento, idempotency_key, payload, "
                "estado, intentos, max_intentos "
                "FROM integraciones_outbox "
                "WHERE empresa_id = %s AND estado = 'pendiente' AND proximo_intento_en <= NOW() "
                "ORDER BY proximo_intento_en, id "
                "FOR UPDATE SKIP LOCKED LIMIT %s",
                (empresa_id, limite),
            ).fetchall()

        for r in filas:
            item = {
                "id": r[0], "empresa_id": r[1], "proveedor": r[2], "tipo_evento": r[3],
                "idempotency_key": r[4],
                "payload": r[5] if isinstance(r[5], dict) else json.loads(r[5] or "{}"),
                "estado": r[6], "intentos": r[7], "max_intentos": r[8],
            }
            c.execute(
                "UPDATE integraciones_outbox SET estado = 'en_proceso', intentos = intentos + 1 "
                "WHERE id = %s",
                (item["id"],),
            )
            cfg = _fila_config(c, empresa_id, item["proveedor"])
            try:
                respuesta = _despachar_evento(c, cfg, item, transport=transport)
                c.execute(
                    "UPDATE integraciones_outbox SET estado = 'completado', respuesta = %s::jsonb, "
                    "completado_en = NOW(), ultimo_error = NULL WHERE id = %s",
                    (json.dumps(respuesta, ensure_ascii=False), item["id"]),
                )
                completados += 1
            except Exception as exc:  # noqa: BLE001
                intentos = item["intentos"] + 1
                err = str(exc)[:500]
                if intentos >= item["max_intentos"]:
                    c.execute(
                        "UPDATE integraciones_outbox SET estado = 'fallo_permanente', ultimo_error = %s "
                        "WHERE id = %s",
                        (err, item["id"]),
                    )
                    fallidos += 1
                else:
                    backoff = seg._backoff_segundos(intentos)
                    c.execute(
                        "UPDATE integraciones_outbox SET estado = 'pendiente', ultimo_error = %s, "
                        "proximo_intento_en = NOW() + make_interval(secs => %s) WHERE id = %s",
                        (err, float(backoff), item["id"]),
                    )
                    reintentos += 1
            procesados += 1
    return {"procesados": procesados, "completados": completados, "reintentos": reintentos, "fallidos": fallidos}


def reintentar_outbox(c, actor: Actor, empresa_id: str, outbox_id: int) -> dict:
    actor.exigir("procesar_outbox_integraciones", empresa_id, None)
    row = c.execute(
        "SELECT id, estado FROM integraciones_outbox WHERE id = %s AND empresa_id = %s",
        (outbox_id, empresa_id),
    ).fetchone()
    if not row:
        raise ErrorIntegracion("ítem no encontrado", estado=404)
    if row[1] not in ("fallo_permanente", "pendiente"):
        raise ErrorIntegracion("solo se reintentan ítems fallidos o pendientes", estado=409)
    c.execute(
        "UPDATE integraciones_outbox SET estado = 'pendiente', proximo_intento_en = NOW(), "
        "ultimo_error = NULL WHERE id = %s",
        (outbox_id,),
    )
    return {"id": outbox_id, "estado": "pendiente"}


def reconciliar_webhook_getnet(
    c, empresa_id: str | None, payload: dict, *, referencia: str | None = None,
) -> dict:
    """Marca intents relacionados como completados de forma segura (idempotente)."""
    ref = referencia or payload.get("referencia") or payload.get("payment_id")
    if not ref:
        return {"reconciliado": False, "motivo": "sin referencia"}
    # Busca outbox pendiente/en_proceso con esa referencia en payload.
    if empresa_id:
        rows = c.execute(
            "SELECT id FROM integraciones_outbox "
            "WHERE proveedor = 'getnet' AND estado IN ('pendiente', 'en_proceso') "
            "AND empresa_id = %s "
            "AND (payload->>'referencia' = %s OR idempotency_key = %s) "
            "LIMIT 20",
            (empresa_id, str(ref), str(ref)),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT id FROM integraciones_outbox "
            "WHERE proveedor = 'getnet' AND estado IN ('pendiente', 'en_proceso') "
            "AND (payload->>'referencia' = %s OR idempotency_key = %s) "
            "LIMIT 20",
            (str(ref), str(ref)),
        ).fetchall()
    for (oid,) in rows:
        c.execute(
            "UPDATE integraciones_outbox SET estado = 'completado', completado_en = NOW(), "
            "respuesta = COALESCE(respuesta, '{}'::jsonb) || %s::jsonb WHERE id = %s",
            (json.dumps({"webhook": payload, "reconciliado": True}, ensure_ascii=False), oid),
        )
    return {"reconciliado": True, "items": len(rows), "referencia": str(ref)}


def eventos_publicos(c, empresa_id: str | None = None, *, limite: int = 30) -> dict:
    """Próximos eventos vigentes de Cafetería Fadwa para la landing."""
    limite = min(50, max(1, int(limite or 30)))
    params: list[Any] = []
    where = "estado = 'vigente' AND fecha_inicio >= NOW() - INTERVAL '1 day'"
    if empresa_id:
        where += " AND empresa_id = %s"
        params.append(empresa_id)
    params.append(limite)
    rows = c.execute(
        f"SELECT id, titulo, organizador, fecha_inicio, fecha_fin, zona, capacidad_publicada, url, sucursal_id "
        f"FROM mi_eventos_locales WHERE {where} "
        f"ORDER BY fecha_inicio ASC LIMIT %s",
        params,
    ).fetchall()
    eventos = []
    for r in rows:
        eventos.append({
            "id": r[0],
            "titulo": r[1],
            "organizador": r[2],
            "inicio": r[3].isoformat() if hasattr(r[3], "isoformat") else r[3],
            "fin": r[4].isoformat() if r[4] and hasattr(r[4], "isoformat") else r[4],
            "zona": r[5],
            "capacidad": r[6],
            "url": r[7],
            "sucursal_id": r[8],
        })
    # Fallback de marca si no hay filas (landing nunca queda vacía sin datos).
    if not eventos:
        eventos = [
            {
                "id": "fadwa-brand-default",
                "titulo": "Agenda Cafetería Fadwa",
                "organizador": "Cafetería Fadwa",
                "inicio": None,
                "fin": None,
                "zona": "America/Santiago",
                "capacidad": None,
                "url": None,
                "sucursal_id": None,
                "nota": "Sin eventos programados por ahora",
            }
        ]
    cuerpo = {"eventos": eventos, "generado_en": _ahora().isoformat()}
    etag = hashlib.sha256(json.dumps(cuerpo, sort_keys=True, default=str).encode()).hexdigest()[:32]
    return {"cuerpo": cuerpo, "etag": f'"{etag}"'}
