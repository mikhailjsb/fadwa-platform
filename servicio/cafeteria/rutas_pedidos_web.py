"""Mostrador: encontrar un pedido hecho por internet por su código de retiro (el que el cliente muestra, dicta o escanea como QR).

`GET /cafeteria/sucursales/{id}/pedidos-web/{codigo}` devuelve el pedido de ESE local (nunca el de otro) con lo que hace falta para
entregarlo y cobrarlo; no expone el token de seguimiento del cliente. Acepta el código en mayúsculas o minúsculas, con espacios o guiones,
o con el prefijo `FADWA:` (así lo escribe un lector de QR USB que actúa como teclado).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..core.permisos import NoEncontrado
from ..public.pedidos import PedidosPublicos, normalizar_codigo_retiro
from ..rutas import comun
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/pedidos-web")


@router.get("")
def pedidos_web_pendientes(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    """Pedidos por internet abiertos de ese local (el panel «Pedidos web» de la caja)."""
    with _nucleo(sesion, conexion, PedidosPublicos) as (servicio, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)
        return servicio.listar_pendientes(empresa, sucursal_id)


@router.get("/{codigo}")
def buscar_pedido_web(sucursal_id: str, codigo: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, PedidosPublicos) as (servicio, actor, empresa):
        actor.exigir("ver", empresa, sucursal_id)   # 404 si el local no está en su ámbito
        limpio = normalizar_codigo_retiro(codigo)
        if limpio is None:
            raise HTTPException(status_code=422, detail={"codigo": "codigo_invalido", "detalle": "El código tiene 5 letras o números (sin I, L, O, 0 ni 1)."})
        try:
            return servicio.buscar_por_codigo(empresa, sucursal_id, limpio)
        except NoEncontrado:
            raise HTTPException(status_code=404, detail="no_encontrado")
