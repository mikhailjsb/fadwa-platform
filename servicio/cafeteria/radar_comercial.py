"""Radar Comercial Fadwa — Fase 1: cruce de mercado con carta, costos de receta y ventas POS.

Solo lectura analítica y gobernanza de emparejamientos. Las recomendaciones nunca cambian precios
ni la carta. Textos de interfaz sin códigos internos.
"""
from __future__ import annotations

import csv
import functools
import io
import logging
import re
import statistics
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from zoneinfo import ZoneInfo

from .. import iva
from ..core.permisos import Actor, NoEncontrado
from . import extractor_cafeteria, lotes
from .ciencia_datos_mercado import (
    ETIQUETA_TEMPORADA,
    TEMPORADAS,
    confianza_estadistica,
    detectar_cambios_precio,
    escalon_precio,
    estadisticas_robustas,
    factor_estacional_categoria,
    prioridad_estacional_categoria,
    proyectar_demanda_30d,
    resumen_temporada,
    serie_ingresos_proyectados,
    simulador_estacional_chillan,
    temporada_de,
)
from .inteligencia_abastecimiento import InteligenciaAbastecimiento
from .inteligencia_mercado import InteligenciaMercado
from .operacion import Nucleo, TransicionInvalida, _id
from .vistas_mercado import _clave, _pct

ZONA = ZoneInfo("America/Santiago")
_log = logging.getLogger(__name__)
DIAS_VENTAS = 30
DIAS_PROMO = 14
MUESTRA_MINIMA = 1
# Semáforo: brecha = (precio_fadwa − mediana) / mediana × 100.
# Negativo = Fadwa más barata (deja margen en la mesa).
UMBRAL_ROJO_PCT = -5.0
UMBRAL_VERDE_PCT = 5.0
UMBRAL_SOBREPRECIO_EXTREMO_PCT = 25.0
TRAMOS_HISTOGRAMA = (
    ("lt_m15", "< −15 %", None, -15.0),
    ("m15_m5", "−15 % a −5 %", -15.0, -5.0),
    ("m5_p5", "−5 % a +5 %", -5.0, 5.0),
    ("p5_p15", "+5 % a +15 %", 5.0, 15.0),
    ("gt_p15", "> +15 %", 15.0, None),
)


@functools.lru_cache(maxsize=131072)
def _plano(texto: str) -> str:
    return _clave(texto)


def _semaforo(brecha_pct: float | None) -> str:
    """rojo = bajo mercado; amarillo = paridad; verde = favorable; sin_dato si no hay cruce."""
    if brecha_pct is None:
        return "sin_dato"
    if brecha_pct <= UMBRAL_ROJO_PCT:
        return "rojo"
    if brecha_pct >= UMBRAL_VERDE_PCT:
        return "verde"
    return "amarillo"


def _semaforo_vs_competidor(precio_fadwa: int | None, precio_comp: int | None) -> str | None:
    """Cómo se ve Fadwa frente a un competidor puntual (misma lógica de umbrales)."""
    if precio_fadwa is None or precio_comp is None or precio_comp <= 0:
        return None
    brecha = round((precio_fadwa - precio_comp) * 100 / precio_comp, 1)
    return _semaforo(brecha)


def _tramo_histograma(brecha_pct: float) -> str:
    for clave, _etiqueta, lo, hi in TRAMOS_HISTOGRAMA:
        if lo is None and brecha_pct < hi:
            return clave
        if hi is None and brecha_pct >= lo:
            return clave
        if lo is not None and hi is not None and lo <= brecha_pct < hi:
            return clave
    return "m5_p5"


# Palabras de familia demasiado genéricas para cruzar solas (té en caja ≠ taza de té).
_GENERICOS_CRUCE = frozenset({
    "te", "cafe", "sandwich", "sanguche", "empanada", "kuchen", "torta", "tarta",
    "queque", "pie", "chocolate", "jugo", "limonada", "infusion", "chai", "matcha",
    "mate", "muffin", "galleta", "alfajor", "croissant", "wrap", "ensalada", "quiche",
    "brownie", "donut", "dona", "berlin",
})
# Stopwords y marcas de formato al extraer el tipo/sabor distintivo.
_STOP_TIPO = _GENERICOS_CRUCE | {
    "de", "del", "la", "el", "los", "las", "y", "con", "en", "a", "un", "una", "unos",
    "unas", "al", "para", "por", "o", "u", "the", "of", "and", "caja", "bolsa", "paquete",
    "frasco", "tarro", "lata", "pack", "grano", "molido", "capsulas", "capsula", "envasado",
    "envasada", "llevar", "retail", "gr", "grs", "gramos", "kg", "ml", "cc", "oz", "onz",
    "porciones", "personas", "pers", "chico", "chica", "mediano", "mediana", "grande",
    "doble", "entera", "entero", "completa", "completo", "familiar", "small", "medium",
    "large", "xl", "jumbo",
}
# Equivalencias de tipo para no perder cruces legítimos (palta↔avocado, arabe↔arabe).
_ALIAS_TIPO: dict[str, str] = {
    "palta": "avocado", "avocado": "avocado", "aguacate": "avocado",
    "arabe": "arabe", "arabes": "arabe",
    "pino": "pino", "queso": "queso", "pollo": "pollo", "vacuno": "vacuno",
    "pizza": "pizza", "jamon": "jamon", "tomate": "tomate",
    "manzana": "manzana", "frambuesa": "frambuesa", "nuez": "nuez",
    "limon": "limon", "lima": "limon", "cereza": "cereza", "verde": "verde",
    "dogus": "dogus", "akbar": "akbar",
}


def _coincide_clave(clave_p: str, clave_c: str) -> bool:
    """Coincidencia exacta o por palabra completa: «te» no debe caer dentro de «latte».

    No basta para un cruce de precios: usar `_cruce_comparable` (formato + tipo).
    """
    if not clave_p or not clave_c:
        return False
    if clave_p == clave_c:
        return True
    return bool(
        re.search(rf"(?:^|\s){re.escape(clave_c)}(?:\s|$)", clave_p)
        or re.search(rf"(?:^|\s){re.escape(clave_p)}(?:\s|$)", clave_c)
    )


@functools.lru_cache(maxsize=65536)
def _tokens_tipo(plano: str) -> frozenset[str]:
    """Calificadores de sabor/variedad (sin familia genérica ni marcas de envase)."""
    out: set[str] = set()
    for raw in re.split(r"[^\w]+", plano or ""):
        t = raw.strip("_")
        if not t or len(t) < 2 or t in _STOP_TIPO or t.isdigit():
            continue
        if re.fullmatch(r"x?\d+[a-z]*", t):
            continue
        out.add(_ALIAS_TIPO.get(t, t))
    return frozenset(out)


_GENERICOS_ORDENADOS = tuple(sorted(_GENERICOS_CRUCE, key=len, reverse=True))   # se ordenaba en cada llamada


@functools.lru_cache(maxsize=65536)
def _familia_generica(plano: str) -> str | None:
    """Familia de producto si el nombre incluye una palabra genérica de cruce."""
    for g in _GENERICOS_ORDENADOS:
        if re.search(rf"(?:^|\s){re.escape(g)}(?:\s|$)", plano or ""):
            if g in ("sanguche",):
                return "sandwich"
            if g in ("dona", "donut", "berlin"):
                return "berlin"
            return g
    return None


def _tipos_compatibles(pa: str, pb: str) -> bool:
    """Misma variedad/sabor cuando ambos declaran tipo; genérico vs específico no cruza."""
    ta, tb = _tokens_tipo(pa), _tokens_tipo(pb)
    if ta and tb:
        return not ta.isdisjoint(tb)
    if ta or tb:
        return False
    return True


def _cruce_comparable(
    nombre_a: str,
    nombre_b: str,
    *,
    categoria_a: str = "",
    categoria_b: str = "",
) -> bool:
    """True solo si A y B son el mismo ítem comparable (formato + tipo, no genérico suelto)."""
    pa, pb = _plano(nombre_a or ""), _plano(nombre_b or "")
    if not pa or not pb:
        return False
    if pa == pb:
        return True

    env_a = extractor_cafeteria.es_envasado(pa, categoria_a)
    env_b = extractor_cafeteria.es_envasado(pb, categoria_b)
    if env_a != env_b:
        return False

    # Una sola palabra genérica nunca cruza con un nombre más específico.
    if (pa in _GENERICOS_CRUCE or pb in _GENERICOS_CRUCE) and pa != pb:
        return False

    fam_a, fam_b = _familia_generica(pa), _familia_generica(pb)
    if fam_a and fam_b:
        if fam_a != fam_b:
            return False
        return _tipos_compatibles(pa, pb)

    # Mismo canónico del extractor (Capuccino↔Cappuccino) o sinónimo conocido
    # (Latte↔Café con leche), sin colapsar familias genéricas con calificadores.
    canon_a, _ = extractor_cafeteria._producto(pa)
    canon_b, _ = extractor_cafeteria._producto(pb)
    if canon_a and canon_a == canon_b:
        fam_canon = _familia_generica(_plano(canon_a))
        if fam_canon and fam_canon in _GENERICOS_CRUCE:
            return _tipos_compatibles(pa, pb)
        return True

    aliases = _alias_planos(pa) & _alias_planos(pb)
    if aliases:
        especificos = aliases - _GENERICOS_CRUCE
        # Cruce solo por «sandwich»/«te»/… sueltos: no comparable.
        if not especificos:
            return False
        # Misma familia genérica con calificadores (avocado≠pizza): exigir tipo.
        if fam_a and fam_b and fam_a == fam_b:
            return _tipos_compatibles(pa, pb)
        # Alias propio (Latte↔Café con leche, Capuccino↔Cappuccino).
        return True

    if fam_a or fam_b:
        # Una punta con familia genérica y la otra sin ella (o canónicos distintos).
        return False

    if not _coincide_clave(pa, pb):
        return False
    return _tipos_compatibles(pa, pb)


def _entero(valor: Decimal | float | int | None) -> int | None:
    if valor is None:
        return None
    return int(Decimal(valor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _mediana(valores: list[int]) -> int | None:
    """Mediana robusta (IQR): excluye outliers extremos cuando hay muestra suficiente."""
    est = estadisticas_robustas(valores)
    return est["mediana"]


def _resumen_mercado(valores: list[int]) -> dict:
    """Estadísticos de mercado con IQR, outliers y confianza."""
    est = estadisticas_robustas(valores)
    est["confianza"] = confianza_estadistica(
        n_comparables=est["n_filtrado"], iqr=est["iqr"], mediana=est["mediana"],
    )
    return est


# Última huella sincronizada por (base de datos, empresa) en este proceso. Se pierde al reiniciar: la primera pantalla sincroniza una vez.
_HUELLAS_CATALOGO: dict[tuple[str, str], str] = {}


def _costo_de(lineas, costos: dict) -> int | None:
    """Costo de una receta con los costos ya cargados; None si no hay receta o a algún insumo le falta costo."""
    if not lineas:
        return None
    total = Decimal(0)
    for insumo_id, cantidad in lineas:
        costo = costos.get(insumo_id)
        if costo is None:
            return None
        total += Decimal(cantidad) * Decimal(costo)
    return _entero(total)


class RadarComercial(Nucleo):
    """Motor del radar: catálogo, emparejamientos, KPIs y series temporales."""

    # ------------------------------------------------------------------ catálogo / semilla
    def _productos_reales_carta(self, empresa_id: str) -> list[tuple[str, str, str]]:
        """Productos activos de la carta real (id, nombre, categoría comercial)."""
        return self.c.execute(
            "SELECT p.id, p.nombre, COALESCE(NULLIF(cat.title, ''), 'Sin categoría') "
            "FROM productos_venta p "
            "LEFT JOIN carta_categorias cat ON cat.empresa_id = p.empresa_id "
            " AND cat.id = p.categoria_comercial_id "
            "WHERE p.empresa_id = %s AND COALESCE(p.activo, true) "
            "AND EXISTS ("
            "  SELECT 1 FROM producto_versiones v "
            "  WHERE v.empresa_id = p.empresa_id AND v.producto_id = p.id"
            ") "
            "ORDER BY COALESCE(cat.position, 2147483647), COALESCE(p.orden, 0), p.nombre",
            (empresa_id,),
        ).fetchall()

    def _sincronizar_catalogo_desde_carta(self, empresa_id: str) -> int:
        """Idempotente: cada producto real de Fadwa entra al catálogo canónico y a sinónimos."""
        creados = 0
        lote_sin: list[tuple] = []
        for _pid, nombre, categoria in self._productos_reales_carta(empresa_id):
            existe = self.c.execute(
                "SELECT id FROM mi_catalogo_canonico WHERE empresa_id = %s AND lower(nombre) = lower(%s)",
                (empresa_id, nombre),
            ).fetchone()
            if existe:
                cid = existe[0]
                self.c.execute(
                    "UPDATE mi_catalogo_canonico SET categoria = %s, activo = true "
                    "WHERE empresa_id = %s AND id = %s AND (categoria IS DISTINCT FROM %s OR NOT activo)",
                    (categoria[:80], empresa_id, cid, categoria[:80]),
                )
            else:
                cid = _id("CAT")
                self.c.execute(
                    "INSERT INTO mi_catalogo_canonico (empresa_id, id, nombre, categoria) "
                    "VALUES (%s, %s, %s, %s)",
                    (empresa_id, cid, nombre[:120], categoria[:80]),
                )
                creados += 1
            sinonimos = {nombre, *_sinonimos_de(nombre)}
            # Alias del extractor (Capuccino↔Cappuccino) solo si el ítem no es retail/envasado
            # y no tiene calificador de tipo sobre una familia genérica («Sándwich avocado»).
            plano = _plano(nombre)
            if not extractor_cafeteria.es_envasado(plano, categoria):
                canon_ex, _cat_ex = extractor_cafeteria._producto(plano)
                if canon_ex:
                    tipos = _tokens_tipo(plano)
                    fam_canon = _familia_generica(_plano(canon_ex))
                    if tipos and fam_canon and fam_canon in _GENERICOS_CRUCE:
                        pass  # específico: no heredar «Sándwich» / «Té» / «Empanada» sueltos
                    else:
                        sinonimos.add(canon_ex)
                        for alt in _sinonimos_de(canon_ex):
                            if _plano(alt) in _GENERICOS_CRUCE and tipos:
                                continue
                            sinonimos.add(alt)
            for sin in sinonimos:
                if not (sin or "").strip():
                    continue
                lote_sin.append((empresa_id, _id("SIN"), cid, sin[:120], empresa_id, sin[:120]))
        if lote_sin:
            with self.c.cursor() as cur:
                cur.executemany(
                    "INSERT INTO mi_sinonimos (empresa_id, id, catalogo_id, texto) "
                    "SELECT %s, %s, %s, %s WHERE NOT EXISTS ("
                    "  SELECT 1 FROM mi_sinonimos WHERE empresa_id = %s AND lower(texto) = lower(%s))", lote_sin)
        return creados

    def _sembrar_catalogo_extractor(self, empresa_id: str) -> int:
        """Solo si aún no hay productos reales: semilla genérica del extractor (sin inventar precios)."""
        creados = 0
        for nombre, categoria, _patron in extractor_cafeteria.CATALOGO:
            existe = self.c.execute(
                "SELECT id FROM mi_catalogo_canonico WHERE empresa_id = %s AND lower(nombre) = lower(%s)",
                (empresa_id, nombre),
            ).fetchone()
            if existe:
                cid = existe[0]
            else:
                cid = _id("CAT")
                self.c.execute(
                    "INSERT INTO mi_catalogo_canonico (empresa_id, id, nombre, categoria) VALUES (%s, %s, %s, %s)",
                    (empresa_id, cid, nombre, categoria),
                )
                creados += 1
            for sin in {nombre, *_sinonimos_de(nombre)}:
                self.c.execute(
                    "INSERT INTO mi_sinonimos (empresa_id, id, catalogo_id, texto) "
                    "SELECT %s, %s, %s, %s WHERE NOT EXISTS ("
                    "  SELECT 1 FROM mi_sinonimos WHERE empresa_id = %s AND lower(texto) = lower(%s))",
                    (empresa_id, _id("SIN"), cid, sin, empresa_id, sin),
                )
        return creados

    def _huella_catalogo(self, empresa_id: str) -> str:
        """Resumen barato de lo que alimenta la sincronización: carta real (ids, nombres y categorías), catálogo y emparejamientos."""
        return "|".join(str(x) for x in self.c.execute(
            "SELECT (SELECT md5(COALESCE(string_agg(p.id || ':' || p.nombre || ':' || COALESCE(p.categoria_comercial_id, '') || ':' || COALESCE(p.activo, true)::text, ',' ORDER BY p.id), '')) "
            "        FROM productos_venta p WHERE p.empresa_id = %(e)s), "
            "       (SELECT count(*) || ':' || COALESCE(max(creado_en)::text, '') FROM producto_versiones WHERE empresa_id = %(e)s), "
            "       (SELECT count(*) FROM mi_catalogo_canonico WHERE empresa_id = %(e)s), "
            "       (SELECT count(*) || ':' || COALESCE(max(actualizado_en)::text, '') FROM mi_emparejamientos WHERE empresa_id = %(e)s)",
            {"e": empresa_id}).fetchone())

    def asegurar_catalogo_base(self, empresa_id: str) -> int:
        """Sincroniza el catálogo canónico con la carta real de Fadwa cuando existe.

        Una pantalla de Competencia lo pide unas 10 veces seguidas y cada sincronización recorre toda la carta: si la huella
        (carta, catálogo, emparejamientos) no cambió desde la última vez en este proceso, no se repite (#356).

        Si la empresa ya tiene productos cargados (`productos_venta` + versiones), esos son la
        base de comparación: no se usan listas demo genéricas. Solo si aún no hay carta real
        se siembra el catálogo del extractor como ayuda de emparejamiento.
        """
        clave = (getattr(self.c.info, "dbname", ""), empresa_id)
        huella = self._huella_catalogo(empresa_id)
        if _HUELLAS_CATALOGO.get(clave) == huella:
            return 0
        reales = self._productos_reales_carta(empresa_id)
        if reales:
            creados = self._sincronizar_catalogo_desde_carta(empresa_id)
            self._sugerir_emparejamientos(empresa_id)
            self._auto_confirmar_emparejamientos_exactos(empresa_id)
            # La sincronización cambia el catálogo y los emparejamientos: la huella válida es la de DESPUÉS de sincronizar.
            _HUELLAS_CATALOGO[clave] = self._huella_catalogo(empresa_id)
            return creados
        n = self.c.execute(
            "SELECT count(*) FROM mi_catalogo_canonico WHERE empresa_id = %s", (empresa_id,)
        ).fetchone()[0]
        if n:
            return int(n)
        return self._sembrar_catalogo_extractor(empresa_id)

    def _auto_confirmar_emparejamientos_exactos(self, empresa_id: str) -> int:
        """Confirma emparejamientos automáticos 1:1 por nombre normalizado (idempotente)."""
        filas = self.c.execute(
            "SELECT e.id, c.nombre, p.nombre FROM mi_emparejamientos e "
            "JOIN mi_catalogo_canonico c ON c.empresa_id = e.empresa_id AND c.id = e.catalogo_id "
            "JOIN productos_venta p ON p.empresa_id = e.empresa_id AND p.id = e.producto_id "
            "WHERE e.empresa_id = %s AND e.estado = 'sugerido' AND e.origen = 'automatico' "
            "AND e.variante_id IS NULL",
            (empresa_id,),
        ).fetchall()
        confirmados = 0
        for eid, cat_nom, prod_nom in filas:
            if _plano(cat_nom) != _plano(prod_nom):
                continue
            # Evitar dos confirmados del mismo producto.
            ya = self.c.execute(
                "SELECT 1 FROM mi_emparejamientos WHERE empresa_id = %s AND producto_id = ("
                "  SELECT producto_id FROM mi_emparejamientos WHERE empresa_id = %s AND id = %s"
                ") AND estado = 'confirmado' AND variante_id IS NULL",
                (empresa_id, empresa_id, eid),
            ).fetchone()
            if ya:
                continue
            self.c.execute(
                "UPDATE mi_emparejamientos SET estado = 'confirmado', confirmado_por = %s, "
                "motivo = %s, actualizado_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s AND estado = 'sugerido'",
                ("sistema:auto-emparejar", "coincidencia exacta con carta real", empresa_id, eid),
            )
            confirmados += 1
        return confirmados

    def _resolver_catalogo(self, empresa_id: str, nombre: str) -> str | None:
        """Resuelve nombre/sinónimo → catalogo_id (o None)."""
        plano = _plano(nombre)
        if not plano:
            return None
        for cid, texto in self.c.execute(
            "SELECT c.id, s.texto FROM mi_catalogo_canonico c "
            "JOIN mi_sinonimos s ON s.empresa_id = c.empresa_id AND s.catalogo_id = c.id "
            "WHERE c.empresa_id = %s AND c.activo",
            (empresa_id,),
        ).fetchall():
            if _plano(texto) == plano:
                return cid
        for cid, nom in self.c.execute(
            "SELECT id, nombre FROM mi_catalogo_canonico WHERE empresa_id = %s AND activo",
            (empresa_id,),
        ).fetchall():
            if _plano(nom) == plano:
                return cid
        return None

    # ------------------------------------------------------------------ registro de precios observados
    def registrar_precio_observado(
        self, empresa_id: str, *, competidor_id: str, fuente_id: str, recoleccion_id: str,
        producto_nombre: str, precio_clp: int, tipo_precio: str, confianza: Decimal | float,
        observacion_id: str | None = None, senal_id: str | None = None,
        nombre_original: str | None = None, variante_tamano: str | None = None,
        categoria: str = "", enlace: str | None = None, catalogo_id: str | None = None,
        observado_en: datetime | None = None,
    ) -> str:
        """Inserta una fila inmutable en el historial (siempre nueva, aunque el precio se repita)."""
        if precio_clp is None or int(precio_clp) <= 0:
            raise TransicionInvalida("precio_clp debe ser positivo")
        if tipo_precio not in ("regular", "promocional", "combo"):
            raise TransicionInvalida("tipo_precio inválido")
        self.asegurar_catalogo_base(empresa_id)
        cat = catalogo_id or self._resolver_catalogo(empresa_id, producto_nombre)
        pid = _id("POB")
        self.c.execute(
            "INSERT INTO mi_precios_observados "
            "(empresa_id, id, competidor_id, fuente_id, recoleccion_id, observacion_id, senal_id, catalogo_id, "
            "producto_nombre, nombre_original, variante_tamano, precio_clp, tipo_precio, categoria, enlace, "
            "confianza, observado_en) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s, clock_timestamp()))",
            (empresa_id, pid, competidor_id, fuente_id, recoleccion_id, observacion_id, senal_id, cat,
             producto_nombre.strip()[:120], (nombre_original or producto_nombre)[:120],
             variante_tamano, int(precio_clp), tipo_precio, (categoria or "")[:80],
             (enlace or "")[:300] or None, Decimal(str(confianza)), observado_en),
        )
        return pid

    # ------------------------------------------------------------------ costos y ventas Fadwa
    def _costo_producto(self, empresa_id: str, producto_id: str, version: int) -> int | None:
        total = Decimal(0)
        lineas = self.c.execute(
            "SELECT insumo_id, cantidad FROM receta_lineas "
            "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
            (empresa_id, producto_id, version),
        ).fetchall()
        if not lineas:
            return None
        for insumo_id, cantidad in lineas:
            costo = lotes.costo_vigente(self.c, empresa_id, insumo_id)
            if costo is None:
                return None
            total += Decimal(cantidad) * Decimal(costo)
        return _entero(total)

    def _costo_variante(self, empresa_id: str, producto_id: str, version: int, variante_id: str) -> int | None:
        """Costo de receta de un tamaño: su receta vigente; si no tiene propia, la base del producto (igual que la caja al descontar)."""
        lineas = self.c.execute(
            "SELECT r.insumo_id, r.cantidad FROM receta_variante_lineas r WHERE r.empresa_id = %s AND r.producto_id = %s AND r.variante_id = %s "
            "AND r.rev = (SELECT max(x.rev) FROM receta_variante_lineas x WHERE x.empresa_id = r.empresa_id AND x.producto_id = r.producto_id "
            "AND x.variante_id = r.variante_id)", (empresa_id, producto_id, variante_id)).fetchall()
        if not lineas:
            return self._costo_producto(empresa_id, producto_id, version)
        total = Decimal(0)
        for insumo_id, cantidad in lineas:
            costo = lotes.costo_vigente(self.c, empresa_id, insumo_id)
            if costo is None:
                return None
            total += Decimal(cantidad) * Decimal(costo)
        return _entero(total)

    def _cargar_costeo(self, empresa_id: str, sucursal_id: str, desde):
        """Recetas, costo vigente por insumo, variantes y ventas por variante de TODA la carta en 5 consultas."""
        recetas: dict[tuple, list] = {}
        for pid, version, insumo_id, cantidad in self.c.execute(
                "SELECT r.producto_id, r.version, r.insumo_id, r.cantidad FROM receta_lineas r "
                "JOIN carta_sucursal cs ON cs.empresa_id = r.empresa_id AND cs.producto_id = r.producto_id AND cs.version = r.version "
                "WHERE r.empresa_id = %s AND cs.sucursal_id = %s", (empresa_id, sucursal_id)).fetchall():
            recetas.setdefault((pid, version), []).append((insumo_id, cantidad))
        # Igual que lotes.costo_vigente: último precio de compra; si no hay, el costo de referencia del insumo.
        costos = {i: c for i, c in self.c.execute(
            "SELECT id, costo_referencia_clp FROM insumos WHERE empresa_id = %s", (empresa_id,)).fetchall()}
        costos.update({i: c for i, c in self.c.execute(
            "SELECT DISTINCT ON (insumo_id) insumo_id, costo_unitario_clp FROM precios_compra WHERE empresa_id = %s "
            "ORDER BY insumo_id, vigente_desde DESC, id DESC", (empresa_id,)).fetchall()})
        variantes: dict[str, list] = {}
        for pid, vid, vnombre, vprecio in self.c.execute(
                "SELECT producto_id, id, name, precio_clp FROM producto_variantes WHERE empresa_id = %s AND activo "
                "ORDER BY producto_id, orden, id", (empresa_id,)).fetchall():
            variantes.setdefault(pid, []).append((vid, vnombre, vprecio))
        recetas_var: dict[tuple, list] = {}
        for pid, vid, insumo_id, cantidad in self.c.execute(
                "SELECT r.producto_id, r.variante_id, r.insumo_id, r.cantidad FROM receta_variante_lineas r "
                "WHERE r.empresa_id = %s AND r.rev = (SELECT max(x.rev) FROM receta_variante_lineas x WHERE x.empresa_id = r.empresa_id "
                "AND x.producto_id = r.producto_id AND x.variante_id = r.variante_id)", (empresa_id,)).fetchall():
            recetas_var.setdefault((pid, vid), []).append((insumo_id, cantidad))
        ventas_var = {(pid, vid): int(n) for pid, vid, n in self.c.execute(
            "SELECT l.producto_id, l.variante_id, sum(l.cantidad) FROM lineas_cuenta l "
            "JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
            "WHERE l.empresa_id = %s AND l.variante_id IS NOT NULL AND cu.sucursal_id = %s AND cu.estado = 'liquidada' "
            "AND cu.modalidad <> 'credito' AND COALESCE(cu.liquidada_en, l.creado_en) >= %s "
            "GROUP BY l.producto_id, l.variante_id", (empresa_id, sucursal_id, desde)).fetchall()}
        return recetas, costos, variantes, recetas_var, ventas_var

    def _carta_y_ventas(self, empresa_id: str, sucursal_id: str, dias: int = DIAS_VENTAS) -> list[dict]:
        """Productos de la carta con precio, costo de receta y unidades vendidas en el POS."""
        desde = datetime.now(ZONA) - timedelta(days=dias)
        filas = self.c.execute(
            "SELECT p.id, p.nombre, cs.version, v.precio_clp, "
            "COALESCE(NULLIF(cat.title, ''), 'Sin categoría') AS categoria, "
            "COALESCE((SELECT sum(l.cantidad) FROM lineas_cuenta l "
            " JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
            " WHERE l.empresa_id = p.empresa_id AND l.producto_id = p.id "
            " AND cu.sucursal_id = %s AND cu.estado = 'liquidada' AND cu.modalidad <> 'credito' "
            " AND COALESCE(cu.liquidada_en, l.creado_en) >= %s), 0) AS unidades "
            "FROM carta_sucursal cs "
            "JOIN productos_venta p ON p.empresa_id = cs.empresa_id AND p.id = cs.producto_id "
            "JOIN producto_versiones v ON v.empresa_id = cs.empresa_id AND v.producto_id = cs.producto_id "
            " AND v.version = cs.version "
            "LEFT JOIN carta_categorias cat ON cat.empresa_id = p.empresa_id "
            " AND cat.id = p.categoria_comercial_id "
            "WHERE cs.empresa_id = %s AND cs.sucursal_id = %s AND cs.disponible "
            # Lo que se vende por cuenta de un tercero (la Fundación) no es de Fadwa: no entra en precios, márgenes ni decisiones.
            "AND NOT EXISTS (SELECT 1 FROM titulares_venta t WHERE t.empresa_id = p.empresa_id AND t.id = p.titular_id AND t.tipo = 'tercero')",
            (sucursal_id, desde, empresa_id, sucursal_id),
        ).fetchall()
        salida = []
        tasa_iva = iva.tasa(self.c)
        # Todo lo que antes se pedía producto por producto (receta, costo de cada insumo, variantes, recetas y ventas por
        # tamaño) se carga una sola vez: el número de consultas ya no crece con el tamaño de la carta.
        recetas, costos, variantes, recetas_var, ventas_var = self._cargar_costeo(empresa_id, sucursal_id, desde)
        for pid, nombre, version, precio, categoria, unidades in filas:
            costo = _costo_de(recetas.get((pid, version)), costos)
            vars_ = []
            for vid, vnombre, vprecio in variantes.get(pid, ()):
                propia = recetas_var.get((pid, vid))
                vcosto = _costo_de(propia, costos) if propia else costo
                vneto = iva.neto_desde_precio(int(vprecio), tasa_iva) if vprecio else 0
                vunidades = ventas_var.get((pid, vid), 0)
                vmargen = (vneto - vcosto) if vcosto is not None else None
                vars_.append({"variante_id": vid, "nombre": vnombre, "precio_clp": vprecio, "precio_neto_clp": vneto,
                              "costo_receta_clp": vcosto, "margen_clp": vmargen,
                              "margen_pct": round(vmargen * 100 / vneto, 1) if vmargen is not None and vneto else None,
                              "unidades_vendidas": int(vunidades)})
            if vars_:
                # Con tamaños, la caja cobra y descuenta por tamaño: el producto es el promedio de sus tamaños ponderado por lo que se vendió
                # (partes iguales si aún no hay ventas). Nunca el precio y la receta base, que ya no son lo que se vende.
                pesos = [v["unidades_vendidas"] for v in vars_]
                if not sum(pesos):
                    pesos = [1] * len(vars_)
                total_p = sum(pesos)
                precio = int(round(sum(v["precio_clp"] * w for v, w in zip(vars_, pesos)) / total_p))
                costo = (int(round(sum(v["costo_receta_clp"] * w for v, w in zip(vars_, pesos)) / total_p))
                         if all(v["costo_receta_clp"] is not None for v in vars_) else None)
            # El precio de carta incluye IVA y ese IVA es del fisco: el margen real es el precio NETO menos el costo de receta.
            neto = iva.neto_desde_precio(int(precio), tasa_iva) if precio else 0
            margen = (neto - costo) if costo is not None else None
            margen_pct = round(margen * 100 / neto, 1) if costo is not None and neto else None
            salida.append({
                "producto_id": pid, "nombre": nombre, "version": version,
                "categoria": categoria or "Sin categoría",
                "precio_clp": precio, "precio_neto_clp": neto, "costo_receta_clp": costo,
                "margen_clp": margen, "margen_pct": margen_pct,
                "unidades_vendidas": int(unidades), "variantes": vars_, "tiene_tamanos": bool(vars_),
                "clave": _plano(nombre),
            })
        return salida

    def _emparejamientos_confirmados(self, empresa_id: str) -> dict[str, dict]:
        """catalogo_id → emparejamiento confirmado (producto/variante)."""
        filas = self.c.execute(
            "SELECT e.catalogo_id, e.producto_id, e.variante_id, e.id, p.nombre, "
            "COALESCE(pv.name, '') "
            "FROM mi_emparejamientos e "
            "JOIN productos_venta p ON p.empresa_id = e.empresa_id AND p.id = e.producto_id "
            "LEFT JOIN producto_variantes pv ON pv.empresa_id = e.empresa_id "
            " AND pv.producto_id = e.producto_id AND pv.id = e.variante_id "
            "WHERE e.empresa_id = %s AND e.estado = 'confirmado'",
            (empresa_id,),
        ).fetchall()
        return {
            r[0]: {
                "emparejamiento_id": r[3], "producto_id": r[1], "variante_id": r[2],
                "producto_nombre": r[4], "variante_nombre": r[5] or None,
            }
            for r in filas
        }

    def _ultimos_precios_mercado(self, empresa_id: str) -> dict[str, list[dict]]:
        """Por catalogo_id (o clave de nombre), últimos precios regulares por competidor."""
        filas = self.c.execute(
            "SELECT DISTINCT ON (competidor_id, COALESCE(catalogo_id, ''), lower(producto_nombre), COALESCE(variante_tamano, '')) "
            "id, competidor_id, catalogo_id, producto_nombre, variante_tamano, precio_clp, confianza, "
            "enlace, observado_en, categoria "
            "FROM mi_precios_observados "
            "WHERE empresa_id = %s AND tipo_precio = 'regular' "
            "ORDER BY competidor_id, COALESCE(catalogo_id, ''), lower(producto_nombre), COALESCE(variante_tamano, ''), "
            "observado_en DESC",
            (empresa_id,),
        ).fetchall()
        por: dict[str, list[dict]] = {}
        for r in filas:
            fila = {
                "precio_id": r[0], "competidor_id": r[1], "catalogo_id": r[2],
                "producto_nombre": r[3], "variante_tamano": r[4], "precio_clp": r[5],
                "confianza": float(r[6]), "enlace": r[7],
                "observado_en": r[8].isoformat() if r[8] else None, "categoria": r[9],
            }
            # Indexar por catálogo y también por nombre: el cruce no se pierde si el
            # precio quedó en un catálogo genérico y la carta usa otro nombre real.
            if r[2]:
                por.setdefault(r[2], []).append(fila)
            por.setdefault(f"nom:{_plano(r[3])}", []).append(fila)
        return por

    def _precios_para_cruce(
        self, empresa_id: str, mercado: dict[str, list[dict]], cats: dict[str, dict],
        *, catalogo_id: str | None, clave_producto: str, categoria_producto: str = "",
        sinonimos: list | None = None,
    ) -> list[dict]:
        """Precios de mercado afines al producto (catálogo, sinónimo o nombre observado).

        Exige compatibilidad de formato (envasado vs preparado) y de tipo/sabor; una
        palabra genérica suelta nunca arrastra precios de otra variedad.
        """
        ids: list[str] = []
        if catalogo_id:
            ids.append(catalogo_id)
        clave = _plano(clave_producto)
        cat_p = categoria_producto or ""
        for cid, info in cats.items():
            nom = info["nombre"]
            if _cruce_comparable(clave_producto, nom, categoria_a=cat_p, categoria_b=info.get("categoria") or ""):
                if cid not in ids:
                    ids.append(cid)
        if sinonimos is None:   # quien llama en bucle los carga una vez y los pasa
            sinonimos = self.c.execute("SELECT catalogo_id, texto FROM mi_sinonimos WHERE empresa_id = %s", (empresa_id,)).fetchall()
        for cid, texto in sinonimos:
            if not (texto or "").strip():
                continue
            info = cats.get(cid) or {}
            if _cruce_comparable(
                clave_producto, texto,
                categoria_a=cat_p, categoria_b=info.get("categoria") or "",
            ):
                if cid not in ids:
                    ids.append(cid)
        vistos: set[str] = set()
        out: list[dict] = []
        for k in [*ids, f"nom:{clave}"]:
            for fila in mercado.get(k, []):
                pid = str(fila.get("precio_id") or "")
                if pid and pid in vistos:
                    continue
                observado = fila.get("producto_nombre") or ""
                if observado and not _cruce_comparable(
                    clave_producto, observado,
                    categoria_a=cat_p, categoria_b=fila.get("categoria") or "",
                ):
                    continue
                if pid:
                    vistos.add(pid)
                out.append(fila)
        return out

    # ------------------------------------------------------------------ endpoints analíticos
    def resumen(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        paridad = self.paridad(actor, empresa_id, sucursal_id)
        alertas = [
            {
                "alerta_id": r[0], "tipo": r[1], "severidad": r[2], "titulo": r[3],
                "detalle": r[4], "creado_en": r[5].isoformat(), "leida": bool(r[6]),
            }
            for r in self.c.execute(
                "SELECT id, tipo, severidad, titulo, detalle, creado_en, leida "
                "FROM mi_alertas_comerciales WHERE empresa_id = %s "
                "ORDER BY creado_en DESC LIMIT 20",
                (empresa_id,),
            ).fetchall()
        ]
        fuentes = self.c.execute(
            "SELECT count(*) FILTER (WHERE estado = 'aprobada'), "
            "count(*) FILTER (WHERE estado = 'pendiente'), count(*) "
            "FROM mi_fuentes WHERE empresa_id = %s", (empresa_id,),
        ).fetchone()
        corrida = self.c.execute(
            "SELECT id, iniciada_en, terminada_en, disparada_por, estado, resumen "
            "FROM mi_vigilancia_corridas WHERE empresa_id = %s "
            "ORDER BY iniciada_en DESC LIMIT 1", (empresa_id,),
        ).fetchone()
        filas_p = paridad["filas"]
        con_dato = [f for f in filas_p if f.get("mediana_mercado_clp") is not None]
        indice = None
        if con_dato:
            pesos = [max(1, f.get("unidades_vendidas") or 1) for f in con_dato]
            diffs = [f["diferencia_vs_mercado_pct"] for f in con_dato if f.get("diferencia_vs_mercado_pct") is not None]
            if diffs and pesos:
                # índice de paridad: 100 = alineado; >100 Fadwa más cara
                ponderado = sum(
                    (100 + (f.get("diferencia_vs_mercado_pct") or 0)) * max(1, f.get("unidades_vendidas") or 1)
                    for f in con_dato
                )
                indice = round(ponderado / sum(max(1, f.get("unidades_vendidas") or 1) for f in con_dato), 1)
        return {
            "kpis": {
                "indice_paridad": indice,
                "productos_con_paridad": len(con_dato),
                "productos_carta": len(filas_p),
                "fuentes_aprobadas": int(fuentes[0]),
                "fuentes_pendientes": int(fuentes[1]),
                "fuentes_total": int(fuentes[2]),
                "oportunidades": len(self.oportunidades(actor, empresa_id, sucursal_id)["filas"]),
                "alertas_sin_leer": sum(1 for a in alertas if not a["leida"]),
            },
            "alertas": alertas,
            "ultima_vigilancia": None if corrida is None else {
                "corrida_id": corrida[0],
                "iniciada_en": corrida[1].isoformat(),
                "terminada_en": corrida[2].isoformat() if corrida[2] else None,
                "disparada_por": corrida[3], "estado": corrida[4], "resumen": corrida[5],
            },
            "modifica_precios": False,
            "nota": "Solo informativo: el radar no cambia precios ni la carta.",
            **self._sync_auto_resumen(empresa_id),
        }

    def _sync_auto_resumen(self, empresa_id: str) -> dict:
        try:
            from . import scheduler_inteligencia as sch
            return sch.resumen_para_api(self.c, empresa_id)
        except Exception:  # noqa: BLE001
            return {
                "ultima_sincronizacion_auto": None,
                "senales_nuevas": None,
                "precios_actualizados": None,
            }

    def paridad(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        carta = self._carta_y_ventas(empresa_id, sucursal_id)
        emp = self._emparejamientos_confirmados(empresa_id)
        mercado = self._ultimos_precios_mercado(empresa_id)
        cats = {
            r[0]: {"nombre": r[1], "categoria": r[2]}
            for r in self.c.execute(
                "SELECT id, nombre, categoria FROM mi_catalogo_canonico WHERE empresa_id = %s",
                (empresa_id,),
            ).fetchall()
        }
        # índice inverso producto → catálogo confirmado
        por_producto = {v["producto_id"]: (cid, v) for cid, v in emp.items()}
        filas = []
        sinonimos = self.c.execute("SELECT catalogo_id, texto FROM mi_sinonimos WHERE empresa_id = %s", (empresa_id,)).fetchall()
        for p in carta:
            cid, meta = por_producto.get(p["producto_id"], (None, None))
            if cid is None:
                # heurística: match por nombre normalizado
                for c_id, info in cats.items():
                    if _plano(info["nombre"]) == p["clave"]:
                        cid = c_id
                        break
            precios = self._precios_para_cruce(
                empresa_id, mercado, cats, catalogo_id=cid,
                clave_producto=p["nombre"], categoria_producto=p.get("categoria") or "", sinonimos=sinonimos,
            )
            valores = [x["precio_clp"] for x in precios]
            est = _resumen_mercado(valores)
            mediana = est["mediana"]
            diff = None
            if mediana:
                diff = round((p["precio_clp"] - mediana) * 100 / mediana, 1)
            cat_nombre = p.get("categoria") or (cats.get(cid, {}).get("categoria") if cid else None)
            filas.append({
                "producto_id": p["producto_id"], "producto": p["nombre"],
                "categoria": cat_nombre or "Sin categoría",
                "catalogo_id": cid, "precio_fadwa_clp": p["precio_clp"],
                "mediana_mercado_clp": mediana, "muestra": est["n_filtrado"],
                "muestra_bruta": est["n"],
                "q1_mercado_clp": est["q1"], "q3_mercado_clp": est["q3"],
                "iqr_mercado_clp": est["iqr"],
                "outliers_excluidos": est["outliers"],
                "confianza_estadistica": est["confianza"],
                "diferencia_vs_mercado_pct": diff,
                "unidades_vendidas": p["unidades_vendidas"],
                "competidores": [
                    {
                        "competidor_id": x["competidor_id"], "precio_clp": x["precio_clp"],
                        "variante": x["variante_tamano"], "confianza": x["confianza"],
                        "outlier": bool(
                            est["fence_lo"] is not None and est["fence_hi"] is not None
                            and (x["precio_clp"] < est["fence_lo"] or x["precio_clp"] > est["fence_hi"])
                        ),
                    }
                    for x in precios
                ],
                "confianza_media": round(sum(x["confianza"] for x in precios) / len(precios), 3) if precios else None,
            })
        filas.sort(key=lambda f: (-(f["unidades_vendidas"] or 0), f["producto"].casefold()))
        return {
            "filas": filas, "dias_ventas": DIAS_VENTAS,
            "modifica_precios": False,
            "nota": "Paridad ponderada por unidades vendidas en el POS. Positivo = Fadwa más cara que la mediana.",
        }

    def matriz(
        self, actor: Actor, empresa_id: str, sucursal_id: str, *,
        competidor_ids: list[str] | None = None,
    ) -> dict:
        """Matriz multi-competidor + ciencia de datos (semáforo, KPIs, histogramas, impacto)."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        paridad = self.paridad(actor, empresa_id, sucursal_id)
        carta = {p["producto_id"]: p for p in self._carta_y_ventas(empresa_id, sucursal_id)}
        comps_db = self.c.execute(
            "SELECT c.id, c.nombre FROM mi_competidores c "
            "WHERE c.empresa_id = %s AND COALESCE(c.activo, true) "
            "AND EXISTS ("
            "  SELECT 1 FROM mi_precios_observados p "
            "  WHERE p.empresa_id = c.empresa_id AND p.competidor_id = c.id"
            ") ORDER BY c.nombre",
            (empresa_id,),
        ).fetchall()
        todos = [{"competidor_id": r[0], "nombre": r[1]} for r in comps_db]
        elegidos = todos
        if competidor_ids:
            queridos = {x for x in competidor_ids if x}
            elegidos = [c for c in todos if c["competidor_id"] in queridos] or todos
        nombres = {c["competidor_id"]: c["nombre"] for c in elegidos}

        temp_actual = temporada_de()
        filas = []
        for f in paridad["filas"]:
            propio = carta.get(f["producto_id"]) or {}
            precios_por = {x["competidor_id"]: x for x in f.get("competidores") or []}
            cols = []
            for c in elegidos:
                obs = precios_por.get(c["competidor_id"])
                precio_c = obs["precio_clp"] if obs else None
                cols.append({
                    "competidor_id": c["competidor_id"],
                    "competidor": c["nombre"],
                    "precio_clp": precio_c,
                    "semaforo": _semaforo_vs_competidor(f["precio_fadwa_clp"], precio_c),
                })
            brecha = f.get("diferencia_vs_mercado_pct")
            sem = _semaforo(brecha)
            unidades = int(f.get("unidades_vendidas") or 0)
            mediana = f.get("mediana_mercado_clp")
            impacto = None
            impacto_base = "sin_ventas"
            if mediana is not None and unidades > 0 and f.get("precio_fadwa_clp") is not None:
                # Delta unitario × unidades 30d → proyección mensual (×30/30 = mismo mes de muestra).
                impacto = int(round((mediana - f["precio_fadwa_clp"]) * unidades))
                impacto_base = "pos_real"
            elif mediana is not None and unidades == 0:
                impacto_base = "sin_ventas"
            valores_comp = [x["precio_clp"] for x in cols if x["precio_clp"] is not None]
            filas.append({
                "producto_id": f["producto_id"],
                "producto": f["producto"],
                "categoria": f["categoria"],
                "catalogo_id": f.get("catalogo_id"),
                "precio_fadwa_clp": f["precio_fadwa_clp"],
                "competidores": cols,
                "mediana_mercado_clp": mediana,
                "q1_mercado_clp": f.get("q1_mercado_clp"),
                "q3_mercado_clp": f.get("q3_mercado_clp"),
                "iqr_mercado_clp": f.get("iqr_mercado_clp"),
                "outliers_excluidos": f.get("outliers_excluidos") or [],
                "confianza_estadistica": f.get("confianza_estadistica") or "Baja",
                "minimo_mercado_clp": min(valores_comp) if valores_comp else None,
                "maximo_mercado_clp": max(valores_comp) if valores_comp else None,
                "brecha_pct": brecha,
                "semaforo": sem,
                "sobreprecio_extremo": bool(brecha is not None and brecha >= UMBRAL_SOBREPRECIO_EXTREMO_PCT),
                "unidades_vendidas_30d": unidades,
                "impacto_mensual_clp": impacto,
                "impacto_base": impacto_base,
                "muestra": f.get("muestra") or 0,
                "margen_pct": propio.get("margen_pct"),
                "costo_receta_clp": propio.get("costo_receta_clp"),
                "prioridad_estacional": prioridad_estacional_categoria(
                    f.get("categoria") or "", temp_actual,
                ),
                "precio_sugerido_clp": (
                    escalon_precio(int(f["precio_fadwa_clp"]), int(mediana))
                    if mediana is not None and f.get("precio_fadwa_clp")
                    and (brecha is not None and brecha <= -5)
                    else None
                ),
                "version": propio.get("version") or 1,
            })

        # Stock real + receta (preparados) para semáforo de abastecimiento en cada fila.
        try:
            abast = InteligenciaAbastecimiento(self.c)
            stock_map = abast.enriquecer_productos(
                empresa_id, sucursal_id,
                [
                    {
                        "producto_id": x["producto_id"],
                        "nombre": x["producto"],
                        "version": x.get("version") or 1,
                        "unidades_vendidas_30d": x.get("unidades_vendidas_30d") or 0,
                    }
                    for x in filas
                ],
            )
            for x in filas:
                x["stock"] = stock_map.get(x["producto_id"])
                x.pop("version", None)
        except Exception:  # noqa: BLE001 — stock es enriquecimiento; la matriz no debe fallar
            _log.exception("no se pudo enriquecer stock en matriz")
            for x in filas:
                x.setdefault("stock", None)
                x.pop("version", None)

        con_brecha = [x for x in filas if x["brecha_pct"] is not None]
        # Índice global: 100 = paridad; <100 Fadwa más barata.
        indice = None
        if con_brecha:
            pesos = [max(1, x["unidades_vendidas_30d"] or 0) for x in con_brecha]
            if sum(pesos) == 0:
                pesos = [1] * len(con_brecha)
            indice = round(
                sum((100 + x["brecha_pct"]) * w for x, w in zip(con_brecha, pesos)) / sum(pesos), 1,
            )
        por_cat: dict[str, list] = {}
        for x in con_brecha:
            por_cat.setdefault(x["categoria"], []).append(x)
        indice_por_categoria = []
        for cat, items in sorted(por_cat.items(), key=lambda kv: kv[0].casefold()):
            pesos = [max(1, i["unidades_vendidas_30d"] or 0) for i in items]
            if sum(pesos) == 0:
                pesos = [1] * len(items)
            idx = round(sum((100 + i["brecha_pct"]) * w for i, w in zip(items, pesos)) / sum(pesos), 1)
            indice_por_categoria.append({
                "categoria": cat,
                "indice": idx,
                "brecha_pct": round(idx - 100, 1),
                "semaforo": _semaforo(idx - 100),
                "productos": len(items),
            })

        dist = {"rojo": 0, "amarillo": 0, "verde": 0, "sin_dato": 0}
        for x in filas:
            dist[x["semaforo"]] = dist.get(x["semaforo"], 0) + 1

        hist = []
        for clave, etiqueta, lo, hi in TRAMOS_HISTOGRAMA:
            n = sum(1 for x in con_brecha if _tramo_histograma(x["brecha_pct"]) == clave)
            color = "rojo" if clave in ("lt_m15", "m15_m5") else (
                "amarillo" if clave == "m5_p5" else "verde"
            )
            hist.append({
                "tramo": clave, "etiqueta": etiqueta, "cantidad": n, "color": color,
                "desde_pct": lo, "hasta_pct": hi,
            })

        perdidas = [
            x for x in filas
            if x["impacto_mensual_clp"] is not None and x["impacto_mensual_clp"] > 0
            and x["semaforo"] == "rojo"
        ]
        perdidas.sort(key=lambda x: -x["impacto_mensual_clp"])
        top_perdidas = [
            {
                "producto_id": x["producto_id"], "producto": x["producto"],
                "categoria": x["categoria"], "brecha_pct": x["brecha_pct"],
                "precio_fadwa_clp": x["precio_fadwa_clp"],
                "mediana_mercado_clp": x["mediana_mercado_clp"],
                "unidades_vendidas_30d": x["unidades_vendidas_30d"],
                "impacto_mensual_clp": x["impacto_mensual_clp"],
                "confianza_estadistica": x.get("confianza_estadistica"),
                "prioridad_estacional": x.get("prioridad_estacional"),
                "ahora_en_temporada": x.get("prioridad_estacional") == "alta",
                "stock": x.get("stock"),
            }
            for x in perdidas[:3]
        ]
        perdida_total = sum(x["impacto_mensual_clp"] for x in perdidas) if perdidas else None
        if not any(x["impacto_base"] == "pos_real" for x in filas):
            perdida_total = None

        oportunidad = [
            x for x in filas
            if x["impacto_mensual_clp"] is not None and x["impacto_mensual_clp"] < 0
        ]
        oportunidad_total = (
            abs(sum(x["impacto_mensual_clp"] for x in oportunidad)) if oportunidad else None
        )
        if not any(x["impacto_base"] == "pos_real" for x in filas):
            oportunidad_total = None

        brechas = [x["brecha_pct"] for x in con_brecha]
        dispersion = None
        if brechas:
            dispersion = {
                "minimo_pct": min(brechas),
                "mediana_pct": round(statistics.median(brechas), 1),
                "maximo_pct": max(brechas),
                "desviacion_pct": round(statistics.pstdev(brechas), 1) if len(brechas) > 1 else 0.0,
                "rango_pct": round(max(brechas) - min(brechas), 1),
            }

        burbujas = []
        for x in filas:
            if x["brecha_pct"] is None:
                continue
            burbujas.append({
                "producto_id": x["producto_id"],
                "producto": x["producto"],
                "categoria": x["categoria"],
                "brecha_pct": x["brecha_pct"],
                "unidades_vendidas_30d": x["unidades_vendidas_30d"],
                "impacto_mensual_clp": x["impacto_mensual_clp"],
                "impacto_base": x["impacto_base"],
                "semaforo": x["semaforo"],
                "sin_ventas": x["impacto_base"] == "sin_ventas",
            })

        categorias = sorted({x["categoria"] for x in filas}, key=lambda s: s.casefold())
        return {
            "competidores": elegidos,
            "competidores_disponibles": todos,
            "nombres_competidores": nombres,
            "filas": filas,
            "kpis": {
                "indice_precio_fadwa": indice,
                "indice_por_categoria": indice_por_categoria,
                "perdida_potencial_mensual_clp": perdida_total,
                "oportunidad_captura_mensual_clp": oportunidad_total,
                "distribucion_semaforo": dist,
                "dispersion": dispersion,
                "productos_carta": len(filas),
                "productos_con_cruce": len(con_brecha),
                "dias_ventas": DIAS_VENTAS,
            },
            "valor_accionable": {
                "top_perdidas": top_perdidas,
                "temporada_actual": temporada_de(),
                "etiqueta_temporada": ETIQUETA_TEMPORADA[temporada_de()],
                "nota_sin_ventas": (
                    "Hay productos bajo mercado sin ventas POS en 30 días: "
                    "no se inventa impacto en CLP/mes."
                    if any(x["semaforo"] == "rojo" and x["impacto_base"] == "sin_ventas" for x in filas)
                    else None
                ),
                "nota_estacional": (
                    "Prioriza ajustes en categorías de temporada alta ahora; "
                    "el resto puede esperar a la próxima estación."
                ),
            },
            "graficos": {
                "histograma_brechas": hist,
                "indice_por_categoria": indice_por_categoria,
                "burbujas_impacto": burbujas,
            },
            "filtros": {"categorias": categorias},
            "leyenda_semaforo": {
                "rojo": "Bajo mercado / pérdida de margen (brecha ≤ −5 %)",
                "amarillo": "En línea / paridad (−5 % < brecha < +5 %)",
                "verde": "Posición favorable / margen protegido (brecha ≥ +5 %)",
                "sobreprecio_extremo": f"Sobreprecio extremo (≥ +{int(UMBRAL_SOBREPRECIO_EXTREMO_PCT)} %): riesgo de demanda",
            },
            "modifica_precios": False,
            "nota": (
                "Matriz sobre la carta real de Fadwa. Sin precio de competidor = «—». "
                "Impacto CLP/mes solo con ventas POS reales de 30 días."
            ),
        }

    def oportunidades(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        paridad = self.paridad(actor, empresa_id, sucursal_id)
        carta = {p["producto_id"]: p for p in self._carta_y_ventas(empresa_id, sucursal_id)}
        filas = []
        for f in paridad["filas"]:
            if f["mediana_mercado_clp"] is None or f["muestra"] < MUESTRA_MINIMA:
                continue
            propio = carta.get(f["producto_id"])
            if not propio or propio["costo_receta_clp"] is None:
                continue
            costo = propio["costo_receta_clp"]
            mediana = f["mediana_mercado_clp"]
            # rango sugerido: entre costo*1.3 y mediana de mercado (o precio actual si ya está por debajo)
            piso = max(costo + 1, int(round(costo * 1.3)))
            techo = max(piso, mediana)
            sugerido_lo, sugerido_hi = min(piso, techo), max(piso, techo)
            posicion = "sobre_mercado" if f["diferencia_vs_mercado_pct"] and f["diferencia_vs_mercado_pct"] > 5 else (
                "bajo_mercado" if f["diferencia_vs_mercado_pct"] is not None and f["diferencia_vs_mercado_pct"] < -5 else "alineado"
            )
            if posicion == "alineado" and propio["margen_pct"] is not None and propio["margen_pct"] >= 40:
                continue  # no es oportunidad urgente
            filas.append({
                "producto_id": f["producto_id"], "producto": f["producto"],
                "categoria": f["categoria"], "precio_actual_clp": f["precio_fadwa_clp"],
                "costo_receta_clp": costo, "margen_actual_clp": propio["margen_clp"],
                "margen_actual_pct": propio["margen_pct"],
                "mediana_mercado_clp": mediana, "muestra": f["muestra"],
                "posicion_mercado": posicion,
                "rango_sugerido_clp": {"desde": sugerido_lo, "hasta": sugerido_hi},
                "unidades_vendidas": f["unidades_vendidas"],
                "confianza_media": f["confianza_media"],
                "modifica_precios": False,
                "recomendacion": (
                    f"Revisar precio: mercado en mediana {mediana} CLP "
                    f"(n={f['muestra']}); margen actual "
                    f"{propio['margen_pct'] if propio['margen_pct'] is not None else '—'} %."
                ),
            })
        filas.sort(key=lambda x: (-(x["unidades_vendidas"] or 0), x["producto"].casefold()))
        return {
            "filas": filas, "modifica_precios": False,
            "nota": "Recomendaciones con fuente de mercado, costo de receta y ventas. No aplican cambios solos.",
        }

    def promociones(self, actor: Actor, empresa_id: str, *, dias: int = DIAS_PROMO) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        desde = datetime.now(ZONA) - timedelta(days=dias)
        filas = self.c.execute(
            "SELECT p.id, p.competidor_id, c.nombre, p.producto_nombre, p.variante_tamano, "
            "p.precio_clp, p.tipo_precio, p.enlace, p.confianza, p.observado_en, p.nombre_original "
            "FROM mi_precios_observados p "
            "JOIN mi_competidores c ON c.empresa_id = p.empresa_id AND c.id = p.competidor_id "
            "WHERE p.empresa_id = %s AND p.tipo_precio IN ('promocional', 'combo') "
            "AND p.observado_en >= %s ORDER BY p.observado_en DESC LIMIT 200",
            (empresa_id, desde),
        ).fetchall()
        # Cambios reales: mismo competidor+producto+variante+tipo_precio entre recolecciones/días distintos.
        # Nunca compara dos ítems del mismo scrape (mismo recoleccion_id) ni del mismo día.
        obs = self.c.execute(
            "SELECT id, competidor_id, producto_nombre, variante_tamano, tipo_precio, precio_clp, "
            "recoleccion_id, observado_en, enlace "
            "FROM mi_precios_observados WHERE empresa_id = %s AND observado_en >= %s "
            "ORDER BY observado_en DESC LIMIT 5000",
            (empresa_id, desde),
        ).fetchall()
        observaciones = [
            {
                "precio_id": r[0], "competidor_id": r[1], "producto_nombre": r[2],
                "variante_tamano": r[3], "tipo_precio": r[4], "precio_clp": r[5],
                "recoleccion_id": r[6], "observado_en": r[7], "enlace": r[8],
            }
            for r in obs
        ]
        nombres = {
            r[0]: r[1] for r in self.c.execute(
                "SELECT id, nombre FROM mi_competidores WHERE empresa_id = %s", (empresa_id,)
            ).fetchall()
        }
        cambios = detectar_cambios_precio(observaciones)
        for c in cambios:
            c["competidor"] = nombres.get(c["competidor_id"], c["competidor_id"])
        # Solo mostrar cambios de precio regular en esta vista (promos van aparte).
        cambios = [c for c in cambios if (c.get("tipo_precio") or "regular") == "regular"]
        promos = [
            {
                "tipo": "promocion", "precio_id": r[0], "competidor_id": r[1], "competidor": r[2],
                "producto": r[3], "variante": r[4], "precio_clp": r[5], "tipo_precio": r[6],
                "enlace": r[7], "confianza": float(r[8]),
                "fecha": r[9].date().isoformat() if r[9] else None,
                "nombre_original": r[10],
            }
            for r in filas
        ]
        return {
            "cambios_precio": cambios, "promociones": promos, "dias": dias,
            "modifica_precios": False,
            "nota": (
                "Los cambios de precio comparan el mismo producto, variante y tipo "
                "entre recolecciones y días distintos. No se mezclan combos con individuales "
                "ni dos líneas del mismo scrape."
            ),
        }

    def temporada_comercial(
        self, actor: Actor, empresa_id: str, sucursal_id: str, *,
        temporada: str | None = None,
    ) -> dict:
        """Estacionalidad Hemisferio Sur + cruce con categorías y ventas reales."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        actual = temporada_de()
        elegida = temporada if temporada in TEMPORADAS else actual
        carta = self._carta_y_ventas(empresa_id, sucursal_id)
        cats = sorted({p.get("categoria") or "Sin categoría" for p in carta}, key=str.casefold)
        # Ventas reales por mes (últimos 24 meses) — sin inventar.
        desde = datetime.now(ZONA) - timedelta(days=800)
        filas = self.c.execute(
            "SELECT EXTRACT(MONTH FROM COALESCE(cu.liquidada_en, l.creado_en))::int AS mes, "
            "COALESCE(sum(l.cantidad), 0) "
            "FROM lineas_cuenta l "
            "JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
            "WHERE l.empresa_id = %s AND cu.sucursal_id = %s AND cu.estado = 'liquidada' "
            "AND cu.modalidad <> 'credito' "
            + "AND COALESCE(l.titular_id, 'fadwa') NOT IN (SELECT t.id FROM titulares_venta t WHERE t.empresa_id = l.empresa_id AND t.tipo = 'tercero') " +
            "AND COALESCE(cu.liquidada_en, l.creado_en) >= %s "
            "GROUP BY 1",
            (empresa_id, sucursal_id, desde),
        ).fetchall()
        ventas_mes = {int(m): int(u) for m, u in filas}
        # Serie mensual cruda (para gráfico) solo con meses que tienen dato.
        serie_anual = [
            {"mes": m, "etiqueta": datetime(2000, m, 1).strftime("%b"), "unidades": ventas_mes[m]}
            for m in range(1, 13) if m in ventas_mes
        ]
        resumen = resumen_temporada(
            temporada=elegida, ventas_por_mes=ventas_mes, categorias_carta=cats,
        )
        # Priorizar top pérdidas / oportunidades de la matriz según temporada.
        matriz = self.matriz(actor, empresa_id, sucursal_id)
        accionables = []
        for f in matriz.get("valor_accionable", {}).get("top_perdidas") or []:
            pri = prioridad_estacional_categoria(f.get("categoria") or "", elegida)
            accionables.append({**f, "prioridad_estacional": pri, "ahora": pri == "alta"})
        for f in matriz.get("filas") or []:
            if f.get("semaforo") != "rojo":
                continue
            if any(a.get("producto_id") == f["producto_id"] for a in accionables):
                continue
            pri = prioridad_estacional_categoria(f.get("categoria") or "", elegida)
            if pri == "alta" and f.get("impacto_mensual_clp"):
                accionables.append({
                    "producto_id": f["producto_id"], "producto": f["producto"],
                    "categoria": f["categoria"], "brecha_pct": f["brecha_pct"],
                    "impacto_mensual_clp": f["impacto_mensual_clp"],
                    "prioridad_estacional": pri, "ahora": True,
                })
        accionables.sort(key=lambda x: (0 if x.get("ahora") else 1, -(x.get("impacto_mensual_clp") or 0)))
        return {
            "temporada_actual": actual,
            "temporada_seleccionada": elegida,
            "etiqueta_actual": ETIQUETA_TEMPORADA[actual],
            "etiqueta_seleccionada": ETIQUETA_TEMPORADA[elegida],
            "temporadas": [
                {"id": k, "etiqueta": ETIQUETA_TEMPORADA[k], "meses": list(v)}
                for k, v in TEMPORADAS.items()
            ],
            "resumen": resumen,
            "serie_anual": serie_anual,
            "valor_accionable_estacional": accionables[:5],
            "modifica_precios": False,
            "nota": (
                "Temporadas del Hemisferio Sur (Chillán). "
                "Las ventas por mes solo aparecen si existen liquidaciones reales en caja."
            ),
        }

    def _geo_competidores_por_id(self, empresa_id: str, sucursal_id: str) -> dict[str, dict]:
        """Mapa competidor_id → {nombre, distancia_m, minutos_caminata, lat/lon} desde la sucursal."""
        from .geo_competencia import GeoCompetencia, haversine_m, minutos_caminata
        geo = GeoCompetencia(self.c)
        try:
            ancla = geo.ancla_sucursal(empresa_id, sucursal_id)
        except Exception:  # noqa: BLE001
            return {}
        out: dict[str, dict] = {}
        for c in geo._competidores_con_geo(empresa_id):
            dist = None
            if c["latitud"] is not None and c["longitud"] is not None:
                dist = haversine_m(ancla["latitud"], ancla["longitud"], c["latitud"], c["longitud"])
            out[c["competidor_id"]] = {
                "competidor_id": c["competidor_id"],
                "nombre": c["nombre"],
                "direccion": c.get("direccion"),
                "latitud": c["latitud"],
                "longitud": c["longitud"],
                "distancia_m": int(round(dist)) if dist is not None else None,
                "minutos_caminata": minutos_caminata(dist),
            }
        return out

    def surtido(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        emp = self._emparejamientos_confirmados(empresa_id)
        carta = self._carta_y_ventas(empresa_id, sucursal_id)
        claves_carta = {_plano(p["nombre"]) for p in carta}
        for meta in emp.values():
            claves_carta.add(_plano(meta["producto_nombre"]))
        mercado = self._ultimos_precios_mercado(empresa_id)
        geo_por_id = self._geo_competidores_por_id(empresa_id, sucursal_id)
        nombres_comp = {
            r[0]: r[1]
            for r in self.c.execute(
                "SELECT id, nombre FROM mi_competidores WHERE empresa_id = %s AND COALESCE(activo, true)",
                (empresa_id,),
            ).fetchall()
        }
        total_activos = max(1, len(nombres_comp))
        temp = temporada_de()
        cats = {
            r[0]: {"nombre": r[1], "categoria": r[2]}
            for r in self.c.execute(
                "SELECT id, nombre, categoria FROM mi_catalogo_canonico WHERE empresa_id = %s AND activo",
                (empresa_id,),
            ).fetchall()
        }
        ausentes = []
        for cid, info in cats.items():
            precios = mercado.get(cid, [])
            if not precios:
                continue
            if _plano(info["nombre"]) in claves_carta or cid in emp:
                continue
            # Un precio por competidor (el más reciente ya viene en _ultimos_precios_mercado).
            por_comp: dict[str, dict] = {}
            for p in precios:
                pid = p["competidor_id"]
                if pid not in por_comp or (p.get("observado_en") or "") > (por_comp[pid].get("observado_en") or ""):
                    por_comp[pid] = p
            lista_comp = []
            for pid, p in por_comp.items():
                g = geo_por_id.get(pid) or {}
                lista_comp.append({
                    "competidor_id": pid,
                    "nombre": g.get("nombre") or nombres_comp.get(pid) or "Competidor",
                    "precio_clp": p["precio_clp"],
                    "distancia_m": g.get("distancia_m"),
                    "minutos_caminata": g.get("minutos_caminata"),
                    "direccion": g.get("direccion"),
                })
            lista_comp.sort(key=lambda x: (
                x["distancia_m"] is None, x["distancia_m"] or 10**9, x["nombre"].casefold(),
            ))
            n_comp = len(lista_comp)
            penetracion = round(n_comp * 100 / total_activos, 1)
            cat = info["categoria"] or "Sin categoría"
            pri = prioridad_estacional_categoria(cat, temp)
            etiqueta = {
                "alta": f"Oportunidad de temporada ({ETIQUETA_TEMPORADA[temp]})",
                "media": f"Relevante en {ETIQUETA_TEMPORADA[temp]}",
                "baja": "Hueco estable (baja urgencia estacional)",
            }.get(pri, "Hueco de surtido")
            ausentes.append({
                "catalogo_id": cid, "producto": info["nombre"], "categoria": cat,
                "competidores_con_producto": n_comp,
                "competidores": lista_comp,
                "penetracion_pct": penetracion,
                "penetracion_barrio": penetracion,
                "prioridad_estacional": pri,
                "etiqueta_oportunidad": etiqueta,
                "temporada": temp,
                "etiqueta_temporada": ETIQUETA_TEMPORADA[temp],
                "mediana_mercado_clp": _mediana([c["precio_clp"] for c in lista_comp]),
                "muestra": len(precios),
            })
        ausentes.sort(key=lambda a: (-a["competidores_con_producto"], a["producto"].casefold()))
        return {
            "filas": ausentes,
            "total_competidores_activos": total_activos,
            "temporada_actual": temp,
            "etiqueta_temporada": ETIQUETA_TEMPORADA[temp],
            "modifica_precios": False,
            "nota": (
                "Huecos: productos que venden competidores y Fadwa aún no tiene. "
                "Cada fila lista quién lo ofrece y a qué precio, ordenados por cercanía."
            ),
        }

    def historial_competidor(
        self, actor: Actor, empresa_id: str, competidor_id: str, *, producto: str | None = None, limite: int = 200,
    ) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        comp = self.c.execute(
            "SELECT id, nombre FROM mi_competidores WHERE empresa_id = %s AND id = %s",
            (empresa_id, competidor_id),
        ).fetchone()
        if comp is None:
            raise NoEncontrado("competidor no encontrado")
        sql = (
            "SELECT id, producto_nombre, nombre_original, variante_tamano, precio_clp, tipo_precio, "
            "confianza, enlace, observado_en, catalogo_id, recoleccion_id "
            "FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s"
        )
        params: list[Any] = [empresa_id, competidor_id]
        if producto:
            sql += " AND lower(producto_nombre) = lower(%s)"
            params.append(producto)
        sql += " ORDER BY observado_en DESC, id DESC LIMIT %s"
        params.append(max(1, min(int(limite), 1000)))
        puntos = [
            {
                "precio_id": r[0], "producto": r[1], "nombre_original": r[2], "variante": r[3],
                "precio_clp": r[4], "tipo_precio": r[5], "confianza": float(r[6]),
                "enlace": r[7], "observado_en": r[8].isoformat(), "catalogo_id": r[9],
                "recoleccion_id": r[10],
            }
            for r in self.c.execute(sql, tuple(params)).fetchall()
        ]
        return {
            "competidor": {"competidor_id": comp[0], "nombre": comp[1]},
            "serie": puntos, "modifica_precios": False,
        }

    # ------------------------------------------------------------------ emparejamientos
    def listar_emparejamientos(self, actor: Actor, empresa_id: str, *, estado: str | None = None) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        self.asegurar_catalogo_base(empresa_id)
        self._sugerir_emparejamientos(empresa_id)
        sql = (
            "SELECT e.id, e.catalogo_id, c.nombre, c.categoria, e.producto_id, p.nombre, "
            "e.variante_id, COALESCE(pv.name, ''), e.estado, e.confianza, e.origen, e.confirmado_por, e.motivo "
            "FROM mi_emparejamientos e "
            "JOIN mi_catalogo_canonico c ON c.empresa_id = e.empresa_id AND c.id = e.catalogo_id "
            "JOIN productos_venta p ON p.empresa_id = e.empresa_id AND p.id = e.producto_id "
            "LEFT JOIN producto_variantes pv ON pv.empresa_id = e.empresa_id "
            " AND pv.producto_id = e.producto_id AND pv.id = e.variante_id "
            "WHERE e.empresa_id = %s"
        )
        params: list[Any] = [empresa_id]
        if estado:
            sql += " AND e.estado = %s"
            params.append(estado)
        sql += " ORDER BY e.estado, e.confianza DESC, c.nombre"
        filas = [
            {
                "emparejamiento_id": r[0], "catalogo_id": r[1], "catalogo": r[2], "categoria": r[3],
                "producto_id": r[4], "producto": r[5], "variante_id": r[6],
                "variante": r[7] or None, "estado": r[8], "confianza": float(r[9]),
                "origen": r[10], "confirmado_por": r[11], "motivo": r[12],
            }
            for r in self.c.execute(sql, tuple(params)).fetchall()
        ]
        return {"emparejamientos": filas, "modifica_precios": False}

    def _sugerir_emparejamientos(self, empresa_id: str) -> int:
        """Sugiere por similitud de nombre (clave normalizada) entre catálogo y carta."""
        productos = self.c.execute(
            "SELECT id, nombre FROM productos_venta WHERE empresa_id = %s", (empresa_id,)
        ).fetchall()
        variantes = self.c.execute(
            "SELECT producto_id, id, name FROM producto_variantes WHERE empresa_id = %s AND activo",
            (empresa_id,),
        ).fetchall()
        cats = self.c.execute(
            "SELECT id, nombre FROM mi_catalogo_canonico WHERE empresa_id = %s AND activo",
            (empresa_id,),
        ).fetchall()
        sinonimos = self.c.execute(
            "SELECT catalogo_id, texto FROM mi_sinonimos WHERE empresa_id = %s", (empresa_id,)
        ).fetchall()
        alias: dict[str, list[str]] = {}
        for cid, nom in cats:
            alias.setdefault(cid, []).append(_plano(nom))
        for cid, texto in sinonimos:
            alias.setdefault(cid, []).append(_plano(texto))
        ya = {
            (r[0], r[1], r[2] or "")
            for r in self.c.execute(
                "SELECT catalogo_id, producto_id, variante_id FROM mi_emparejamientos WHERE empresa_id = %s",
                (empresa_id,),
            ).fetchall()
        }
        creados = 0
        nuevos: list[tuple] = []
        nombres_prod = {pid: nom for pid, nom in productos}
        pares = [(pid, None, nom) for pid, nom in productos] + [
            (pid, vid, f"{nombres_prod.get(pid, '')} {nom}") for pid, vid, nom in variantes
        ]
        for cid, claves in alias.items():
            for pid, vid, etiqueta in pares:
                clave_p = _plano(etiqueta)
                if not clave_p:
                    continue
                if any(
                    _cruce_comparable(etiqueta, c) or (c and clave_p == c)
                    for c in claves if c
                ):
                    llave = (cid, pid, vid or "")
                    if llave in ya:
                        continue
                    conf = Decimal("0.95") if any(clave_p == c for c in claves) else Decimal("0.75")
                    nuevos.append((empresa_id, _id("EMP"), cid, pid, vid, conf))
                    ya.add(llave)
                    creados += 1
        if nuevos:
            # Una sola ida y vuelta a la base (modo pipeline de psycopg 3) en vez de una por fila.
            with self.c.cursor() as cur:
                cur.executemany(
                    "INSERT INTO mi_emparejamientos "
                    "(empresa_id, id, catalogo_id, producto_id, variante_id, estado, confianza, origen) "
                    "VALUES (%s, %s, %s, %s, %s, 'sugerido', %s, 'automatico')", nuevos)
        return creados

    def confirmar_emparejamiento(
        self, actor: Actor, empresa_id: str, emparejamiento_id: str, *, aprobar: bool = True, motivo: str = "",
    ) -> dict:
        actor.exigir("aprobar_fuente_mercado", empresa_id, None)
        nuevo = "confirmado" if aprobar else "rechazado"
        with self.c.transaction():
            actual = self.c.execute(
                "SELECT id, catalogo_id, producto_id, variante_id, estado FROM mi_emparejamientos "
                "WHERE empresa_id = %s AND id = %s",
                (empresa_id, emparejamiento_id),
            ).fetchone()
            if actual is None:
                raise NoEncontrado("emparejamiento no encontrado")
            if aprobar:
                ya = self.c.execute(
                    "SELECT id, catalogo_id, producto_id FROM mi_emparejamientos "
                    "WHERE empresa_id = %s AND producto_id = %s "
                    "AND COALESCE(variante_id, '') = COALESCE(%s, '') AND estado = 'confirmado'",
                    (empresa_id, actual[2], actual[3]),
                ).fetchone()
                if ya:
                    # Idempotente: si el producto ya está confirmado (p. ej. auto-empareje), no choca el índice único.
                    return {
                        "emparejamiento_id": ya[0], "estado": "confirmado",
                        "catalogo_id": ya[1], "producto_id": ya[2],
                        "confirmado_por": actor.usuario_id,
                    }
            fila = self.c.execute(
                "UPDATE mi_emparejamientos SET estado = %s, confirmado_por = %s, motivo = %s, "
                "actualizado_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s RETURNING id, catalogo_id, producto_id",
                (nuevo, actor.usuario_id, (motivo or "")[:300], empresa_id, emparejamiento_id),
            ).fetchone()
        return {
            "emparejamiento_id": fila[0], "estado": nuevo,
            "catalogo_id": fila[1], "producto_id": fila[2],
            "confirmado_por": actor.usuario_id,
        }

    # ------------------------------------------------------------------ aplicar sugerencia + predicción
    def aplicar_sugerencia_precio(
        self, actor: Actor, empresa_id: str, sucursal_id: str, *,
        producto_id: str, precio_sugerido_clp: int, motivo: str = "",
        clave: str | None = None,
    ) -> dict:
        """Aplica de verdad un precio sugerido vía ``cambiar_precio`` (auditoría + nueva versión)."""
        actor.exigir("publicar_producto", empresa_id, sucursal_id)
        if not isinstance(precio_sugerido_clp, int) or isinstance(precio_sugerido_clp, bool) or precio_sugerido_clp <= 0:
            raise TransicionInvalida("el precio sugerido debe ser un entero en pesos mayor que cero")
        carta = {p["producto_id"]: p for p in self._carta_y_ventas(empresa_id, sucursal_id)}
        propio = carta.get(producto_id)
        if propio is None:
            raise NoEncontrado("producto no está en la carta de esta sucursal")
        if propio.get("tiene_tamanos"):
            raise TransicionInvalida(
                "este producto se vende por tamaño: el precio se ajusta en cada variante, no en el producto base"
            )
        actual = int(propio["precio_clp"])
        if precio_sugerido_clp == actual:
            raise TransicionInvalida("el precio sugerido es igual al precio actual")
        motivo_n = (motivo or "Sugerencia del radar comercial (paridad de mercado)").strip()[:300]
        res = self.cambiar_precio(
            actor, empresa_id, sucursal_id, producto_id, precio_sugerido_clp,
            motivo_n, clave=clave or f"radar-aplicar-{producto_id}-{precio_sugerido_clp}",
        )
        # Registra/actualiza decisión del ciclo (trazabilidad) sin inventar impacto.
        try:
            from .ciclo_comercial import CicloComercial
            cc = CicloComercial(self.c)
            mediana = None
            par = self.paridad(actor, empresa_id, sucursal_id)
            fila = next((f for f in par["filas"] if f["producto_id"] == producto_id), None)
            if fila:
                mediana = fila.get("mediana_mercado_clp")
            brecha = None
            if mediana:
                brecha = round((precio_sugerido_clp - mediana) * 100 / mediana, 1)
            impacto = None
            unidades = int(propio.get("unidades_vendidas") or 0)
            if mediana is not None and unidades > 0:
                impacto = int(round((mediana - precio_sugerido_clp) * unidades))
            did, _creada = cc._upsert_decision(
                empresa_id, sucursal_id=sucursal_id, tipo="ajuste_precio",
                dedup_clave=f"ajuste_precio:{sucursal_id}:{producto_id}",
                titulo=f"Precio aplicado: {propio['nombre']}",
                resumen=(
                    f"Se aplicó el precio sugerido del radar: {actual} → {precio_sugerido_clp} CLP "
                    f"({motivo_n})."
                ),
                accion=f"Precio de {propio['nombre']} quedó en {precio_sugerido_clp} CLP.",
                prioridad=1,
                producto_id=producto_id, competidor_id=None,
                impacto=impacto,
                base_calculo="pos_real" if impacto is not None else "estimado_sin_pos",
                evidencia={
                    "competencia": {"mediana_mercado_clp": mediana, "brecha_pct_resultado": brecha},
                    "costo_margen": {
                        "precio_anterior_clp": actual, "precio_aplicado_clp": precio_sugerido_clp,
                    },
                    "salon": {}, "club": {}, "origen": "aplicar_sugerencia_radar",
                },
            )
            self.c.execute(
                "UPDATE mi_decisiones_comerciales SET estado = 'en_ejecucion', "
                "actualizada_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s AND estado IN ('propuesta', 'aprobada')",
                (empresa_id, did),
            )
        except Exception:  # noqa: BLE001 — la aplicación del precio ya ocurrió
            _log.warning("no se pudo registrar la decisión tras aplicar sugerencia", exc_info=True)
        return {
            "producto_id": producto_id,
            "producto": propio["nombre"],
            "precio_anterior_clp": actual,
            "precio_nuevo_clp": precio_sugerido_clp,
            "version": res.get("version"),
            "cambio": res.get("cambio", True),
            "motivo": motivo_n,
            "modifica_precios": True,
            "nota": "Precio aplicado en la carta operativa de la sucursal. Publica la carta si quieres que el público lo vea.",
        }

    def prediccion(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        """Proyección 30 días por categoría + ranking de lanzamientos de temporada."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        temp = temporada_de()
        carta = self._carta_y_ventas(empresa_id, sucursal_id)
        # Ventas por categoría en ventanas 7 / 30 / 90.
        def _ventas_cat(dias: int) -> dict[str, dict]:
            desde = datetime.now(ZONA) - timedelta(days=dias)
            filas = self.c.execute(
                "SELECT COALESCE(NULLIF(cat.title, ''), 'Sin categoría') AS categoria, "
                "COALESCE(sum(l.cantidad), 0) AS u, "
                "COALESCE(sum(l.cantidad * l.precio_unitario_clp), 0) AS ingreso "
                "FROM lineas_cuenta l "
                "JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
                "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
                "LEFT JOIN carta_categorias cat ON cat.empresa_id = p.empresa_id "
                " AND cat.id = p.categoria_comercial_id "
                "WHERE l.empresa_id = %s AND cu.sucursal_id = %s AND cu.estado = 'liquidada' "
                "AND cu.modalidad <> 'credito' "
                + "AND COALESCE(l.titular_id, 'fadwa') NOT IN (SELECT t.id FROM titulares_venta t WHERE t.empresa_id = l.empresa_id AND t.tipo = 'tercero') " +
                "AND COALESCE(cu.liquidada_en, l.creado_en) >= %s "
                "GROUP BY 1",
                (empresa_id, sucursal_id, desde),
            ).fetchall()
            return {r[0]: {"unidades": int(r[1]), "ingreso_clp": int(r[2])} for r in filas}

        v7, v30, v90 = _ventas_cat(7), _ventas_cat(30), _ventas_cat(90)
        cats = sorted({
            *(p.get("categoria") or "Sin categoría" for p in carta),
            *v7, *v30, *v90,
        }, key=str.casefold)
        proyecciones = []
        for cat in cats:
            u7 = (v7.get(cat) or {}).get("unidades", 0)
            u30 = (v30.get(cat) or {}).get("unidades", 0)
            u90 = (v90.get(cat) or {}).get("unidades", 0)
            ing30 = (v30.get(cat) or {}).get("ingreso_clp", 0)
            factor = factor_estacional_categoria(cat, temp)
            proy = proyectar_demanda_30d(
                unidades_7d=u7, unidades_30d=u30, unidades_90d=u90, factor_estacional=factor,
            )
            precio_medio = int(round(ing30 / u30)) if u30 > 0 else None
            ingreso = None
            ingreso_baja = ingreso_alta = None
            if proy["unidades_proyectadas"] is not None and precio_medio:
                ingreso = proy["unidades_proyectadas"] * precio_medio
                ingreso_baja = proy["unidades_baja"] * precio_medio
                ingreso_alta = proy["unidades_alta"] * precio_medio
            proyecciones.append({
                "categoria": cat,
                "unidades_7d": u7, "unidades_30d": u30, "unidades_90d": u90,
                "factor_estacional": factor,
                "prioridad_estacional": prioridad_estacional_categoria(cat, temp),
                **proy,
                "precio_medio_30d_clp": precio_medio,
                "ingreso_proyectado_clp": ingreso,
                "ingreso_baja_clp": ingreso_baja,
                "ingreso_alta_clp": ingreso_alta,
            })
        proyecciones.sort(key=lambda x: (
            {"alta": 0, "media": 1, "baja": 2}.get(x["prioridad_estacional"], 9),
            -(x["unidades_proyectadas"] or -1),
            x["categoria"].casefold(),
        ))

        # Lanzamientos: productos de mercado en ≥2 competidores ausentes en carta Fadwa.
        surtido = self.surtido(actor, empresa_id, sucursal_id)
        # Competidores cercanos (< 2 km) si hay geo.
        cercanos: set[str] = set()
        try:
            from .geo_competencia import GeoCompetencia
            geo = GeoCompetencia(self.c)
            radar_g = geo.radar_geo(actor, empresa_id, sucursal_id, radio_m=2000)
            cercanos = {
                c["competidor_id"] for c in radar_g.get("competidores") or []
                if c.get("distancia_m") is not None
            }
        except Exception:  # noqa: BLE001
            cercanos = set()
        # Menciones OSINT ya enriquecidas (productos_mencionados).
        menciones: dict[str, int] = {}
        try:
            for prods, in self.c.execute(
                "SELECT productos_mencionados FROM mi_osint_senales "
                "WHERE empresa_id = %s AND capturado_en >= %s",
                (empresa_id, datetime.now(ZONA) - timedelta(days=45)),
            ).fetchall():
                for p in (prods or []):
                    menciones[str(p).casefold()] = menciones.get(str(p).casefold(), 0) + 1
        except Exception:  # noqa: BLE001 — migración OSINT puede faltar en entornos viejos
            pass

        mercado = self._ultimos_precios_mercado(empresa_id)
        lanzamientos = []
        for hueco in surtido.get("filas") or []:
            n_comp = int(hueco.get("competidores_con_producto") or 0)
            if n_comp < 2:
                continue
            cat = hueco.get("categoria") or "Sin categoría"
            pri = prioridad_estacional_categoria(cat, temp)
            precios = []
            for p in mercado.get(hueco.get("catalogo_id") or "", []):
                if cercanos and p["competidor_id"] not in cercanos:
                    continue
                precios.append(p["precio_clp"])
            if not precios:
                precios = [p["precio_clp"] for p in mercado.get(hueco.get("catalogo_id") or "", [])]
            est = _resumen_mercado(precios)
            ment = menciones.get((hueco.get("producto") or "").casefold(), 0)
            comps_detalle = list(hueco.get("competidores") or [])
            if cercanos:
                cercanos_detalle = [c for c in comps_detalle if c.get("competidor_id") in cercanos]
                if cercanos_detalle:
                    comps_detalle = cercanos_detalle
            nombres_chip = ", ".join(
                f"{c['nombre']} ${int(c['precio_clp']):,}".replace(",", ".")
                for c in comps_detalle[:6]
            )
            lanzamientos.append({
                "catalogo_id": hueco.get("catalogo_id"),
                "producto": hueco.get("producto"),
                "categoria": cat,
                "competidores_con_producto": n_comp,
                "competidores": comps_detalle,
                "penetracion_pct": hueco.get("penetracion_pct"),
                "etiqueta_oportunidad": hueco.get("etiqueta_oportunidad"),
                "competidores_cercanos_con_dato": len(precios),
                "precio_objetivo": {
                    "q1_clp": est["q1"], "mediana_clp": est["mediana"], "q3_clp": est["q3"],
                },
                "confianza_estadistica": est["confianza"],
                "prioridad_estacional": pri,
                "menciones_osint": ment,
                "motivo": (
                    (f"Lo ofrecen: {nombres_chip}" if nombres_chip else f"Lo ofrecen {n_comp} competidores")
                    + (f" (dato de {len(precios)} cercanos)" if precios else "")
                    + f"; afinidad {pri} en {ETIQUETA_TEMPORADA[temp]}"
                    + (f"; {ment} menciones OSINT recientes" if ment else "")
                    + "."
                ),
                "ahora": pri == "alta",
            })
        lanzamientos.sort(key=lambda x: (
            0 if x["ahora"] else 1,
            -x["competidores_con_producto"],
            -x["menciones_osint"],
            x["producto"].casefold(),
        ))
        # Panel de compra + stock de carta (los lanzamientos son huecos sin producto_id Fadwa).
        abastecimiento = None
        try:
            ia = InteligenciaAbastecimiento(self.c)
            carta_ctx = [
                {
                    "producto_id": p["producto_id"],
                    "nombre": p["nombre"],
                    "version": p["version"],
                    "unidades_vendidas_30d": p.get("unidades_vendidas") or 0,
                    "demanda_proyectada_30d": next(
                        (
                            pr.get("unidades_proyectadas")
                            for pr in proyecciones
                            if pr["categoria"] == (p.get("categoria") or "Sin categoría")
                            and pr.get("unidades_proyectadas") is not None
                        ),
                        None,
                    ),
                }
                for p in carta
            ]
            abastecimiento = ia.panel_compra(
                actor, empresa_id, sucursal_id,
                dias_cobertura=14, productos_contexto=carta_ctx,
            )
        except Exception:  # noqa: BLE001
            _log.exception("no se pudo armar panel de abastecimiento en predicción")
        # Serie de ingresos reales (o vacío) + simulador estacional si faltan ventas.
        ingreso_30 = sum((v30.get(c) or {}).get("ingreso_clp", 0) for c in cats) if v30 else 0
        factor_global = 1.0
        altas = [p for p in proyecciones if p.get("prioridad_estacional") == "alta" and p.get("factor_estacional")]
        if altas:
            factor_global = sum(p["factor_estacional"] for p in altas) / len(altas)
        serie_ing = serie_ingresos_proyectados(
            ingreso_30d_clp=ingreso_30 or None, factor_estacional=factor_global,
        )
        con_proyeccion = [p for p in proyecciones if p.get("unidades_proyectadas") is not None]
        simulador = None
        if len(con_proyeccion) == 0:
            medianas = [
                p.get("precio_objetivo", {}).get("mediana_clp")
                for p in lanzamientos
                if (p.get("precio_objetivo") or {}).get("mediana_clp")
            ]
            med = int(round(sum(medianas) / len(medianas))) if medianas else None
            simulador = simulador_estacional_chillan(
                temporada=temp,
                mediana_mercado_clp=med,
                categorias_carta=[p.get("categoria") or "" for p in carta],
            )
            # Adjunta insumos sugeridos desde abastecimiento si hay panel.
            if abastecimiento and simulador:
                simulador["insumos_sugeridos"] = [
                    {
                        "insumo": it.get("nombre"),
                        "pedir": it.get("cantidad_sugerida"),
                        "unidad": it.get("unidad"),
                        "mejor_proveedor": (it.get("mejor_proveedor") or {}).get("proveedor"),
                    }
                    for it in (abastecimiento.get("items") or [])[:8]
                ]
        return {
            "temporada_actual": temp,
            "etiqueta_temporada": ETIQUETA_TEMPORADA[temp],
            "proyeccion_30d": proyecciones,
            "lanzamientos_sugeridos": lanzamientos[:20],
            "serie_ingresos": serie_ing,
            "simulador_estacional": simulador,
            "abastecimiento": abastecimiento,
            "modifica_precios": False,
            "nota": (
                "Proyección informativa con ventas reales y factor estacional de Chillán. "
                "Sin histórico suficiente no se inventan unidades ni ingresos; "
                "se muestra el modelo estacional Chillán + mercado. "
                "El bloque de compra usa stock real y recetas; no cambia precios ni emite órdenes solo."
            ),
        }

    def analisis_competidor(
        self, actor: Actor, empresa_id: str, sucursal_id: str, competidor_id: str,
    ) -> dict:
        """Ficha estratégica: precios, alzas/bajas reales y aprendizajes OSINT."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        comp = self.c.execute(
            "SELECT c.id, c.nombre, c.categoria, c.zona, c.url_publica, c.cuenta_profesional, "
            "p.direccion, p.latitud, p.longitud "
            "FROM mi_competidores c "
            "LEFT JOIN mi_competidor_perfil p ON p.empresa_id = c.empresa_id AND p.competidor_id = c.id "
            "WHERE c.empresa_id = %s AND c.id = %s",
            (empresa_id, competidor_id),
        ).fetchone()
        if comp is None:
            raise NoEncontrado("competidor no encontrado")
        # Distancia desde Fadwa si hay coords.
        distancia_m = minutos = None
        try:
            from .geo_competencia import FADWA_CHILLAN, GeoCompetencia, haversine_m, minutos_caminata
            geo = GeoCompetencia(self.c)
            ancla = geo.ancla_sucursal(empresa_id, sucursal_id)
            if comp[7] is not None and comp[8] is not None:
                distancia_m = int(round(haversine_m(
                    ancla["latitud"], ancla["longitud"], float(comp[7]), float(comp[8]),
                )))
                minutos = minutos_caminata(distancia_m)
        except Exception:  # noqa: BLE001
            if comp[7] is not None and comp[8] is not None:
                from .geo_competencia import FADWA_CHILLAN, haversine_m, minutos_caminata
                distancia_m = int(round(haversine_m(
                    FADWA_CHILLAN["latitud"], FADWA_CHILLAN["longitud"], float(comp[7]), float(comp[8]),
                )))
                minutos = minutos_caminata(distancia_m)

        par = self.paridad(actor, empresa_id, sucursal_id)
        comparaciones = []
        for f in par["filas"]:
            obs = next((c for c in (f.get("competidores") or []) if c["competidor_id"] == competidor_id), None)
            if not obs or not f.get("precio_fadwa_clp") or not obs.get("precio_clp"):
                continue
            pf, pc = int(f["precio_fadwa_clp"]), int(obs["precio_clp"])
            brecha = round((pf - pc) * 100 / pc, 1) if pc else None
            comparaciones.append({
                "producto_id": f["producto_id"], "producto": f["producto"],
                "categoria": f["categoria"],
                "precio_fadwa_clp": pf, "precio_competidor_clp": pc,
                "brecha_pct": brecha, "semaforo": _semaforo(brecha),
                "variante": obs.get("variante"),
            })
        dist_sem = {"rojo": 0, "amarillo": 0, "verde": 0}
        for c in comparaciones:
            dist_sem[c["semaforo"]] = dist_sem.get(c["semaforo"], 0) + 1
        indice = None
        if comparaciones:
            indice = round(
                sum(100 + (c["brecha_pct"] or 0) for c in comparaciones) / len(comparaciones), 1,
            )

        # Estrategia: premium / promocional / competitivo
        n_promos = self.c.execute(
            "SELECT count(*) FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s "
            "AND tipo_precio IN ('promocional', 'combo') "
            "AND observado_en >= %s",
            (empresa_id, competidor_id, datetime.now(ZONA) - timedelta(days=45)),
        ).fetchone()[0]
        n_regulares = self.c.execute(
            "SELECT count(*) FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s "
            "AND tipo_precio = 'regular' AND observado_en >= %s",
            (empresa_id, competidor_id, datetime.now(ZONA) - timedelta(days=45)),
        ).fetchone()[0]
        if n_promos >= max(3, int(n_regulares) * 0.25):
            estrategia = "Promocional / combos"
        elif indice is not None and indice < 95:
            # Fadwa más barata → este competidor está más caro = premium relativo
            estrategia = "Premium / alzas"
        elif indice is not None and indice > 105:
            estrategia = "Competitivo / estable"
        else:
            estrategia = "Competitivo / estable"

        # Alzas y bajas reales (misma lógica anti-falsos)
        obs = self.c.execute(
            "SELECT id, competidor_id, producto_nombre, variante_tamano, tipo_precio, precio_clp, "
            "recoleccion_id, observado_en, enlace "
            "FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s "
            "AND observado_en >= %s ORDER BY observado_en DESC LIMIT 3000",
            (empresa_id, competidor_id, datetime.now(ZONA) - timedelta(days=90)),
        ).fetchall()
        observaciones = [
            {
                "precio_id": r[0], "competidor_id": r[1], "producto_nombre": r[2],
                "variante_tamano": r[3], "tipo_precio": r[4], "precio_clp": r[5],
                "recoleccion_id": r[6], "observado_en": r[7], "enlace": r[8],
            }
            for r in obs
        ]
        cambios = [c for c in detectar_cambios_precio(observaciones) if (c.get("tipo_precio") or "regular") == "regular"]
        subidas = [c for c in cambios if (c.get("variacion_pct") or 0) > 0]
        bajadas = [c for c in cambios if (c.get("variacion_pct") or 0) < 0]
        var_prom = None
        if cambios:
            var_prom = round(sum(c["variacion_pct"] for c in cambios) / len(cambios), 1)

        # Surtido que tiene y Fadwa no (sobre este competidor)
        mercado = self._ultimos_precios_mercado(empresa_id)
        carta_claves = {_plano(p["nombre"]) for p in self._carta_y_ventas(empresa_id, sucursal_id)}
        fortalezas_surtido = []
        por_cat: dict[str, int] = {}
        for clave, precios in mercado.items():
            del_comp = [p for p in precios if p["competidor_id"] == competidor_id]
            if not del_comp:
                continue
            nom = del_comp[0]["producto_nombre"]
            cat = del_comp[0].get("categoria") or "Sin categoría"
            por_cat[cat] = por_cat.get(cat, 0) + 1
            if _plano(nom) not in carta_claves:
                fortalezas_surtido.append({
                    "producto": nom, "categoria": cat,
                    "precio_clp": del_comp[0]["precio_clp"],
                })
        fortalezas_surtido.sort(key=lambda x: (x["categoria"].casefold(), x["producto"].casefold()))
        cats_destacadas = sorted(por_cat.items(), key=lambda kv: (-kv[1], kv[0].casefold()))[:5]

        # OSINT: temas positivos / negativos
        temas_pos: dict[str, int] = {}
        temas_neg: dict[str, int] = {}
        n_posts = n_comentarios = n_promos_osint = 0
        try:
            filas_os = self.c.execute(
                "SELECT tipo, sentimiento, texto, hashtags FROM mi_osint_senales "
                "WHERE empresa_id = %s AND competidor_id = %s AND capturado_en >= %s",
                (empresa_id, competidor_id, datetime.now(ZONA) - timedelta(days=60)),
            ).fetchall()
            for tipo, sent, texto, tags in filas_os:
                if tipo == "post":
                    n_posts += 1
                elif tipo in ("comentario", "resena"):
                    n_comentarios += 1
                elif tipo == "promocion":
                    n_promos_osint += 1
                for t in (tags or []):
                    clave = str(t).lstrip("#").casefold()
                    if not clave:
                        continue
                    if sent == "positivo":
                        temas_pos[clave] = temas_pos.get(clave, 0) + 1
                    elif sent == "negativo":
                        temas_neg[clave] = temas_neg.get(clave, 0) + 1
                # Palabras clave simples del texto
                plano = (texto or "").casefold()
                for w in ("rápido", "rapido", "amable", "rico", "delicioso", "calidad", "ambiente"):
                    if w in plano and sent == "positivo":
                        temas_pos[w] = temas_pos.get(w, 0) + 1
                for w in ("espera", "caro", "lento", "frío", "frio", "malo", "demora"):
                    if w in plano and sent == "negativo":
                        temas_neg[w] = temas_neg.get(w, 0) + 1
        except Exception:  # noqa: BLE001
            pass

        def top_temas(d: dict[str, int], n: int = 5) -> list[dict]:
            return [
                {"tema": k, "conteo": v}
                for k, v in sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
            ]

        return {
            "competidor": {
                "competidor_id": comp[0], "nombre": comp[1], "categoria": comp[2],
                "zona": comp[3], "url_publica": comp[4], "cuenta_profesional": comp[5],
                "direccion": comp[6],
                "latitud": float(comp[7]) if comp[7] is not None else None,
                "longitud": float(comp[8]) if comp[8] is not None else None,
                "distancia_m": distancia_m, "minutos_caminata": minutos,
            },
            "estrategia_precios": {
                "indice_vs_fadwa": indice,
                "productos_comparados": len(comparaciones),
                "distribucion_semaforo": dist_sem,
                "clasificacion": estrategia,
                "promos_45d": int(n_promos),
                "precios_regulares_45d": int(n_regulares),
                "comparaciones": comparaciones[:40],
            },
            "movimientos_precio": {
                "variacion_promedio_pct": var_prom,
                "subidas": [
                    {
                        "producto": c["producto"], "variante": c.get("variante"),
                        "precio_anterior_clp": c["precio_anterior_clp"],
                        "precio_nuevo_clp": c["precio_nuevo_clp"],
                        "variacion_pct": c["variacion_pct"], "fecha": c.get("fecha"),
                    }
                    for c in subidas[:15]
                ],
                "bajadas": [
                    {
                        "producto": c["producto"], "variante": c.get("variante"),
                        "precio_anterior_clp": c["precio_anterior_clp"],
                        "precio_nuevo_clp": c["precio_nuevo_clp"],
                        "variacion_pct": c["variacion_pct"], "fecha": c.get("fecha"),
                    }
                    for c in bajadas[:15]
                ],
                "nota": (
                    "Solo cambios entre recolecciones y días distintos del mismo "
                    "producto, variante y tipo de precio."
                ),
            },
            "aprender": {
                "categorias_fuertes": [
                    {"categoria": c, "productos": n} for c, n in cats_destacadas
                ],
                "productos_que_fadwa_no_tiene": fortalezas_surtido[:20],
                "frecuencia_osint": {
                    "posts": n_posts, "comentarios": n_comentarios, "promos": n_promos_osint,
                },
                "temas_positivos": top_temas(temas_pos),
                "temas_negativos_oportunidad": top_temas(temas_neg),
            },
            "modifica_precios": False,
            "nota": "Ficha informativa: no cambia precios ni la carta de Fadwa.",
        }

    def alta_competidor_libre(
        self, actor: Actor, empresa_id: str, *,
        nombre: str, zona: str = "Chillán", categoria: str = "cafeteria",
        direccion: str | None = None, latitud: float | None = None,
        longitud: float | None = None, url_publica: str | None = None,
        cuenta_profesional: str | None = None, fuente_url: str | None = None,
        fuente_metodo: str = "manual",
    ) -> dict:
        """Alta libre de competidor + perfil geo opcional + fuente OSINT opcional."""
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        mi = InteligenciaMercado(self.c)
        r = mi.registrar_competidor(
            actor, empresa_id, nombre.strip()[:120], categoria.strip()[:80], zona.strip()[:80],
            url_publica=url_publica, cuenta_profesional=cuenta_profesional,
            clave=f"alta-libre-{_plano(nombre)}-{_id('ALT')[-6:]}",
        )
        cid = r["competidor_id"]
        if direccion or latitud is not None or longitud is not None:
            self.c.execute(
                "INSERT INTO mi_competidor_perfil "
                "(empresa_id, competidor_id, direccion, latitud, longitud, fuente_perfil, actualizado_en) "
                "VALUES (%s, %s, %s, %s, %s, 'alta_manual', clock_timestamp()) "
                "ON CONFLICT (empresa_id, competidor_id) DO UPDATE SET "
                "direccion = COALESCE(EXCLUDED.direccion, mi_competidor_perfil.direccion), "
                "latitud = COALESCE(EXCLUDED.latitud, mi_competidor_perfil.latitud), "
                "longitud = COALESCE(EXCLUDED.longitud, mi_competidor_perfil.longitud), "
                "actualizado_en = clock_timestamp()",
                (
                    empresa_id, cid, (direccion or "")[:200] or None,
                    latitud, longitud,
                ),
            )
        fuente_id = None
        if fuente_url and str(fuente_url).startswith(("https://", "http://")):
            from datetime import date as _date
            f = mi.registrar_fuente(
                actor, empresa_id, cid, fuente_url, fuente_metodo if fuente_metodo in (
                    "api_oficial", "manual", "osintgram_experimental", "web_publica",
                ) else "manual",
                "Alta libre", "Fuente registrada al dar de alta el competidor",
                uso_comercial=True, vigencia_hasta=_date.today() + timedelta(days=365),
                cuota_diaria_items=400, clave=f"alta-f-{cid}",
            )
            fuente_id = f.get("fuente_id")
        return {
            "competidor_id": cid, "nombre": nombre, "direccion": direccion,
            "latitud": latitud, "longitud": longitud, "fuente_id": fuente_id,
            "modifica_precios": False,
        }

    def guardar_idea_lanzamiento(
        self, actor: Actor, empresa_id: str, sucursal_id: str, *,
        catalogo_id: str, producto: str, categoria: str = "",
        precio_objetivo_clp: int | None = None, motivo: str = "",
    ) -> dict:
        """Guarda/aprueba una idea de lanzamiento en el ciclo comercial."""
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        from .ciclo_comercial import CicloComercial
        cc = CicloComercial(self.c)
        titulo = f"Lanzar {producto} esta temporada"
        resumen = motivo or (
            f"Oportunidad de surtido: {producto} ({categoria or 'sin categoría'}) "
            f"visto en competencia y alineado a la temporada."
        )
        accion = (
            f"Evaluar receta y precio objetivo"
            + (f" cerca de {precio_objetivo_clp} CLP" if precio_objetivo_clp else "")
            + f" para {producto}."
        )
        did, creada = cc._upsert_decision(
            empresa_id, sucursal_id=sucursal_id, tipo="ingenieria_menu",
            dedup_clave=f"lanzamiento:{sucursal_id}:{catalogo_id or producto}",
            titulo=titulo, resumen=resumen, accion=accion, prioridad=2,
            producto_id=None, competidor_id=None, impacto=None,
            base_calculo="estimado_sin_pos",
            evidencia={
                "competencia": {"catalogo_id": catalogo_id, "precio_objetivo_clp": precio_objetivo_clp},
                "costo_margen": {}, "salon": {}, "club": {},
                "origen": "prediccion_lanzamiento", "categoria": categoria,
            },
        )
        return {
            "decision_id": did, "creada": creada, "titulo": titulo,
            "modifica_precios": False,
        }

    # ------------------------------------------------------------------ CSV carta competidora
    def cargar_csv_carta(
        self, mi: InteligenciaMercado, actor: Actor, empresa_id: str, fuente_id: str, csv_texto: str,
    ) -> dict:
        """Carga rápida de carta competidora (CSV) vía recolección manual + historial observado."""
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        self.asegurar_catalogo_base(empresa_id)
        fuente = self.c.execute(
            "SELECT competidor_id, metodo, estado FROM mi_fuentes WHERE empresa_id = %s AND id = %s",
            (empresa_id, fuente_id),
        ).fetchone()
        if fuente is None:
            raise NoEncontrado("fuente no encontrada")
        competidor_id, metodo, estado = fuente
        if estado != "aprobada":
            raise TransicionInvalida("la fuente debe estar aprobada para cargar la carta")
        items = _parsear_csv_carta(csv_texto)
        if not items:
            raise TransicionInvalida("el CSV no tiene filas de producto con precio válidas")
        payload = [
            {
                "referencia_externa": it["referencia_externa"],
                "texto": it["texto"],
                "enlace": it.get("enlace"),
                "fecha_publicacion": datetime.now(ZONA).isoformat(),
            }
            for it in items
        ]
        res = mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=payload, http_status=200)
        nuevas = set(res.get("observaciones") or [])
        senales = precios = 0
        recoleccion_id = res.get("recoleccion_id")
        from .inteligencia_mercado import _sha256
        for it in items:
            texto = (it.get("texto") or "").strip()
            fila = self.c.execute(
                "SELECT id FROM mi_observaciones WHERE empresa_id = %s AND fuente_id = %s AND contenido_sha256 = %s",
                (empresa_id, fuente_id, _sha256(texto)),
            ).fetchone()
            if fila is None:
                continue
            oid = fila[0]
            sen = None
            if oid in nuevas:
                try:
                    sen = mi.registrar_senal(actor, empresa_id, oid, extractor_cafeteria.a_senal(it))
                    senales += 1
                except TransicionInvalida:
                    sen = None
            if it.get("precio_clp") and recoleccion_id:
                try:
                    self.registrar_precio_observado(
                        empresa_id, competidor_id=competidor_id, fuente_id=fuente_id,
                        recoleccion_id=recoleccion_id, observacion_id=oid,
                        senal_id=(sen or {}).get("senal_id"),
                        producto_nombre=it["producto_canonico"], precio_clp=it["precio_clp"],
                        tipo_precio=it["tipo_precio"], confianza=it["confianza"],
                        nombre_original=it.get("nombre_original"), variante_tamano=it.get("variante_tamano"),
                        categoria=it.get("categoria") or "", enlace=it.get("enlace"),
                    )
                    precios += 1
                except Exception:  # noqa: BLE001 — historial no debe tumbar la carga CSV
                    _log.warning("no se pudo guardar el historial CSV de %s", it.get("producto_canonico"), exc_info=True)
        return {
            **res, "filas_csv": len(items), "senales_creadas": senales,
            "precios_observados": precios, "metodo_fuente": metodo,
            "modifica_precios": False,
        }


_SINONIMOS_CANONICOS: dict[str, list[str]] = {
    "Capuccino": ["Cappuccino", "Capuchino", "Capucino"],
    "Latte": ["Café con leche", "Cafe con leche"],
    "Mocaccino": ["Mocha", "Moka", "Mocaccino"],
    "Sándwich": ["Sandwich", "Sánguche", "Sanguche"],
    "Té / infusión": ["Té", "Te", "Infusión", "Infusion"],
    "Chocolate caliente": ["Chocolate", "Chocolate con leche"],
    "Jugo / limonada": ["Jugo", "Limonada", "Smoothie"],
    "Empanada / salado": ["Empanada", "Quiche"],
    "Desayuno / combo": ["Desayuno", "Once", "Brunch", "Combo"],
    "Café helado": ["Cafe helado", "Iced coffee", "Frappé", "Frappe"],
}


def _sinonimos_de(nombre: str) -> list[str]:
    return list(_SINONIMOS_CANONICOS.get(nombre, []))


@functools.lru_cache(maxsize=65536)
def _alias_planos(plano: str) -> frozenset[str]:
    """Nombre plano + canónico del extractor + sinónimos ortográficos conocidos."""
    out = {plano}
    canon, _ = extractor_cafeteria._producto(plano)
    if canon:
        out.add(_plano(canon))
        out.update(_plano(s) for s in _sinonimos_de(canon))
    for canon_nom, alts in _SINONIMOS_CANONICOS.items():
        claves = {_plano(canon_nom), *(_plano(a) for a in alts)}
        if plano in claves:
            out |= claves
    return frozenset(out)


def _parsear_csv_carta(texto: str) -> list[dict]:
    """CSV con cabeceras flexibles: producto, precio, tamaño, tipo, categoría, enlace."""
    if not (texto or "").strip():
        return []
    sample = texto[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(texto), dialect=dialect)
    if not reader.fieldnames:
        return []

    def col(*nombres: str) -> str | None:
        bajos = { (f or "").strip().casefold(): f for f in reader.fieldnames }
        for n in nombres:
            if n.casefold() in bajos:
                return bajos[n.casefold()]
        return None

    c_prod = col("producto", "nombre", "item", "producto_nombre")
    c_precio = col("precio", "precio_clp", "valor")
    c_tam = col("tamaño", "tamano", "variante", "variante_tamano", "size")
    c_tipo = col("tipo", "tipo_precio")
    c_cat = col("categoria", "categoría")
    c_enlace = col("enlace", "url", "fuente")
    if not c_prod or not c_precio:
        raise TransicionInvalida("el CSV debe tener columnas producto y precio")
    items = []
    for i, fila in enumerate(reader, start=1):
        nombre = (fila.get(c_prod) or "").strip()
        bruto = (fila.get(c_precio) or "").strip()
        precio = extractor_cafeteria.precio_clp(bruto) if not bruto.replace(".", "").replace(",", "").isdigit() else None
        if precio is None:
            limpio = re.sub(r"[^\d]", "", bruto.replace(".", "").replace(",", ""))
            if limpio.isdigit() and extractor_cafeteria.PRECIO_MIN <= int(limpio) <= extractor_cafeteria.PRECIO_MAX:
                precio = int(limpio)
        if not nombre or precio is None:
            continue
        plano = extractor_cafeteria._plano(nombre)
        canon, categoria = extractor_cafeteria._producto(plano)
        tam = (fila.get(c_tam) or "").strip() or extractor_cafeteria._tamano(plano)
        if tam:
            tam_n = tam.casefold()
            if tam_n in ("chico", "mediano", "grande", "doble") or re.match(r"\d{2,3}\s?(ml|cc|oz)", tam_n):
                pass
            else:
                tam = extractor_cafeteria._tamano(extractor_cafeteria._plano(tam)) or tam[:40]
        tipo = ((fila.get(c_tipo) or "").strip().casefold() or extractor_cafeteria._tipo(plano))
        if tipo not in ("regular", "promocional", "combo"):
            tipo = "regular"
        cat = (fila.get(c_cat) or "").strip() or categoria or "Sin categoría"
        enlace = (fila.get(c_enlace) or "").strip() or None
        it = {
            "producto_canonico": canon or nombre[:80],
            "producto_nombre": (canon if canon and tipo == "regular" else nombre)[:80],
            "nombre_original": nombre[:120],
            "categoria": cat[:80],
            "variante_tamano": tam,
            "precio_clp": precio,
            "tipo_precio": tipo,
            "vigencia_texto": None,
            "confianza": 0.85 if canon else 0.55,
            "fuente": "csv",
            "en_rubro": canon is not None,
            "enlace": enlace,
            "referencia_externa": f"csv-{i}",
        }
        it["texto"] = extractor_cafeteria.texto_observacion(it)
        items.append(it)
    return items
