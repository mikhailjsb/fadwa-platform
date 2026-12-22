"""POST /cafeteria/sucursales/{id}/inventario/importar: insumos y recetas desde un archivo preparado (ver importar_inventario.py)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..rutas import comun
from .importar_inventario import InventarioIn, importar_inventario
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/inventario")


@router.post("/importar")
def importar(sucursal_id: str, cuerpo: InventarioIn, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        actor.exigir("publicar_producto", empresa, None)
        return importar_inventario(n, actor, conexion, empresa, sucursal_id, cuerpo)
