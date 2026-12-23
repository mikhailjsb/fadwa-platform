"""Cruce de celular con socios del Club Fadwa."""
from __future__ import annotations

from servicio.cafeteria.fidelizacion_match import variantes_identificador_telefono


def test_variantes_identificador_telefono_cubre_formatos_chilenos():
    vars_ = variantes_identificador_telefono("+56912345678")
    assert "+56912345678" in vars_
    assert "56912345678" in vars_
    assert "912345678" in vars_

    vars2 = variantes_identificador_telefono("912345678")
    assert "+56912345678" in vars2
    assert "912345678" in vars2

    assert variantes_identificador_telefono("") == []
    assert variantes_identificador_telefono(None) == []
