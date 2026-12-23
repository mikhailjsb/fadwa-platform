"""Cruce de celular con socios del Club Fadwa.

`fidelizacion_socios.identificador` se guarda en minúsculas (email o celular).
Aceptamos coincidencia exacta contra variantes normalizadas del E.164 chileno.
"""
from __future__ import annotations

import re


def variantes_identificador_telefono(telefono_e164: str) -> list[str]:
    """Variantes canónicas para cruzar con `identificador` (ya lowercased al registrar)."""
    if not telefono_e164 or not isinstance(telefono_e164, str):
        return []
    bruto = telefono_e164.strip().lower()
    digitos = re.sub(r"\D", "", bruto)
    out: list[str] = []
    for v in (bruto, digitos, "+" + digitos if digitos else ""):
        if v and v not in out:
            out.append(v)
    if digitos.startswith("56") and len(digitos) == 11 and digitos[2] == "9":
        local = digitos[2:]  # 9XXXXXXXX
        if local not in out:
            out.append(local)
        e164 = "+" + digitos
        if e164 not in out:
            out.append(e164)
    elif digitos.startswith("9") and len(digitos) == 9:
        e164 = "+56" + digitos
        if e164 not in out:
            out.append(e164)
        if ("56" + digitos) not in out:
            out.append("56" + digitos)
    return out


def socio_id_por_telefono(conexion, empresa_id: str, telefono_e164: str | None) -> str | None:
    """Devuelve el id del socio cuyo identificador coincide con el celular, o None."""
    if not telefono_e164:
        return None
    for ident in variantes_identificador_telefono(telefono_e164):
        fila = conexion.execute(
            "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND identificador = %s",
            (empresa_id, ident),
        ).fetchone()
        if fila is not None:
            return fila[0]
    return None


def desvinculo_cliente_vigente(conexion, empresa_id: str, cuenta_id: str) -> bool:
    """True si el último evento `cliente` de la cuenta es un desvínculo explícito (`valor='nuevo'`).

    El endpoint `…/cliente` registra ese evento al marcar la mesa como Nuevo; el auto-match
    no debe volver a asociar el Club mientras ese desvínculo sea el último.
    """
    if not cuenta_id:
        return False
    fila = conexion.execute(
        "SELECT valor FROM mesa_sesion_eventos "
        "WHERE empresa_id = %s AND cuenta_id = %s AND tipo = 'cliente' "
        "ORDER BY creado_en DESC, id DESC LIMIT 1",
        (empresa_id, cuenta_id),
    ).fetchone()
    return fila is not None and fila[0] == "nuevo"


def vincular_cuenta_si_club(conexion, empresa_id: str, cuenta_id: str, telefono_e164: str | None) -> str | None:
    """Si el celular pertenece a un socio y la cuenta aún no tiene Club, lo asocia. Idempotente.

    No re-vincula tras un desvínculo explícito (último evento cliente = 'nuevo').
    Solo para auto-match al crear/vincular pedido; el POST …/cliente puede re-vincular a propósito.
    """
    if desvinculo_cliente_vigente(conexion, empresa_id, cuenta_id):
        return None
    sid = socio_id_por_telefono(conexion, empresa_id, telefono_e164)
    if sid is None:
        return None
    fila = conexion.execute(
        "UPDATE cuentas SET socio_fidelizacion_id = %s, version = version + 1 "
        "WHERE empresa_id = %s AND id = %s AND socio_fidelizacion_id IS NULL "
        "RETURNING id",
        (sid, empresa_id, cuenta_id),
    ).fetchone()
    if fila is None:
        # Ya tenía socio o la cuenta no existe: si ya es el mismo, OK.
        actual = conexion.execute(
            "SELECT socio_fidelizacion_id FROM cuentas WHERE empresa_id = %s AND id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()
        return actual[0] if actual else None
    return sid
