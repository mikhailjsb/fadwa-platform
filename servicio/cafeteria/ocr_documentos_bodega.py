"""Reconocimiento de facturas/guías/boletas para ingreso rápido a Bodega (visión Gemini).

No escribe inventario hasta `confirmar_documento`. Tope 8 MB, MIME estricto y
límite diario acumulado por sucursal (40). Sin GEMINI_API_KEY responde mensaje
claro (503), nunca un traceback.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from . import lotes
from .abastecimiento import Abastecimiento
from .importar_inventario import UNIDADES, _clave, id_insumo
from .importador_bodega import ROLES_IMPORTAR
from .lectura_documentos import _parecido, _normalizar_texto, catalogo_insumos
from .operacion import Nucleo, TransicionInvalida
from .. import documento
from ..core.permisos import Actor, Denegado, NoEncontrado
from ..facturas_proveedor import tipo_real

MAX_BYTES_OCR = 8 * 1024 * 1024
MIME_OK = frozenset({"image/jpeg", "image/png", "image/webp", "application/pdf"})
LIMITE_DIARIO = 40
TIMEOUT_GEMINI = 25.0
MODELOS_OCR = ("gemini-2.5-flash", "gemini-2.0-flash")
ACCION_RECONOCER = "reconocer_documento_bodega"
ACCION_CONFIRMAR = "confirmar_documento_bodega"

INSTRUCCIONES_OCR = """Eres un transcriptor de documentos comerciales chilenos
(factura, guía de despacho, boleta, cotización). Devuelve SOLO JSON válido con esta forma:
{
  "tipo_documento": "factura|guia_despacho|boleta|cotizacion|otro",
  "proveedor": {"nombre": "", "rut": "", "telefono": ""},
  "documento": {"folio": "", "fecha": "YYYY-MM-DD", "neto": 0, "iva": 0, "total": 0},
  "items": [
    {"descripcion_doc": "", "cantidad": 1, "unidad": "u|kg|g|l|ml", "precio_unitario": 0, "subtotal": 0}
  ]
}
Reglas: transcribe solo lo visible; si un dato no se lee, usa "" o 0.
Nunca inventes precios. Números sin separador de miles. Máximo 80 ítems."""


class OcrBodegaError(Exception):
    """Error controlado de reconocimiento/confirmación (se mapea a HTTP en la ruta)."""

    def __init__(self, mensaje: str, status: int = 400):
        super().__init__(mensaje)
        self.status = status


def _exigir_rol(actor: Actor, empresa_id: str) -> None:
    if not any(m.empresa_id == empresa_id and m.rol in ROLES_IMPORTAR for m in actor.membresias):
        raise Denegado("tu rol no permite el reconocimiento de documentos en bodega")


def _validar_archivo(contenido: bytes, tipo_mime: str | None, nombre: str | None) -> str:
    if not contenido:
        raise OcrBodegaError("el archivo está vacío")
    if len(contenido) > MAX_BYTES_OCR:
        raise OcrBodegaError("el archivo supera 8 MB")
    real = tipo_real(contenido)
    if real is None or real not in MIME_OK:
        raise OcrBodegaError("solo se aceptan JPG, PNG, WebP o PDF")
    declarado = (tipo_mime or "").lower().replace("image/jpg", "image/jpeg")
    if declarado and declarado not in ("application/octet-stream", "") and declarado not in MIME_OK:
        raise OcrBodegaError("tipo de archivo no permitido")
    if declarado in MIME_OK and declarado != real:
        # Desconfianza del MIME declarado si no cuadra con los bytes.
        if not (declarado.startswith("image/") and real.startswith("image/")):
            raise OcrBodegaError("el archivo no es del tipo que dice ser")
    _ = nombre  # reservado para logs futuros
    return real


def _conteo_diario(conexion, empresa_id: str, sucursal_id: str) -> int:
    fila = conexion.execute(
        "SELECT count(*) FROM auditoria_operaciones "
        "WHERE empresa_id = %s AND sucursal_id = %s AND accion = %s "
        "AND (creado_en AT TIME ZONE 'America/Santiago')::date "
        "= (clock_timestamp() AT TIME ZONE 'America/Santiago')::date",
        (empresa_id, sucursal_id, ACCION_RECONOCER),
    ).fetchone()
    return int(fila[0] if fila else 0)


def _exigir_cupo(conexion, empresa_id: str, sucursal_id: str) -> None:
    if _conteo_diario(conexion, empresa_id, sucursal_id) >= LIMITE_DIARIO:
        raise OcrBodegaError("límite diario de reconocimiento de documentos alcanzado", status=429)


def _json_de_texto(texto: str) -> dict:
    texto = (texto or "").strip()
    m = re.search(r"\{.*\}", texto, re.S)
    if not m:
        raise OcrBodegaError("la lectura automática no devolvió datos útiles", status=502)
    try:
        datos = json.loads(m.group(0))
    except json.JSONDecodeError as error:
        raise OcrBodegaError("la lectura automática no devolvió datos útiles", status=502) from error
    if not isinstance(datos, dict):
        raise OcrBodegaError("la lectura automática no devolvió datos útiles", status=502)
    return datos


def _llamar_gemini(contenido: bytes, mime: str) -> dict:
    clave = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not clave:
        raise OcrBodegaError("Falta configurar GEMINI_API_KEY en el servidor", status=503)
    cuerpo = {
        "systemInstruction": {"parts": [{"text": INSTRUCCIONES_OCR}]},
        "contents": [{"role": "user", "parts": [
            {"text": "Transcribe este documento comercial chileno."},
            {"inline_data": {"mime_type": mime, "data": base64.b64encode(contenido).decode()}},
        ]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    ultimo: Exception | None = None
    for modelo in MODELOS_OCR:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        try:
            with httpx.Client(timeout=TIMEOUT_GEMINI) as cliente:
                r = cliente.post(url, headers={"x-goog-api-key": clave}, json=cuerpo)
            if r.status_code >= 400:
                ultimo = OcrBodegaError(
                    f"el proveedor de visión respondió {r.status_code}",
                    status=502 if r.status_code >= 500 else 502,
                )
                continue
            payload = r.json()
            texto = "".join(
                p.get("text", "")
                for p in payload["candidates"][0]["content"]["parts"]
            )
            return _json_de_texto(texto)
        except OcrBodegaError as error:
            ultimo = error
        except (httpx.HTTPError, KeyError, IndexError, TypeError) as error:
            ultimo = OcrBodegaError("el proveedor de visión no respondió a tiempo", status=502)
            _ = error
            time.sleep(0.4)
    if isinstance(ultimo, OcrBodegaError):
        raise ultimo
    raise OcrBodegaError("el proveedor de visión no respondió a tiempo", status=502)


def _numero(valor: Any) -> Decimal | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float, Decimal)):
        return Decimal(str(valor))
    t = str(valor).strip().replace("$", "").replace(" ", "").replace(".", "").replace(",", ".")
    # Si venía con miles chilenos 12.500 → ya quitamos puntos; si era 12,5 → coma a punto.
    # Rehacer con cuidado: preferir parseo simple.
    t = str(valor).strip().replace("$", "").replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?", t):
        t = t.replace(".", "").replace(",", ".")
    elif "," in t and "." not in t:
        t = t.replace(",", ".")
    try:
        return Decimal(t)
    except (InvalidOperation, ValueError):
        return None


def _unidad_ok(unidad: str | None) -> str:
    u = (unidad or "u").strip().casefold()
    if u in UNIDADES or u in {"kg", "l", "caja", "pack", "bolsa"}:
        return u
    return "u"


def _tokens(texto: str) -> set[str]:
    return {t for t in _normalizar_texto(texto).split() if t and not t.isdigit()}


def _parecido_ocr(a: str, b: str) -> float:
    """Similitud tolerante a envases (1L, x12) que el matching estricto de recepción descarta."""
    if not a or not b:
        return 0.0
    base = _parecido(a, b)
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return base
    jaccard = len(ta & tb) / len(ta | tb)
    contiguo = 0.0
    sa, sb = " ".join(sorted(ta)), " ".join(sorted(tb))
    if sa in sb or sb in sa:
        contiguo = 0.85 if min(len(sa), len(sb)) >= 4 else 0.0
    # Cobertura del nombre del catálogo dentro de la descripción del documento.
    cobertura = len(ta & tb) / len(tb) if tb else 0.0
    return max(base, jaccard, contiguo, cobertura * 0.95)


def _mapear_item(catalogo: list[dict], descripcion: str) -> dict:
    nombre_n = _normalizar_texto(descripcion)
    mejor, score = None, 0.0
    for item in catalogo:
        s = max(
            _parecido_ocr(nombre_n, _normalizar_texto(item.get("nombre"))),
            _parecido_ocr(nombre_n, _normalizar_texto(item.get("insumo_id"))) * 0.95,
        )
        if s > score:
            mejor, score = item, s
    if mejor is None or score < 0.35:
        return {
            "insumo_sugerido_id": None,
            "insumo_sugerido_nombre": None,
            "confianza": 0.0,
        }
    return {
        "insumo_sugerido_id": mejor["insumo_id"],
        "insumo_sugerido_nombre": mejor["nombre"],
        "confianza": round(min(1.0, float(score)), 3),
    }


def _normalizar_extraccion(bruto: dict, catalogo: list[dict]) -> dict:
    tipo = str(bruto.get("tipo_documento") or "otro").strip().casefold()
    if tipo in ("guia", "guía", "guia despacho", "guía de despacho"):
        tipo = "guia_despacho"
    if tipo not in ("factura", "guia_despacho", "boleta", "cotizacion", "otro"):
        tipo = "otro"
    prov = bruto.get("proveedor") if isinstance(bruto.get("proveedor"), dict) else {}
    doc = bruto.get("documento") if isinstance(bruto.get("documento"), dict) else {}
    items_in = bruto.get("items") if isinstance(bruto.get("items"), list) else []
    items = []
    for raw in items_in[:80]:
        if not isinstance(raw, dict):
            continue
        desc = str(raw.get("descripcion_doc") or raw.get("descripcion") or "").strip()[:200]
        if not desc:
            continue
        cant = _numero(raw.get("cantidad")) or Decimal(1)
        precio = _numero(raw.get("precio_unitario")) or Decimal(0)
        sub = _numero(raw.get("subtotal"))
        if sub is None and cant is not None and precio is not None:
            sub = cant * precio
        mapa = _mapear_item(catalogo, desc)
        items.append({
            "descripcion_doc": desc,
            "cantidad": float(cant),
            "unidad": _unidad_ok(raw.get("unidad")),
            "precio_unitario": float(precio),
            "subtotal": float(sub or 0),
            **mapa,
        })
    return {
        "tipo_documento": tipo,
        "proveedor": {
            "nombre": str(prov.get("nombre") or "").strip()[:160],
            "rut": str(prov.get("rut") or "").strip()[:20],
            "telefono": str(prov.get("telefono") or "").strip()[:30],
        },
        "documento": {
            "folio": str(doc.get("folio") or "").strip()[:40],
            "fecha": str(doc.get("fecha") or "").strip()[:10],
            "neto": float(_numero(doc.get("neto")) or 0),
            "iva": float(_numero(doc.get("iva")) or 0),
            "total": float(_numero(doc.get("total")) or 0),
        },
        "items": items,
        "escaneos_restantes_hoy": None,
    }


def reconocer_documento(
    nucleo: Nucleo,
    actor: Actor,
    conexion,
    empresa_id: str,
    sucursal_id: str,
    contenido: bytes,
    tipo_mime: str | None,
    nombre: str | None,
    *,
    extraer=None,
) -> dict:
    """Lee el documento con Gemini Vision y sugiere insumos del catálogo."""
    _exigir_rol(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    mime = _validar_archivo(contenido, tipo_mime, nombre)
    _exigir_cupo(conexion, empresa_id, sucursal_id)
    catalogo = catalogo_insumos(conexion, empresa_id)
    extractor = extraer or _llamar_gemini
    bruto = extractor(contenido, mime)
    if not isinstance(bruto, dict):
        raise OcrBodegaError("la lectura automática no devolvió datos útiles", status=502)
    resultado = _normalizar_extraccion(bruto, catalogo)
    usados = _conteo_diario(conexion, empresa_id, sucursal_id)
    with conexion.transaction():
        nucleo._auditar(
            actor, empresa_id, sucursal_id, ACCION_RECONOCER, "documento", sucursal_id,
            motivo=resultado["tipo_documento"],
            datos={
                "folio": resultado["documento"].get("folio"),
                "proveedor": resultado["proveedor"].get("nombre"),
                "items": len(resultado["items"]),
                "mime": mime,
            },
        )
    resultado["escaneos_restantes_hoy"] = max(0, LIMITE_DIARIO - usados - 1)
    return resultado


def _rut_sintetico(nombre: str) -> str:
    cuerpo = 77_000_000 + (abs(hash(_clave(nombre))) % 999_999)
    return documento.normalizar_rut(f"{cuerpo}-{documento.digito_verificador(cuerpo)}")


def _crear_insumo_si_falta(conexion, empresa_id: str, nombre: str, unidad: str) -> tuple[str, str]:
    nombre = (nombre or "").strip()
    if not nombre:
        raise OcrBodegaError("falta el nombre del insumo a crear")
    u = _unidad_ok(unidad)
    if u not in UNIDADES:
        u = "u"
    iid = id_insumo(nombre)
    prev = conexion.execute(
        "SELECT id, nombre FROM insumos WHERE empresa_id = %s AND id = %s",
        (empresa_id, iid),
    ).fetchone()
    if prev:
        return prev[0], prev[1]
    for oid, onombre in conexion.execute(
        "SELECT id, nombre FROM insumos WHERE empresa_id = %s", (empresa_id,),
    ).fetchall():
        if _clave(onombre) == _clave(nombre):
            return oid, onombre
    conexion.execute(
        "INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, %s, %s)",
        (empresa_id, iid, nombre[:120], u, None),
    )
    return iid, nombre[:120]


def _upsert_proveedor(conexion, empresa_id: str, rut_n: str, nombre: str) -> str:
    fila = conexion.execute(
        "INSERT INTO proveedores (empresa_id, id, rut, razon_social) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT (empresa_id, rut) DO UPDATE SET razon_social = EXCLUDED.razon_social RETURNING id",
        (empresa_id, lotes.nuevo_id("PRV"), rut_n, nombre[:160]),
    ).fetchone()
    return fila[0]


def _ingresar_recepcion(
    conexion, actor: Actor, empresa_id: str, sucursal_id: str, proveedor_id: str,
    lineas: list[dict], *, guia: str | None, fecha,
) -> str:
    """Réplica acotada de recepción para el flujo OCR (ya autorizado por rol de carga)."""
    fecha_r = lotes.hoy() if fecha is None else fecha
    if isinstance(fecha_r, str) and fecha_r:
        try:
            from datetime import date as _date
            fecha_r = _date.fromisoformat(fecha_r[:10])
        except ValueError:
            fecha_r = lotes.hoy()
    recepcion_id = lotes.nuevo_id("REC")
    conexion.execute(
        "INSERT INTO recepciones (empresa_id, id, sucursal_id, proveedor_id, orden_id, fecha_recepcion, "
        "guia_o_documento, actor) VALUES (%s, %s, %s, %s, NULL, %s, %s, %s)",
        (empresa_id, recepcion_id, sucursal_id, proveedor_id, fecha_r, guia, actor.usuario_id),
    )
    for n, lin in enumerate(lineas, start=1):
        iid = lin["insumo_id"]
        plazo = conexion.execute(
            "SELECT plazo_interno_dias, se_guarda_en_bodega FROM insumos WHERE empresa_id = %s AND id = %s",
            (empresa_id, iid),
        ).fetchone()
        if plazo is None:
            raise OcrBodegaError(f"insumo «{iid}» no encontrado")
        destino = lotes.ubicacion_valida(
            conexion, empresa_id, sucursal_id, None,
            "almacen" if plazo[1] else "operativa",
        )
        recibida = Decimal(lin["recibida"])
        costo = lin.get("costo_unitario_clp")
        costo_d = None if costo is None else Decimal(str(costo))
        lote_id = None
        if recibida > 0:
            lote_id, _limite = lotes.crear_lote(
                conexion, empresa_id, sucursal_id, iid,
                unidades_compra=recibida,
                fecha_recepcion=fecha_r, recepcion_id=recepcion_id,
                plazo_interno_dias=plazo[0], factor=Decimal(1), costo_unitario=costo_d,
            )
            conexion.execute(
                "INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, "
                "recepcion_id, costo_unitario_clp, actor, ubicacion_id) "
                "VALUES (%s, %s, %s, %s, 'recepcion', %s, %s, %s, %s, %s)",
                (empresa_id, sucursal_id, iid, recibida, lote_id, recepcion_id, costo_d,
                 actor.usuario_id, destino),
            )
        conexion.execute(
            "INSERT INTO recepcion_lineas (empresa_id, recepcion_id, linea, insumo_id, orden_linea, cantidad_recibida, "
            "cantidad_conforme, cantidad_rechazada, cantidad_cuarentena, lote_id, lote_cuarentena_id, motivo, ubicacion_id) "
            "VALUES (%s, %s, %s, %s, NULL, %s, %s, 0, 0, %s, NULL, NULL, %s)",
            (empresa_id, recepcion_id, n, iid, recibida, recibida, lote_id, destino),
        )
        if costo_d is not None:
            conexion.execute(
                "INSERT INTO precios_compra (empresa_id, insumo_id, proveedor_id, costo_unitario_clp, origen, referencia) "
                "VALUES (%s, %s, %s, %s, 'recepcion', %s)",
                (empresa_id, iid, proveedor_id, costo_d, recepcion_id),
            )
    return recepcion_id


def confirmar_documento(
    nucleo: Nucleo,
    actor: Actor,
    conexion,
    empresa_id: str,
    sucursal_id: str,
    cuerpo: dict,
) -> dict:
    """Upsert proveedor, precios y recepción de stock en una sola transacción."""
    _exigir_rol(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    if not isinstance(cuerpo, dict):
        raise OcrBodegaError("cuerpo inválido")
    tipo_doc = str(cuerpo.get("tipo_documento") or "otro").strip()[:40]
    prov = cuerpo.get("proveedor") if isinstance(cuerpo.get("proveedor"), dict) else {}
    doc = cuerpo.get("documento") if isinstance(cuerpo.get("documento"), dict) else {}
    items = cuerpo.get("items") if isinstance(cuerpo.get("items"), list) else []
    if not items:
        raise OcrBodegaError("indica al menos un ítem para ingresar")

    lineas_recepcion: list[dict] = []
    creados = 0
    nombre_prov = str(prov.get("nombre") or "").strip()
    if not nombre_prov:
        raise OcrBodegaError("indica el proveedor para ingresar mercadería")

    with conexion.transaction():
        rut_prov = str(prov.get("rut") or "").strip()
        try:
            rut_n = documento.normalizar_rut(rut_prov) if rut_prov else _rut_sintetico(nombre_prov)
        except documento.DocumentoInvalido:
            rut_n = _rut_sintetico(nombre_prov)
        proveedor_id = _upsert_proveedor(conexion, empresa_id, rut_n, nombre_prov)
        telefono = str(prov.get("telefono") or "").strip() or None
        if telefono:
            try:
                Abastecimiento(conexion).configurar_pedido_proveedor(
                    actor, empresa_id, proveedor_id, "whatsapp", whatsapp=telefono,
                )
            except (Denegado, TransicionInvalida, NoEncontrado):
                pass

        for raw in items:
            if not isinstance(raw, dict) or raw.get("incluir") is False:
                continue
            iid = (raw.get("insumo_id") or "").strip() or None
            inombre = (raw.get("insumo_nombre") or raw.get("descripcion_doc") or "").strip()
            crear = bool(raw.get("crear_si_no_existe"))
            unidad = _unidad_ok(raw.get("unidad"))
            try:
                cantidad = Decimal(str(raw.get("cantidad") or 0))
                precio = Decimal(str(raw.get("precio_unitario") or 0))
            except (InvalidOperation, ValueError) as error:
                raise OcrBodegaError("cantidad o precio inválido en un ítem") from error
            if cantidad <= 0:
                continue
            if not iid:
                if crear and inombre:
                    iid, inombre = _crear_insumo_si_falta(conexion, empresa_id, inombre, unidad)
                    creados += 1
                else:
                    raise OcrBodegaError(f"falta asociar el ítem «{inombre or 'sin nombre'}» a un insumo")
            else:
                fila = conexion.execute(
                    "SELECT id, nombre FROM insumos WHERE empresa_id = %s AND id = %s AND COALESCE(activo, true)",
                    (empresa_id, iid),
                ).fetchone()
                if fila is None:
                    raise OcrBodegaError(f"insumo «{iid}» no encontrado")
            lineas_recepcion.append({
                "insumo_id": iid,
                "recibida": cantidad,
                "costo_unitario_clp": precio if precio >= 0 else None,
            })

        if not lineas_recepcion:
            raise OcrBodegaError("indica al menos un ítem con cantidad mayor que 0")

        guia = str(doc.get("folio") or "").strip() or None
        fecha = str(doc.get("fecha") or "").strip() or None
        recepcion_id = _ingresar_recepcion(
            conexion, actor, empresa_id, sucursal_id, proveedor_id, lineas_recepcion,
            guia=guia, fecha=fecha or None,
        )
        nucleo._auditar(
            actor, empresa_id, sucursal_id, ACCION_CONFIRMAR, "documento",
            recepcion_id,
            motivo=tipo_doc,
            datos={
                "tipo_documento": tipo_doc,
                "folio": doc.get("folio"),
                "proveedor": nombre_prov,
                "proveedor_id": proveedor_id,
                "total": doc.get("total"),
                "lineas": len(lineas_recepcion),
                "insumos_creados": creados,
                "recepcion_id": recepcion_id,
            },
        )

    return {
        "ok": True,
        "recepcion_id": recepcion_id,
        "proveedor_id": proveedor_id,
        "lineas": len(lineas_recepcion),
        "insumos_creados": creados,
    }
