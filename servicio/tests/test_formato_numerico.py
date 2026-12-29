"""Formato de números y moneda: validación, formateo y archivos descargables."""
from __future__ import annotations

import pytest

from servicio import formato_numerico as fn
from servicio.cafeteria import exportaciones


def test_por_defecto_es_el_formato_chileno():
    assert fn.moneda_pantalla(4500) == "$4.500"
    assert fn.moneda_pantalla(-1234567) == "-$1.234.567"
    assert fn.numero_pantalla(1234.5, 2) == "1.234,50"
    assert fn.numero_archivo(0.25) == "0,25" and fn.numero_archivo(7) == "7" and fn.numero_archivo(1234.50) == "1234,5"


def test_se_puede_cambiar_a_punto_decimal_y_simbolo_despues():
    f = fn.validar({"decimal_pantalla": ".", "miles_pantalla": ",", "moneda_decimales": 2, "simbolo_antes": False, "moneda_simbolo": "US$", "moneda_codigo": "usd"})
    assert f.moneda_codigo == "USD"
    assert fn.moneda_pantalla(1234567.891, f) == "1,234,567.89 US$"
    assert fn.moneda_pantalla(-5, f) == "-5.00 US$"
    sin_miles = fn.validar({"miles_pantalla": ""})
    assert fn.moneda_pantalla(1234567, sin_miles) == "$1234567"


def test_numero_archivo_nunca_usa_notacion_cientifica_ni_separador_de_miles():
    assert fn.numero_archivo(1e-05) == "0,00001"
    assert fn.numero_archivo(1234567.5) == "1234567,5"
    punto = fn.validar({"archivo_decimal": ".", "archivo_separador": ";"})
    assert fn.numero_archivo(1.5, punto) == "1.5"


@pytest.mark.parametrize("malo", [
    {"decimal_pantalla": ".", "miles_pantalla": "."},
    {"archivo_separador": ",", "archivo_decimal": ","},
    {"archivo_separador": ";", "archivo_decimal": ";"},
    {"decimal_pantalla": "x"}, {"miles_pantalla": "'"}, {"moneda_codigo": "PESO"}, {"moneda_codigo": "12A"},
    {"moneda_simbolo": ""}, {"moneda_simbolo": "demasiado"}, {"moneda_decimales": 3}, {"moneda_decimales": True},
    {"simbolo_antes": "si"}, {"campo_inventado": 1},
])
def test_rechaza_lo_invalido(malo):
    with pytest.raises(fn.FormatoInvalido):
        fn.validar(malo)


def test_el_csv_sale_con_el_decimal_y_el_separador_elegidos():
    cuerpo = exportaciones.planilla_csv("x", ["Producto", "Cantidad", "Precio"], [["Café", 1.5, 2500], ["Té", 0.25, 1800]]).body.decode("utf-8-sig")
    assert cuerpo.splitlines() == ["Producto;Cantidad;Precio", "Café;1,5;2500", "Té;0,25;1800"]
    # el separador se puede pasar explícito
    coma = exportaciones.planilla_csv("x", ["a", "b"], [[1, 2]], separador=",").body.decode("utf-8-sig")
    assert coma.splitlines() == ["a,b", "1,2"]


def test_una_celda_de_texto_con_formula_sigue_neutralizada():
    cuerpo = exportaciones.planilla_csv("x", ["a"], [["=1+1"], ["@cmd"], ["-5 de descuento"]]).body.decode("utf-8-sig").splitlines()
    assert cuerpo[1:] == ["'=1+1", "'@cmd", "'-5 de descuento"]


def test_el_pdf_respeta_el_formato():
    from servicio.cafeteria.documentos_pdf import formato_pesos
    assert formato_pesos(24980) == "$24.980"
