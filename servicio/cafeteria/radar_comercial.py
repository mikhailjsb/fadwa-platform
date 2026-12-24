"""Radar Comercial Fadwa — Fase 1: cruce de mercado con carta, costos de receta y ventas POS.

Solo lectura analítica y gobernanza de emparejamientos. Las recomendaciones nunca cambian precios
ni la carta. Textos de interfaz sin códigos internos.
"""
from __future__ import annotations

import csv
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
from .inteligencia_mercado import InteligenciaMercado
from .operacion import Nucleo, TransicionInvalida, _id
from .vistas_mercado import _clave, _pct

ZONA = ZoneInfo("America/Santiago")
_log = logging.getLogger(__name__)
DIAS_VENTAS = 30
DIAS_PROMO = 14
MUESTRA_MINIMA = 1


def _plano(texto: str) -> str:
    return _clave(texto)


def _coincide_clave(clave_p: str, clave_c: str) -> bool:
    """Coincidencia exacta o por palabra completa: «te» no debe caer dentro de «latte»."""
    if not clave_p or not clave_c:
        return False
    if clave_p == clave_c:
        return True
    return bool(
        re.search(rf"(?:^|\s){re.escape(clave_c)}(?:\s|$)", clave_p)
        or re.search(rf"(?:^|\s){re.escape(clave_p)}(?:\s|$)", clave_c)
    )


def _entero(valor: Decimal | float | int | None) -> int | None:
    if valor is None:
        return None
    return int(Decimal(valor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _mediana(valores: list[int]) -> int | None:
    if not valores:
        return None
    return int(round(statistics.median(valores)))


class RadarComercial(Nucleo):
    """Motor del radar: catálogo, emparejamientos, KPIs y series temporales."""

    # ------------------------------------------------------------------ catálogo / semilla
    def asegurar_catalogo_base(self, empresa_id: str) -> int:
        """Siembra el catálogo canónico del extractor si la empresa aún no tiene ítems."""
        n = self.c.execute(
            "SELECT count(*) FROM mi_catalogo_canonico WHERE empresa_id = %s", (empresa_id,)
        ).fetchone()[0]
        if n:
            return int(n)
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

    def _carta_y_ventas(self, empresa_id: str, sucursal_id: str, dias: int = DIAS_VENTAS) -> list[dict]:
        """Productos de la carta con precio, costo de receta y unidades vendidas en el POS."""
        desde = datetime.now(ZONA) - timedelta(days=dias)
        filas = self.c.execute(
            "SELECT p.id, p.nombre, cs.version, v.precio_clp, "
            "COALESCE((SELECT sum(l.cantidad) FROM lineas_cuenta l "
            " JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
            " WHERE l.empresa_id = p.empresa_id AND l.producto_id = p.id "
            " AND cu.sucursal_id = %s AND cu.estado = 'liquidada' AND cu.modalidad <> 'credito' "
            " AND COALESCE(cu.liquidada_en, l.creado_en) >= %s), 0) AS unidades "
            "FROM carta_sucursal cs "
            "JOIN productos_venta p ON p.empresa_id = cs.empresa_id AND p.id = cs.producto_id "
            "JOIN producto_versiones v ON v.empresa_id = cs.empresa_id AND v.producto_id = cs.producto_id "
            " AND v.version = cs.version "
            "WHERE cs.empresa_id = %s AND cs.sucursal_id = %s AND cs.disponible",
            (sucursal_id, desde, empresa_id, sucursal_id),
        ).fetchall()
        salida = []
        tasa_iva = iva.tasa(self.c)
        for pid, nombre, version, precio, unidades in filas:
            costo = self._costo_producto(empresa_id, pid, version)
            vars_ = []
            for vid, vnombre, vprecio in self.c.execute(
                    "SELECT id, name, precio_clp FROM producto_variantes "
                    "WHERE empresa_id = %s AND producto_id = %s AND activo ORDER BY orden, id",
                    (empresa_id, pid)).fetchall():
                vcosto = self._costo_variante(empresa_id, pid, version, vid)
                vneto = iva.neto_desde_precio(int(vprecio), tasa_iva) if vprecio else 0
                vunidades = self.c.execute(
                    "SELECT COALESCE(sum(l.cantidad), 0) FROM lineas_cuenta l "
                    "JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
                    "WHERE l.empresa_id = %s AND l.producto_id = %s AND l.variante_id = %s "
                    "AND cu.sucursal_id = %s AND cu.estado = 'liquidada' AND cu.modalidad <> 'credito' "
                    "AND COALESCE(cu.liquidada_en, l.creado_en) >= %s", (empresa_id, pid, vid, sucursal_id, desde)).fetchone()[0]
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
            clave = r[2] or f"nom:{_plano(r[3])}"
            por.setdefault(clave, []).append({
                "precio_id": r[0], "competidor_id": r[1], "catalogo_id": r[2],
                "producto_nombre": r[3], "variante_tamano": r[4], "precio_clp": r[5],
                "confianza": float(r[6]), "enlace": r[7],
                "observado_en": r[8].isoformat() if r[8] else None, "categoria": r[9],
            })
        return por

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
        for p in carta:
            cid, meta = por_producto.get(p["producto_id"], (None, None))
            if cid is None:
                # heurística: match por nombre normalizado
                for c_id, info in cats.items():
                    if _plano(info["nombre"]) == p["clave"]:
                        cid = c_id
                        break
            precios = mercado.get(cid or f"nom:{p['clave']}", [])
            valores = [x["precio_clp"] for x in precios]
            mediana = _mediana(valores)
            diff = _pct(p["precio_clp"], mediana) if mediana else None  # + = Fadwa más cara que la mediana
            # _pct(nuevo, anterior) = (nuevo-anterior)/anterior; aquí queremos Fadwa vs mercado
            if mediana:
                diff = round((p["precio_clp"] - mediana) * 100 / mediana, 1)
            cat_nombre = cats.get(cid, {}).get("categoria") if cid else None
            filas.append({
                "producto_id": p["producto_id"], "producto": p["nombre"],
                "categoria": cat_nombre or "Sin categoría",
                "catalogo_id": cid, "precio_fadwa_clp": p["precio_clp"],
                "mediana_mercado_clp": mediana, "muestra": len(valores),
                "diferencia_vs_mercado_pct": diff,
                "unidades_vendidas": p["unidades_vendidas"],
                "competidores": [
                    {"competidor_id": x["competidor_id"], "precio_clp": x["precio_clp"],
                     "variante": x["variante_tamano"], "confianza": x["confianza"]}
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
        # cambios de precio relevantes (≥10 %)
        cambios = []
        series = self.c.execute(
            "SELECT competidor_id, producto_nombre, variante_tamano, array_agg(precio_clp ORDER BY observado_en DESC), "
            "array_agg(observado_en ORDER BY observado_en DESC), array_agg(enlace ORDER BY observado_en DESC) "
            "FROM mi_precios_observados WHERE empresa_id = %s AND tipo_precio = 'regular' "
            "AND observado_en >= %s GROUP BY competidor_id, producto_nombre, variante_tamano",
            (empresa_id, desde),
        ).fetchall()
        nombres = {
            r[0]: r[1] for r in self.c.execute(
                "SELECT id, nombre FROM mi_competidores WHERE empresa_id = %s", (empresa_id,)
            ).fetchall()
        }
        for cid, prod, var, precios, fechas, enlaces in series:
            if len(precios) < 2:
                continue
            nuevo, previo = int(precios[0]), int(precios[1])
            v = _pct(nuevo, previo)
            if abs(v) >= 10:
                cambios.append({
                    "tipo": "cambio_precio", "competidor_id": cid, "competidor": nombres.get(cid, cid),
                    "producto": prod, "variante": var, "precio_anterior_clp": previo,
                    "precio_nuevo_clp": nuevo, "variacion_pct": v,
                    "fecha": fechas[0].date().isoformat() if fechas else None,
                    "enlace": enlaces[0] if enlaces else None,
                })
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
        }

    def surtido(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self.asegurar_catalogo_base(empresa_id)
        emp = self._emparejamientos_confirmados(empresa_id)
        carta = self._carta_y_ventas(empresa_id, sucursal_id)
        claves_carta = {_plano(p["nombre"]) for p in carta}
        for meta in emp.values():
            claves_carta.add(_plano(meta["producto_nombre"]))
        mercado = self._ultimos_precios_mercado(empresa_id)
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
            ausentes.append({
                "catalogo_id": cid, "producto": info["nombre"], "categoria": info["categoria"],
                "competidores_con_producto": len({p["competidor_id"] for p in precios}),
                "mediana_mercado_clp": _mediana([p["precio_clp"] for p in precios]),
                "muestra": len(precios),
            })
        ausentes.sort(key=lambda a: (-a["competidores_con_producto"], a["producto"].casefold()))
        return {"filas": ausentes, "modifica_precios": False,
                "nota": "Productos canónicos vistos en competidores y ausentes en la carta de Fadwa."}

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
        nombres_prod = {pid: nom for pid, nom in productos}
        pares = [(pid, None, nom) for pid, nom in productos] + [
            (pid, vid, f"{nombres_prod.get(pid, '')} {nom}") for pid, vid, nom in variantes
        ]
        for cid, claves in alias.items():
            for pid, vid, etiqueta in pares:
                clave_p = _plano(etiqueta)
                if not clave_p:
                    continue
                if any(_coincide_clave(clave_p, c) for c in claves if c):
                    llave = (cid, pid, vid or "")
                    if llave in ya:
                        continue
                    conf = Decimal("0.95") if any(clave_p == c for c in claves) else Decimal("0.75")
                    self.c.execute(
                        "INSERT INTO mi_emparejamientos "
                        "(empresa_id, id, catalogo_id, producto_id, variante_id, estado, confianza, origen) "
                        "VALUES (%s, %s, %s, %s, %s, 'sugerido', %s, 'automatico')",
                        (empresa_id, _id("EMP"), cid, pid, vid, conf),
                    )
                    ya.add(llave)
                    creados += 1
        return creados

    def confirmar_emparejamiento(
        self, actor: Actor, empresa_id: str, emparejamiento_id: str, *, aprobar: bool = True, motivo: str = "",
    ) -> dict:
        actor.exigir("aprobar_fuente_mercado", empresa_id, None)
        nuevo = "confirmado" if aprobar else "rechazado"
        with self.c.transaction():
            fila = self.c.execute(
                "UPDATE mi_emparejamientos SET estado = %s, confirmado_por = %s, motivo = %s, "
                "actualizado_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s RETURNING id, catalogo_id, producto_id",
                (nuevo, actor.usuario_id, (motivo or "")[:300], empresa_id, emparejamiento_id),
            ).fetchone()
            if fila is None:
                raise NoEncontrado("emparejamiento no encontrado")
        return {
            "emparejamiento_id": fila[0], "estado": nuevo,
            "catalogo_id": fila[1], "producto_id": fila[2],
            "confirmado_por": actor.usuario_id,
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


def _sinonimos_de(nombre: str) -> list[str]:
    extra = {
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
    return extra.get(nombre, [])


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
