"""Webhook público de pasarelas (#222).

Ruta copiable en `/gestion`: `/api/v1/public/webhooks/pasarelas/{proveedor}`.
No usa el Bearer de la API pública: autentica por firma HMAC del cuerpo.
Respuestas: 400 proveedor inválido, 401 sin firma, 403 firma/inactiva, nunca 404.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from ..rutas import comun
from .operacion import TransicionInvalida
from .pasarelas import PROVEEDORES, NOMBRES_UI, Pasarelas

router = APIRouter(prefix="/api/v1/public/webhooks/pasarelas")


def _empresa(request: Request) -> str:
    config = getattr(request.app.state, "configuracion", None)
    empresa_id = (getattr(config, "empresa_id", None) or "").strip()
    if not empresa_id:
        raise HTTPException(status_code=503, detail="EMPRESA_ID no configurada")
    return empresa_id


@router.get("/{proveedor}")
def estado_webhook(proveedor: str) -> dict:
    """Permite verificar que la URL copiable existe (sin secretos)."""
    if proveedor not in PROVEEDORES:
        raise HTTPException(status_code=400, detail="proveedor de pasarela no admitido")
    return {
        "ok": True,
        "proveedor": proveedor,
        "nombre": NOMBRES_UI[proveedor],
        "receptor": "pasarelas",
        "metodo": "POST",
        "firma": "X-Fadwa-Signature: sha256=<hmac-sha256-hex del cuerpo>",
    }


@router.post("/{proveedor}")
async def recibir_webhook(
    proveedor: str,
    request: Request,
    conexion=Depends(comun.conexion),
    x_fadwa_signature: str | None = Header(default=None),
    x_signature: str | None = Header(default=None),
) -> dict:
    if proveedor not in PROVEEDORES:
        raise HTTPException(status_code=400, detail="proveedor de pasarela no admitido")
    empresa_id = _empresa(request)
    cuerpo = await request.body()
    firma = x_fadwa_signature or x_signature
    conexion.commit()
    conexion.autocommit = True
    servicio = Pasarelas(conexion)
    try:
        return servicio.recibir_webhook(empresa_id, proveedor, cuerpo, firma)
    except TransicionInvalida as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except PermissionError as error:
        mensaje = str(error)
        codigo = 401 if "ausente" in mensaje else 403
        raise HTTPException(status_code=codigo, detail=mensaje) from error
