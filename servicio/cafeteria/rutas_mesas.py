"""Mantenedor de mesas de un local. Hasta ahora solo existían en las pruebas: una caja nueva no tenía donde abrir cuentas.

`POST /cafeteria/sucursales/{id}/mesas/asegurar {cantidad}` deja creadas las mesas 1..N que falten (ids M1..MN, nombre «Mesa i»).
Nunca renombra, desactiva ni borra una mesa existente (hay cuentas, QR e historial que dependen de ella); repetirlo no cambia nada.
El tope acumulado por sucursal (`MAX_MESAS_POR_SUCURSAL`) se verifica dentro del candado advisory.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from ..rutas import comun
from .mesas_constantes import MAX_MESAS_POR_SUCURSAL, exigir_cupo_mesas, nombre_mesa_disponible
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/sucursales/{sucursal_id}/mesas")


class AsegurarMesas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cantidad: StrictInt = Field(ge=1, le=MAX_MESAS_POR_SUCURSAL)


@router.post("/asegurar")
def asegurar_mesas(sucursal_id: str, datos: AsegurarMesas, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (_, actor, empresa):
        actor.exigir("configurar_estructura", empresa, sucursal_id)
        with conexion.transaction():
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa, sucursal_id))
            existentes = {
                fila[0]
                for fila in conexion.execute(
                    "SELECT id FROM mesas WHERE empresa_id = %s AND sucursal_id = %s",
                    (empresa, sucursal_id),
                ).fetchall()
            }
            faltantes = [f"M{i}" for i in range(1, datos.cantidad + 1) if f"M{i}" not in existentes]
            exigir_cupo_mesas(conexion, empresa, sucursal_id, len(faltantes))
            creadas = []
            for mesa_id in faltantes:
                i = int(mesa_id[1:])
                nombre = nombre_mesa_disponible(conexion, empresa, sucursal_id, f"Mesa {i}")
                conexion.execute(
                    "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre) VALUES (%s, %s, %s, %s)",
                    (empresa, sucursal_id, mesa_id, nombre),
                )
                creadas.append(mesa_id)
            if creadas:
                conexion.execute(
                    "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                    (empresa, sucursal_id, actor.usuario_id, "asegurar_mesas", "mesas", sucursal_id,
                     "alta de mesas del local", json.dumps({"creadas": creadas})),
                )
        total = conexion.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa, sucursal_id),
        ).fetchone()[0]
        return {"creadas": creadas, "total": total}
