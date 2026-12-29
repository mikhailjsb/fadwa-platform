"""Unidades comerciales de compra (presentación) a partir de cantidades de receta.

Convierte sugerencias absurdas de receta (2 g Tahini, 10 ml aceite) en packs
reales de compra para cafetería. Conserva cantidad_base + unidad_base para la
matemática interna; expone cantidad_compra_texto limpio para WhatsApp / UI / PDF
y cantidad_compra_base (pack comercial expresado en unidad_base) para costear
el pack exacto (p. ej. Palta 1 kg = 1000 g × $/g).
"""
from __future__ import annotations

import math
import re
from decimal import Decimal, ROUND_CEILING
from typing import Any

def _norm(s: str) -> str:
    return (s or "").casefold().strip()

# Especialidades en frasco / especia → 500 g.
_FRASCO_500 = re.compile(
    r"\b(tahini|tahina|zatar|zaatar|za'atar|sumac|sumaq|halawa|halva|"
    r"cardamomo|canela|pimienta|esencia|sahlep|sameh|maramie|"
    r"agua de rosas|mermelada|mlokhied|mloukhiya)\b",
    re.I,
)

# Bulk / vega / secos → 1 kg.
_KILO = re.compile(
    r"\b(palta|harina|azucar|azúcar|arroz|papa|papas|cebolla|tomate|"
    r"limon|limón|fruta|verdura|menta|perejil|cilantro|choclo)\b",
    re.I,
)

# Líquidos embotellados → 1 L.
_BOTELLA_L = re.compile(
    r"\b(aceite|leche|vinagre|jugo|agua mineral|crema|salsa)\b",
    re.I,
)

_HUEVO = re.compile(r"\bhuevos?\b", re.I)


def _dec(v) -> Decimal:
    if isinstance(v, Decimal):
        return v
    try:
        return Decimal(str(v))
    except Exception:
        return Decimal(0)


def _ceil_packs(necesario: Decimal, pack: Decimal) -> int:
    if pack <= 0:
        return 1
    if necesario <= 0:
        return 1
    n = (necesario / pack).to_integral_value(rounding=ROUND_CEILING)
    return max(1, int(n))


def presentacion_compra(
    nombre: str | None,
    cantidad_sugerida,
    unidad: str | None,
    *,
    rubro_compra: str | None = None,
) -> dict[str, Any]:
    """Deriva presentación comercial a partir de la cantidad base sugerida.

    Returns dict con:
      cantidad_base, unidad_base,
      cantidad_compra, unidad_compra, presentacion_compra,
      cantidad_compra_texto, cantidad_compra_base
    """
    nombre_s = (nombre or "").strip()
    unidad_base = (unidad or "u").strip().lower() or "u"
    cant_base = _dec(cantidad_sugerida)
    if cant_base < 0:
        cant_base = Decimal(0)

    rubro = (rubro_compra or "").strip()

    # —— Huevos: bandeja 30 u ——
    if _HUEVO.search(nombre_s) and unidad_base in ("u", "unidad", "unidades", "porcion", "porción"):
        packs = _ceil_packs(cant_base if cant_base > 0 else Decimal(1), Decimal(30))
        total_u = packs * 30
        texto = "1 bandeja (30 u)" if packs == 1 else f"{packs} bandejas ({total_u} u)"
        return {
            "cantidad_base": float(cant_base),
            "unidad_base": unidad_base,
            "cantidad_compra": packs,
            "unidad_compra": "bandeja",
            "presentacion_compra": "bandeja_30u",
            "cantidad_compra_texto": texto,
            "cantidad_compra_base": float(total_u),
        }

    # —— Gramos → frasco 500 g o 1 kg ——
    if unidad_base in ("g", "gr", "gramo", "gramos"):
        if cant_base >= 500 and cant_base < 1000 and not _KILO.search(nombre_s):
            # Ya es un pack razonable (~500 g)
            return {
                "cantidad_base": float(cant_base),
                "unidad_base": "g",
                "cantidad_compra": 1,
                "unidad_compra": "frasco",
                "presentacion_compra": "frasco_500g",
                "cantidad_compra_texto": "1 frasco (500 g)",
                "cantidad_compra_base": 500.0,
            }
        if cant_base >= 1000:
            kilos = _ceil_packs(cant_base, Decimal(1000))
            return {
                "cantidad_base": float(cant_base),
                "unidad_base": "g",
                "cantidad_compra": kilos,
                "unidad_compra": "kg",
                "presentacion_compra": "kg",
                "cantidad_compra_texto": "1 kg" if kilos == 1 else f"{kilos} kg",
                "cantidad_compra_base": float(kilos * 1000),
            }
        # < 500 g: especialidad → frasco 500 g; vega/bulk → 1 kg
        es_frasco = bool(_FRASCO_500.search(nombre_s)) or rubro == "especialidad_arabe"
        es_kilo = bool(_KILO.search(nombre_s)) or rubro == "frescos_vega"
        if es_kilo and not es_frasco:
            return {
                "cantidad_base": float(cant_base),
                "unidad_base": "g",
                "cantidad_compra": 1,
                "unidad_compra": "kg",
                "presentacion_compra": "kg",
                "cantidad_compra_texto": "1 kg",
                "cantidad_compra_base": 1000.0,
            }
        # Default especialidad / especias / resto: frasco 500 g
        return {
            "cantidad_base": float(cant_base),
            "unidad_base": "g",
            "cantidad_compra": 1,
            "unidad_compra": "frasco",
            "presentacion_compra": "frasco_500g",
            "cantidad_compra_texto": "1 frasco (500 g)",
            "cantidad_compra_base": 500.0,
        }

    # —— ml → botella 1 L ——
    if unidad_base in ("ml", "mililitro", "mililitros", "cc"):
        if cant_base >= 1000:
            litros = _ceil_packs(cant_base, Decimal(1000))
            if _BOTELLA_L.search(nombre_s) or rubro == "supermercado":
                texto = "1 botella (1 L)" if litros == 1 else f"{litros} botellas (1 L)"
                return {
                    "cantidad_base": float(cant_base),
                    "unidad_base": "ml",
                    "cantidad_compra": litros,
                    "unidad_compra": "botella",
                    "presentacion_compra": "botella_1l",
                    "cantidad_compra_texto": texto,
                    "cantidad_compra_base": float(litros * 1000),
                }
            return {
                "cantidad_base": float(cant_base),
                "unidad_base": "ml",
                "cantidad_compra": litros,
                "unidad_compra": "L",
                "presentacion_compra": "litro",
                "cantidad_compra_texto": "1 L" if litros == 1 else f"{litros} L",
                "cantidad_compra_base": float(litros * 1000),
            }
        # < 1000 ml → 1 botella (1 L)
        return {
            "cantidad_base": float(cant_base),
            "unidad_base": "ml",
            "cantidad_compra": 1,
            "unidad_compra": "botella",
            "presentacion_compra": "botella_1l",
            "cantidad_compra_texto": "1 botella (1 L)",
            "cantidad_compra_base": 1000.0,
        }

    # —— kg / L / u ya comerciales ——
    if unidad_base in ("kg", "kilo", "kilos"):
        n = max(1, int(math.ceil(float(cant_base or 1))))
        return {
            "cantidad_base": float(cant_base),
            "unidad_base": "kg",
            "cantidad_compra": n,
            "unidad_compra": "kg",
            "presentacion_compra": "kg",
            "cantidad_compra_texto": f"{n} kg",
            "cantidad_compra_base": float(n),
        }
    if unidad_base in ("l", "lt", "litro", "litros"):
        n = max(1, int(math.ceil(float(cant_base or 1))))
        if _BOTELLA_L.search(nombre_s):
            texto = "1 botella (1 L)" if n == 1 else f"{n} botellas (1 L)"
            return {
                "cantidad_base": float(cant_base),
                "unidad_base": "L",
                "cantidad_compra": n,
                "unidad_compra": "botella",
                "presentacion_compra": "botella_1l",
                "cantidad_compra_texto": texto,
                "cantidad_compra_base": float(n),
            }
        return {
            "cantidad_base": float(cant_base),
            "unidad_base": "L",
            "cantidad_compra": n,
            "unidad_compra": "L",
            "presentacion_compra": "litro",
            "cantidad_compra_texto": f"{n} L",
            "cantidad_compra_base": float(n),
        }

    # Unidades / porciones: mantener u (envases comerciales ya tipificados)
    n = max(1, int(math.ceil(float(cant_base or 1)))) if cant_base else 1
    # Si el nombre ya trae presentación (p.ej. "Aceitunas grilladas 600 g"), pedir unidades
    texto = f"{n} u"
    return {
        "cantidad_base": float(cant_base),
        "unidad_base": unidad_base if unidad_base else "u",
        "cantidad_compra": n,
        "unidad_compra": "u",
        "presentacion_compra": "unidad",
        "cantidad_compra_texto": texto,
        "cantidad_compra_base": float(n),
    }


def enriquecer_item_compra(item: dict) -> dict:
    """Añade campos de presentación comercial al ítem de lista/panel.

    Incluye cantidad_compra_base: cantidad del pack comercial en unidad_base
    (p. ej. «1 kg» con unidad_base=g → 1000) para costear el pack exacto.
    """
    if not item:
        return item
    pres = presentacion_compra(
        item.get("nombre"),
        item.get("cantidad_sugerida"),
        item.get("unidad"),
        rubro_compra=item.get("rubro_compra"),
    )
    out = {**item, **pres}
    return out
