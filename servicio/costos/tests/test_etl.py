"""ETL de planillas: reconocimiento de hojas, faltante != cero, ejemplos fuera, seguridad del archivo e idempotencia.
Usa planillas SINTÉTICAS generadas en memoria (no son datos de Fadwa). La prueba contra los archivos reales corre solo si se
define FADWA_DATOS_REALES (carpeta local con los .xlsx originales) y nunca se sube al repositorio."""
from __future__ import annotations

import io
import os
import zipfile
from decimal import Decimal as D
from pathlib import Path

import openpyxl
import pytest

from servicio.costos import etl


def libro(hojas: dict[str, list[list]]) -> bytes:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for nombre, filas in hojas.items():
        ws = wb.create_sheet(nombre)
        for f in filas:
            ws.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


INSUMOS = [["Insumo", "Cantidad comprada mensual", "Unidad base", "Cantidad comprada en unidad base", "Precio compra", "Costo por unidad base"],
           ["Café en grano (ejemplo)", "Bolsa 1 kg", "g", 1000, 18000, 18],
           ["Café en grano", "Bolsa 1 kg", "g", 1000, 27500, 27.5],
           ["Leche", None, "ml", None, None, 0],
           ["Azúcar", "Saco", "g", 1000, 0, 0],
           ["Servilleta", "Paquete", "xx", 100, 1000, 10],
           ["Café en Grano", "otra fila", "g", 500, 14000, 28]]
RECETAS = [["Producto", "Insumo", "Cantidad usada", "Unidad", "Costo unitario"],
           ["Americano", "Café en grano", 18, "g", None],
           ["Americano", "Agua", 200, "ml", None],
           ["Latte", "Leche", None, "ml", None],
           ["Trozo de pan", None, None, None, None]]
PRECIOS = [["Margen objetivo", 0.65], [None], ["Producto", "Costo receta", "Costos extra", "Costo total", "Porcentaje ganancia", "Precio sugerido", "Precio actual"],
           ["Americano", 495, 841.5, 1336.5, 0.15, None, 2500], ["Latte", 100, 170, 270, 0.15, None, 3200]]
INVENTARIO = [["Insumo", "Unidad", "Hay hoy", "Mínimo", "Estado", "Cantidad a pedir", "Uso semanal", "Proveedor"],
              ["Leche", "unidad", None, 12, "SIN CONTAR", 25, 25, None],
              ["Té Akbar", "caja", 0, "2 cajas", "SIN CONTAR", "1 caja", "800 g", "Bidfood"],
              ["Caja Akbar Té Verde", "un", None, "Se descontinúa", "SIN CONTAR", None, None, None]]


def informe_tipico():
    return etl.analizar("demo.xlsx", libro({"Inicio": [["FADWA"], ["texto"]], "Insumos": INSUMOS, "Recetas": RECETAS, "Costos y Precios": PRECIOS, "Lácteos": INVENTARIO}))


def por(inf, tipo, nombre):
    return next(r for r in inf.registros if r.tipo == tipo and r.datos.get("insumo", r.datos.get("producto")) == nombre)


def codigos(r):
    return {h.codigo for h in r.hallazgos}


# ---------------------------------------------------------------- reconocimiento
def test_reconoce_hojas_por_su_encabezado_aunque_el_nombre_sea_otro_y_la_cabecera_no_este_en_la_fila_1():
    inf = informe_tipico()
    assert inf.hojas_reconocidas == {"Insumos": "insumos_costos", "Recetas": "recetas", "Costos y Precios": "precios_productos", "Lácteos": "inventario_sector"}
    assert inf.hojas_ignoradas == ["Inicio"]
    assert len(inf.reales("precio_producto")) == 2          # la cabecera estaba en la fila 3


def test_procedencia_archivo_hoja_fila_y_huella():
    r = por(informe_tipico(), "insumo_costo", "Café en grano")
    assert r.procedencia["archivo"] == "demo.xlsx" and r.procedencia["hoja"] == "Insumos" and r.procedencia["fila"] == 3
    assert len(r.procedencia["huella"]) == 64


def test_archivo_sin_formato_conocido_lo_dice():
    inf = etl.analizar("x.xlsx", libro({"Hoja": [["a", "b", "c"], [1, 2, 3]]}))
    assert inf.hojas_reconocidas == {} and inf.hallazgos_globales[0].codigo == "sin_hojas_reconocidas"


# ---------------------------------------------------------------- faltante vs cero, ejemplos, errores
def test_ejemplos_quedan_fuera_de_lo_real():
    inf = informe_tipico()
    assert {r.datos["insumo"] for r in inf.reales("insumo_costo")} == {"Café en grano", "Leche", "Azúcar", "Servilleta", "Café en Grano"}
    assert inf.resumen()["excluidos"] == {"ejemplo": 1}


def test_cero_escrito_es_distinto_de_celda_vacia():
    inf = informe_tipico()
    azucar, leche = por(inf, "insumo_costo", "Azúcar"), por(inf, "insumo_costo", "Leche")
    assert azucar.datos["precio_compra"] == D(0) and azucar.datos["costo_unidad_base"] == D(0)
    assert leche.datos["precio_compra"] is None and leche.datos["costo_unidad_base"] is None
    assert "sin_datos_de_compra" in codigos(leche) and "sin_datos_de_compra" not in codigos(azucar)


def test_la_planilla_dice_costo_cero_pero_sin_datos_se_trata_como_desconocido():
    assert por(informe_tipico(), "insumo_costo", "Leche").datos["costo_unidad_base"] is None


def test_costo_se_recalcula_y_se_avisa_si_difiere_de_la_celda():
    wb = libro({"Insumos": [INSUMOS[0], ["Harina", "Saco", "g", 1000, 2000, 99]]})
    r = etl.analizar("x.xlsx", wb).reales("insumo_costo")[0]
    assert r.datos["costo_unidad_base"] == D(2) and "costo_difiere_de_la_planilla" in codigos(r)


def test_unidad_desconocida_y_existencia_cero_vs_sin_contar():
    inf = informe_tipico()
    assert "unidad_desconocida" in codigos(por(inf, "insumo_costo", "Servilleta"))
    te, leche = por(inf, "inventario", "Té Akbar"), por(inf, "inventario", "Leche")
    assert te.datos["existencia"] == D(0) and "sin_contar" not in codigos(te)
    assert leche.datos["existencia"] is None and "sin_contar" in codigos(leche)


def test_textos_no_numericos_no_se_convierten_se_conservan_y_se_avisan():
    te = por(informe_tipico(), "inventario", "Té Akbar")
    assert te.datos["minimo"] is None and te.datos["minimo_texto"] == "2 cajas" and "minimo_no_numerico" in codigos(te)
    assert te.datos["uso_semanal_texto"] == "800 g"
    assert "unidad_es_envase" in codigos(te)               # «caja» no es unidad base


def test_descontinuado_se_detecta_desde_el_minimo():
    r = por(informe_tipico(), "inventario", "Caja Akbar Té Verde")
    assert r.datos.get("descontinuado") is True and "descontinuado" in codigos(r)


def test_errores_de_excel_se_marcan_como_error_de_calculo():
    filas = [["Producto", "Costo receta", "Precio actual"], ["Café", "#VALUE!", 2500]]
    r = etl.analizar("x.xlsx", libro({"P": filas})).registros[0]
    assert r.datos["costo_receta"] is None and "error_de_calculo" in codigos(r)


def test_negativos_se_marcan():
    r = etl.analizar("x.xlsx", libro({"I": [INSUMOS[0], ["Raro", "x", "g", 1000, -5, None]]})).reales("insumo_costo")[0]
    assert "valor_negativo" in codigos(r)


# ---------------------------------------------------------------- cruces
def test_duplicados_normalizando_mayusculas_y_acentos():
    inf = informe_tipico()
    assert "duplicado" in codigos(por(inf, "insumo_costo", "Café en grano")) and "duplicado" in codigos(por(inf, "insumo_costo", "Café en Grano"))
    assert "duplicado" not in codigos(por(inf, "insumo_costo", "Leche"))


def test_receta_con_insumo_que_no_existe_y_producto_sin_ingredientes():
    inf = informe_tipico()
    agua = next(r for r in inf.registros if r.tipo == "receta_linea" and r.datos["insumo"] == "Agua")
    assert "insumo_de_receta_inexistente" in codigos(agua)
    assert "insumo_de_receta_inexistente" not in codigos(next(r for r in inf.registros if r.datos.get("insumo") == "Café en grano" and r.tipo == "receta_linea"))
    pan = next(r for r in inf.registros if r.tipo == "receta_linea" and r.datos["producto"] == "Trozo de pan")
    assert "producto_sin_ingredientes" in codigos(pan)
    sin_qty = next(r for r in inf.registros if r.tipo == "receta_linea" and r.datos["insumo"] == "Leche")
    assert sin_qty.datos["cantidad"] is None and "sin_cantidad" in codigos(sin_qty)


def test_unidad_de_la_receta_debe_coincidir_con_la_unidad_base_del_insumo():
    wb = libro({"Insumos": [INSUMOS[0], ["Harina", "Saco", "g", 1000, 2000, None], ["Huevo", "Bandeja", "un", 30, 6000, None]],
                "Recetas": [RECETAS[0], ["Torta", "Harina", 200, "g", None], ["Torta", "Huevo", 100, "g", None], ["Torta", "Huevo", 2, "unidad", None]]})
    inf = etl.analizar("x.xlsx", wb)
    lineas = {(r.datos["insumo"], r.datos["unidad"]): r for r in inf.reales("receta_linea")}
    assert "unidad_incompatible" not in codigos(lineas[("Harina", "g")]) and "unidad_incompatible" not in codigos(lineas[("Huevo", "u")])
    assert "unidad_incompatible" in codigos(lineas[("Huevo", "g")])


def test_factor_constante_de_costos_extra_se_senala_como_hallazgo_global():
    inf = etl.analizar("x.xlsx", libro({"P": [["Producto", "Costo receta", "Costos extra", "Precio actual"], ["A", 100, 170, 1], ["B", 200, 340, 1]]}))
    assert any(h.codigo == "costos_extra_factor_constante" and "1.7000" in h.mensaje for h in inf.hallazgos_globales)


# ---------------------------------------------------------------- seguridad
def test_celdas_que_empiezan_como_formula_se_neutralizan():
    wb = libro({"I": [INSUMOS[0], ["=HYPERLINK(\"http://malo\")", "x", "g", 1000, 100, None], ["@SUM(1)", "x", "g", 1000, 100, None]]})
    inf = etl.analizar("x.xlsx", wb)
    assert {r.datos["insumo"] for r in inf.reales("insumo_costo")} == {"'@SUM(1)"}          # texto que parece fórmula: inerte
    sin_nombre = [r for r in inf.registros if r.excluido == "sin_nombre"]                    # fórmula real: no se evalúa ni se pierde en silencio
    assert len(sin_nombre) == 1 and sin_nombre[0].fila == 2 and "fila_sin_nombre" in codigos(sin_nombre[0])


def test_csv_de_salida_neutraliza_formulas():
    out = etl.a_csv_seguro([{"n": "=1+1", "m": "ok"}, {"n": "-2", "m": None}], ["n", "m"])
    assert "'=1+1" in out and "'-2" in out and "\n=1" not in out


@pytest.mark.parametrize("nombre,contenido,texto", [
    ("a.exe", b"MZ", "no admitida"), ("a.xlsm", b"PK", "no admitida"), ("a.xlsx", b"", "vacío"), ("a.xlsx", b"no es zip", "no es un .xlsx"),
    ("a.xlsx", b"PK\x03\x04roto", "zip corrupto")])
def test_archivos_invalidos_se_rechazan(nombre, contenido, texto):
    with pytest.raises(etl.ArchivoInvalido, match=texto):
        etl.analizar(nombre, contenido)


def test_archivo_demasiado_grande_se_rechaza():
    with pytest.raises(etl.ArchivoInvalido, match="supera"):
        etl.validar_archivo("a.csv", b"x" * (etl.MAX_BYTES + 1))


def test_bomba_de_descompresion_se_rechaza():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<x/>")
        z.writestr("relleno.bin", b"\0" * (60 * 1024 * 1024))
    with pytest.raises(etl.ArchivoInvalido, match="bomba"):
        etl.validar_archivo("a.xlsx", b.getvalue())


def test_zip_sin_libro_o_con_macros_o_rutas_peligrosas_se_rechaza():
    def zip_con(*nombres):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n in nombres:
                z.writestr(n, "x")
        return b.getvalue()

    with pytest.raises(etl.ArchivoInvalido, match="falta xl/workbook"):
        etl.validar_archivo("a.xlsx", zip_con("otro.txt"))
    with pytest.raises(etl.ArchivoInvalido, match="macros"):
        etl.validar_archivo("a.xlsx", zip_con("xl/workbook.xml", "xl/vbaProject.bin"))
    with pytest.raises(etl.ArchivoInvalido, match="rutas"):
        etl.validar_archivo("a.xlsx", zip_con("xl/workbook.xml", "../evil.txt"))


def test_las_formulas_no_se_evaluan_se_lee_el_valor_guardado():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Insumos"
    ws.append(INSUMOS[0])
    ws.append(["X", "x", "g", 1000, "=1+1", None])      # sin valor calculado guardado: openpyxl no lo evalúa
    b = io.BytesIO()
    wb.save(b)
    assert etl.analizar("x.xlsx", b.getvalue()).reales("insumo_costo")[0].datos["precio_compra"] is None


# ---------------------------------------------------------------- tipos de producto y sectores
@pytest.mark.parametrize("nombre,sector,tipo,base", [
    ("Vaso 12 oz 50 u.", "Desechables y embalaje", "desechable_embalaje", "sector"),
    ("Torta de zanahoria y nuez (producto terminado) 16 u.", "Dulces y pastelería", "producto_terminado", "nombre"),
    ("Masa de waffle", "Dulces y pastelería", "preparacion_propia", "nombre"),
    ("Salsa tahini preparada", "Despensa", "preparacion_propia", "nombre"),
    ("Leche", "Lácteos y refrigerados", "materia_prima", "por_defecto"),
    (None, None, "materia_prima", "por_defecto")])
def test_tipo_de_producto_solo_se_infiere_de_senales_explicitas(nombre, sector, tipo, base):
    assert etl.clasificar_tipo(nombre, sector) == (tipo, base)


def test_sectores_con_variantes_de_nombre_quedan_en_un_codigo_canonico():
    assert etl.sector_canonico("Despensa y especias-salsas ") == etl.sector_canonico("Despensa y salsas") == ("despensa_especias", "Despensa y especias-salsas")
    assert etl.sector_canonico("Helados y toppings")[0] == etl.sector_canonico("Toppings y salsas dulces")[0]
    assert etl.sector_canonico("Cafés, té y bebidas")[0] == "cafes_te_bebidas" and etl.sector_canonico("Otro") is None and etl.sector_canonico(None) is None


def test_el_inventario_lleva_sector_y_tipo_y_avisa_lo_que_falta_confirmar():
    wb = libro({"Desechables y embalaje": [INVENTARIO[0], ["Vaso 8 oz", "un", None, 20, "SIN CONTAR", 100, None, None]],
                "Hoja rara": [INVENTARIO[0], ["Leche", "unidad", None, 12, "SIN CONTAR", 25, 25, None]]})
    inf = etl.analizar("x.xlsx", wb)
    vaso, leche = por(inf, "inventario", "Vaso 8 oz"), por(inf, "inventario", "Leche")
    assert (vaso.datos["sector_codigo"], vaso.datos["tipo_item"]) == ("desechables_embalaje", "desechable_embalaje") and "tipo_por_confirmar" not in codigos(vaso)
    assert leche.datos["sector_codigo"] is None and {"sector_desconocido", "tipo_por_confirmar"} <= codigos(leche)


# ---------------------------------------------------------------- CSV, idempotencia, cambios, plantillas
def test_csv_con_punto_y_coma_y_coma_decimal():
    csv_ = "Insumo;Cantidad comprada mensual;Unidad base;Cantidad comprada en unidad base;Precio compra\nHarina;Saco;g;1000;2500,5\n".encode()
    r = etl.analizar("insumos.csv", csv_).reales("insumo_costo")[0]
    assert r.datos["precio_compra"] == D("2500.5") and r.datos["costo_unidad_base"] == D("2.5005")


def test_mismo_archivo_misma_huella_y_se_reconoce_como_ya_importado():
    # Los MISMOS bytes. (Generar el libro dos veces no sirve: openpyxl escribe la fecha de creación y cambia cada segundo.)
    contenido = libro({"Inicio": [["FADWA"], ["texto"]], "Insumos": INSUMOS, "Recetas": RECETAS})
    a, b = etl.analizar("demo.xlsx", contenido), etl.analizar("copia.xlsx", contenido)
    assert a.huella == b.huella and etl.ya_importado(b, [a.huella]) and not etl.ya_importado(b, ["otra"])
    assert etl.analizar("demo.xlsx", libro({"Insumos": INSUMOS[:3]})).huella != a.huella
    # Guardar de nuevo los mismos datos cambia los bytes (otra huella): por eso la idempotencia tiene un segundo nivel, la clave natural de cada registro.
    reg = lambda inf: {r.clave_natural for r in inf.reales()}
    assert reg(a) == reg(etl.analizar("otra.xlsx", libro({"Inicio": [["FADWA"], ["texto"]], "Insumos": INSUMOS, "Recetas": RECETAS})))


def test_clave_natural_ignora_mayusculas_acentos_y_envases():
    a = etl.Registro("insumo_costo", "a", "h", "H", 1, {"insumo": "Café en grano 1000 g"})
    b = etl.Registro("insumo_costo", "b", "h2", "H", 9, {"insumo": "CAFE EN GRANO"})
    assert a.clave_natural == b.clave_natural


def test_cambios_distingue_nuevo_sin_cambio_y_actualiza():
    inf = etl.analizar("x.xlsx", libro({"Insumos": [INSUMOS[0], ["Harina", "Saco", "g", 1000, 2000, None], ["Sal", "Saco", "g", 1000, 500, None], ["Pan", "u", "u", 10, 6500, None]]}))
    regs = {r.datos["insumo"]: r for r in inf.reales()}
    existentes = {regs["Harina"].clave_natural: {"precio_compra": D(2000)}, regs["Sal"].clave_natural: {"precio_compra": D(450)}}
    c = etl.cambios(inf, existentes)
    assert [r.datos["insumo"] for r in c["nuevo"]] == ["Pan"] and [r.datos["insumo"] for r in c["sin_cambio"]] == ["Harina"] and [r.datos["insumo"] for r in c["actualiza"]] == ["Sal"]


def test_plantillas_se_leen_de_vuelta_con_el_mismo_lector():
    for tipo in ("insumos_costos", "recetas", "inventario_sector"):
        cab, texto = etl.plantilla(tipo)
        assert etl.reconocer([(1, cab)])[0] == tipo
        assert texto.splitlines()[0].split(",")[0] == cab[0]
    with pytest.raises(KeyError):
        etl.plantilla("nada")


def test_resumen_cuenta_por_tipo_y_codigo():
    s = informe_tipico().resumen()
    assert s["registros"] == {"insumo_costo": 5, "receta_linea": 4, "precio_producto": 2, "inventario": 3}
    assert s["hallazgos_por_codigo"]["duplicado"] == 2


# ---------------------------------------------------------------- archivos reales (solo local, nunca en el repo)
REALES = Path(os.environ["FADWA_DATOS_REALES"]) if os.environ.get("FADWA_DATOS_REALES") else None


@pytest.mark.skipif(not (REALES and (REALES / "BASE INVENTARIO.xlsx").exists() and (REALES / "FINAL costos corregido.xlsx").exists()),
                    reason="define FADWA_DATOS_REALES con la carpeta de los .xlsx originales")
def test_archivos_reales_no_pierden_informacion_relevante():
    inv = etl.analizar_ruta(REALES / "BASE INVENTARIO.xlsx")
    costos = etl.analizar_ruta(REALES / "FINAL costos corregido.xlsx")
    assert len(inv.hojas_reconocidas) == 9 and inv.hojas_ignoradas == ["Inicio", "Instrucciones", "Resumen"]
    assert len(inv.reales("inventario")) == 178
    assert len(costos.reales("insumo_costo")) == 154 and len(costos.reales("receta_linea")) == 416 and len(costos.reales("precio_producto")) == 29
    assert costos.resumen()["excluidos"] == {"ejemplo": 3}
    # cada registro conserva su procedencia
    assert all(r.procedencia["hoja"] and r.procedencia["fila"] > 1 for r in inv.registros + costos.registros)
    # lo que no tiene precio queda desconocido, no cero
    sin_precio = [r for r in costos.reales("insumo_costo") if r.datos["precio_compra"] is None]
    assert sin_precio and all(r.datos["costo_unidad_base"] is None for r in sin_precio)
    assert any(h.codigo == "costos_extra_factor_constante" for h in costos.hallazgos_globales)
