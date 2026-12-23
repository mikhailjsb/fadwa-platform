"""RUN/RUT chileno: normalización y dígito verificador (módulo 11).

Formato de almacenamiento canónico: `12345678-9` (sin puntos, K mayúscula),
igual que fadwa-fidelizacion-main. El formato con puntos solo se usa al mostrar.
Acepta cuerpos de 6 a 8 dígitos.
"""
from __future__ import annotations

import re

from .operacion import TransicionInvalida

_RUN_RE = re.compile(r"^(\d{6,8})-([0-9K])$")


def digito_verificador(cuerpo: str) -> str:
    if not re.fullmatch(r"\d{6,8}", cuerpo):
        raise TransicionInvalida("el cuerpo del RUN debe tener 6 a 8 dígitos")
    suma, multiplo = 0, 2
    for ch in reversed(cuerpo):
        suma += int(ch) * multiplo
        multiplo = 2 if multiplo == 7 else multiplo + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def normalizar_run(texto: str | None) -> str:
    """Devuelve `12345678-9` o lanza TransicionInvalida."""
    if texto is None or isinstance(texto, bool):
        raise TransicionInvalida("indica un RUN chileno válido (ej. 12.345.678-9)")
    if not isinstance(texto, str):
        raise TransicionInvalida("indica un RUN chileno válido (ej. 12.345.678-9)")
    limpio = re.sub(r"[^0-9Kk]", "", texto.strip()).upper()
    if len(limpio) < 2:
        raise TransicionInvalida("indica un RUN chileno válido (ej. 12.345.678-9)")
    cuerpo, dv = limpio[:-1], limpio[-1]
    if not re.fullmatch(r"\d{6,8}", cuerpo):
        raise TransicionInvalida("el RUN debe tener entre 6 y 8 dígitos más el verificador")
    if digito_verificador(cuerpo) != dv:
        raise TransicionInvalida("el dígito verificador del RUN no corresponde")
    return f"{cuerpo}-{dv}"


def es_run_valido(texto: str | None) -> bool:
    try:
        normalizar_run(texto)
        return True
    except TransicionInvalida:
        return False


def formatear_run(run: str) -> str:
    """`12345678-9` → `12.345.678-9` (solo pantalla)."""
    m = _RUN_RE.match(run or "")
    if not m:
        return run or ""
    cuerpo, dv = m.group(1), m.group(2)
    # Miles desde la derecha.
    partes = []
    while cuerpo:
        partes.append(cuerpo[-3:])
        cuerpo = cuerpo[:-3]
    return ".".join(reversed(partes)) + f"-{dv}"


def parece_run(consulta: str) -> bool:
    limpio = re.sub(r"[^0-9Kk]", "", (consulta or "").strip())
    return 7 <= len(limpio) <= 9
