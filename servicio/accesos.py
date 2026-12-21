"""Accesos a la cafetería: qué rol tiene cada persona en cada local (tabla `membresias`).

Hasta ahora ninguna ruta creaba membresías (solo las pruebas): una cuenta podía iniciar sesión y no ver nada de la cafetería.
* El **súper administrador** recibe todos los roles de cafetería en todos los locales (sucursal NULL = toda la empresa) cada vez que
  arranca el servicio, de modo que alcanza TODA la funcionalidad. Los roles con privilegio siguen exigiendo el segundo factor (RF-060).
* La administración de plataforma asigna y retira roles a las demás cuentas, respetando la jerarquía de cuentas (`roles.puede_gestionar`).
"""
from __future__ import annotations

import psycopg

from . import roles
from .core.permisos import PERMISOS, ROLES_CON_DOBLE_FACTOR

ROLES_CAFETERIA = tuple(sorted(PERMISOS))


class AccesoInvalido(ValueError):
    pass


class NoEncontrado(LookupError):
    pass


def asegurar_acceso_super_admin(conexion: psycopg.Connection, empresa_id: str) -> int:
    """Concede a cada súper administrador activo todos los roles de cafetería en toda la empresa. Idempotente; devuelve cuántos agregó."""
    agregados = 0
    if conexion.execute("SELECT 1 FROM empresas WHERE id = %s", (empresa_id,)).fetchone() is None:
        return 0  # sin estructura (ver estructura.py) no hay a qué dar acceso; no se rompe el arranque
    for (usuario_id,) in conexion.execute(
        "SELECT id FROM usuarios WHERE empresa_id = %s AND rol = %s AND activo = true", (empresa_id, roles.SUPER_ADMIN)
    ).fetchall():
        for rol in ROLES_CAFETERIA:
            hecho = conexion.execute(
                "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) SELECT %s, %s, NULL, %s "
                "WHERE NOT EXISTS (SELECT 1 FROM membresias WHERE usuario_id = %s AND empresa_id = %s AND sucursal_id IS NULL AND rol = %s)",
                (usuario_id, empresa_id, rol, usuario_id, empresa_id, rol),
            ).rowcount
            agregados += hecho
    return agregados


def _usuario(conexion, empresa_id: str, usuario_id: str) -> tuple[str, str, str]:
    fila = conexion.execute("SELECT id, nombre, rol FROM usuarios WHERE id = %s AND empresa_id = %s AND activo = true", (usuario_id, empresa_id)).fetchone()
    if fila is None:
        raise NoEncontrado("usuario no encontrado")
    return fila


def _validar(conexion, empresa_id: str, rol: str, sucursal_id: str | None) -> None:
    if rol not in PERMISOS:
        raise AccesoInvalido(f"rol «{rol}» no existe; válidos: {', '.join(ROLES_CAFETERIA)}")
    if sucursal_id is not None and conexion.execute("SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)).fetchone() is None:
        raise AccesoInvalido(f"el local «{sucursal_id}» no existe")


def conceder(conexion, empresa_id: str, usuario_id: str, rol: str, sucursal_id: str | None) -> tuple[bool, str]:
    """(creada, rol de la cuenta destino). `sucursal_id=None` = todos los locales."""
    _, _, rol_cuenta = _usuario(conexion, empresa_id, usuario_id)
    _validar(conexion, empresa_id, rol, sucursal_id)
    n = conexion.execute(
        "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) SELECT %s, %s, %s, %s "
        "WHERE NOT EXISTS (SELECT 1 FROM membresias WHERE usuario_id = %s AND empresa_id = %s AND COALESCE(sucursal_id, '*') = COALESCE(%s, '*') AND rol = %s)",
        (usuario_id, empresa_id, sucursal_id, rol, usuario_id, empresa_id, sucursal_id, rol),
    ).rowcount
    return n > 0, rol_cuenta


def revocar(conexion, empresa_id: str, usuario_id: str, rol: str, sucursal_id: str | None) -> tuple[bool, str]:
    _, _, rol_cuenta = _usuario(conexion, empresa_id, usuario_id)
    n = conexion.execute(
        "DELETE FROM membresias WHERE usuario_id = %s AND empresa_id = %s AND COALESCE(sucursal_id, '*') = COALESCE(%s, '*') AND rol = %s",
        (usuario_id, empresa_id, sucursal_id, rol),
    ).rowcount
    return n > 0, rol_cuenta


def listar(conexion, empresa_id: str) -> dict:
    cuentas = conexion.execute(
        "SELECT id, nombre, rol, COALESCE(totp_activado, false), email IS NOT NULL FROM usuarios WHERE empresa_id = %s AND activo = true ORDER BY nombre", (empresa_id,)
    ).fetchall()
    por: dict[str, list[dict]] = {}
    for u, suc, rol in conexion.execute("SELECT usuario_id, sucursal_id, rol FROM membresias WHERE empresa_id = %s ORDER BY id", (empresa_id,)).fetchall():
        por.setdefault(u, []).append({"sucursal_id": suc, "rol": rol})
    locales = [{"id": i, "nombre": n} for i, n in conexion.execute("SELECT id, nombre FROM sucursales WHERE empresa_id = %s ORDER BY nombre", (empresa_id,)).fetchall()]
    return {
        "roles": [{"rol": r, "exige_segundo_factor": r in ROLES_CON_DOBLE_FACTOR} for r in ROLES_CAFETERIA],
        "locales": locales,
        "cuentas": [{"id": i, "nombre": n, "rol_cuenta": r, "segundo_factor_activo": bool(t), "google_vinculado": bool(e), "accesos": por.get(i, [])} for i, n, r, t, e in cuentas],
    }
