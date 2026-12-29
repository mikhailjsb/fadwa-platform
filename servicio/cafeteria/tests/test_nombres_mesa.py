"""Unicidad de nombres de mesa: clave, lote y reparación."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from servicio.cafeteria.mesas_constantes import (
    clave_nombre_mesa,
    exigir_nombres_mesa_unicos,
)


def test_clave_nombre_mesa_ignora_mayusculas_y_espacios():
    assert clave_nombre_mesa("  Mesa   1 ") == clave_nombre_mesa("mesa 1")
    assert clave_nombre_mesa("Terraza") != clave_nombre_mesa("Mesa 1")


def test_exigir_nombres_unicos_permite_intercambio_y_rechaza_choque():
    exigir_nombres_mesa_unicos({"M1": "Mesa 2", "M2": "Mesa 1"})
    with pytest.raises(HTTPException) as err:
        exigir_nombres_mesa_unicos({"M1": "Mesa 1", "M2": "mesa  1"})
    assert err.value.status_code == 409
