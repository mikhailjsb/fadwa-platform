"""Mantenedor de mesas de un local. Hasta ahora solo existían en las pruebas: una caja nueva no tenía donde abrir cuentas.

`POST /cafeteria/sucursales/{id}/mesas/asegurar {cantidad}` deja creadas las mesas 1..N que falten (ids M1..MN, nombre «Mesa i»).
Nunca renombra, desactiva ni borra una mesa existente (hay cuentas, QR e historial que dependen de ella); repetirlo no cambia nada.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..rutas import comun
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/mesas")


class AsegurarMesas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cantidad: StrictInt = Field(ge=1, le=100)


@router.post("/asegurar")
def asegurar_mesas(sucursal_id: str, datos: AsegurarMesas, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        existentes = {fila[0] for fila in conexion.execute("SELECT id FROM mesas WHERE empresa_id = %s AND sucursal_id = %s", (empresa, sucursal_id)).fetchall()}
        creadas = []
        with conexion.transaction():
            for i in range(1, datos.cantidad + 1):
                mesa_id = f"M{i}"
                if mesa_id in existentes:
                    continue
                conexion.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre) VALUES (%s, %s, %s, %s)", (empresa, sucursal_id, mesa_id, f"Mesa {i}"))
                creadas.append(mesa_id)
            if creadas:
                conexion.execute(
                    "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                    (empresa, sucursal_id, actor.usuario_id, "asegurar_mesas", "mesas", sucursal_id, "alta de mesas del local", json.dumps({"creadas": creadas})))
        total = conexion.execute("SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = %s", (empresa, sucursal_id)).fetchone()[0]
        return {"creadas": creadas, "total": total}
