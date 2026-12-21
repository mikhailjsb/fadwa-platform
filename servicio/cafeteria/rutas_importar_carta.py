"""Mantenedor de la carta: importar la carta publicada (snapshot versionado en `database/seeds/carta/`) a un local.

Carga categorías, productos, precios (versión nueva solo si cambian) y variantes en la carta OPERATIVA del local, de modo que la caja la vea.
NO publica la carta pública: publicar sigue siendo un paso aparte con su propio permiso (RF-010, `/cafeteria/catalogo/publicar`).
Es idempotente: repetirla no duplica y deja el informe de qué creó, actualizó o dejó igual.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..rutas import comun
from .importar_carta_menu import importar_carta_menu
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/carta")


@router.post("/importar")
def importar_carta(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)   # 404 si el local no es del ámbito de la persona; 403 si su rol no puede
        informe = importar_carta_menu(conexion, empresa, sucursal_id)
        return informe.a_dict()
