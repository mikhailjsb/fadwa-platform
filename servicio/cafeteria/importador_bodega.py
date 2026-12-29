"""Carga masiva de arranque en Bodega: stock, proveedores/precios y recetas (BOM).

Acepta CSV (`;` o `,`) y Excel `.xlsx` con sello Fadwa. Tope 500 filas y 1 MB.
dry_run valida sin escribir; dry_run=false aplica en una sola transacción y deja
rastro en auditoria_operaciones. Al exportar se neutralizan celdas que empiezan
por = + - @.
"""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .abastecimiento import Abastecimiento
from .importar_inventario import _clave
from .operacion import Nucleo, TransicionInvalida
from .. import documento
from ..core.permisos import Actor, Denegado, NoEncontrado
from .exportaciones import escritor_csv

TIPOS = ("stock", "proveedores", "recetas")
MAX_BYTES = 1 * 1024 * 1024
MAX_FILAS = 500
MAX_FILAS_LEIDAS = MAX_FILAS + 100   # filas que se recorren como máximo en un Excel (datos + sello + cabecera + holgura)
MAX_COLUMNAS = 60
BOM = "\ufeff"
FIN_LINEA = "\r\n"
INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")
ROLES_IMPORTAR = frozenset({"bodega", "administracion", "gerencia", "compras"})
ZONA = ZoneInfo("America/Santiago")
SELLO_CSV = "# Cafetería Fadwa · RUT 76.000.009-7 · Chillán"
# Paleta sello oficial de plantillas de carga
_EMERALD = "2D7A77"
_CREMA = "F7F4EC"
_ORO = "C5A255"
_CAB_OSCURO = "1F4E4B"

CABECERAS = {
    "stock": ("insumo_id", "nombre", "unidad", "stock_actual", "stock_minimo"),
    "proveedores": ("proveedor", "rut", "telefono", "rubro", "insumo_nombre", "precio_unitario", "unidad_compra"),
    "recetas": ("producto_nombre", "insumo_nombre", "cantidad", "unidad"),
}

INSTRUCCIONES_XLSX = {
    "stock": (
        "1. Completa stock_actual y/o stock_minimo en la hoja Datos (no borres la cabecera ni el sello Fadwa).",
        "2. Unidades válidas: las del catálogo (g, ml, u, porcion, kg, l, etc.). No cambies la unidad aquí.",
        "3. Puedes dejar stock_actual vacío si solo actualizas el mínimo, y viceversa.",
        "4. Guarda el archivo y súbelo en Bodega → Carga de datos → Excel / CSV (Fadwa).",
        "5. Revisa la previsualización y confirma. Todo se aplica en una sola operación.",
    ),
    "proveedores": (
        "1. Una fila por combinación proveedor + insumo (precio de compra).",
        "2. RUT chileno con dígito verificador. Teléfono opcional (WhatsApp).",
        "3. insumo_nombre debe coincidir con un insumo activo de la cafetería.",
        "4. precio_unitario ≥ 0 en pesos chilenos. unidad_compra: u, caja, kg, etc.",
        "5. Sube el archivo en Bodega → Carga de datos y confirma tras la validación.",
    ),
    "recetas": (
        "1. Cada fila es un insumo de la receta (BOM) de un producto de la carta.",
        "2. producto_nombre e insumo_nombre deben existir en este local.",
        "3. cantidad > 0 en la unidad del insumo (g, ml, u…).",
        "4. Se crea una versión nueva del producto conservando precio y estación.",
        "5. Sube el archivo en Bodega → Carga de datos y confirma tras la validación.",
    ),
}


class ImportacionInvalida(ValueError):
    """CSV rechazado antes de validar filas (tamaño, delimitador, tipo)."""


def celda_segura(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, Decimal):
        return format(valor, "f")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return str(valor)
    texto = str(valor)
    if texto[:1] in INICIO_FORMULA:
        return "'" + texto
    return texto


def _numero(texto: str | None) -> Decimal | None:
    if texto is None:
        return None
    t = str(texto).strip()
    if not t:
        return None
    t = t.replace(" ", "").replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation as error:
        raise ValueError("número inválido") from error


def detectar_delimitador(texto: str) -> str:
    muestra = texto[:4096]
    # Preferir el que más aparece en la primera línea no vacía.
    for linea in muestra.splitlines():
        if not linea.strip():
            continue
        n_pyc = linea.count(";")
        n_coma = linea.count(",")
        if n_pyc == 0 and n_coma == 0:
            continue
        return ";" if n_pyc >= n_coma else ","
    return ";"


def parsear_csv(csv_texto: str) -> tuple[list[str], list[dict[str, str]], str]:
    """Devuelve (cabeceras_normalizadas, filas_dict, delimitador)."""
    if csv_texto is None:
        raise ImportacionInvalida("falta el texto CSV")
    raw = csv_texto.encode("utf-8") if isinstance(csv_texto, str) else csv_texto
    if len(raw) > MAX_BYTES:
        raise ImportacionInvalida("el archivo supera 1 MB")
    texto = csv_texto.lstrip("\ufeff") if isinstance(csv_texto, str) else raw.decode("utf-8-sig")
    texto = texto.lstrip("\ufeff")
    if not texto.strip():
        raise ImportacionInvalida("el CSV está vacío")
    delim = detectar_delimitador(texto)
    lector = csv.reader(io.StringIO(texto), delimiter=delim)
    filas_raw = list(lector)
    if not filas_raw:
        raise ImportacionInvalida("el CSV está vacío")
    # Saltar filas de comentario / ejemplo (empiezan con # o (ejemplo))
    inicio = 0
    while inicio < len(filas_raw) and (
        not any(c.strip() for c in filas_raw[inicio])
        or (filas_raw[inicio][0].strip().startswith("#"))
    ):
        inicio += 1
    if inicio >= len(filas_raw):
        raise ImportacionInvalida("no hay cabecera en el CSV")
    cabeceras = [c.strip().casefold() for c in filas_raw[inicio]]
    datos: list[dict[str, str]] = []
    for i, fila in enumerate(filas_raw[inicio + 1 :], start=inicio + 2):
        if not any(c.strip() for c in fila):
            continue
        if fila and str(fila[0]).strip().startswith("#"):
            continue
        if any("(ejemplo)" in (c or "").casefold() for c in fila):
            continue
        datos.append({cabeceras[j] if j < len(cabeceras) else f"col{j}": (fila[j].strip() if j < len(fila) else "")
                      for j in range(max(len(cabeceras), len(fila)))})
    if len(datos) > MAX_FILAS:
        raise ImportacionInvalida(f"más de {MAX_FILAS} filas de datos")
    return cabeceras, datos, delim


def _exigir_rol_importar(actor: Actor, empresa_id: str) -> None:
    if not any(m.empresa_id == empresa_id and m.rol in ROLES_IMPORTAR for m in actor.membresias):
        raise Denegado("tu rol no permite la carga de datos de bodega")


def es_xlsx(contenido: bytes, nombre: str | None = None) -> bool:
    """ZIP/OOXML (PK) o extensión .xlsx."""
    if nombre and str(nombre).lower().endswith(".xlsx"):
        return True
    return bool(contenido) and contenido[:4] == b"PK\x03\x04"


def _ahora_clt() -> str:
    return datetime.now(ZONA).strftime("%d/%m/%Y %H:%M CLT")


def _filas_plantilla(conexion, empresa_id: str, sucursal_id: str, tipo: str) -> list[list[Any]]:
    """Filas de datos (sin cabecera) para CSV/XLSX, con celdas ya neutralizadas."""
    if tipo == "stock":
        repos = {
            r[0]: r[1]
            for r in conexion.execute(
                "SELECT insumo_id, minimo FROM cafeteria_reposicion "
                "WHERE empresa_id = %s AND sucursal_id = %s",
                (empresa_id, sucursal_id),
            ).fetchall()
        }
        filas = []
        for iid, nombre, unidad in conexion.execute(
            "SELECT id, nombre, unidad FROM insumos WHERE empresa_id = %s AND COALESCE(activo, true) ORDER BY nombre",
            (empresa_id,),
        ).fetchall():
            saldo = _saldo(conexion, empresa_id, sucursal_id, iid)
            minimo = repos.get(iid, "")
            filas.append([celda_segura(iid), celda_segura(nombre), celda_segura(unidad),
                          celda_segura(saldo), celda_segura(minimo)])
        return filas
    if tipo == "proveedores":
        return [
            [celda_segura("# (ejemplo) Lácteos del Sur"), celda_segura("76.543.210-K"),
             celda_segura("912345678"), celda_segura("lácteos"), celda_segura("Leche"),
             celda_segura("1200"), celda_segura("caja")],
            [celda_segura("# (ejemplo) Panadería Central"), celda_segura("76.111.222-3"),
             celda_segura("987654321"), celda_segura("panadería"), celda_segura("Pan"),
             celda_segura("800"), celda_segura("u")],
        ]
    sin_receta = conexion.execute(
        "SELECT p.nombre FROM carta_sucursal c "
        "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
        "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND COALESCE(p.activo, true) "
        "AND NOT EXISTS (SELECT 1 FROM receta_lineas r WHERE r.empresa_id = c.empresa_id "
        "  AND r.producto_id = c.producto_id AND r.version = c.version) "
        "ORDER BY p.nombre LIMIT 40",
        (empresa_id, sucursal_id),
    ).fetchall()
    if not sin_receta:
        sin_receta = conexion.execute(
            "SELECT p.nombre FROM carta_sucursal c "
            "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND COALESCE(p.activo, true) "
            "ORDER BY p.nombre LIMIT 20",
            (empresa_id, sucursal_id),
        ).fetchall()
    return [[celda_segura(nombre), "", "", ""] for (nombre,) in sin_receta]


def catalogo_carga(conexion, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
    """Insumos y productos del local para autocompletar la carga manual."""
    _exigir_rol_importar(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    insumos = [
        {"id": iid, "nombre": nombre, "unidad": unidad}
        for iid, nombre, unidad in conexion.execute(
            "SELECT id, nombre, unidad FROM insumos WHERE empresa_id = %s AND COALESCE(activo, true) ORDER BY nombre",
            (empresa_id,),
        ).fetchall()
    ]
    productos = [
        {"id": pid, "nombre": nombre}
        for pid, nombre in conexion.execute(
            "SELECT p.id, p.nombre FROM carta_sucursal c "
            "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND COALESCE(p.activo, true) "
            "ORDER BY p.nombre",
            (empresa_id, sucursal_id),
        ).fetchall()
    ]
    return {"insumos": insumos, "productos": productos}


def _mapa_insumos(conexion, empresa_id: str) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """por_id y por_nombre_clave → (id, nombre, unidad, activo)."""
    por_id: dict[str, tuple] = {}
    por_nombre: dict[str, tuple] = {}
    for iid, nombre, unidad, activo in conexion.execute(
        "SELECT id, nombre, unidad, COALESCE(activo, true) FROM insumos WHERE empresa_id = %s",
        (empresa_id,),
    ).fetchall():
        fila = (iid, nombre, unidad, activo)
        por_id[iid] = fila
        por_nombre[_clave(nombre)] = fila
    return por_id, por_nombre


def _saldo(conexion, empresa_id: str, sucursal_id: str, insumo_id: str) -> Decimal:
    return conexion.execute(
        "SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex "
        "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
        (empresa_id, sucursal_id, insumo_id),
    ).fetchone()[0]


def _tuvo_movimientos(conexion, empresa_id: str, sucursal_id: str, insumo_id: str) -> bool:
    return conexion.execute(
        "SELECT 1 FROM movimientos_kardex WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s LIMIT 1",
        (empresa_id, sucursal_id, insumo_id),
    ).fetchone() is not None


def plantilla_csv(conexion, actor: Actor, empresa_id: str, sucursal_id: str, tipo: str) -> str:
    _exigir_rol_importar(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    if tipo not in TIPOS:
        raise ImportacionInvalida("tipo de plantilla no válido")
    salida = io.StringIO()
    w = escritor_csv(salida, FIN_LINEA)
    w.writerow([SELLO_CSV])
    w.writerow(CABECERAS[tipo])
    for fila in _filas_plantilla(conexion, empresa_id, sucursal_id, tipo):
        w.writerow(fila)
    return BOM + salida.getvalue()


def plantilla_xlsx(conexion, actor: Actor, empresa_id: str, sucursal_id: str, tipo: str) -> bytes:
    """Excel corporativo: hoja Datos (sello + cabeceras + filas) e Instrucciones."""
    _exigir_rol_importar(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    if tipo not in TIPOS:
        raise ImportacionInvalida("tipo de plantilla no válido")

    libro = Workbook()
    ws = libro.active
    ws.title = "Datos"
    n_cols = len(CABECERAS[tipo])

    fill_marca = PatternFill("solid", fgColor=_EMERALD)
    font_marca = Font(name="Calibri", bold=True, size=14, color="FFFFFF")
    fill_meta = PatternFill("solid", fgColor=_CREMA)
    font_meta = Font(name="Calibri", size=10, color=_CAB_OSCURO)
    oro = Side(style="medium", color=_ORO)
    fill_cab = PatternFill("solid", fgColor=_CAB_OSCURO)
    font_cab = Font(name="Calibri", bold=True, size=10, color="FFFFFF")
    font_dato = Font(name="Calibri", size=10)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_cols)
    c1 = ws.cell(1, 1, "CAFETERÍA FADWA · CAFÉ CULTURA")
    c1.fill = fill_marca
    c1.font = font_marca
    c1.alignment = Alignment(horizontal="center", vertical="center")
    for col in range(1, n_cols + 1):
        ws.cell(1, col).fill = fill_marca
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n_cols)
    c2 = ws.cell(
        2, 1,
        f"RUT 76.000.009-7 · Arturo Prat 430, Local 14 · Chillán · Plantilla oficial: {tipo}",
    )
    c2.fill = fill_meta
    c2.font = font_meta
    c2.alignment = Alignment(horizontal="center", vertical="center")
    c2.border = Border(bottom=oro)
    for col in range(1, n_cols + 1):
        cel = ws.cell(2, col)
        cel.fill = fill_meta
        cel.border = Border(bottom=oro)
    ws.row_dimensions[2].height = 20

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=n_cols)
    c3 = ws.cell(3, 1, f"Generada: {_ahora_clt()}")
    c3.fill = fill_meta
    c3.font = Font(name="Calibri", size=9, color=_EMERALD)
    c3.alignment = Alignment(horizontal="center")
    for col in range(1, n_cols + 1):
        ws.cell(3, col).fill = fill_meta

    for i, h in enumerate(CABECERAS[tipo], start=1):
        cel = ws.cell(4, i, h)
        cel.fill = fill_cab
        cel.font = font_cab
        cel.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[4].height = 22
    ws.freeze_panes = "A5"

    for r_i, fila in enumerate(_filas_plantilla(conexion, empresa_id, sucursal_id, tipo), start=5):
        for c_i, valor in enumerate(fila, start=1):
            cel = ws.cell(r_i, c_i, valor if valor != "" else None)
            cel.font = font_dato

    for i in range(1, n_cols + 1):
        letra = get_column_letter(i)
        max_len = len(str(CABECERAS[tipo][i - 1]))
        for fila in ws.iter_rows(min_row=5, max_row=ws.max_row, min_col=i, max_col=i):
            for cel in fila:
                if cel.value is not None:
                    max_len = max(max_len, min(48, len(str(cel.value))))
        ws.column_dimensions[letra].width = max(12, max_len + 2)

    wi = libro.create_sheet("Instrucciones")
    wi["A1"] = "Cómo usar esta plantilla"
    wi["A1"].font = Font(name="Calibri", bold=True, size=14, color=_EMERALD)
    wi["A2"] = f"Tipo: {tipo} · Cafetería Fadwa · Chillán"
    wi["A2"].font = font_meta
    for i, paso in enumerate(INSTRUCCIONES_XLSX[tipo], start=4):
        wi.cell(i, 1, paso).font = Font(name="Calibri", size=11)
    wi.column_dimensions["A"].width = 100

    buf = io.BytesIO()
    libro.save(buf)
    return buf.getvalue()


def parsear_xlsx(contenido: bytes) -> tuple[list[str], list[dict[str, str]]]:
    """Lee la hoja Datos (o la primera) y detecta la fila de cabecera tras el sello Fadwa."""
    if contenido is None or not contenido:
        raise ImportacionInvalida("el archivo está vacío")
    if len(contenido) > MAX_BYTES:
        raise ImportacionInvalida("el archivo supera 1 MB")
    try:
        libro = load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
    except Exception as error:  # noqa: BLE001 - archivo corrupto del usuario
        raise ImportacionInvalida("no se pudo leer el Excel (.xlsx)") from error
    ws = libro["Datos"] if "Datos" in libro.sheetnames else libro[libro.sheetnames[0]]
    filas_raw: list[list[str]] = []
    recorridas = 0
    for fila in ws.iter_rows(values_only=True):
        # Un .xlsx de 150 KB puede declarar un millón de filas: se corta apenas se pasa del máximo (con holgura para sello y cabecera),
        # antes de acumular nada (antes se leía todo y bloqueaba el servidor decenas de segundos).
        recorridas += 1
        if recorridas > MAX_FILAS_LEIDAS:
            libro.close()
            raise ImportacionInvalida(f"el Excel tiene demasiadas filas (el máximo es {MAX_FILAS} de datos)")
        celdas = [("" if v is None else str(v).strip()) for v in fila[:MAX_COLUMNAS]]
        if any(celdas):
            filas_raw.append(celdas)
    libro.close()
    if not filas_raw:
        raise ImportacionInvalida("la hoja está vacía")

    esperadas = set()
    for cols in CABECERAS.values():
        esperadas |= set(cols)

    inicio = 0
    for i, fila in enumerate(filas_raw):
        claves = {c.strip().casefold() for c in fila if c.strip()}
        if claves & esperadas and len(claves & esperadas) >= 2:
            inicio = i
            break
    else:
        raise ImportacionInvalida("no se encontró la fila de cabeceras en el Excel")

    cabeceras = [c.strip().casefold() for c in filas_raw[inicio]]
    datos: list[dict[str, str]] = []
    for i, fila in enumerate(filas_raw[inicio + 1 :], start=inicio + 2):
        if not any(c.strip() for c in fila):
            continue
        if fila and str(fila[0]).strip().startswith("#"):
            continue
        if any("(ejemplo)" in (c or "").casefold() for c in fila):
            continue
        datos.append({
            cabeceras[j] if j < len(cabeceras) else f"col{j}": (fila[j].strip() if j < len(fila) else "")
            for j in range(max(len(cabeceras), len(fila)))
        })
    if len(datos) > MAX_FILAS:
        raise ImportacionInvalida(f"más de {MAX_FILAS} filas de datos")
    return cabeceras, datos


def texto_csv_desde_filas(cabeceras: list[str], filas: list[dict[str, str]]) -> str:
    """Serializa filas ya parseadas a CSV `;` para reutilizar el pipeline de importar()."""
    salida = io.StringIO()
    w = escritor_csv(salida, FIN_LINEA)
    w.writerow(cabeceras)
    for fila in filas:
        w.writerow([fila.get(h, "") for h in cabeceras])
    return salida.getvalue()


def contenido_a_csv_texto(contenido: bytes, nombre: str | None = None) -> str:
    """CSV UTF-8 o XLSX → texto CSV listo para importar()."""
    if len(contenido) > MAX_BYTES:
        raise ImportacionInvalida("el archivo supera 1 MB")
    if es_xlsx(contenido, nombre):
        cab, filas = parsear_xlsx(contenido)
        return texto_csv_desde_filas(cab, filas)
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ImportacionInvalida("el archivo no es UTF-8 ni Excel (.xlsx)") from error


def _cabeceras_ok(tipo: str, cabeceras: list[str]) -> bool:
    esperadas = set(CABECERAS[tipo])
    presentes = set(cabeceras)
    return esperadas.issubset(presentes)


def importar(
    nucleo: Nucleo,
    actor: Actor,
    conexion,
    empresa_id: str,
    sucursal_id: str,
    tipo: str,
    csv_texto: str,
    *,
    dry_run: bool = True,
) -> dict:
    _exigir_rol_importar(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    if tipo not in TIPOS:
        raise ImportacionInvalida("tipo de importación no válido")
    cabeceras, filas, _delim = parsear_csv(csv_texto)
    if not _cabeceras_ok(tipo, cabeceras):
        raise ImportacionInvalida(
            f"faltan columnas; se esperan: {', '.join(CABECERAS[tipo])}"
        )
    if tipo == "stock":
        return _importar_stock(nucleo, actor, conexion, empresa_id, sucursal_id, filas, dry_run=dry_run)
    if tipo == "proveedores":
        return _importar_proveedores(nucleo, actor, conexion, empresa_id, sucursal_id, filas, dry_run=dry_run)
    return _importar_recetas(nucleo, actor, conexion, empresa_id, sucursal_id, filas, dry_run=dry_run)


def _resultado(ok, dry_run, total, validas, errores, resumen, aplicados) -> dict:
    return {
        "ok": ok,
        "dry_run": dry_run,
        "total_filas": total,
        "validas": validas,
        "errores": errores,
        "resumen_cambios": resumen,
        "aplicados": aplicados,
    }


def _importar_stock(nucleo, actor, conexion, empresa_id, sucursal_id, filas, *, dry_run) -> dict:
    por_id, por_nombre = _mapa_insumos(conexion, empresa_id)
    abast = Abastecimiento(conexion)
    errores: list[dict] = []
    resumen: list[dict] = []
    pendientes: list[dict] = []
    vistos: set[str] = set()

    for n, fila in enumerate(filas, start=2):
        iid = (fila.get("insumo_id") or "").strip()
        nombre = (fila.get("nombre") or "").strip()
        try:
            stock = _numero(fila.get("stock_actual"))
            minimo = _numero(fila.get("stock_minimo"))
        except ValueError:
            errores.append({"fila": n, "motivo": "stock_actual o stock_minimo no es un número válido"})
            continue
        if stock is None and minimo is None:
            errores.append({"fila": n, "motivo": "indica stock_actual o stock_minimo"})
            continue
        if stock is not None and stock < 0:
            errores.append({"fila": n, "motivo": "stock_actual no puede ser negativo"})
            continue
        if minimo is not None and minimo < 0:
            errores.append({"fila": n, "motivo": "stock_minimo no puede ser negativo"})
            continue
        ins = None
        if iid:
            ins = por_id.get(iid)
        if ins is None and nombre:
            ins = por_nombre.get(_clave(nombre))
        if ins is None:
            errores.append({"fila": n, "motivo": "insumo no encontrado"})
            continue
        if not ins[3]:
            errores.append({"fila": n, "motivo": f"insumo «{ins[1]}» está inactivo"})
            continue
        if ins[0] in vistos:
            errores.append({"fila": n, "motivo": "insumo repetido en el archivo"})
            continue
        vistos.add(ins[0])
        if minimo is not None:
            try:
                actor.exigir("configurar_reposicion", empresa_id, sucursal_id)
            except (Denegado, NoEncontrado):
                errores.append({"fila": n, "motivo": "tu rol no puede actualizar el mínimo de reposición"})
                continue
        if stock is not None:
            try:
                actor.exigir("inventario_inicial", empresa_id, sucursal_id)
            except (Denegado, NoEncontrado):
                try:
                    actor.exigir("registrar_conteo", empresa_id, sucursal_id)
                except (Denegado, NoEncontrado):
                    errores.append({"fila": n, "motivo": "tu rol no puede registrar stock"})
                    continue
        actual = _saldo(conexion, empresa_id, sucursal_id, ins[0])
        cambio = {
            "fila": n,
            "insumo_id": ins[0],
            "nombre": ins[1],
            "unidad": ins[2],
            "stock_actual": str(stock) if stock is not None else None,
            "stock_sistema": str(actual),
            "stock_minimo": str(minimo) if minimo is not None else None,
        }
        resumen.append(cambio)
        pendientes.append({**cambio, "stock": stock, "minimo": minimo})

    validas = len(pendientes)
    if dry_run or validas == 0:
        return _resultado(len(errores) == 0 and validas > 0, True, len(filas), validas, errores, resumen, 0)

    aplicados = 0
    with conexion.transaction():
        for p in pendientes:
            if p["stock"] is not None:
                if not _tuvo_movimientos(conexion, empresa_id, sucursal_id, p["insumo_id"]):
                    nucleo.inventario_inicial(actor, empresa_id, sucursal_id, {p["insumo_id"]: p["stock"]})
                else:
                    # Conteo + ajuste inmediato si administración puede aprobar.
                    r = abast.registrar_conteo(
                        actor, empresa_id, sucursal_id, p["insumo_id"], p["stock"],
                        "carga masiva CSV", clave=uuid.uuid4().hex,
                    )
                    if Decimal(str(r["diferencia"])) != 0:
                        try:
                            actor.exigir("aprobar_ajuste", empresa_id, sucursal_id)
                            abast.resolver_conteo(
                                actor, empresa_id, r["conteo_id"], "aprobado",
                                "ajuste por carga masiva CSV",
                            )
                        except (Denegado, NoEncontrado):
                            # Queda pendiente de aprobación; el conteo ya quedó registrado.
                            pass
            if p["minimo"] is not None:
                prev = conexion.execute(
                    "SELECT minimo, objetivo, factor_compra, canal, proveedor_id, minimo_operativa "
                    "FROM cafeteria_reposicion WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
                    (empresa_id, sucursal_id, p["insumo_id"]),
                ).fetchone()
                if prev:
                    objetivo = max(prev[1], p["minimo"]) if prev[1] is not None else max(p["minimo"], Decimal(1))
                    abast.configurar_reposicion(
                        actor, empresa_id, sucursal_id, p["insumo_id"],
                        minimo=p["minimo"], objetivo=objetivo, canal=prev[3],
                        proveedor_id=prev[4], factor_compra=prev[2], minimo_operativa=prev[5],
                    )
                else:
                    objetivo = p["minimo"] if p["minimo"] > 0 else Decimal(1)
                    if objetivo < p["minimo"]:
                        objetivo = p["minimo"]
                    if objetivo == 0:
                        objetivo = Decimal(1)
                    abast.configurar_reposicion(
                        actor, empresa_id, sucursal_id, p["insumo_id"],
                        minimo=p["minimo"], objetivo=max(objetivo, p["minimo"] or Decimal(1)),
                        canal="compras",
                    )
            aplicados += 1
        nucleo._auditar(
            actor, empresa_id, sucursal_id, "importar_csv_bodega", "importacion", sucursal_id,
            motivo="stock", datos={"tipo": "stock", "aplicados": aplicados, "errores": len(errores)},
        )
    return _resultado(True, False, len(filas), validas, errores, resumen, aplicados)


def _importar_proveedores(nucleo, actor, conexion, empresa_id, sucursal_id, filas, *, dry_run) -> dict:
    try:
        actor.exigir("gestionar_proveedores", empresa_id, None)
    except (Denegado, NoEncontrado):
        raise Denegado("tu rol no permite importar proveedores")
    por_id, por_nombre = _mapa_insumos(conexion, empresa_id)
    abast = Abastecimiento(conexion)
    errores: list[dict] = []
    resumen: list[dict] = []
    pendientes: list[dict] = []

    for n, fila in enumerate(filas, start=2):
        proveedor = (fila.get("proveedor") or "").strip()
        rut = (fila.get("rut") or "").strip()
        telefono = (fila.get("telefono") or "").strip()
        rubro = (fila.get("rubro") or "").strip()
        insumo_nombre = (fila.get("insumo_nombre") or "").strip()
        try:
            precio = _numero(fila.get("precio_unitario"))
        except ValueError:
            errores.append({"fila": n, "motivo": "precio_unitario no es un número válido"})
            continue
        unidad_compra = (fila.get("unidad_compra") or "").strip() or "u"
        if not proveedor:
            errores.append({"fila": n, "motivo": "falta el nombre del proveedor"})
            continue
        if not rut:
            errores.append({"fila": n, "motivo": "falta el RUT del proveedor"})
            continue
        try:
            rut_n = documento.normalizar_rut(rut)
        except documento.DocumentoInvalido as error:
            errores.append({"fila": n, "motivo": str(error)})
            continue
        if not insumo_nombre:
            errores.append({"fila": n, "motivo": "falta insumo_nombre"})
            continue
        ins = por_nombre.get(_clave(insumo_nombre))
        if ins is None:
            errores.append({"fila": n, "motivo": f"insumo «{insumo_nombre}» no encontrado"})
            continue
        if precio is None or precio < 0:
            errores.append({"fila": n, "motivo": "precio_unitario debe ser ≥ 0"})
            continue
        cambio = {
            "fila": n,
            "proveedor": proveedor,
            "rut": rut_n,
            "telefono": telefono or None,
            "rubro": rubro or None,
            "insumo_id": ins[0],
            "insumo_nombre": ins[1],
            "precio_unitario": str(precio),
            "unidad_compra": unidad_compra,
        }
        resumen.append(cambio)
        pendientes.append(cambio)

    validas = len(pendientes)
    if dry_run or validas == 0:
        return _resultado(len(errores) == 0 and validas > 0, True, len(filas), validas, errores, resumen, 0)

    aplicados = 0
    with conexion.transaction():
        for p in pendientes:
            reg = abast.registrar_proveedor(actor, empresa_id, p["rut"], p["proveedor"])
            proveedor_id = reg["proveedor_id"]
            if p["telefono"]:
                try:
                    abast.configurar_pedido_proveedor(
                        actor, empresa_id, proveedor_id, "whatsapp", whatsapp=p["telefono"],
                    )
                except TransicionInvalida:
                    pass  # teléfono opcional: no tumba la fila ya validada
            # Precio unitario ofrecido (no cambia costos de kardex).
            conexion.execute(
                "INSERT INTO precios_compra (empresa_id, insumo_id, proveedor_id, costo_unitario_clp, origen, referencia) "
                "VALUES (%s, %s, %s, %s, 'cotizacion', %s)",
                (empresa_id, p["insumo_id"], proveedor_id, Decimal(p["precio_unitario"]),
                 f"csv:{uuid.uuid4().hex[:10]}"),
            )
            # Proveedor habitual + mínimo conservado si ya existía.
            prev = conexion.execute(
                "SELECT minimo, objetivo, factor_compra, minimo_operativa FROM cafeteria_reposicion "
                "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
                (empresa_id, sucursal_id, p["insumo_id"]),
            ).fetchone()
            if prev:
                abast.configurar_reposicion(
                    actor, empresa_id, sucursal_id, p["insumo_id"],
                    minimo=prev[0], objetivo=prev[1], canal="directo",
                    proveedor_id=proveedor_id, factor_compra=prev[2], minimo_operativa=prev[3],
                )
            else:
                try:
                    actor.exigir("configurar_reposicion", empresa_id, sucursal_id)
                    abast.configurar_reposicion(
                        actor, empresa_id, sucursal_id, p["insumo_id"],
                        minimo=0, objetivo=1, canal="directo", proveedor_id=proveedor_id,
                    )
                except (Denegado, NoEncontrado):
                    pass
            aplicados += 1
        nucleo._auditar(
            actor, empresa_id, sucursal_id, "importar_csv_bodega", "importacion", sucursal_id,
            motivo="proveedores", datos={"tipo": "proveedores", "aplicados": aplicados, "errores": len(errores)},
        )
    return _resultado(True, False, len(filas), validas, errores, resumen, aplicados)


def _importar_recetas(nucleo, actor, conexion, empresa_id, sucursal_id, filas, *, dry_run) -> dict:
    try:
        actor.exigir("publicar_producto", empresa_id, None)
        actor.exigir("configurar_estructura", empresa_id, sucursal_id)
    except (Denegado, NoEncontrado):
        raise Denegado("tu rol no permite importar recetas")
    por_id, por_nombre = _mapa_insumos(conexion, empresa_id)
    productos: dict[str, list[str]] = {}
    for pid, nombre in conexion.execute(
        "SELECT id, nombre FROM productos_venta WHERE empresa_id = %s", (empresa_id,),
    ).fetchall():
        productos.setdefault(_clave(nombre), []).append(pid)

    errores: list[dict] = []
    resumen: list[dict] = []
    # Agrupar por producto: {pid: {insumo_id: cantidad, ...}}
    por_producto: dict[str, dict[str, Decimal]] = {}
    nombres_prod: dict[str, str] = {}

    for n, fila in enumerate(filas, start=2):
        producto_nombre = (fila.get("producto_nombre") or "").strip()
        insumo_nombre = (fila.get("insumo_nombre") or "").strip()
        unidad = (fila.get("unidad") or "").strip()
        try:
            cantidad = _numero(fila.get("cantidad"))
        except ValueError:
            errores.append({"fila": n, "motivo": "cantidad no es un número válido"})
            continue
        if not producto_nombre:
            errores.append({"fila": n, "motivo": "falta producto_nombre"})
            continue
        if not insumo_nombre:
            errores.append({"fila": n, "motivo": "falta insumo_nombre"})
            continue
        if cantidad is None or cantidad <= 0:
            errores.append({"fila": n, "motivo": "cantidad debe ser mayor que 0"})
            continue
        cands = productos.get(_clave(producto_nombre), [])
        if len(cands) != 1:
            errores.append({
                "fila": n,
                "motivo": "producto no está en la carta" if not cands else "nombre de producto ambiguo",
            })
            continue
        pid = cands[0]
        ins = por_nombre.get(_clave(insumo_nombre))
        if ins is None:
            errores.append({"fila": n, "motivo": f"insumo «{insumo_nombre}» no encontrado"})
            continue
        if unidad and unidad.casefold() not in {ins[2].casefold()}:
            # Aviso suave: unidad distinta a la del insumo.
            pass
        vigencia = conexion.execute(
            "SELECT version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = %s",
            (empresa_id, sucursal_id, pid),
        ).fetchone()
        if vigencia is None:
            errores.append({"fila": n, "motivo": "el producto no está vigente en este local"})
            continue
        por_producto.setdefault(pid, {})
        por_producto[pid][ins[0]] = por_producto[pid].get(ins[0], Decimal(0)) + cantidad
        nombres_prod[pid] = producto_nombre
        resumen.append({
            "fila": n,
            "producto_id": pid,
            "producto_nombre": producto_nombre,
            "insumo_id": ins[0],
            "insumo_nombre": ins[1],
            "cantidad": str(cantidad),
            "unidad": ins[2],
        })

    validas = len(resumen)
    if dry_run or validas == 0:
        return _resultado(len(errores) == 0 and validas > 0, True, len(filas), validas, errores, resumen, 0)

    aplicados = 0
    with conexion.transaction():
        for pid, receta_csv in por_producto.items():
            vig = conexion.execute(
                "SELECT version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = %s",
                (empresa_id, sucursal_id, pid),
            ).fetchone()[0]
            # Partir de la receta vigente y sobrescribir/agregar líneas del CSV.
            actual = {
                i: Decimal(c)
                for i, c in conexion.execute(
                    "SELECT insumo_id, cantidad FROM receta_lineas "
                    "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                    (empresa_id, pid, vig),
                ).fetchall()
            }
            nueva_receta = {**actual, **receta_csv}
            if nueva_receta == actual:
                continue
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, pid))
            precio, estacion = conexion.execute(
                "SELECT precio_clp, estacion FROM producto_versiones "
                "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                (empresa_id, pid, vig),
            ).fetchone()
            nueva = conexion.execute(
                "SELECT COALESCE(max(version), 0) + 1 FROM producto_versiones "
                "WHERE empresa_id = %s AND producto_id = %s",
                (empresa_id, pid),
            ).fetchone()[0]
            conexion.execute(
                "INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (empresa_id, pid, nueva, precio, estacion, actor.usuario_id),
            )
            for iid, cantidad in nueva_receta.items():
                conexion.execute(
                    "INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (empresa_id, pid, nueva, iid, cantidad),
                )
            conexion.execute(
                "UPDATE carta_sucursal SET version = %s "
                "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                (nueva, empresa_id, pid, vig),
            )
            aplicados += 1
        nucleo._auditar(
            actor, empresa_id, sucursal_id, "importar_csv_bodega", "importacion", sucursal_id,
            motivo="recetas",
            datos={"tipo": "recetas", "productos": aplicados, "filas": validas, "errores": len(errores)},
        )
    return _resultado(True, False, len(filas), validas, errores, resumen, aplicados)
