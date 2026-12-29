"""Formato de números y moneda configurable (pantalla y archivos descargables).

Qué se configura (por empresa, tabla `formato_numerico`; sin fila rige el formato chileno):
  * pantalla: separador decimal, separador de miles, símbolo y código de moneda, decimales de la moneda y si el símbolo va antes o después;
  * archivos (CSV): separador de campos y separador decimal de los números.
Los montos del sistema son siempre enteros en la unidad de la moneda (CLP sin decimales); los decimales de la moneda solo cambian cómo se
MUESTRAN, nunca lo que se guarda. Un CSV con «;» de separador y coma decimal es lo que Excel en español de Chile abre sin romperse.

La configuración se lee solo si alguien la pide (una exportación, `/yo`): la sesión registra su conexión en un contexto de la petición y
`actual()` la consulta una vez. Fuera de una petición (pruebas, scripts) rige el formato por defecto.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

DECIMALES_VALIDOS = (",", ".")
MILES_VALIDOS = (".", ",", " ", "")
SEPARADORES_ARCHIVO = (";", ",", "\t")


class FormatoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Formato:
    decimal_pantalla: str = ","
    miles_pantalla: str = "."
    moneda_codigo: str = "CLP"
    moneda_simbolo: str = "$"
    moneda_decimales: int = 0
    simbolo_antes: bool = True
    archivo_separador: str = ";"
    archivo_decimal: str = ","

    def como_dict(self) -> dict[str, Any]:
        return asdict(self)


POR_DEFECTO = Formato()


def validar(datos: dict[str, Any]) -> Formato:
    """Convierte lo recibido en un `Formato` válido o levanta `FormatoInvalido` con el motivo (en español, para mostrar)."""
    base = POR_DEFECTO.como_dict()
    desconocidas = set(datos) - set(base)
    if desconocidas:
        raise FormatoInvalido(f"campos desconocidos: {', '.join(sorted(desconocidas))}")
    v = {**base, **{k: datos[k] for k in datos if datos[k] is not None}}
    if v["decimal_pantalla"] not in DECIMALES_VALIDOS:
        raise FormatoInvalido("El separador decimal debe ser coma o punto.")
    if v["miles_pantalla"] not in MILES_VALIDOS:
        raise FormatoInvalido("El separador de miles debe ser punto, coma, espacio o ninguno.")
    if v["decimal_pantalla"] == v["miles_pantalla"]:
        raise FormatoInvalido("El separador decimal y el de miles no pueden ser el mismo.")
    codigo = str(v["moneda_codigo"]).strip().upper()
    if len(codigo) != 3 or not codigo.isalpha() or not codigo.isascii():
        raise FormatoInvalido("El código de moneda son 3 letras (por ejemplo CLP o USD).")
    simbolo = str(v["moneda_simbolo"]).strip()
    if not 1 <= len(simbolo) <= 4:
        raise FormatoInvalido("El símbolo de la moneda va de 1 a 4 caracteres.")
    if isinstance(v["moneda_decimales"], bool) or not isinstance(v["moneda_decimales"], int) or not 0 <= v["moneda_decimales"] <= 2:
        raise FormatoInvalido("Los decimales de la moneda son 0, 1 o 2.")
    if not isinstance(v["simbolo_antes"], bool):
        raise FormatoInvalido("La posición del símbolo es antes o después.")
    if v["archivo_separador"] not in SEPARADORES_ARCHIVO:
        raise FormatoInvalido("El separador de campos del archivo debe ser punto y coma, coma o tabulación.")
    if v["archivo_decimal"] not in DECIMALES_VALIDOS:
        raise FormatoInvalido("El separador decimal del archivo debe ser coma o punto.")
    if v["archivo_separador"] == v["archivo_decimal"]:
        raise FormatoInvalido("En el archivo, el separador de campos y el decimal no pueden ser el mismo: las cifras se partirían en dos columnas.")
    return Formato(v["decimal_pantalla"], v["miles_pantalla"], codigo, simbolo, v["moneda_decimales"], v["simbolo_antes"],
                   v["archivo_separador"], v["archivo_decimal"])


def cargar(conexion, empresa_id: str) -> Formato:
    fila = conexion.execute(
        "SELECT decimal_pantalla, miles_pantalla, moneda_codigo, moneda_simbolo, moneda_decimales, simbolo_antes, archivo_separador, archivo_decimal "
        "FROM formato_numerico WHERE empresa_id = %s", (empresa_id,)).fetchone()
    return POR_DEFECTO if fila is None else Formato(*fila)


def guardar(conexion, empresa_id: str, datos: dict[str, Any], actor: str) -> Formato:
    f = validar(datos)
    conexion.execute(
        "INSERT INTO formato_numerico (empresa_id, decimal_pantalla, miles_pantalla, moneda_codigo, moneda_simbolo, moneda_decimales, "
        "simbolo_antes, archivo_separador, archivo_decimal, actualizado_por) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (empresa_id) DO UPDATE SET decimal_pantalla = EXCLUDED.decimal_pantalla, miles_pantalla = EXCLUDED.miles_pantalla, "
        "moneda_codigo = EXCLUDED.moneda_codigo, moneda_simbolo = EXCLUDED.moneda_simbolo, moneda_decimales = EXCLUDED.moneda_decimales, "
        "simbolo_antes = EXCLUDED.simbolo_antes, archivo_separador = EXCLUDED.archivo_separador, archivo_decimal = EXCLUDED.archivo_decimal, "
        "actualizado_por = EXCLUDED.actualizado_por, actualizado_en = clock_timestamp()",
        (empresa_id, f.decimal_pantalla, f.miles_pantalla, f.moneda_codigo, f.moneda_simbolo, f.moneda_decimales, f.simbolo_antes,
         f.archivo_separador, f.archivo_decimal, actor))
    return f


# --------------------------------------------------------------------------- contexto por petición
_contexto: ContextVar[dict | None] = ContextVar("formato_numerico", default=None)


def abrir_contexto() -> dict:
    """Lo abre el middleware de observabilidad: un diccionario mutable, compartido con los hilos del manejador."""
    datos: dict = {}
    _contexto.set(datos)
    return datos


def registrar(conexion, empresa_id: str) -> None:
    """La sesión deja aquí su conexión; la configuración se consulta solo si alguien la necesita."""
    datos = _contexto.get()
    if datos is not None:
        datos["conexion"], datos["empresa"] = conexion, empresa_id


def actual() -> Formato:
    datos = _contexto.get()
    if not datos:
        return POR_DEFECTO
    if "formato" not in datos:
        try:
            datos["formato"] = cargar(datos["conexion"], datos["empresa"]) if "conexion" in datos else POR_DEFECTO
        except Exception:  # una configuración ilegible nunca debe impedir una exportación
            datos["formato"] = POR_DEFECTO
    return datos["formato"]


# --------------------------------------------------------------------------- formatear
def _agrupar(entero: str, miles: str) -> str:
    if not miles or len(entero) <= 3:
        return entero
    partes = []
    while entero:
        partes.append(entero[-3:])
        entero = entero[:-3]
    return miles.join(reversed(partes))


def numero_pantalla(valor, decimales: int, f: Formato = POR_DEFECTO) -> str:
    """1234567.5 con 2 decimales → «1.234.567,50» (según la configuración)."""
    d = Decimal(str(valor)).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    signo = "-" if d < 0 else ""
    entero, _, frac = format(abs(d), "f").partition(".")
    cuerpo = _agrupar(entero, f.miles_pantalla) + (f.decimal_pantalla + frac if decimales else "")
    return signo + cuerpo


def moneda_pantalla(valor, f: Formato = POR_DEFECTO) -> str:
    """4500 → «$4.500»; con símbolo después, «4.500 $»."""
    cuerpo = numero_pantalla(valor, f.moneda_decimales, f)
    if cuerpo.startswith("-"):
        return "-" + (f.moneda_simbolo + cuerpo[1:] if f.simbolo_antes else cuerpo[1:] + " " + f.moneda_simbolo)
    return f.moneda_simbolo + cuerpo if f.simbolo_antes else cuerpo + " " + f.moneda_simbolo


def numero_archivo(valor, f: Formato = POR_DEFECTO) -> str:
    """Número para un CSV: sin separador de miles (Excel lo toma como número), con el decimal elegido y sin notación científica."""
    d = Decimal(str(valor))
    texto = format(d.normalize(), "f") if d != d.to_integral_value() else format(d.to_integral_value(), "f")
    return texto.replace(".", f.archivo_decimal)
