"""API del formato de números y moneda: lectura para cualquier sesión, cambio solo con permiso, y efecto en /yo y en los archivos descargados."""
from __future__ import annotations

import psycopg
import pytest

from servicio.cafeteria.tests.test_mesas_orden_y_tope import EMP, URL_SERVIDOR, clientes  # noqa: F401  (fixture con gerente y cajera)

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def test_sin_configurar_rige_el_formato_chileno_y_todos_lo_leen(clientes):
    for quien in ("cajera-a", "gerente"):
        r = clientes[quien].get("/cafeteria/formato")
        assert r.status_code == 200, r.text
        assert r.json() == {"decimal_pantalla": ",", "miles_pantalla": ".", "moneda_codigo": "CLP", "moneda_simbolo": "$", "moneda_decimales": 0,
                            "simbolo_antes": True, "archivo_separador": ";", "archivo_decimal": ","}
    assert clientes["cajera-a"].get("/cafeteria/yo").json()["formato"]["archivo_decimal"] == ","


def test_solo_quien_configura_puede_cambiarlo_y_queda_valido(clientes):
    assert clientes["cajera-a"].put("/cafeteria/formato", json={"decimal_pantalla": "."}).status_code == 403
    malo = clientes["gerente"].put("/cafeteria/formato", json={"decimal_pantalla": ".", "miles_pantalla": "."})
    assert malo.status_code == 422 and "no pueden ser el mismo" in malo.json()["detail"]
    csv_roto = clientes["gerente"].put("/cafeteria/formato", json={"archivo_separador": ",", "archivo_decimal": ","})
    assert csv_roto.status_code == 422
    assert clientes["gerente"].get("/cafeteria/formato").json()["decimal_pantalla"] == ",", "lo rechazado no cambia nada"


def test_el_cambio_se_guarda_se_ve_en_yo_y_cambia_el_csv(clientes):
    g = clientes["gerente"]
    ok = g.put("/cafeteria/formato", json={"decimal_pantalla": ".", "miles_pantalla": ",", "archivo_decimal": ".", "archivo_separador": ","})
    assert ok.status_code == 200, ok.text
    assert clientes["cajera-a"].get("/cafeteria/yo").json()["formato"]["decimal_pantalla"] == "."
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute("SELECT archivo_separador, archivo_decimal, actualizado_por FROM formato_numerico WHERE empresa_id = %s", (EMP,)).fetchone()[:2] == (",", ".")
    # un archivo descargado usa el formato elegido: separador «,» y decimal «.»
    r = g.get("/cafeteria/inventario/A/kardex/cafe?formato=csv")
    assert r.status_code == 200, r.text
    primera = r.content.decode("utf-8-sig").splitlines()[0]
    assert ";" not in primera and "," in primera
    # y al volver al formato chileno, el archivo vuelve a «;»
    assert g.put("/cafeteria/formato", json={"archivo_separador": ";", "archivo_decimal": ",", "decimal_pantalla": ",", "miles_pantalla": "."}).status_code == 200
    r2 = g.get("/cafeteria/inventario/A/kardex/cafe?formato=csv")
    assert r2.status_code == 200, r2.text
    assert ";" in r2.content.decode("utf-8-sig").splitlines()[0]
