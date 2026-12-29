"""La lista de compra la leen quienes compran y reponen; no abre el resto de la inteligencia de mercado.

Hallazgo del recorrido E2E por roles: compras, bodega y producción veían la pestaña «Abastecimiento» pero la API les respondía 403."""
import pytest

from servicio.cafeteria.inteligencia_abastecimiento import exigir_lectura_abastecimiento
from servicio.core.permisos import PERMISOS, Actor, Denegado, Membresia

EMP = "EMP-T"


def _actor(rol):
    return Actor(usuario_id="u", membresias=(Membresia(empresa_id=EMP, sucursal_id=None, rol=rol),))


@pytest.mark.parametrize("rol", ["compras", "bodega", "produccion", "administracion", "gerencia", "finanzas", "auditoria"])
def test_leen_la_lista_de_compra(rol):
    exigir_lectura_abastecimiento(_actor(rol), EMP, "S1")


@pytest.mark.parametrize("rol", ["caja", "supervisor"])
def test_los_demas_no(rol):
    with pytest.raises(Denegado):
        exigir_lectura_abastecimiento(_actor(rol), EMP, "S1")


@pytest.mark.parametrize("rol", ["compras", "bodega", "produccion"])
def test_el_permiso_nuevo_no_abre_la_inteligencia_de_mercado(rol):
    assert "ver_abastecimiento" in PERMISOS[rol]
    assert "ver_inteligencia_mercado" not in PERMISOS[rol]
