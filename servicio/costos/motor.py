"""Motor de costos y precios (reglas de negocio centralizadas).

Funciones puras: no leen ni escriben la base y no tienen estado. Todo en `Decimal`; nunca `float`.
Las reglas están en `specs/costos-inventario/business-rules.md` y cada una tiene prueba.

Principios:
* **Faltante no es cero.** Un precio, cantidad o costo desconocido es `None` y se propaga: el resultado se marca `completo=False`
  y lista lo que falta. Nunca se suma un faltante como 0 (daría un costo menor al real y un margen falso).
* **Margen no es recargo.** Margen = utilidad / precio neto (siempre < 100 %). Markup = utilidad / costo (puede superar 100 %).
  Son magnitudes distintas y se calculan por separado.
* **Nada codificado.** Tasas de impuesto, margen objetivo, markup y costos adicionales llegan como parámetros (`Parametros`);
  `vigente()` elige el valor que regía en una fecha para que un cambio no reescriba el pasado.
* **Redondeo solo al presentar.** Se calcula con precisión completa y se redondea a pesos al final (`a_pesos`).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Mapping, Sequence

CERO = Decimal(0)
UNO = Decimal(1)
CIEN = Decimal(100)


class ReglaInvalida(ValueError):
    """Un dato rompe una regla de negocio (cantidad no positiva, margen >= 100 %, tasa negativa, etc.)."""


def d(valor, nombre: str = "valor") -> Decimal | None:
    """Convierte a Decimal. None se queda en None (faltante). Rechaza bool, float no finito y texto no numérico."""
    if valor is None:
        return None
    if isinstance(valor, bool):
        raise ReglaInvalida(f"{nombre}: un booleano no es una cantidad")
    try:
        x = valor if isinstance(valor, Decimal) else Decimal(str(valor).strip().replace(",", "."))
    except Exception as e:  # noqa: BLE001 - se traduce a un error de dominio
        raise ReglaInvalida(f"{nombre}: «{valor}» no es un número") from e
    if not x.is_finite():
        raise ReglaInvalida(f"{nombre}: no es finito")
    return x


def a_pesos(valor: Decimal | None) -> int | None:
    """Pesos chilenos enteros, redondeo medio hacia arriba (misma convención de `servicio/iva.py`)."""
    return None if valor is None else int(valor.quantize(UNO, rounding=ROUND_HALF_UP))


def porcentaje(valor: Decimal | None, decimales: int = 2) -> Decimal | None:
    return None if valor is None else (valor * CIEN).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------- parámetros con vigencia
@dataclass(frozen=True)
class ValorVigente:
    clave: str
    valor: Decimal
    vigente_desde: date
    ambito: str = ""  # '' = general; o una categoría / producto


def vigente(valores: Iterable[ValorVigente], clave: str, en: date, ambito: str = "") -> ValorVigente | None:
    """El valor más reciente con `vigente_desde <= en`. Un ámbito específico gana sobre el general. None si no hay ninguno."""
    candidatos = [v for v in valores if v.clave == clave and v.vigente_desde <= en]
    for amb in ([ambito, ""] if ambito else [""]):
        propios = [v for v in candidatos if v.ambito == amb]
        if propios:
            return max(propios, key=lambda v: v.vigente_desde)
    return None


@dataclass(frozen=True)
class CostoAdicional:
    """Un costo que se suma al de la receta. `tipo`: 'fijo' (pesos por unidad), 'porcentaje_receta' (fracción del costo de receta)
    o 'porcentaje_precio' no se admite aquí porque dependería del precio y haría circular el cálculo."""
    nombre: str
    tipo: str
    valor: Decimal

    def __post_init__(self):
        if self.tipo not in ("fijo", "porcentaje_receta"):
            raise ReglaInvalida(f"costo adicional «{self.nombre}»: tipo «{self.tipo}» no soportado")
        if self.valor < 0:
            raise ReglaInvalida(f"costo adicional «{self.nombre}»: no puede ser negativo")


@dataclass(frozen=True)
class Parametros:
    tasa_impuesto: Decimal = CERO            # fracción: 0.19 = 19 %
    iva_recuperable: bool = True              # si el IVA de compra es crédito fiscal, el costo efectivo es el neto
    margen_objetivo: Decimal | None = None    # fracción de 0 a < 1
    markup_objetivo: Decimal | None = None    # fracción >= 0 (1.5 = 150 %)
    adicionales: tuple[CostoAdicional, ...] = ()

    def __post_init__(self):
        if self.tasa_impuesto < 0:
            raise ReglaInvalida("tasa de impuesto negativa")
        if self.margen_objetivo is not None and not (CERO <= self.margen_objetivo < UNO):
            raise ReglaInvalida("el margen objetivo debe estar entre 0 y menos de 100 % (con 100 % el precio sería infinito)")
        if self.markup_objetivo is not None and self.markup_objetivo < 0:
            raise ReglaInvalida("markup negativo")


# ---------------------------------------------------------------- insumos y recetas
def costo_unitario(precio_compra, cantidad_base, *, incluye_iva: bool = False, tasa_impuesto=CERO, iva_recuperable: bool = True) -> Decimal | None:
    """Costo por unidad base = precio de adquisición / cantidad adquirida en unidad base.

    Si el precio incluye IVA y el IVA es recuperable, el costo efectivo es el neto (precio / (1 + tasa)). Si no es recuperable
    forma parte del costo y se conserva completo. Faltante en cualquiera de los dos => None (no 0)."""
    precio, cant = d(precio_compra, "precio de compra"), d(cantidad_base, "cantidad en unidad base")
    if precio is None or cant is None:
        return None
    if cant <= 0:
        raise ReglaInvalida("la cantidad adquirida en unidad base debe ser mayor que cero")
    if precio < 0:
        raise ReglaInvalida("precio de compra negativo")
    tasa = d(tasa_impuesto, "tasa") or CERO
    if incluye_iva and iva_recuperable:
        precio = precio / (UNO + tasa)
    elif not incluye_iva and not iva_recuperable:
        precio = precio * (UNO + tasa)
    return precio / cant


def costo_ingrediente(cantidad_usada, costo_unitario_base) -> Decimal | None:
    q, c = d(cantidad_usada, "cantidad usada"), d(costo_unitario_base, "costo unitario")
    if q is None or c is None:
        return None
    if q < 0:
        raise ReglaInvalida("cantidad usada negativa")
    return q * c


@dataclass(frozen=True)
class LineaReceta:
    insumo: str
    cantidad: Decimal | None
    costo_unitario: Decimal | None


@dataclass(frozen=True)
class CostoReceta:
    costo: Decimal                      # suma de las líneas conocidas
    completo: bool                      # False si alguna línea no tiene costo calculable
    faltantes: tuple[str, ...]          # insumos de las líneas sin costo
    detalle: tuple[tuple[str, Decimal | None], ...]

    @property
    def utilizable(self) -> bool:
        return self.completo and bool(self.detalle)


def costo_receta(lineas: Sequence[LineaReceta]) -> CostoReceta:
    detalle, faltantes, total = [], [], CERO
    for ln in lineas:
        c = costo_ingrediente(ln.cantidad, ln.costo_unitario)
        detalle.append((ln.insumo, c))
        if c is None:
            faltantes.append(ln.insumo)
        else:
            total += c
    return CostoReceta(total, not faltantes and bool(lineas), tuple(faltantes), tuple(detalle))


@dataclass(frozen=True)
class CostoTotal:
    receta: CostoReceta
    adicionales: tuple[tuple[str, Decimal], ...]
    costo: Decimal | None               # None si la receta no está completa: no se afirma un costo parcial como total

    @property
    def completo(self) -> bool:
        return self.costo is not None


def costo_total(receta: CostoReceta, adicionales: Sequence[CostoAdicional] = ()) -> CostoTotal:
    extras = tuple((a.nombre, a.valor if a.tipo == "fijo" else receta.costo * a.valor) for a in adicionales)
    if not receta.utilizable:
        return CostoTotal(receta, extras, None)
    return CostoTotal(receta, extras, receta.costo + sum((v for _, v in extras), CERO))


# ---------------------------------------------------------------- precios y rentabilidad
def neto_desde_final(precio_final, tasa_impuesto) -> Decimal | None:
    p, t = d(precio_final, "precio final"), d(tasa_impuesto, "tasa") or CERO
    return None if p is None else p / (UNO + t)


def final_desde_neto(precio_neto, tasa_impuesto) -> Decimal | None:
    p, t = d(precio_neto, "precio neto"), d(tasa_impuesto, "tasa") or CERO
    return None if p is None else p * (UNO + t)


def precio_neto_por_margen(costo, margen_objetivo) -> Decimal | None:
    """Precio neto = costo / (1 - margen). El margen debe ser < 100 %."""
    c, m = d(costo, "costo"), d(margen_objetivo, "margen")
    if c is None or m is None:
        return None
    if not (CERO <= m < UNO):
        raise ReglaInvalida("margen objetivo fuera de rango [0, 1)")
    return c / (UNO - m)


def precio_neto_por_markup(costo, markup) -> Decimal | None:
    """Precio neto = costo x (1 + markup)."""
    c, k = d(costo, "costo"), d(markup, "markup")
    if c is None or k is None:
        return None
    if k < 0:
        raise ReglaInvalida("markup negativo")
    return c * (UNO + k)


@dataclass(frozen=True)
class Rentabilidad:
    costo: Decimal | None
    precio_neto: Decimal | None
    utilidad: Decimal | None            # precio neto - costo
    margen: Decimal | None              # utilidad / precio neto
    markup: Decimal | None              # utilidad / costo
    bajo_costo: bool | None             # utilidad < 0 (None si no se puede saber)


def rentabilidad(costo, precio_neto) -> Rentabilidad:
    c, p = d(costo, "costo"), d(precio_neto, "precio neto")
    if c is None or p is None:
        return Rentabilidad(c, p, None, None, None, None)
    u = p - c
    margen = (u / p) if p > 0 else None
    markup = (u / c) if c > 0 else None
    return Rentabilidad(c, p, u, margen, markup, u < 0)


@dataclass(frozen=True)
class Evaluacion:
    producto: str
    costo: CostoTotal
    precio_final_vigente: Decimal | None
    precio_neto_vigente: Decimal | None
    rentabilidad: Rentabilidad
    sugerido_neto_margen: Decimal | None
    sugerido_final_margen: Decimal | None
    sugerido_neto_markup: Decimal | None
    sugerido_final_markup: Decimal | None
    diferencia_final_vs_sugerido_margen: Decimal | None   # vigente - sugerido (negativo = el vigente está por debajo)
    diferencia_pct_vs_sugerido_margen: Decimal | None
    margen_bajo_objetivo: bool | None
    advertencias: tuple[str, ...] = ()


def evaluar(producto: str, lineas: Sequence[LineaReceta], precio_final_vigente, p: Parametros) -> Evaluacion:
    """Evalúa un producto de punta a punta con los parámetros dados. No toca nada: devuelve un resultado nuevo."""
    rec = costo_receta(lineas)
    tot = costo_total(rec, p.adicionales)
    vig_final = d(precio_final_vigente, "precio vigente")
    vig_neto = neto_desde_final(vig_final, p.tasa_impuesto)
    rent = rentabilidad(tot.costo, vig_neto)
    s_m = precio_neto_por_margen(tot.costo, p.margen_objetivo) if p.margen_objetivo is not None else None
    s_k = precio_neto_por_markup(tot.costo, p.markup_objetivo) if p.markup_objetivo is not None else None
    s_m_f, s_k_f = final_desde_neto(s_m, p.tasa_impuesto), final_desde_neto(s_k, p.tasa_impuesto)
    dif = (vig_final - s_m_f) if vig_final is not None and s_m_f is not None else None
    dif_pct = (dif / s_m_f) if dif is not None and s_m_f else None
    bajo = (rent.margen < p.margen_objetivo) if rent.margen is not None and p.margen_objetivo is not None else None
    adv = []
    if not tot.completo:
        adv.append("costo incompleto: " + (", ".join(rec.faltantes) if rec.faltantes else "receta sin líneas"))
    if p.margen_objetivo is None:
        adv.append("sin margen objetivo configurado")
    if vig_final is None:
        adv.append("sin precio vigente")
    return Evaluacion(producto, tot, vig_final, vig_neto, rent, s_m, s_m_f, s_k, s_k_f, dif, dif_pct, bajo, tuple(adv))


# ---------------------------------------------------------------- propagación y escenarios
def productos_afectados(recetas: Mapping[str, Sequence[LineaReceta]], insumo: str) -> list[str]:
    """Productos cuya receta usa el insumo (para recalcular cuando cambia su precio)."""
    return sorted(prod for prod, ls in recetas.items() if any(ln.insumo == insumo for ln in ls))


def con_precio_de_insumo(recetas: Mapping[str, Sequence[LineaReceta]], insumo: str, nuevo_costo_unitario) -> dict[str, tuple[LineaReceta, ...]]:
    """Copia de las recetas con el costo unitario del insumo cambiado. No modifica el original (los datos son inmutables)."""
    nuevo = d(nuevo_costo_unitario, "nuevo costo")
    return {prod: tuple(replace(ln, costo_unitario=nuevo) if ln.insumo == insumo else ln for ln in ls) for prod, ls in recetas.items()}


@dataclass(frozen=True)
class Comparacion:
    producto: str
    antes: Evaluacion
    despues: Evaluacion
    delta_costo: Decimal | None
    delta_costo_pct: Decimal | None
    delta_utilidad: Decimal | None
    delta_margen_puntos: Decimal | None   # en puntos porcentuales (fracción): despues.margen - antes.margen


def _resta(a, b):
    return None if a is None or b is None else a - b


def comparar(antes: Evaluacion, despues: Evaluacion) -> Comparacion:
    dc = _resta(despues.costo.costo, antes.costo.costo)
    dcp = (dc / antes.costo.costo) if dc is not None and antes.costo.costo else None
    return Comparacion(antes.producto, antes, despues, dc, dcp, _resta(despues.rentabilidad.utilidad, antes.rentabilidad.utilidad),
                       _resta(despues.rentabilidad.margen, antes.rentabilidad.margen))


@dataclass(frozen=True)
class Escenario:
    """Cambios hipotéticos. Aplicarlos NO modifica nada operativo; solo produce la comparación."""
    nombre: str = "escenario"
    costo_insumos: Mapping[str, Decimal] = field(default_factory=dict)   # insumo -> nuevo costo unitario
    parametros: Parametros | None = None                                  # reemplaza margen/impuesto/adicionales
    descuento_precio: Decimal | None = None                               # fracción sobre el precio final vigente (0.1 = 10 %)
    precio_final: Mapping[str, Decimal] = field(default_factory=dict)     # producto -> precio final propuesto


def simular(recetas: Mapping[str, Sequence[LineaReceta]], precios_finales: Mapping[str, Decimal | None], base: Parametros, esc: Escenario) -> list[Comparacion]:
    recetas_sim = recetas
    for insumo, costo in esc.costo_insumos.items():
        recetas_sim = con_precio_de_insumo(recetas_sim, insumo, costo)
    p_sim = esc.parametros or base
    if esc.descuento_precio is not None and not (CERO <= esc.descuento_precio < UNO):
        raise ReglaInvalida("el descuento debe estar entre 0 y menos de 100 %")
    salida = []
    for prod, lineas in recetas.items():
        vig = precios_finales.get(prod)
        antes = evaluar(prod, lineas, vig, base)
        precio_sim = esc.precio_final.get(prod, vig)
        if esc.descuento_precio is not None and precio_sim is not None:
            precio_sim = d(precio_sim) * (UNO - esc.descuento_precio)
        salida.append(comparar(antes, evaluar(prod, recetas_sim[prod], precio_sim, p_sim)))
    return salida
