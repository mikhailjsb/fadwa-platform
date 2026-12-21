"""ETL de planillas de inventario, insumos, recetas y precios (Excel y CSV). Solo LEE y analiza: no escribe en la base.

Produce una *vista previa* (`Informe`) que una persona revisa antes de confirmar nada. Cada registro lleva su procedencia
(archivo, huella, hoja, fila) y una lista de hallazgos con código y severidad. Reglas de calidad: `specs/costos-inventario/data-quality.md`.

Principios:
* **Faltante (`None`) no es cero (`Decimal(0)`).** Una celda vacía queda vacía; un 0 escrito es un 0.
* **No se inventa nada.** Un texto que no es número («1 caja», «invierno») no se convierte; queda como `texto` y se avisa.
* **Ejemplos fuera.** Filas marcadas «(ejemplo)» no entran a los registros reales.
* **Planilla no confiable.** Se valida extensión, tamaño, estructura del zip (bombas de descompresión) y se neutralizan celdas que
  empiezan por `= + - @` (inyección de fórmulas al exportar). Las fórmulas se leen por su último valor calculado, nunca se evalúan.
* **Idempotencia.** La huella SHA-256 del archivo y la clave natural de cada registro permiten reconocer una reimportación.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable

MAX_BYTES = 10 * 1024 * 1024          # 10 MB por archivo
MAX_DESCOMPRIMIDO = 100 * 1024 * 1024  # 100 MB una vez descomprimido
MAX_RATIO = 200                        # descomprimido / comprimido
MAX_FILAS_HOJA = 20000
EXTENSIONES = {".xlsx", ".csv"}

# severidades
ERROR, ADVERTENCIA, INFO = "error", "advertencia", "info"

# Unidades base que admite el esquema de `insumos` (g, ml, u, porcion) y sinónimos de las planillas reales.
UNIDADES = {
    "g": "g", "gr": "g", "gramo": "g", "gramos": "g", "kg": "kg", "kilo": "kg", "kilos": "kg",
    "ml": "ml", "cc": "ml", "l": "l", "lt": "l", "litro": "l", "litros": "l",
    "u": "u", "un": "u", "und": "u", "unidad": "u", "unidades": "u", "unid": "u",
    "porcion": "porcion", "porciones": "porcion", "rebanada": "porcion", "rebanadas": "porcion", "trozo": "porcion",
}
BASE = {"g", "ml", "u", "porcion"}
CONVERSION_A_BASE = {"kg": ("g", Decimal(1000)), "l": ("ml", Decimal(1000))}
ENVASES = {"bolsa", "caja", "paquete", "bandeja", "pack", "cajon", "saco", "frasco", "botella", "lata"}


# ------------------------------------------------------------------ utilidades
def sin_acentos(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def clave(texto: Any) -> str:
    """Clave de comparación de nombres: minúsculas, sin acentos, sin paréntesis ni cantidades de envase, sin puntuación."""
    s = sin_acentos(str(texto or "").casefold())
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\b\d+([.,]\d+)?\s*(g|gr|gramos|kg|ml|un|u|oz|cc|l)\b\.?", " ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def limpiar_texto(valor: Any) -> str | None:
    if valor is None:
        return None
    s = " ".join(str(valor).split())
    return s or None


def neutralizar_formula(texto: str | None) -> tuple[str | None, bool]:
    """Si un texto empieza como fórmula de planilla se antepone «'» (se guarda inerte) y se avisa."""
    if texto and texto[0] in "=+-@\t\r":
        return "'" + texto, True
    return texto, False


def numero(valor: Any) -> tuple[Decimal | None, str | None]:
    """(Decimal|None, texto_original_no_numerico|None). Vacío -> (None, None). 'abc' -> (None, 'abc'). 0 -> (Decimal(0), None)."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None, None
    if isinstance(valor, bool):
        return None, str(valor)
    if isinstance(valor, (int, Decimal)):
        return Decimal(valor), None
    if isinstance(valor, float):
        return (Decimal(repr(valor)) if valor == valor and valor not in (float("inf"), float("-inf")) else None), None
    t = str(valor).strip()
    if t.startswith("#"):
        return None, t                                  # #VALUE!, #DIV/0!, #REF!
    try:
        return Decimal(t.replace(" ", "").replace(",", ".")), None
    except InvalidOperation:
        return None, t


def unidad_normal(texto: Any) -> tuple[str | None, str | None]:
    """(unidad_canónica|None, motivo|None). Distingue base, convertible (kg, l), envase y desconocida."""
    t = limpiar_texto(texto)
    if t is None:
        return None, "sin_unidad"
    k = sin_acentos(t.casefold()).rstrip(".")
    if k in ENVASES:
        return None, "unidad_es_envase"
    if k in UNIDADES:
        return UNIDADES[k], None
    return None, "unidad_desconocida"


# ------------------------------------------------------------------ tipos de producto del inventario
# Los sectores del inventario (hojas de BASE INVENTARIO) son la clasificación de bodega. El *tipo* distingue cómo se costea y se repone cada ítem.
TIPOS = {
    "materia_prima": "Insumo que se transforma en una receta",
    "producto_terminado": "Producto comprado que se vende tal cual (reventa)",
    "preparacion_propia": "Preparación hecha en el local (masa, salsa, relleno)",
    "desechable_embalaje": "Vasos, tapas, bolsas y embalaje",
}
SECTORES = {  # nombre en la planilla (normalizado) -> (código, nombre canónico)
    "frutas y verduras": ("frutas_verduras", "Frutas y verduras"), "dulces y pasteleria": ("dulces_pasteleria", "Dulces y pastelería"),
    "lacteos y refrigerados": ("lacteos_refrigerados", "Lácteos y refrigerados"), "carnes y proteinas": ("carnes_proteinas", "Carnes y proteínas"),
    "panes y masas": ("panes_masas", "Panes y masas"), "cafes, te y bebidas": ("cafes_te_bebidas", "Cafés, té y bebidas"),
    "desechables y embalaje": ("desechables_embalaje", "Desechables y embalaje"),
    "toppings y salsas dulces": ("toppings_salsas_dulces", "Toppings y salsas dulces"), "helados y toppings": ("toppings_salsas_dulces", "Toppings y salsas dulces"),
    "despensa y especias-salsas": ("despensa_especias", "Despensa y especias-salsas"), "despensa y salsas": ("despensa_especias", "Despensa y especias-salsas"),
}


def sector_canonico(nombre: str | None) -> tuple[str, str] | None:
    return SECTORES.get(" ".join(sin_acentos(str(nombre or "")).casefold().split()))


def clasificar_tipo(nombre: str | None, sector: str | None = None) -> tuple[str, str]:
    """(tipo, base). Se infiere solo por señales explícitas de la planilla; lo demás es `materia_prima` por defecto y se marca para confirmar."""
    n = sin_acentos(str(nombre or "").casefold())
    sec = sector_canonico(sector)
    if sec and sec[0] == "desechables_embalaje":
        return "desechable_embalaje", "sector"
    if "producto terminado" in n:
        return "producto_terminado", "nombre"
    if re.search(r"\b(preparad[oa]s?|fabrica aqui|masa de waffle)\b", n):
        return "preparacion_propia", "nombre"
    return "materia_prima", "por_defecto"


# ------------------------------------------------------------------ modelo
@dataclass
class Hallazgo:
    codigo: str
    severidad: str
    mensaje: str


@dataclass
class Registro:
    tipo: str                       # insumo_costo | receta_linea | precio_producto | inventario
    archivo: str
    huella: str
    hoja: str
    fila: int
    datos: dict[str, Any]
    hallazgos: list[Hallazgo] = field(default_factory=list)
    excluido: str | None = None     # motivo si no pasa a operación (p. ej. ejemplo)

    def avisa(self, codigo: str, severidad: str, mensaje: str) -> None:
        self.hallazgos.append(Hallazgo(codigo, severidad, mensaje))

    @property
    def clave_natural(self) -> str:
        d = self.datos
        base = {"insumo_costo": (d.get("insumo"),), "receta_linea": (d.get("producto"), d.get("insumo")),
                "precio_producto": (d.get("producto"),), "inventario": (d.get("sector"), d.get("insumo"))}[self.tipo]
        return self.tipo + "|" + "|".join(clave(x) for x in base)

    @property
    def procedencia(self) -> dict:
        return {"archivo": self.archivo, "huella": self.huella, "hoja": self.hoja, "fila": self.fila}


@dataclass
class Informe:
    archivo: str
    huella: str
    registros: list[Registro]
    hojas_reconocidas: dict[str, str]
    hojas_ignoradas: list[str]
    hallazgos_globales: list[Hallazgo] = field(default_factory=list)

    def reales(self, tipo: str | None = None) -> list[Registro]:
        return [r for r in self.registros if r.excluido is None and (tipo is None or r.tipo == tipo)]

    def resumen(self) -> dict:
        cod = Counter(h.codigo for r in self.registros for h in r.hallazgos)
        sev = Counter(h.severidad for r in self.registros for h in r.hallazgos)
        return {"archivo": self.archivo, "huella": self.huella, "hojas_reconocidas": self.hojas_reconocidas, "hojas_ignoradas": self.hojas_ignoradas,
                "registros": {t: len(self.reales(t)) for t in ("insumo_costo", "receta_linea", "precio_producto", "inventario")},
                "excluidos": dict(Counter(r.excluido for r in self.registros if r.excluido)),
                "hallazgos_por_codigo": dict(cod), "hallazgos_por_severidad": dict(sev),
                "hallazgos_globales": [h.__dict__ for h in self.hallazgos_globales]}


class ArchivoInvalido(ValueError):
    pass


# ------------------------------------------------------------------ lectura segura
def huella_sha256(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def validar_archivo(nombre: str, contenido: bytes) -> str:
    ext = Path(nombre).suffix.lower()
    if ext not in EXTENSIONES:
        raise ArchivoInvalido(f"extensión «{ext}» no admitida (solo .xlsx y .csv)")
    if not contenido:
        raise ArchivoInvalido("archivo vacío")
    if len(contenido) > MAX_BYTES:
        raise ArchivoInvalido(f"el archivo supera {MAX_BYTES // (1024 * 1024)} MB")
    if ext == ".xlsx":
        if contenido[:2] != b"PK":
            raise ArchivoInvalido("no es un .xlsx válido (no es un zip)")
        try:
            with zipfile.ZipFile(io.BytesIO(contenido)) as z:
                infos = z.infolist()
                total = sum(i.file_size for i in infos)
                comprimido = max(sum(i.compress_size for i in infos), 1)
                if total > MAX_DESCOMPRIMIDO or total / comprimido > MAX_RATIO:
                    raise ArchivoInvalido("estructura sospechosa (posible bomba de descompresión)")
                nombres = {i.filename for i in infos}
                if any(n.startswith("/") or ".." in n.split("/") for n in nombres):
                    raise ArchivoInvalido("rutas internas inválidas en el archivo")
                if "xl/workbook.xml" not in nombres:
                    raise ArchivoInvalido("no es un libro de Excel (falta xl/workbook.xml)")
                if any(n.lower().endswith(("vbaproject.bin",)) or "macrosheets" in n.lower() for n in nombres):
                    raise ArchivoInvalido("el libro contiene macros; no se importa")
        except zipfile.BadZipFile as e:
            raise ArchivoInvalido("zip corrupto") from e
    return ext


def _hojas(nombre: str, contenido: bytes) -> dict[str, list[tuple[int, list]]]:
    """{hoja: [(n_fila, [celdas]), ...]} con valores calculados (no fórmulas)."""
    ext = validar_archivo(nombre, contenido)
    if ext == ".csv":
        texto = contenido.decode("utf-8-sig", errors="replace")
        try:
            dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t")
        except csv.Error:
            dialecto = csv.excel
        return {Path(nombre).stem: [(i, row) for i, row in enumerate(csv.reader(io.StringIO(texto), dialecto), start=1)]}
    import openpyxl  # import tardío: solo se necesita al leer .xlsx

    libro = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
    salida = {}
    for ws in libro.worksheets:
        filas = []
        for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
            if i > MAX_FILAS_HOJA:
                break
            filas.append((i, list(row)))
        salida[ws.title] = filas
    libro.close()
    return salida


# ------------------------------------------------------------------ reconocimiento de hojas
FIRMAS = {
    "insumos_costos": {"insumo", "unidad base", "precio compra"},
    "recetas": {"producto", "insumo", "cantidad usada"},
    "precios_productos": {"producto", "costo receta", "precio actual"},
    "inventario_sector": {"insumo", "unidad", "hay hoy", "minimo"},
}


def _encabezado(filas: list[tuple[int, list]]) -> tuple[int, dict[str, int]] | None:
    for n, row in filas[:6]:
        cols = {sin_acentos(str(c).strip().casefold()): i for i, c in enumerate(row) if c is not None and str(c).strip()}
        if len(cols) >= 3:
            return n, cols
    return None


def reconocer(filas: list[tuple[int, list]]) -> tuple[str, int, dict[str, int]] | None:
    enc = _encabezado(filas)
    if not enc:
        return None
    n, cols = enc
    for tipo, firma in FIRMAS.items():
        if firma <= set(cols):
            return tipo, n, cols
    return None


def _celda(row: list, cols: dict[str, int], nombre: str):
    i = cols.get(nombre)
    return row[i] if i is not None and i < len(row) else None


def _texto(reg: Registro, row, cols, nombre, campo):
    t = limpiar_texto(_celda(row, cols, nombre))
    t, riesgo = neutralizar_formula(t)
    if riesgo:
        reg.avisa("formula_neutralizada", ADVERTENCIA, f"«{campo}» empezaba como fórmula; se guardó como texto inerte")
    return t


def _num(reg: Registro, row, cols, nombre, campo, *, positivo=False):
    v, crudo = numero(_celda(row, cols, nombre))
    if crudo is not None:
        if crudo.startswith("#"):
            reg.avisa("error_de_calculo", ERROR, f"«{campo}» trae un error de Excel ({crudo})")
        else:
            reg.avisa("valor_no_numerico", ADVERTENCIA, f"«{campo}» no es número: «{crudo}»")
    if v is not None and v < 0:
        reg.avisa("valor_negativo", ERROR, f"«{campo}» es negativo ({v})")
    if positivo and v is not None and v == 0:
        reg.avisa("valor_cero_sospechoso", ADVERTENCIA, f"«{campo}» es 0 (¿dato real o falta cargarlo?)")
    return v, crudo


def _fila_sin_nombre(tipo, base, hoja, n, row, nombre_col_idx) -> Registro | None:
    """Fila con datos pero sin nombre (p. ej. una fórmula sin valor guardado): no se descarta en silencio, queda excluida y avisada."""
    resto = [c for i, c in enumerate(row) if i != nombre_col_idx and c is not None and str(c).strip()]
    if not resto:
        return None
    reg = Registro(tipo, *base, hoja, n, {"insumo": None, "producto": None, "sector": hoja.strip()})
    reg.excluido = "sin_nombre"
    reg.avisa("fila_sin_nombre", ERROR, "la fila tiene datos pero el nombre está vacío (¿fórmula sin valor calculado?); no se importa")
    return reg


def _es_ejemplo(*textos) -> bool:
    return any(t and "(ejemplo)" in str(t).casefold() for t in textos)


# ------------------------------------------------------------------ extractores por tipo de hoja
def _insumos_costos(base, hoja, n_enc, cols, filas):
    out = []
    for n, row in filas:
        if n <= n_enc or not any(c is not None for c in row[:6]):
            continue
        nombre_crudo = limpiar_texto(_celda(row, cols, "insumo"))
        if not nombre_crudo:
            if (sn := _fila_sin_nombre("insumo_costo", base, hoja, n, row, cols.get("insumo"))):
                out.append(sn)
            continue
        reg = Registro("insumo_costo", *base, hoja, n, {})
        reg.datos["insumo"] = _texto(reg, row, cols, "insumo", "insumo")
        reg.datos["tipo_item"], reg.datos["tipo_base"] = clasificar_tipo(nombre_crudo)
        if _es_ejemplo(nombre_crudo):
            reg.excluido = "ejemplo"
        reg.datos["presentacion"] = _texto(reg, row, cols, "cantidad comprada mensual", "presentación")
        u_crudo = _celda(row, cols, "unidad base")
        u, motivo = unidad_normal(u_crudo) if not isinstance(u_crudo, (int, float)) else (None, "unidad_desconocida")
        reg.datos["unidad_original"] = limpiar_texto(u_crudo) if u_crudo is not None else None
        if motivo:
            reg.avisa(motivo, ADVERTENCIA if motivo == "sin_unidad" else ERROR, f"unidad base «{u_crudo}»: {motivo}")
        reg.datos["unidad_base"] = u
        cant, _ = _num(reg, row, cols, "cantidad comprada en unidad base", "cantidad en unidad base", positivo=True)
        precio, _ = _num(reg, row, cols, "precio compra", "precio de compra")
        reg.datos["cantidad_base"], reg.datos["precio_compra"] = cant, precio
        # conversión kg->g, l->ml (la base de la planilla ya viene en g/ml; si no, se avisa)
        if cant is not None and cant <= 0:
            reg.avisa("cantidad_no_positiva", ERROR, "la cantidad comprada debe ser mayor que cero")
        calc = (precio / cant) if precio is not None and cant not in (None, 0) else None
        reg.datos["costo_unidad_base"] = calc
        cache, _ = numero(_celda(row, cols, "costo por unidad base"))
        if calc is not None and cache is not None and abs(calc - cache) > Decimal("0.01"):
            reg.avisa("costo_difiere_de_la_planilla", ADVERTENCIA, f"costo recalculado {calc:.4f} ≠ celda {cache:.4f}")
        if precio is None or cant is None:
            reg.avisa("sin_datos_de_compra", ADVERTENCIA, "falta precio o cantidad de compra: el costo queda desconocido (no 0)")
        elif cache == 0 and calc is None:
            reg.avisa("costo_cero_aparente", ADVERTENCIA, "la planilla muestra costo 0 sin datos de compra; se trata como desconocido")
        out.append(reg)
    return out


def _recetas(base, hoja, n_enc, cols, filas):
    out, producto_actual = [], None
    for n, row in filas:
        if n <= n_enc:
            continue
        p = limpiar_texto(_celda(row, cols, "producto"))
        i = limpiar_texto(_celda(row, cols, "insumo"))
        if p:
            producto_actual = p
        if not p and not i:
            continue
        if not i:                                          # producto sin ingredientes (p. ej. «Trozo pan Baguette»)
            reg = Registro("receta_linea", *base, hoja, n, {"producto": p, "insumo": None})
            reg.avisa("producto_sin_ingredientes", ADVERTENCIA, "producto sin líneas de receta")
            if _es_ejemplo(p):
                reg.excluido = "ejemplo"
            out.append(reg)
            continue
        reg = Registro("receta_linea", *base, hoja, n, {})
        reg.datos["producto"] = _texto(reg, row, cols, "producto", "producto") or producto_actual
        reg.datos["insumo"] = _texto(reg, row, cols, "insumo", "insumo")
        if _es_ejemplo(reg.datos["producto"], i):
            reg.excluido = "ejemplo"
        q, _ = _num(reg, row, cols, "cantidad usada", "cantidad usada")
        reg.datos["cantidad"] = q
        if q is None:
            reg.avisa("sin_cantidad", ADVERTENCIA, "la línea no tiene cantidad usada")
        elif q == 0:
            reg.avisa("cantidad_cero", ADVERTENCIA, "cantidad usada 0")
        u, motivo = unidad_normal(_celda(row, cols, "unidad"))
        reg.datos["unidad"] = u
        reg.datos["unidad_original"] = limpiar_texto(_celda(row, cols, "unidad"))
        if motivo:
            reg.avisa(motivo, ADVERTENCIA, f"unidad de la línea: {motivo}")
        out.append(reg)
    return out


def _precios(base, hoja, n_enc, cols, filas):
    out = []
    for n, row in filas:
        if n <= n_enc:
            continue
        nombre = limpiar_texto(_celda(row, cols, "producto"))
        if not nombre:
            if (sn := _fila_sin_nombre("precio_producto", base, hoja, n, row, cols.get("producto"))):
                out.append(sn)
            continue
        reg = Registro("precio_producto", *base, hoja, n, {})
        reg.datos["producto"] = _texto(reg, row, cols, "producto", "producto")
        if _es_ejemplo(nombre):
            reg.excluido = "ejemplo"
        for col, campo in (("costo receta", "costo_receta"), ("costos extra", "costos_extra"), ("costo total", "costo_total"),
                           ("porcentaje ganancia", "porcentaje_ganancia"), ("precio actual", "precio_actual"),
                           ("ganancia por unidad", "ganancia_planilla"), ("margen real", "margen_real_planilla"), ("% ganancia/precio venta", "pct_sobre_precio_planilla")):
            reg.datos[campo], _ = _num(reg, row, cols, col, campo.replace("_", " "))
        cr, ce = reg.datos["costo_receta"], reg.datos["costos_extra"]
        if cr and ce is not None:
            reg.datos["factor_extra_sobre_receta"] = ce / cr
        if reg.datos["precio_actual"] is None:
            reg.avisa("sin_precio_actual", ADVERTENCIA, "sin precio actual")
        if reg.datos["costo_receta"] is None:
            reg.avisa("sin_costo_de_receta", ADVERTENCIA, "sin costo de receta (receta incompleta)")
        out.append(reg)
    return out


def _inventario(base, hoja, n_enc, cols, filas):
    out = []
    for n, row in filas:
        if n <= n_enc:
            continue
        nombre = limpiar_texto(_celda(row, cols, "insumo"))
        if not nombre:
            if (sn := _fila_sin_nombre("inventario", base, hoja, n, row, cols.get("insumo"))):
                out.append(sn)
            continue
        reg = Registro("inventario", *base, hoja, n, {"sector": hoja.strip()})
        reg.datos["insumo"] = _texto(reg, row, cols, "insumo", "insumo")
        sec = sector_canonico(hoja)
        reg.datos["sector_codigo"] = sec[0] if sec else None
        if sec is None:
            reg.avisa("sector_desconocido", ADVERTENCIA, f"la hoja «{hoja.strip()}» no es un sector conocido del inventario")
        reg.datos["tipo_item"], reg.datos["tipo_base"] = clasificar_tipo(nombre, hoja)
        if reg.datos["tipo_base"] == "por_defecto":
            reg.avisa("tipo_por_confirmar", INFO, "tipo de producto asumido como materia prima; confirmar si es reventa, preparación propia o desechable")
        if _es_ejemplo(nombre):
            reg.excluido = "ejemplo"
        u_crudo = _celda(row, cols, "unidad")
        u, motivo = unidad_normal(u_crudo)
        reg.datos["unidad_original"] = limpiar_texto(u_crudo)
        reg.datos["unidad"] = u
        if motivo == "unidad_es_envase":
            reg.avisa("unidad_es_envase", ADVERTENCIA, f"«{u_crudo}» es un envase, no una unidad base: falta el contenido por envase")
        elif motivo:
            reg.avisa(motivo, ADVERTENCIA, f"unidad «{u_crudo}»: {motivo}")
        for col, campo in (("hay hoy", "existencia"), ("minimo", "minimo"), ("cantidad a pedir", "cantidad_a_pedir"), ("uso semanal", "uso_semanal")):
            v, crudo = numero(_celda(row, cols, col))
            reg.datos[campo] = v
            if crudo is not None and not crudo.startswith("#"):
                reg.datos[campo + "_texto"] = crudo
                reg.avisa(f"{campo}_no_numerico", ADVERTENCIA, f"«{campo}» es texto: «{crudo}»")
        reg.datos["proveedor"] = _texto(reg, row, cols, "proveedor", "proveedor")
        if "descontin" in str(reg.datos.get("minimo_texto", "")).casefold():
            reg.datos["descontinuado"] = True
            reg.avisa("descontinuado", INFO, "marcado como descontinuado en la planilla")
        if reg.datos["existencia"] is None:
            reg.avisa("sin_contar", INFO, "sin conteo de existencia (no se asume 0)")
        out.append(reg)
    return out


EXTRACTORES = {"insumos_costos": _insumos_costos, "recetas": _recetas, "precios_productos": _precios, "inventario_sector": _inventario}


# ------------------------------------------------------------------ análisis cruzado
def _cruzar(registros: list[Registro]) -> list[Hallazgo]:
    globales = []
    reales = [r for r in registros if r.excluido is None]
    # duplicados dentro de un tipo (insumos, inventario por sector)
    for tipo in ("insumo_costo", "inventario", "precio_producto"):
        vistos = defaultdict(list)
        for r in reales:
            if r.tipo == tipo:
                vistos[r.clave_natural].append(r)
        for k, rs in vistos.items():
            if len(rs) > 1:
                for r in rs:
                    r.avisa("duplicado", ADVERTENCIA, f"aparece {len(rs)} veces ({', '.join(f'{x.hoja}!{x.fila}' for x in rs)})")
    # receta -> insumos
    claves_insumo = {clave(r.datos["insumo"]) for r in reales if r.tipo == "insumo_costo"}
    claves_inventario = {clave(r.datos["insumo"]) for r in reales if r.tipo == "inventario"}
    if claves_insumo:
        for r in reales:
            if r.tipo == "receta_linea" and r.datos.get("insumo") and clave(r.datos["insumo"]) not in claves_insumo:
                r.avisa("insumo_de_receta_inexistente", ERROR, f"«{r.datos['insumo']}» no existe en la hoja de insumos")
    unidad_de = {clave(r.datos["insumo"]): r.datos.get("unidad_base") for r in reales if r.tipo == "insumo_costo"}
    for r in reales:
        if r.tipo != "receta_linea" or not r.datos.get("insumo"):
            continue
        ub, ul = unidad_de.get(clave(r.datos["insumo"])), r.datos.get("unidad")
        if ub and ul and ub != ul:
            r.avisa("unidad_incompatible", ERROR, f"la línea usa «{ul}» y el insumo se compra en «{ub}»: no se puede costear sin una conversión definida")
        elif ub is None and clave(r.datos["insumo"]) in unidad_de:
            r.avisa("insumo_sin_unidad_base", ADVERTENCIA, "el insumo no tiene unidad base definida")
    if claves_insumo and claves_inventario:
        for r in reales:
            if r.tipo == "inventario" and clave(r.datos["insumo"]) not in claves_insumo:
                r.avisa("inventario_sin_costo", INFO, "el insumo del inventario no tiene fila en la hoja de costos")
    # costo extra: factor constante sospechoso
    factores = {round(r.datos["factor_extra_sobre_receta"], 4) for r in reales if r.tipo == "precio_producto" and r.datos.get("factor_extra_sobre_receta") is not None}
    if len(factores) == 1:
        f = next(iter(factores))
        globales.append(Hallazgo("costos_extra_factor_constante", ADVERTENCIA,
                                 f"«costos extra» es siempre {f} veces el costo de receta: parece un factor fijo, no un costo medido. Confirmar antes de usarlo."))
    # productos del precio sin receta y viceversa
    prods_receta = {clave(r.datos["producto"]) for r in reales if r.tipo == "receta_linea" and r.datos.get("producto")}
    for r in reales:
        if r.tipo == "precio_producto" and prods_receta and clave(r.datos["producto"]) not in prods_receta:
            r.avisa("precio_sin_receta", ADVERTENCIA, "producto con precio pero sin receta")
    return globales


# ------------------------------------------------------------------ API
def analizar(nombre: str, contenido: bytes) -> Informe:
    """Lee un archivo y devuelve la vista previa. No escribe en ningún lado."""
    huella = huella_sha256(contenido)
    hojas = _hojas(nombre, contenido)
    base = (nombre, huella)
    registros, reconocidas, ignoradas = [], {}, []
    for hoja, filas in hojas.items():
        rec = reconocer(filas)
        if not rec:
            ignoradas.append(hoja)
            continue
        tipo, n_enc, cols = rec
        reconocidas[hoja] = tipo
        registros += EXTRACTORES[tipo](base, hoja, n_enc, cols, filas)
    inf = Informe(nombre, huella, registros, reconocidas, ignoradas)
    inf.hallazgos_globales = _cruzar(registros)
    if not reconocidas:
        inf.hallazgos_globales.append(Hallazgo("sin_hojas_reconocidas", ERROR, "ninguna hoja coincide con un formato conocido"))
    return inf


def analizar_ruta(ruta: str | Path) -> Informe:
    p = Path(ruta)
    return analizar(p.name, p.read_bytes())


def ya_importado(informe: Informe, huellas_previas: Iterable[str]) -> bool:
    """Idempotencia a nivel de archivo: el mismo contenido (SHA-256) no se importa dos veces."""
    return informe.huella in set(huellas_previas)


def cambios(informe: Informe, existentes: dict[str, dict]) -> dict[str, list[Registro]]:
    """Clasifica los registros reales contra lo ya guardado (por clave natural): nuevo / sin_cambio / actualiza.
    `existentes`: {clave_natural: datos_guardados}. Compara solo los campos presentes en el registro."""
    out = {"nuevo": [], "sin_cambio": [], "actualiza": []}
    for r in informe.reales():
        previo = existentes.get(r.clave_natural)
        if previo is None:
            out["nuevo"].append(r)
        elif all(previo.get(k) == v for k, v in r.datos.items() if v is not None and k in previo):
            out["sin_cambio"].append(r)
        else:
            out["actualiza"].append(r)
    return out


def a_csv_seguro(filas: list[dict], columnas: list[str]) -> str:
    """CSV de exportación con celdas neutralizadas contra inyección de fórmulas (se abre en Excel)."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(columnas)
    for f in filas:
        w.writerow([neutralizar_formula(None if f.get(c) is None else str(f[c]))[0] or "" for c in columnas])
    return buf.getvalue()


def plantilla(tipo: str) -> tuple[list[str], str]:
    """Encabezados de plantillas compatibles con el lector (para futuras actualizaciones)."""
    cabeceras = {
        "insumos_costos": ["Insumo", "Cantidad comprada mensual", "Unidad base", "Cantidad comprada en unidad base", "Precio compra"],
        "recetas": ["Producto", "Insumo", "Cantidad usada", "Unidad"],
        "inventario_sector": ["Insumo", "Unidad", "Hay hoy", "Mínimo", "Estado", "Cantidad a pedir", "Uso semanal", "Proveedor"],
    }
    if tipo not in cabeceras:
        raise KeyError(tipo)
    return cabeceras[tipo], a_csv_seguro([], cabeceras[tipo])
