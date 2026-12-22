"""Estructura mínima de la cafetería al arrancar: empresa, unidad de negocio y primer local.

Antes ninguna ruta ni arranque creaba estas filas (solo las pruebas y `scripts/demo_local.py`): en un despliegue nuevo las cuentas existían
(`usuarios.empresa_id` es texto sin clave foránea) pero el núcleo de la cafetería (`membresias`, `sucursales`, `insumos`…, que sí referencian
`empresas`) quedaba vacío y nadie podía operar. Idempotente y sin inventar datos: el RUT es obligatorio y único en el esquema, así que
solo se crea la empresa si `EMPRESA_RUT` está configurado; si falta, se informa y se omite (no se usa un RUT inventado).
"""
from __future__ import annotations

import logging

import psycopg

log = logging.getLogger("servicio.estructura")
UNIDAD_ID = "CAFETERIA"


def asegurar_estructura_inicial(conexion: psycopg.Connection, *, empresa_id: str, nombre: str | None, rut: str | None,
                                sucursal_id: str, sucursal_nombre: str | None = None) -> dict:
    """Crea (si faltan) empresa y unidad `CAFETERIA`, y el local `sucursal_id` solo si la empresa no tiene ninguno. Nunca modifica lo existente."""
    if conexion.execute("SELECT 1 FROM empresas WHERE id = %s", (empresa_id,)).fetchone() is None:
        if not rut:
            log.warning("estructura omitida: la empresa %s no existe y falta EMPRESA_RUT", empresa_id)
            return {"estado": "omitida", "motivo": "falta EMPRESA_RUT"}
        if conexion.execute("SELECT id FROM empresas WHERE rut = %s", (rut,)).fetchone() is not None:
            log.warning("estructura omitida: el RUT ya pertenece a otra empresa")
            return {"estado": "omitida", "motivo": "el RUT ya pertenece a otra empresa"}
        conexion.execute("INSERT INTO empresas (id, rut, razon_social) VALUES (%s, %s, %s)", (empresa_id, rut, nombre or "Cafetería Fadwa"))
        creada = True
    else:
        creada = False
    u = conexion.execute(
        "INSERT INTO unidades_negocio (empresa_id, id, nombre) VALUES (%s, %s, 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (empresa_id, UNIDAD_ID)
    ).rowcount
    # El local inicial solo existe para que un despliegue nuevo sea operable: si la empresa ya tiene locales (con cualquier id), no se agrega otro.
    # Sin EMPRESA_RUT no se crea el local (p. ej. pruebas sintéticas que solo necesitan la fila en empresas por la FK de usuarios).
    s = 0
    if rut and conexion.execute("SELECT 1 FROM sucursales WHERE empresa_id = %s LIMIT 1", (empresa_id,)).fetchone() is None:
        s = conexion.execute(
            "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES (%s, %s, %s, %s, true) ON CONFLICT DO NOTHING",
            (empresa_id, sucursal_id, UNIDAD_ID, sucursal_nombre or "Local principal"),
        ).rowcount
    return {"estado": "ok", "empresa_creada": creada, "unidad_creada": bool(u), "sucursal_creada": bool(s)}
