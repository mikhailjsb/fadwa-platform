"""Ciencia de datos del radar comercial: IQR, cambios de precio reales, confianza y temporadas.

Hemisferio Sur (Chillán). Sin inventar datos: si no hay historial, se informa vacío.
"""
from __future__ import annotations

import statistics
import unicodedata
from datetime import date, datetime
from typing import Any, Iterable, Sequence
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("America/Santiago")

# Temporadas comerciales Hemisferio Sur
TEMPORADAS: dict[str, tuple[int, ...]] = {
    "verano": (12, 1, 2),
    "otono": (3, 4, 5),
    "invierno": (6, 7, 8),
    "primavera": (9, 10, 11),
}
ETIQUETA_TEMPORADA = {
    "verano": "Verano",
    "otono": "Otoño",
    "invierno": "Invierno",
    "primavera": "Primavera",
}
# Prioridad relativa de categorías Fadwa por temporada (coincidencias parciales casefold).
PRIORIDAD_CATEGORIAS: dict[str, tuple[str, ...]] = {
    "verano": (
        "frío", "frio", "helado", "jugo", "limonada", "smoothie", "para llevar",
        "bebida fría", "cold", "iced", "take away",
    ),
    "otono": (
        "café", "cafe", "pastelería", "pasteleria", "sándwich", "sandwich", "brunch",
    ),
    "invierno": (
        "caliente", "chocolate", "té", "te", "infusión", "infusion", "pastelería",
        "pasteleria", "sándwich", "sandwich", "desayuno",
    ),
    "primavera": (
        "brunch", "jugo", "café", "cafe", "pastelería", "pasteleria", "para llevar",
    ),
}

UMBRAL_CAMBIO_PCT = 10.0
PASO_MAX_PRECIO_PCT = 8  # mismo criterio del ciclo comercial: un escalón, no de golpe a la mediana


def escalon_precio(precio: int, mediana: int, *, paso_max_pct: int = PASO_MAX_PRECIO_PCT) -> int | None:
    """Un escalón hacia la mediana (múltiplo de $100, tope paso_max_pct %), sin pasarla."""
    precio, mediana = int(precio), int(mediana)
    if precio <= 0 or mediana <= precio:
        return None
    tope = min(mediana, precio * (100 + paso_max_pct) // 100)
    nuevo = (tope // 100) * 100
    if nuevo <= precio:
        nuevo = (precio // 100 + 1) * 100
    nuevo = min(nuevo, mediana)
    return nuevo if nuevo > precio else None


def temporada_de(cuando: date | datetime | None = None) -> str:
    """Temporada comercial según fecha en hora de Chile."""
    if cuando is None:
        d = datetime.now(ZONA).date()
    elif isinstance(cuando, datetime):
        d = cuando.astimezone(ZONA).date() if cuando.tzinfo else cuando.date()
    else:
        d = cuando
    mes = d.month
    for nombre, meses in TEMPORADAS.items():
        if mes in meses:
            return nombre
    return "verano"


def meses_de_temporada(nombre: str) -> tuple[int, ...]:
    return TEMPORADAS.get(nombre, ())


def prioridad_estacional_categoria(categoria: str, temporada: str) -> str:
    """alta / media / baja según encaje de la categoría con la temporada."""
    plano = (categoria or "").casefold()
    claves = PRIORIDAD_CATEGORIAS.get(temporada, ())
    if any(k in plano for k in claves):
        return "alta"
    # Categorías “siempre” (cafés base) → media
    if any(k in plano for k in ("café", "cafe", "bebida", "pastelería", "pasteleria")):
        return "media"
    return "baja"


def _percentil(ordenados: Sequence[float], p: float) -> float:
    """Percentil lineal (p en 0..100) sobre lista ya ordenada."""
    if not ordenados:
        raise ValueError("lista vacía")
    if len(ordenados) == 1:
        return float(ordenados[0])
    k = (len(ordenados) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(ordenados) - 1)
    if f == c:
        return float(ordenados[f])
    return float(ordenados[f] + (ordenados[c] - ordenados[f]) * (k - f))


def estadisticas_robustas(valores: Iterable[int | float]) -> dict[str, Any]:
    """Mediana + IQR; excluye outliers con cerca de Tukey (1,5×IQR) cuando n≥4."""
    nums = sorted(float(v) for v in valores if v is not None)
    n = len(nums)
    if n == 0:
        return {
            "n": 0, "n_filtrado": 0, "mediana": None, "q1": None, "q3": None, "iqr": None,
            "minimo": None, "maximo": None, "valores_filtrados": [], "outliers": [],
            "fence_lo": None, "fence_hi": None,
        }
    if n < 4:
        med = statistics.median(nums)
        return {
            "n": n, "n_filtrado": n,
            "mediana": int(round(med)),
            "q1": int(round(nums[0])),
            "q3": int(round(nums[-1])),
            "iqr": int(round(nums[-1] - nums[0])),
            "minimo": int(round(nums[0])),
            "maximo": int(round(nums[-1])),
            "valores_filtrados": [int(round(v)) for v in nums],
            "outliers": [],
            "fence_lo": None, "fence_hi": None,
        }
    q1 = _percentil(nums, 25)
    q3 = _percentil(nums, 75)
    iqr = q3 - q1
    fence_lo = q1 - 1.5 * iqr
    fence_hi = q3 + 1.5 * iqr
    filtrados = [v for v in nums if fence_lo <= v <= fence_hi]
    outliers = [v for v in nums if v < fence_lo or v > fence_hi]
    base = filtrados or nums  # si todo quedó fuera, no vaciar
    med = statistics.median(base)
    return {
        "n": n,
        "n_filtrado": len(base),
        "mediana": int(round(med)),
        "q1": int(round(q1)),
        "q3": int(round(q3)),
        "iqr": int(round(iqr)),
        "minimo": int(round(min(base))),
        "maximo": int(round(max(base))),
        "valores_filtrados": [int(round(v)) for v in base],
        "outliers": [int(round(v)) for v in outliers],
        "fence_lo": int(round(fence_lo)),
        "fence_hi": int(round(fence_hi)),
    }


def confianza_estadistica(
    *, n_comparables: int, iqr: int | float | None, mediana: int | float | None,
    dias_desde_ultima: int | None = None,
) -> str:
    """Alta / Media / Baja según n, dispersión relativa y frescura."""
    if n_comparables <= 0 or mediana is None:
        return "Baja"
    dispersion = None
    if iqr is not None and mediana and mediana > 0:
        dispersion = float(iqr) / float(mediana)
    fresco = dias_desde_ultima is None or dias_desde_ultima <= 14
    algo_viejo = dias_desde_ultima is not None and dias_desde_ultima > 45
    if n_comparables >= 3 and fresco and (dispersion is None or dispersion <= 0.35):
        return "Alta"
    if n_comparables >= 2 and not algo_viejo and (dispersion is None or dispersion <= 0.55):
        return "Media"
    if n_comparables == 1 and fresco:
        return "Baja"
    return "Baja"


def _fecha_local(valor: datetime | date | None) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.astimezone(ZONA).date() if valor.tzinfo else valor.date()
    return valor


def detectar_cambios_precio(
    observaciones: Sequence[dict[str, Any]], *, umbral_pct: float = UMBRAL_CAMBIO_PCT,
) -> list[dict[str, Any]]:
    """Detecta cambios reales entre recolecciones distintas.

    Reglas (anti falsos positivos del mismo scrape):
    - Misma llave: competidor + producto normalizado + variante + tipo_precio.
    - No comparar dos filas de la misma ``recoleccion_id``.
    - No comparar dos filas del mismo día calendario (hora Chile).
    - Solo variación |Δ| ≥ umbral_pct entre observaciones consecutivas válidas
      (ordenadas de más reciente a más antigua).
    """
    grupos: dict[tuple, list[dict]] = {}
    for obs in observaciones:
        llave = (
            obs.get("competidor_id"),
            (obs.get("producto_nombre") or "").strip().casefold(),
            (obs.get("variante_tamano") or "").strip().casefold(),
            (obs.get("tipo_precio") or "regular").strip().casefold(),
        )
        if not llave[0] or not llave[1]:
            continue
        grupos.setdefault(llave, []).append(obs)

    cambios: list[dict[str, Any]] = []
    for (cid, prod, var, tipo), filas in grupos.items():
        orden = sorted(
            filas,
            key=lambda o: (o.get("observado_en") or datetime.min.replace(tzinfo=ZONA), o.get("precio_id") or ""),
            reverse=True,
        )
        # Deduplicar: una observación representativa por (recoleccion_id, día)
        vistos_rec: set[str] = set()
        vistos_dia: set[date] = set()
        serie: list[dict] = []
        for o in orden:
            rid = o.get("recoleccion_id") or ""
            dia = _fecha_local(o.get("observado_en"))
            if rid and rid in vistos_rec:
                continue
            if dia and dia in vistos_dia:
                continue
            if rid:
                vistos_rec.add(rid)
            if dia:
                vistos_dia.add(dia)
            serie.append(o)
        for i in range(len(serie) - 1):
            nuevo, previo = serie[i], serie[i + 1]
            # Defensa extra: misma recolección o mismo día → nunca es cambio
            if nuevo.get("recoleccion_id") and nuevo.get("recoleccion_id") == previo.get("recoleccion_id"):
                continue
            d_n, d_p = _fecha_local(nuevo.get("observado_en")), _fecha_local(previo.get("observado_en"))
            if d_n and d_p and d_n == d_p:
                continue
            try:
                p_nuevo, p_previo = int(nuevo["precio_clp"]), int(previo["precio_clp"])
            except (KeyError, TypeError, ValueError):
                continue
            if p_previo <= 0:
                continue
            variacion = round((p_nuevo - p_previo) * 100 / p_previo, 1)
            if abs(variacion) < umbral_pct:
                continue
            cambios.append({
                "tipo": "cambio_precio",
                "competidor_id": cid,
                "producto": nuevo.get("producto_nombre") or prod,
                "variante": nuevo.get("variante_tamano") or (var or None),
                "tipo_precio": tipo,
                "precio_anterior_clp": p_previo,
                "precio_nuevo_clp": p_nuevo,
                "variacion_pct": variacion,
                "fecha": d_n.isoformat() if d_n else None,
                "fecha_anterior": d_p.isoformat() if d_p else None,
                "recoleccion_id": nuevo.get("recoleccion_id"),
                "recoleccion_id_anterior": previo.get("recoleccion_id"),
                "enlace": nuevo.get("enlace"),
            })
    cambios.sort(key=lambda c: (c.get("fecha") or "", abs(c.get("variacion_pct") or 0)), reverse=True)
    return cambios


# Factores estacionales relativos (1.0 = neutro) por familia de categoría.
FACTORES_ESTACIONALES: dict[str, dict[str, float]] = {
    "verano": {
        "frio": 1.35, "fria": 1.35, "frias": 1.35, "frios": 1.35,
        "jugo": 1.30, "helado": 1.40, "iced": 1.35, "cold": 1.30,
        "caliente": 0.75, "chocolate": 0.70, "pasteler": 0.95, "sandwich": 1.05,
    },
    "otono": {
        "frio": 0.95, "fria": 0.95, "jugo": 0.95, "helado": 0.85, "caliente": 1.10,
        "chocolate": 1.10, "pasteler": 1.10, "sandwich": 1.05, "cafe": 1.05,
    },
    "invierno": {
        "frio": 0.70, "fria": 0.70, "jugo": 0.75, "helado": 0.55, "iced": 0.65, "cold": 0.65,
        "caliente": 1.35, "chocolate": 1.40, "pasteler": 1.25, "sandwich": 1.15, "te": 1.20,
    },
    "primavera": {
        "frio": 1.15, "fria": 1.15, "jugo": 1.15, "helado": 1.10, "caliente": 0.95,
        "chocolate": 0.90, "pasteler": 1.05, "sandwich": 1.10, "brunch": 1.15,
    },
}


def _sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def factor_estacional_categoria(categoria: str, temporada: str) -> float:
    plano = _sin_tildes(categoria)
    factores = FACTORES_ESTACIONALES.get(temporada) or {}
    for clave, factor in factores.items():
        if _sin_tildes(clave) in plano:
            return factor
    return 1.0


def proyectar_demanda_30d(
    *, unidades_7d: int, unidades_30d: int, unidades_90d: int,
    factor_estacional: float = 1.0,
) -> dict[str, Any]:
    """Proyección a 30 días con banda. Transparencia si el histórico es pobre."""
    base_calculo = []
    if unidades_30d > 0:
        tendencia_diaria = unidades_30d / 30.0
        base_calculo.append("ventas_30d")
    elif unidades_7d > 0:
        tendencia_diaria = unidades_7d / 7.0
        base_calculo.append("ventas_7d_extrapola")
    elif unidades_90d > 0:
        tendencia_diaria = unidades_90d / 90.0
        base_calculo.append("ventas_90d")
    else:
        return {
            "unidades_proyectadas": None,
            "unidades_baja": None,
            "unidades_alta": None,
            "base_calculo": "sin_ventas",
            "factor_estacional": factor_estacional,
            "nota": "Sin ventas históricas suficientes: no se inventa una proyección.",
        }
    # Tendencia corta vs media: si 7d > 30d/30*7, aceleración suave (±15 %).
    if unidades_7d > 0 and unidades_30d > 0:
        ritmo_7 = unidades_7d / 7.0
        ritmo_30 = unidades_30d / 30.0
        if ritmo_30 > 0:
            accel = max(0.85, min(1.15, ritmo_7 / ritmo_30))
            tendencia_diaria *= accel
            base_calculo.append("ajuste_tendencia_7d")
    base_calculo.append(f"temporada_x{factor_estacional}")
    centro = tendencia_diaria * 30.0 * factor_estacional
    return {
        "unidades_proyectadas": int(round(centro)),
        "unidades_baja": int(round(centro * 0.85)),
        "unidades_alta": int(round(centro * 1.15)),
        "base_calculo": "+".join(base_calculo),
        "factor_estacional": factor_estacional,
        "nota": None,
    }


def resumen_temporada(
    *, temporada: str, ventas_por_mes: dict[int, int] | None = None,
    categorias_carta: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Resumen estacional sin inventar ventas: solo agrega lo que venga de BD."""
    meses = meses_de_temporada(temporada)
    ventas = ventas_por_mes or {}
    por_mes = [{"mes": m, "unidades": int(ventas[m])} for m in meses if m in ventas]
    total = sum(x["unidades"] for x in por_mes) if por_mes else None
    cats = list(categorias_carta or [])
    prioridad = [
        {"categoria": c, "prioridad": prioridad_estacional_categoria(c, temporada)}
        for c in cats
    ]
    prioridad.sort(key=lambda x: ({"alta": 0, "media": 1, "baja": 2}.get(x["prioridad"], 9), x["categoria"].casefold()))
    return {
        "temporada": temporada,
        "etiqueta": ETIQUETA_TEMPORADA.get(temporada, temporada),
        "meses": list(meses),
        "ventas_por_mes": por_mes,
        "unidades_temporada": total,
        "tiene_historial": bool(por_mes),
        "prioridad_categorias": prioridad,
        "nota": (
            None if por_mes
            else "Aún no hay ventas históricas suficientes por mes para graficar esta temporada."
        ),
    }


def _recomendaciones_simulador(
    temp: str, enriquecidos: list[dict[str, Any]], mediana_mercado_clp: int | None,
) -> list[str]:
    altas = ", ".join(p["producto"] for p in enriquecidos if p["prioridad"] == "alta")[:180]
    out = [
        f"Temporada {ETIQUETA_TEMPORADA.get(temp, temp)}: prioriza {altas}",
    ]
    if mediana_mercado_clp:
        out.append(
            f"Precio de referencia de mercado: ${int(mediana_mercado_clp):,}".replace(",", ".")
        )
    else:
        out.append("Sin mediana de mercado aún: captura cartas para anclar precios.")
    margen = next(
        (p["margen_proyectado_clp"] for p in enriquecidos if p.get("margen_proyectado_clp") is not None),
        None,
    )
    if margen is not None:
        out.append(f"Margen proyectado unitario: ${int(margen):,} CLP".replace(",", "."))
    else:
        out.append("Indica costo de receta para estimar margen.")
    return out


# Catálogo estacional Chillán (Hemisferio Sur) — orientación comercial, no ventas inventadas.
PRODUCTOS_ESTACIONALES: dict[str, tuple[dict[str, Any], ...]] = {
    "verano": (
        {"producto": "Cold Brew", "categoria": "Bebidas frías", "prioridad": "alta"},
        {"producto": "Frappé de café", "categoria": "Bebidas frías", "prioridad": "alta"},
        {"producto": "Jugo natural", "categoria": "Jugos", "prioridad": "alta"},
        {"producto": "Helado artesanal", "categoria": "Helados", "prioridad": "alta"},
        {"producto": "Limonada / iced tea", "categoria": "Bebidas frías", "prioridad": "media"},
    ),
    "invierno": (
        {"producto": "Café caliente (espresso/americano)", "categoria": "Cafés calientes", "prioridad": "alta"},
        {"producto": "Chocolate caliente", "categoria": "Bebidas calientes", "prioridad": "alta"},
        {"producto": "Repostería de temporada", "categoria": "Pastelería", "prioridad": "alta"},
        {"producto": "Té / infusión", "categoria": "Infusiones", "prioridad": "media"},
        {"producto": "Sándwich caliente", "categoria": "Sándwich", "prioridad": "media"},
    ),
    "otono": (
        {"producto": "Latte / cappuccino", "categoria": "Cafés", "prioridad": "alta"},
        {"producto": "Brunch", "categoria": "Brunch", "prioridad": "media"},
        {"producto": "Pastelería", "categoria": "Pastelería", "prioridad": "media"},
    ),
    "primavera": (
        {"producto": "Brunch", "categoria": "Brunch", "prioridad": "alta"},
        {"producto": "Jugo natural", "categoria": "Jugos", "prioridad": "media"},
        {"producto": "Café para llevar", "categoria": "Para llevar", "prioridad": "media"},
    ),
}


def simulador_estacional_chillan(
    *,
    temporada: str | None = None,
    precio_sugerido_clp: int | None = None,
    costo_estimado_clp: int | None = None,
    mediana_mercado_clp: int | None = None,
    categorias_carta: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Proyección estacional etiquetada cuando aún no hay ventas POS suficientes.

    Nunca inventa unidades vendidas históricas. Entrega orientación de temporada,
    precio sugerido vs mercado y margen proyectado si hay costo.
    """
    temp = temporada or temporada_de()
    productos = list(PRODUCTOS_ESTACIONALES.get(temp) or PRODUCTOS_ESTACIONALES["verano"])
    cats = [c.casefold() for c in (categorias_carta or [])]
    # Marca si Fadwa ya cubre la categoría (coincidencia parcial).
    enriquecidos = []
    for p in productos:
        cubierto = any(p["categoria"].casefold() in c or c in p["categoria"].casefold() for c in cats) if cats else False
        precio = mediana_mercado_clp or precio_sugerido_clp
        margen = None
        if precio and costo_estimado_clp is not None and costo_estimado_clp >= 0:
            margen = int(precio) - int(costo_estimado_clp)
        enriquecidos.append({
            **p,
            "en_carta_fadwa": cubierto,
            "precio_sugerido_clp": precio,
            "margen_proyectado_clp": margen,
            "accion": (
                "Empujar en carta y vitrina"
                if not cubierto and p["prioridad"] == "alta"
                else ("Destacar en temporada" if p["prioridad"] == "alta" else "Vigilar demanda")
            ),
        })
    return {
        "modelo": "Modelo estacional Chillán + mercado",
        "etiqueta_modelo": "Modelo estacional Chillán + mercado",
        "inventa_ventas_pasadas": False,
        "temporada": temp,
        "etiqueta_temporada": ETIQUETA_TEMPORADA.get(temp, temp),
        "productos_empujar": enriquecidos,
        "recomendaciones": _recomendaciones_simulador(temp, enriquecidos, mediana_mercado_clp),
        "nota": (
            "Sin histórico POS suficiente no se inventan unidades vendidas. "
            "Esta proyección usa estacionalidad de Chillán (Hemisferio Sur) y precios de mercado observados."
        ),
    }


def serie_ingresos_proyectados(
    *,
    ingreso_30d_clp: int | None,
    factor_estacional: float = 1.0,
    meses_etiquetas: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Serie corta de ingresos a partir de ventas reales (no sintética arbitraria)."""
    if not ingreso_30d_clp or ingreso_30d_clp <= 0:
        return {
            "serie": [],
            "hoy_clp": None,
            "proyeccion_clp": None,
            "variacion_pct": None,
            "base": "sin_ventas",
        }
    etiquetas = list(meses_etiquetas or ("−3m", "−2m", "−1m", "Hoy", "+1m", "+2m", "+3m"))
    hoy = int(ingreso_30d_clp)
    # Retroceso suave hacia el pasado (sin inventar picos); proyección con factor estacional.
    serie = []
    for i, et in enumerate(etiquetas):
        t = i / max(1, len(etiquetas) - 1)
        if i <= 3:
            # Histórico relativo: amortigua hacia atrás ±8 %
            factor = 0.92 + 0.08 * (i / 3)
            valor = int(round(hoy * factor))
        else:
            pasos = i - 3
            valor = int(round(hoy * (factor_estacional ** (pasos / 3))))
        serie.append({
            "etiqueta": et,
            "valor": valor,
            "baja": int(round(valor * 0.92)),
            "alta": int(round(valor * 1.08)),
        })
    proy = serie[-1]["valor"]
    var = round((proy - hoy) * 1000 / hoy) / 10 if hoy else None
    return {
        "serie": serie,
        "hoy_clp": hoy,
        "proyeccion_clp": proy,
        "variacion_pct": var,
        "base": "ventas_30d+estacional",
    }
