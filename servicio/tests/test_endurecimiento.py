"""Hallazgos del concilio de revisión (seguridad y robustez): Excel bomba, CSV con fórmulas, datos fuera de rango y log sin query."""
from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from openpyxl import Workbook

from servicio.cafeteria import exportaciones
from servicio.cafeteria.importador_bodega import ImportacionInvalida, MAX_FILAS, parsear_xlsx

RAIZ = Path(__file__).resolve().parents[1]


def _xlsx(filas: int) -> bytes:
    libro = Workbook(write_only=True)
    hoja = libro.create_sheet("Datos")
    hoja.append(["insumo_id", "nombre", "unidad", "stock_actual", "stock_minimo"])
    for i in range(filas):
        hoja.append([f"I{i}", f"Insumo {i}", "g", i, 1])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def test_un_excel_con_miles_de_filas_se_rechaza_rapido_sin_acumularlas():
    contenido = _xlsx(MAX_FILAS * 40)
    assert len(contenido) < 1_048_576
    with pytest.raises(ImportacionInvalida, match="demasiadas filas"):
        parsear_xlsx(contenido)


def test_un_excel_dentro_del_maximo_se_lee():
    cabeceras, filas = parsear_xlsx(_xlsx(50))
    assert len(filas) == 50


def test_el_csv_neutraliza_las_formulas_en_todas_las_celdas_de_texto():
    salida = io.StringIO()
    w = exportaciones.escritor_csv(salida)
    w.writerow(["Nombre", "Monto"])
    w.writerow(['=HYPERLINK("http://x","clic")', -5])
    w.writerow(["@SUM(A1)", 1.5])
    lineas = salida.getvalue().splitlines()
    assert lineas[1] == '"\'=HYPERLINK(""http://x"",""clic"")";-5'   # texto con apóstrofe delante; el número negativo sigue siendo número
    assert lineas[2] == "'@SUM(A1);1,5"


def test_ningun_modulo_escribe_csv_a_mano():
    """Toda exportación CSV pasa por `exportaciones.escritor_csv`: formato elegido y fórmulas neutralizadas."""
    permitidos = {"exportaciones.py", "inteligencia_interna.py", "etl.py"}   # estos dos primeros ya neutralizan y leen el formato; etl.py es interno
    sueltos = []
    for ruta in RAIZ.rglob("*.py"):
        if "tests" in ruta.parts or ruta.name in permitidos:
            continue
        if re.search(r"\bcsv\.writer\(", ruta.read_text(encoding="utf-8")):
            sueltos.append(str(ruta.relative_to(RAIZ)))
    assert not sueltos, f"usa csv.writer a mano (use exportaciones.escritor_csv): {sueltos}"


def test_uvicorn_no_registra_la_query_de_las_peticiones():
    fuente = (RAIZ / "aplicacion.py").read_text(encoding="utf-8")
    assert "access_log=False" in fuente, "la línea de acceso de uvicorn trae celular, RUN y códigos de OAuth"


def test_un_error_de_dato_de_la_base_responde_422_y_no_500():
    import psycopg
    from fastapi.testclient import TestClient

    from servicio.aplicacion import crear_app

    app = crear_app()

    @app.get("/__prueba_dato_fuera_de_rango")
    def _boom():
        raise psycopg.errors.NumericValueOutOfRange("integer out of range")

    r = TestClient(app, raise_server_exceptions=False).get("/__prueba_dato_fuera_de_rango")
    assert r.status_code == 422 and "fuera de rango" in r.json()["detail"]
