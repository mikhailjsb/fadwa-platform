"""Mostrador: encontrar un pedido hecho por internet por su código de retiro (el que el cliente muestra, dicta o escanea como QR).

`GET /cafeteria/sucursales/{id}/pedidos-web/{codigo}` devuelve el pedido de ESE local (nunca el de otro) con lo que hace falta para
entregarlo y cobrarlo; no expone el token de seguimiento del cliente. Acepta el código en mayúsculas o minúsculas, con espacios o guiones,
o con el prefijo `FADWA:` (así lo escribe un lector de QR USB que actúa como teclado).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..core.permisos import NoEncontrado
from ..public.pedidos import PagoPendiente, PedidosPublicos, normalizar_codigo_retiro
from ..rutas import comun
from .aviso_pedido import marcar_aviso_manual, reenviar_aviso
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/pedidos-web")


@router.get("")
def pedidos_web_pendientes(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    """Pedidos por internet abiertos de ese local (el panel «Pedidos web» de la caja)."""
    with _nucleo(sesion, conexion, PedidosPublicos) as (servicio, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)
        return servicio.listar_pendientes(empresa, sucursal_id)


@router.post("/cuentas/{cuenta_id}/aviso-listo")
def reenviar_aviso_listo(sucursal_id: str, cuenta_id: str, sesion=Depends(comun.requerir_sesion),
                         conexion=Depends(comun.conexion)) -> dict:
    """Reenvía / regenera el aviso de pedido listo (enlace WhatsApp listo para abrir)."""
    with _nucleo(sesion, conexion, PedidosPublicos) as (servicio, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)
        aviso = reenviar_aviso(servicio.c, empresa, cuenta_id)
        if not aviso:
            raise HTTPException(status_code=404, detail="no_encontrado")
        return aviso


@router.post("/avisos/{aviso_id}/manual")
def marcar_aviso_como_manual(sucursal_id: str, aviso_id: str, sesion=Depends(comun.requerir_sesion),
                             conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, PedidosPublicos) as (servicio, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)
        out = marcar_aviso_manual(servicio.c, empresa, aviso_id)
        if not out:
            raise HTTPException(status_code=404, detail="no_encontrado")
        return out


@router.get("/{codigo}")
def buscar_pedido_web(sucursal_id: str, codigo: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, PedidosPublicos) as (servicio, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)   # 404 si el local no está en su ámbito
        limpio = normalizar_codigo_retiro(codigo)
        if limpio is None:
            raise HTTPException(status_code=422, detail={"codigo": "codigo_invalido", "detalle": "El código tiene 5 letras o números (sin I, L, O, 0 ni 1)."})
        try:
            return servicio.buscar_por_codigo(empresa, sucursal_id, limpio)
        except PagoPendiente as error:
            raise HTTPException(status_code=409, detail={"codigo": "pago_pendiente", "detalle": error.mensaje})
        except NoEncontrado:
            raise HTTPException(status_code=404, detail="no_encontrado")
