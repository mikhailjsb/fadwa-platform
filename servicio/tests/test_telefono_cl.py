"""Normalización de celular chileno +56 9 (#221)."""
from __future__ import annotations

import pytest

from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.telefono_cl import normalizar_telefono_cl, telefono_para_wa


@pytest.mark.parametrize("entrada,esperado", [
    ("912345678", "+56912345678"),
    ("56912345678", "+56912345678"),
    ("+56 9 1234 5678", "+56912345678"),
    ("+56912345678", "+56912345678"),
    ("56 9 8765 4321", "+56987654321"),
])
def test_normaliza_formatos_comunes(entrada, esperado):
    assert normalizar_telefono_cl(entrada) == esperado
    assert telefono_para_wa(esperado) == esperado[1:]


@pytest.mark.parametrize("malo", ["", "812345678", "5691234567", "123", None, 56912345678, "+541112345678"])
def test_rechaza_invalidos(malo):
    with pytest.raises(TransicionInvalida):
        normalizar_telefono_cl(malo)
