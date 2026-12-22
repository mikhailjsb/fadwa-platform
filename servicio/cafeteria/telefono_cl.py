"""Normalización y validación de celular chileno (+56 9).

Acepta formatos comunes (`912345678`, `56912345678`, `+56 9 1234 5678`, etc.)
y normaliza a E.164 `+569XXXXXXXX`. Solo móviles que empiezan con 9.
"""
from __future__ import annotations

import re

from .operacion import TransicionInvalida

_E164 = re.compile(r"^\+569[0-9]{8}$")


def normalizar_telefono_cl(valor) -> str:
    """Devuelve E.164 `+569XXXXXXXX` o lanza TransicionInvalida con mensaje claro."""
    if valor is None or isinstance(valor, bool):
        raise TransicionInvalida("indica un celular chileno con formato +56 9 XXXX XXXX")
    if not isinstance(valor, str):
        raise TransicionInvalida("indica un celular chileno con formato +56 9 XXXX XXXX")
    digitos = re.sub(r"\D", "", valor.strip())
    if digitos.startswith("569") and len(digitos) == 11:
        e164 = "+" + digitos
    elif digitos.startswith("9") and len(digitos) == 9:
        e164 = "+56" + digitos
    elif digitos.startswith("56") and len(digitos) == 11 and digitos[2] == "9":
        e164 = "+" + digitos
    else:
        raise TransicionInvalida(
            "el celular debe ser un móvil chileno (+56 9 XXXX XXXX); "
            "ejemplos: 912345678, +56 9 1234 5678"
        )
    if not _E164.match(e164):
        raise TransicionInvalida("el celular debe ser un móvil chileno (+56 9 XXXX XXXX)")
    return e164


def es_telefono_cl(valor: str) -> bool:
    try:
        normalizar_telefono_cl(valor)
        return True
    except TransicionInvalida:
        return False


def telefono_para_wa(e164: str) -> str:
    """Dígitos sin + para wa.me (569XXXXXXXX)."""
    return re.sub(r"\D", "", e164 or "")
