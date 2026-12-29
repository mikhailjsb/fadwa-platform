"""Inteligencia de stock, recetas (preparados) y mejor proveedor para el panel comercial.

Cruza carta/recomendaciones con kardex real, BOM (`receta_lineas` / `receta_variante_lineas`)
e historial de `precios_compra` + cotizaciones + proveedores. Solo lectura analítica salvo
«Preparar orden de compra», que crea un borrador vía Abastecimiento (nunca emite sola).

Estados de stock de insumo: `sin_conteo` | `agotado` | `bajo_minimo` | `ok`.
Productos sin receta se evalúan por insumo homónimo (`origen_evaluacion: producto_directo`).

Textos de interfaz sin códigos internos.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from ..core.permisos import Actor, Denegado, NoEncontrado
from .abastecimiento import Abastecimiento
from .descubrimiento_mercado import normalizar_texto
from .operacion import Nucleo, TransicionInvalida

ZONA = ZoneInfo("America/Santiago")
DIAS_COBERTURA_DEFAULT = 14
DIAS_VENTAS_VELOCIDAD = 14
DIAS_META_DEFAULT = 7
DIAS_COBERTURA_MAX = 30
UMBRAL_STOCK_BAJO_DIAS = 7
UMBRAL_CRITICO_DIAS = 2
UMBRAL_REPONER_DIAS = 5
PISO_MINIMO_BASE_U = 2  # cold start: 1–2 envases, nunca horizonte×porciones
# Tope acumulado de borradores creados desde el radar (empresa/sucursal/día, TZ Santiago).
MAX_BORRADORES_RADAR_DIA = 25


def _q(valor: Decimal, places: str = "0.01") -> Decimal:
    return valor.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _entero_clp(valor: Decimal | int | float | None) -> int | None:
    if valor is None:
        return None
    return int(Decimal(valor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _dec(valor) -> Decimal:
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor or 0))


def _fmt_clp(valor) -> str:
    n = int(Decimal(str(valor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return f"{n:,}".replace(",", ".")


def exigir_lectura_abastecimiento(actor, empresa_id: str, sucursal_id: str | None) -> None:
    """La lista de compra la leen quienes compran y reponen (compras, bodega, producción) además de quienes ven la
    inteligencia de mercado. `ver_abastecimiento` NO da acceso al resto del radar (precios de la competencia, etc.)."""
    try:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
    except Denegado:
        actor.exigir("ver_abastecimiento", empresa_id, sucursal_id)


class InteligenciaAbastecimiento(Nucleo):
    """Stock + explosión de receta + ranking de proveedores para Inteligencia Comercial."""

    def _verificar_sucursal(self, empresa_id: str, sucursal_id: str) -> None:
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

    # ------------------------------------------------------------------ stock / historial
    def stock_por_insumo(self, empresa_id: str, sucursal_id: str) -> dict[str, Decimal]:
        """Saldo físico reconocido por kardex (bodega + cocina)."""
        return {
            ins: Decimal(saldo)
            for ins, saldo in self.c.execute(
                "SELECT insumo_id, COALESCE(sum(cantidad), 0) FROM movimientos_kardex "
                "WHERE empresa_id = %s AND sucursal_id = %s GROUP BY insumo_id",
                (empresa_id, sucursal_id),
            ).fetchall()
        }

    def _conteo_movimientos(self, empresa_id: str, sucursal_id: str) -> dict[str, int]:
        return {
            iid: int(n)
            for iid, n in self.c.execute(
                "SELECT insumo_id, count(*) FROM movimientos_kardex "
                "WHERE empresa_id = %s AND sucursal_id = %s GROUP BY insumo_id",
                (empresa_id, sucursal_id),
            ).fetchall()
        }

    def _conteo_fisicos(self, empresa_id: str, sucursal_id: str) -> dict[str, int]:
        return {
            iid: int(n)
            for iid, n in self.c.execute(
                "SELECT insumo_id, count(*) FROM conteos_inventario "
                "WHERE empresa_id = %s AND sucursal_id = %s GROUP BY insumo_id",
                (empresa_id, sucursal_id),
            ).fetchall()
        }

    def _minimos_reposicion(self, empresa_id: str, sucursal_id: str) -> dict[str, Decimal]:
        return {
            iid: Decimal(mn)
            for iid, mn in self.c.execute(
                "SELECT insumo_id, minimo FROM cafeteria_reposicion "
                "WHERE empresa_id = %s AND sucursal_id = %s",
                (empresa_id, sucursal_id),
            ).fetchall()
        }

    def estado_stock_insumo(
        self,
        empresa_id: str,
        sucursal_id: str,
        insumo_id: str,
        *,
        saldo: Decimal | None = None,
        n_mov: int | None = None,
        n_conteo: int | None = None,
        minimo: Decimal | None = None,
        cobertura_dias: float | None = None,
        stock: dict[str, Decimal] | None = None,
        movimientos: dict[str, int] | None = None,
        conteos: dict[str, int] | None = None,
        minimos: dict[str, Decimal] | None = None,
    ) -> str:
        """`sin_conteo` | `agotado` | `bajo_minimo` | `ok`."""
        if stock is None and saldo is None:
            stock = self.stock_por_insumo(empresa_id, sucursal_id)
        if movimientos is None and n_mov is None:
            movimientos = self._conteo_movimientos(empresa_id, sucursal_id)
        if conteos is None and n_conteo is None:
            conteos = self._conteo_fisicos(empresa_id, sucursal_id)
        if minimos is None and minimo is None:
            minimos = self._minimos_reposicion(empresa_id, sucursal_id)

        saldo = _dec(saldo if saldo is not None else (stock or {}).get(insumo_id, 0))
        n_mov = int(n_mov if n_mov is not None else (movimientos or {}).get(insumo_id, 0))
        n_conteo = int(n_conteo if n_conteo is not None else (conteos or {}).get(insumo_id, 0))
        minimo = minimo if minimo is not None else (minimos or {}).get(insumo_id)

        if n_mov == 0 and n_conteo == 0:
            return "sin_conteo"
        if saldo <= 0:
            return "agotado"
        if minimo is not None and saldo <= minimo:
            return "bajo_minimo"
        if cobertura_dias is not None and cobertura_dias < UMBRAL_STOCK_BAJO_DIAS:
            return "bajo_minimo"
        return "ok"

    # Recetas y nombres de insumos se cargan UNA vez por instancia (que vive lo que dura la petición): antes se pedían
    # producto por producto (150 productos = 300 consultas extra en la matriz, la temporada y la predicción).
    def _todos_los_insumos(self, empresa_id: str, exigir: set[str] | None = None) -> dict[str, dict]:
        cache = self.__dict__.setdefault("_c_insumos", {})
        if empresa_id in cache and exigir and not exigir <= cache[empresa_id].keys():
            del cache[empresa_id]   # apareció un insumo después de la primera lectura (instancia reutilizada): recarga una vez
        if empresa_id not in cache:
            cache[empresa_id] = {i: {"insumo_id": i, "nombre": n, "unidad": u, "costo_referencia_clp": ref}
                                 for i, n, u, ref in self.c.execute(
                "SELECT id, nombre, unidad, costo_referencia_clp FROM insumos WHERE empresa_id = %s", (empresa_id,)).fetchall()}
        return cache[empresa_id]

    def _nombres_insumos(self, empresa_id: str, ids: set[str]) -> dict[str, dict]:
        if not ids:
            return {}
        todos = self._todos_los_insumos(empresa_id, ids)
        return {i: {k: v for k, v in todos[i].items() if k != "costo_referencia_clp"} for i in ids if i in todos}

    def _insumo_homonimo(
        self, empresa_id: str, nombre_producto: str | None, producto_id: str | None = None,
    ) -> dict | None:
        """Busca insumo con nombre normalizado igual al del producto (Para Llevar / envasados)."""
        candidatos: list[tuple[str, str, str]] = []
        if nombre_producto:
            nq = normalizar_texto(nombre_producto)
            if nq:
                for iid, nom, uni in self.c.execute(
                    "SELECT id, nombre, unidad FROM insumos "
                    "WHERE empresa_id = %s AND COALESCE(activo, true)",
                    (empresa_id,),
                ).fetchall():
                    if normalizar_texto(nom) == nq:
                        return {"insumo_id": iid, "nombre": nom, "unidad": uni}
                    candidatos.append((iid, nom, uni))
                # Contiene mutuo (p. ej. producto más largo)
                for iid, nom, uni in candidatos:
                    nn = normalizar_texto(nom)
                    if nn and (nn in nq or nq in nn) and abs(len(nn) - len(nq)) <= 8:
                        return {"insumo_id": iid, "nombre": nom, "unidad": uni}
        if producto_id:
            fila = self.c.execute(
                "SELECT id, nombre, unidad FROM insumos "
                "WHERE empresa_id = %s AND id = %s AND COALESCE(activo, true)",
                (empresa_id, producto_id),
            ).fetchone()
            if fila:
                return {"insumo_id": fila[0], "nombre": fila[1], "unidad": fila[2]}
        return None

    def _receta_base(self, empresa_id: str, producto_id: str, version: int) -> list[tuple[str, Decimal]]:
        cache = self.__dict__.setdefault("_c_recetas", {})
        if empresa_id not in cache:
            por: dict[tuple, list] = {}
            for pid, ver, ins, cant in self.c.execute(
                    "SELECT producto_id, version, insumo_id, cantidad FROM receta_lineas WHERE empresa_id = %s", (empresa_id,)).fetchall():
                por.setdefault((pid, ver), []).append((ins, Decimal(cant)))
            cache[empresa_id] = por
        return list(cache[empresa_id].get((producto_id, version), ()))

    def _receta_variante(
        self, empresa_id: str, producto_id: str, variante_id: str,
    ) -> list[tuple[str, Decimal]]:
        cache = self.__dict__.setdefault("_c_recetas_var", {})
        if empresa_id not in cache:
            por: dict[tuple, list] = {}
            for pid, vid, ins, cant in self.c.execute(
                    "SELECT r.producto_id, r.variante_id, r.insumo_id, r.cantidad FROM receta_variante_lineas r "
                    "WHERE r.empresa_id = %s AND r.rev = (SELECT max(x.rev) FROM receta_variante_lineas x "
                    "WHERE x.empresa_id = r.empresa_id AND x.producto_id = r.producto_id AND x.variante_id = r.variante_id)",
                    (empresa_id,)).fetchall():
                por.setdefault((pid, vid), []).append((ins, Decimal(cant)))
            cache[empresa_id] = por
        return list(cache[empresa_id].get((producto_id, variante_id), ()))

    def _receta_efectiva(
        self, empresa_id: str, producto_id: str, version: int, variante_id: str | None = None,
    ) -> list[tuple[str, Decimal]]:
        if variante_id:
            propia = self._receta_variante(empresa_id, producto_id, variante_id)
            if propia:
                return propia
        return self._receta_base(empresa_id, producto_id, version)

    def _porciones_y_cuellos(
        self, receta: list[tuple[str, Decimal]], stock: dict[str, Decimal],
    ) -> tuple[int | None, list[dict], str]:
        """Devuelve (porciones_disponibles, insumos_detalle, estado_base legado)."""
        if not receta:
            return None, [], "sin_dato"
        detalles = []
        porciones: list[int] = []
        for insumo_id, cant in receta:
            if cant <= 0:
                continue
            saldo = stock.get(insumo_id, Decimal(0))
            p = int((saldo / cant).to_integral_value(rounding=ROUND_DOWN))
            porciones.append(max(0, p))
            detalles.append({
                "insumo_id": insumo_id,
                "cantidad_por_porcion": cant,
                "stock_actual": saldo,
                "porciones_con_este": max(0, p),
            })
        if not detalles:
            return None, [], "sin_dato"
        disponible = min(porciones) if porciones else 0
        minimo = min(d["porciones_con_este"] for d in detalles)
        for d in detalles:
            d["es_cuello"] = d["porciones_con_este"] == minimo
        if disponible <= 0:
            estado = "sin_stock"
        else:
            estado = "ok"
        return disponible, detalles, estado

    def evaluar_producto(
        self,
        empresa_id: str,
        sucursal_id: str,
        *,
        producto_id: str,
        version: int,
        nombre: str | None = None,
        unidades_30d: int | None = None,
        demanda_proyectada_30d: int | None = None,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
        stock: dict[str, Decimal] | None = None,
        variante_id: str | None = None,
        movimientos: dict[str, int] | None = None,
        conteos: dict[str, int] | None = None,
        minimos: dict[str, Decimal] | None = None,
    ) -> dict:
        """Estado de stock para un producto de carta (directo, preparado o sin receta → homónimo)."""
        dias = max(1, min(int(dias_cobertura or DIAS_COBERTURA_DEFAULT), DIAS_COBERTURA_MAX))
        stock = stock if stock is not None else self.stock_por_insumo(empresa_id, sucursal_id)
        movimientos = movimientos if movimientos is not None else self._conteo_movimientos(empresa_id, sucursal_id)
        conteos = conteos if conteos is not None else self._conteo_fisicos(empresa_id, sucursal_id)
        minimos = minimos if minimos is not None else self._minimos_reposicion(empresa_id, sucursal_id)

        receta = self._receta_efectiva(empresa_id, producto_id, version, variante_id)
        origen_evaluacion = "receta"
        tipo = "sin_receta"
        if not receta:
            hom = self._insumo_homonimo(empresa_id, nombre, producto_id)
            if hom:
                receta = [(hom["insumo_id"], Decimal(1))]
                origen_evaluacion = "producto_directo"
                tipo = "directo"
        elif len(receta) == 1:
            tipo = "directo"
        elif len(receta) >= 2:
            tipo = "preparado"

        meta = self._nombres_insumos(empresa_id, {i for i, _ in receta})
        porciones, detalles_raw, estado_base = self._porciones_y_cuellos(receta, stock)

        # Estados limpios por insumo cuello / agregado del producto
        estados_insumo = []
        for d in detalles_raw:
            est = self.estado_stock_insumo(
                empresa_id, sucursal_id, d["insumo_id"],
                saldo=d["stock_actual"],
                n_mov=movimientos.get(d["insumo_id"], 0),
                n_conteo=conteos.get(d["insumo_id"], 0),
                minimo=minimos.get(d["insumo_id"]),
                stock=stock, movimientos=movimientos, conteos=conteos, minimos=minimos,
            )
            d["estado_stock"] = est
            estados_insumo.append(est)

        # Ventana de velocidad real: unidades_30d se interpreta como total del
        # periodo informado; si viene de _carta_con_ventas es ya 14d.
        dias_ventana = int(
            getattr(self, "_dias_ventana_ventas", None)
            or (14 if unidades_30d is not None else 30)
        )
        demanda_ref = demanda_proyectada_30d if demanda_proyectada_30d is not None else unidades_30d
        demanda_diaria = None
        ventas_diarias_14d = None
        if demanda_ref is not None and demanda_ref > 0:
            demanda_diaria = Decimal(demanda_ref) / Decimal(max(1, dias_ventana))
            ventas_diarias_14d = float(_q(demanda_diaria, "0.01"))

        dias_meta = max(1, min(int(dias or DIAS_META_DEFAULT), DIAS_COBERTURA_MAX))

        cobertura_dias = None
        if porciones is not None and demanda_diaria and demanda_diaria > 0:
            cobertura_dias = float(_q(Decimal(porciones) / demanda_diaria, "0.1"))

        # Estado de producto (prioridad: cuello sin_conteo > agotado > bajo_minimo > ok)
        if not detalles_raw:
            estado = "sin_dato"
        elif any(d["es_cuello"] and d["estado_stock"] == "sin_conteo" for d in detalles_raw):
            estado = "sin_conteo"
        elif any(d["es_cuello"] and d["estado_stock"] == "agotado" for d in detalles_raw) or (
            estado_base == "sin_stock" and any(e == "agotado" for e in estados_insumo)
        ):
            estado = "agotado"
        elif estado_base == "sin_stock" and any(e == "sin_conteo" for e in estados_insumo):
            estado = "sin_conteo"
        elif estado_base == "sin_stock":
            estado = "agotado"
        elif estado_base == "ok" and cobertura_dias is not None and cobertura_dias < UMBRAL_STOCK_BAJO_DIAS:
            estado = "bajo_minimo"
        elif any(e == "bajo_minimo" for e in estados_insumo):
            estado = "bajo_minimo"
        elif estado_base == "ok":
            estado = "ok"
        else:
            estado = "sin_dato"

        # Alias legado para badges existentes
        estado_legado = {
            "sin_conteo": "sin_stock",
            "agotado": "sin_stock",
            "bajo_minimo": "stock_bajo",
            "ok": "ok",
            "sin_dato": "sin_dato",
        }.get(estado, estado)

        insumos = []
        cuellos = []
        faltantes = []
        comprar_para_demanda: list[dict] = []
        porciones_objetivo = None
        base_demanda = "ventas_reales_14d"
        if demanda_diaria and demanda_diaria > 0:
            porciones_objetivo = int(
                (demanda_diaria * Decimal(dias_meta)).to_integral_value(rounding=ROUND_CEILING)
            )
        elif estado in ("agotado", "bajo_minimo", "sin_conteo", "sin_stock", "stock_bajo"):
            # Cold start: 1–2 envases / porciones, nunca horizonte×BOM inflado.
            porciones_objetivo = PISO_MINIMO_BASE_U
            base_demanda = "minimo_base"

        for d in detalles_raw:
            info = meta.get(d["insumo_id"]) or {
                "insumo_id": d["insumo_id"], "nombre": d["insumo_id"], "unidad": "u",
            }
            # Recalcular bajo_minimo con cobertura si aplica
            est_i = d["estado_stock"]
            if est_i == "ok" and cobertura_dias is not None and cobertura_dias < UMBRAL_STOCK_BAJO_DIAS and d["es_cuello"]:
                est_i = "bajo_minimo"
            consumo_diario_real = None
            if demanda_diaria and demanda_diaria > 0:
                consumo_diario_real = float(_q(demanda_diaria * d["cantidad_por_porcion"], "0.01"))
            fila = {
                **info,
                "cantidad_por_porcion": float(d["cantidad_por_porcion"]),
                "stock_actual": float(d["stock_actual"]),
                "porciones_con_este": d["porciones_con_este"],
                "es_cuello": bool(d["es_cuello"]),
                "estado_stock": est_i,
                "consumo_diario_real": consumo_diario_real,
            }
            insumos.append(fila)
            if d["porciones_con_este"] <= 0 or est_i in ("sin_conteo", "agotado"):
                faltantes.append(info["nombre"])
            if d["es_cuello"] and (
                estado in ("agotado", "bajo_minimo", "sin_conteo") or d["porciones_con_este"] == 0
            ):
                cuellos.append(info["nombre"])

            if porciones_objetivo is not None:
                if base_demanda == "ventas_reales_14d" and demanda_diaria and demanda_diaria > 0:
                    necesario = demanda_diaria * Decimal(dias_meta) * d["cantidad_por_porcion"]
                    falta = necesario - d["stock_actual"]
                elif base_demanda == "minimo_base":
                    minimo_ins = minimos.get(d["insumo_id"])
                    if minimo_ins is not None:
                        falta = minimo_ins - d["stock_actual"]
                        necesario = minimo_ins
                    else:
                        # 1–2 envases del BOM (nunca 14×ni 56 u)
                        pack = d["cantidad_por_porcion"] * Decimal(PISO_MINIMO_BASE_U)
                        necesario = pack
                        falta = pack - d["stock_actual"]
                else:
                    necesario = Decimal(porciones_objetivo) * d["cantidad_por_porcion"]
                    falta = necesario - d["stock_actual"]
                if falta > 0 or est_i == "sin_conteo":
                    falta_eff = falta if falta > 0 else (
                        d["cantidad_por_porcion"] * Decimal(PISO_MINIMO_BASE_U)
                        if base_demanda == "minimo_base"
                        else necesario
                    )
                    if falta_eff < 0:
                        falta_eff = Decimal(0)
                    comprar_para_demanda.append({
                        "insumo_id": info["insumo_id"],
                        "nombre": info["nombre"],
                        "unidad": info["unidad"],
                        "cantidad_sugerida": float(
                            falta_eff.to_integral_value(rounding=ROUND_CEILING)
                            if info["unidad"] in ("u", "porcion")
                            else _q(falta_eff, "0.01")
                        ),
                        "stock_actual": float(d["stock_actual"]),
                        "necesario_para_demanda": float(_q(necesario, "0.01")),
                        "base_calculo": base_demanda,
                        "origen_calculo": base_demanda,
                        "estado_stock": est_i,
                        "consumo_diario_real": consumo_diario_real,
                        "ventas_diarias_14d": ventas_diarias_14d,
                    })

        etiqueta = self._etiqueta_stock(
            estado=estado, tipo=tipo, porciones=porciones,
            faltantes=faltantes, cuellos=cuellos, cobertura_dias=cobertura_dias,
            origen_evaluacion=origen_evaluacion,
        )
        return {
            "producto_id": producto_id,
            "producto": nombre,
            "tipo": tipo,
            "origen_evaluacion": origen_evaluacion,
            "estado": estado,
            "estado_legado": estado_legado,
            "porciones_disponibles": porciones,
            "cobertura_dias": cobertura_dias,
            "demanda_diaria": float(_q(demanda_diaria, "0.01")) if demanda_diaria else None,
            "ventas_diarias_14d": ventas_diarias_14d,
            "dias_cobertura_objetivo": dias_meta,
            "porciones_objetivo": porciones_objetivo,
            "insumos": insumos,
            "insumos_faltantes": faltantes,
            "cuellos_botella": cuellos,
            "compra_sugerida": comprar_para_demanda,
            "base_demanda": base_demanda if porciones_objetivo is not None else None,
            "origen_calculo": base_demanda if porciones_objetivo is not None else None,
            "etiqueta": etiqueta,
            "tiene_alerta": estado in ("agotado", "bajo_minimo", "sin_conteo", "sin_stock", "stock_bajo"),
        }

    @staticmethod
    def _etiqueta_stock(
        *, estado: str, tipo: str, porciones: int | None,
        faltantes: list[str], cuellos: list[str], cobertura_dias: float | None,
        origen_evaluacion: str = "receta",
    ) -> str:
        if estado == "sin_dato" or (tipo == "sin_receta" and origen_evaluacion != "producto_directo"):
            return "Sin receta · stock no evaluable"
        if estado == "sin_conteo":
            if faltantes:
                if len(faltantes) == 1:
                    return f"Sin conteo inicial · {faltantes[0]}"
                return f"Sin conteo inicial · {len(faltantes)} insumos"
            return "Sin conteo inicial"
        if estado in ("agotado", "sin_stock"):
            if faltantes:
                if len(faltantes) == 1:
                    return f"Agotado · falta {faltantes[0]}"
                return f"Agotado · faltan {len(faltantes)} insumos"
            return "Agotado"
        if estado in ("bajo_minimo", "stock_bajo"):
            detalle = ""
            if cuellos:
                detalle = f" · falta {cuellos[0]}" if len(cuellos) == 1 else f" · cuello: {cuellos[0]}"
            elif cobertura_dias is not None:
                detalle = f" · {cobertura_dias:g} días"
            if tipo == "directo" and porciones is not None:
                return f"Bajo mínimo · {porciones} u{detalle}"
            if porciones is not None:
                return f"Bajo mínimo · {porciones} porciones{detalle}"
            return f"Bajo mínimo{detalle}"
        if tipo == "directo" and porciones is not None:
            extra = f" · {cobertura_dias:g} días" if cobertura_dias is not None else ""
            return f"Stock OK · {porciones} u{extra}"
        if porciones is not None:
            return f"Stock OK · {porciones} porciones"
        return "Stock OK"

    def enriquecer_productos(
        self,
        empresa_id: str,
        sucursal_id: str,
        productos: list[dict],
        *,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
    ) -> dict[str, dict]:
        """Mapa producto_id → evaluación de stock para una lista de filas de carta/radar."""
        stock = self.stock_por_insumo(empresa_id, sucursal_id)
        movimientos = self._conteo_movimientos(empresa_id, sucursal_id)
        conteos = self._conteo_fisicos(empresa_id, sucursal_id)
        minimos = self._minimos_reposicion(empresa_id, sucursal_id)
        out: dict[str, dict] = {}
        for p in productos:
            pid = p.get("producto_id")
            if not pid:
                continue
            version = int(p.get("version") or 1)
            out[pid] = self.evaluar_producto(
                empresa_id, sucursal_id,
                producto_id=pid,
                version=version,
                nombre=p.get("nombre") or p.get("producto"),
                unidades_30d=p.get("unidades_vendidas") or p.get("unidades_vendidas_30d"),
                demanda_proyectada_30d=p.get("demanda_proyectada_30d"),
                dias_cobertura=dias_cobertura,
                stock=stock,
                variante_id=p.get("variante_id"),
                movimientos=movimientos,
                conteos=conteos,
                minimos=minimos,
            )
        return out

    # ------------------------------------------------------------------ proveedores
    def _precios_de_proveedores(self, empresa_id: str, insumo_id: str) -> tuple[list, list]:
        """Último precio de compra y última cotización vigente por (insumo, proveedor), de toda la empresa en 2 consultas."""
        cache = self.__dict__.setdefault("_c_precios_prov", {})
        if empresa_id not in cache:
            hoy = datetime.now(ZONA).date()
            compras: dict[str, list] = {}
            for fila in self.c.execute(
                    "SELECT DISTINCT ON (pc.insumo_id, pc.proveedor_id) pc.insumo_id, "
                    "pc.proveedor_id, COALESCE(p.razon_social, 'Proveedor sin nombre'), "
                    "pc.costo_unitario_clp, pc.vigente_desde, pc.origen, pc.referencia, NULLIF(BTRIM(p.direccion), '') "
                    "FROM precios_compra pc "
                    "LEFT JOIN proveedores p ON p.empresa_id = pc.empresa_id AND p.id = pc.proveedor_id "
                    "WHERE pc.empresa_id = %s AND pc.proveedor_id IS NOT NULL "
                    "ORDER BY pc.insumo_id, pc.proveedor_id, pc.vigente_desde DESC, pc.id DESC", (empresa_id,)).fetchall():
                compras.setdefault(fila[0], []).append(fila[1:])
            cotizadas: dict[str, list] = {}
            for fila in self.c.execute(
                    "SELECT DISTINCT ON (c.insumo_id, c.proveedor_id) c.insumo_id, "
                    "c.proveedor_id, COALESCE(p.razon_social, 'Proveedor sin nombre'), "
                    "c.precio_clp, c.contenido, c.fecha, c.vigente_hasta, NULLIF(BTRIM(p.direccion), '') "
                    "FROM cotizaciones_proveedor c "
                    "LEFT JOIN proveedores p ON p.empresa_id = c.empresa_id AND p.id = c.proveedor_id "
                    "WHERE c.empresa_id = %s AND (c.vigente_hasta IS NULL OR c.vigente_hasta >= %s) "
                    "ORDER BY c.insumo_id, c.proveedor_id, c.fecha DESC, c.creado_en DESC", (empresa_id, hoy)).fetchall():
                cotizadas.setdefault(fila[0], []).append(fila[1:])
            cache[empresa_id] = (compras, cotizadas)
        compras, cotizadas = cache[empresa_id]
        return compras.get(insumo_id, []), cotizadas.get(insumo_id, [])

    def ranking_proveedores(self, empresa_id: str, insumo_id: str) -> dict:
        """Ranking: precios_compra + cotizaciones vigentes; referencia interna aparte."""
        # Último precio de compra por proveedor (cargado una vez para todos los insumos)
        filas_pc, filas_cot = self._precios_de_proveedores(empresa_id, insumo_id)
        por_prov: dict[str, dict] = {}
        for pid, nombre, costo, vigente, origen, ref, direccion in filas_pc:
            por_prov[pid] = {
                "proveedor_id": pid,
                "proveedor": nombre,
                "direccion": direccion,
                "precio_unitario_clp": float(costo),
                "fecha_ultimo_precio": vigente.isoformat() if vigente else None,
                "origen": origen or "precios_compra",
                "referencia": ref,
                "fuente_precio": "precios_compra",
            }

        for pid, nombre, precio, contenido, fecha, _vh, direccion in filas_cot:
            # Precio unitario = precio / contenido (contenido en unidad del insumo)
            cont = Decimal(str(contenido or 1))
            if cont <= 0:
                continue
            unitario = float(_q(Decimal(str(precio)) / cont, "0.01"))
            actual = por_prov.get(pid)
            if actual is None or unitario < float(actual["precio_unitario_clp"]):
                por_prov[pid] = {
                    "proveedor_id": pid,
                    "proveedor": nombre,
                    "direccion": direccion,
                    "precio_unitario_clp": unitario,
                    "fecha_ultimo_precio": fecha.isoformat() if fecha else None,
                    "origen": "cotizacion",
                    "referencia": None,
                    "fuente_precio": "cotizaciones_proveedor",
                }

        comparativa = list(por_prov.values())
        comparativa.sort(key=lambda x: (x["precio_unitario_clp"], x["proveedor"].casefold()))

        ref_interna = None
        costo_ref = self._todos_los_insumos(empresa_id, {insumo_id}).get(insumo_id, {}).get("costo_referencia_clp")
        if costo_ref is not None:
            ref_interna = {
                "precio_unitario_clp": float(costo_ref),
                "fuente": "referencia_interna",
                "nota": "Costo de referencia interno; no es un proveedor.",
            }

        if not comparativa:
            return {
                "insumo_id": insumo_id,
                "comparativa": [],
                "mejor_proveedor": None,
                "mejor_precio_unitario_clp": None,
                "fecha_ultimo_precio": None,
                "precio_promedio_clp": None,
                "ahorro_clp": None,
                "ahorro_pct_vs_promedio": None,
                "ahorro_vs_segundo_clp": None,
                "etiqueta_mejor": None,
                "referencia_interna": ref_interna,
            }

        precios = [Decimal(str(x["precio_unitario_clp"])) for x in comparativa]
        promedio = sum(precios) / Decimal(len(precios))
        mejor = comparativa[0]
        mejor_precio = Decimal(str(mejor["precio_unitario_clp"]))
        ahorro = promedio - mejor_precio
        ahorro_pct = None
        if promedio > 0:
            ahorro_pct = float(_q(ahorro * 100 / promedio, "0.1"))
        ahorro_vs_segundo = None
        if len(comparativa) > 1:
            delta = Decimal(str(comparativa[1]["precio_unitario_clp"])) - mejor_precio
            if delta > 0:
                ahorro_vs_segundo = float(_q(delta, "0.01"))
        for i, c in enumerate(comparativa):
            c["es_mejor"] = i == 0
            if promedio > 0 and i > 0:
                delta = Decimal(str(c["precio_unitario_clp"])) - mejor_precio
                c["pct_mas_caro_vs_mejor"] = (
                    float(_q(delta * 100 / mejor_precio, "0.1")) if mejor_precio else None
                )
            else:
                c["pct_mas_caro_vs_mejor"] = 0.0 if i == 0 else None
            if i == 0 and ahorro_pct is not None and ahorro_pct > 0:
                c["etiqueta"] = (
                    f"{c['proveedor']} ${_fmt_clp(mejor_precio)} · Mejor precio (−{ahorro_pct:g}%)"
                )
            else:
                c["etiqueta"] = f"{c['proveedor']} ${_fmt_clp(c['precio_unitario_clp'])}"
        etiqueta_mejor = comparativa[0]["etiqueta"]
        return {
            "insumo_id": insumo_id,
            "comparativa": comparativa,
            "mejor_proveedor": {
                "proveedor_id": mejor["proveedor_id"],
                "proveedor": mejor["proveedor"],
                "direccion": mejor.get("direccion"),
            },
            "mejor_precio_unitario_clp": float(mejor_precio),
            "fecha_ultimo_precio": mejor["fecha_ultimo_precio"],
            "precio_promedio_clp": float(_q(promedio, "0.01")),
            "ahorro_clp": float(_q(ahorro, "0.01")) if ahorro > 0 else 0.0,
            "ahorro_pct_vs_promedio": ahorro_pct if (ahorro_pct or 0) > 0 else 0.0,
            "ahorro_vs_segundo_clp": ahorro_vs_segundo,
            "etiqueta_mejor": etiqueta_mejor,
            "referencia_interna": ref_interna,
        }

    # ------------------------------------------------------------------ panel / lista compra
    @staticmethod
    def _deduplicar_productos_contexto(productos: list[dict]) -> list[dict]:
        """Fusiona carta + interludio (u homónimos) por nombre normalizado: suma ventas, un solo id."""
        por_clave: dict[str, dict] = {}
        orden: list[str] = []
        for p in productos or []:
            pid = p.get("producto_id")
            if not pid:
                continue
            nombre = p.get("nombre") or p.get("producto") or pid
            clave = normalizar_texto(nombre) or pid
            ventas = int(p.get("unidades_vendidas_30d") or p.get("unidades_vendidas") or 0)
            if clave not in por_clave:
                por_clave[clave] = {
                    **p,
                    "nombre": nombre,
                    "unidades_vendidas_30d": ventas,
                    "unidades_vendidas": ventas,
                    "_ids_grupo": [pid],
                    "_nombres_grupo": [nombre],
                }
                orden.append(clave)
            else:
                slot = por_clave[clave]
                slot["unidades_vendidas_30d"] = int(slot.get("unidades_vendidas_30d") or 0) + ventas
                slot["unidades_vendidas"] = slot["unidades_vendidas_30d"]
                if pid not in slot["_ids_grupo"]:
                    slot["_ids_grupo"].append(pid)
                if nombre not in slot["_nombres_grupo"]:
                    slot["_nombres_grupo"].append(nombre)
                # Preferir el que tenga más ventas como id canónico
                if ventas > int(p.get("_ventas_prev") or 0) and ventas >= int(
                    (slot.get("unidades_vendidas_30d") or 0) - ventas
                ):
                    # mantener id con mayor venta individual ya cargado; no rotar si empatan
                    pass
        return [por_clave[k] for k in orden]

    @staticmethod
    def _deduplicar_desbloquea(lista: list[dict]) -> list[dict]:
        vistos: set[str] = set()
        out: list[dict] = []
        for d in lista or []:
            clave = normalizar_texto(d.get("producto") or "") or d.get("producto_id") or ""
            if clave in vistos:
                continue
            vistos.add(clave)
            out.append(d)
        return out

    @staticmethod
    def _clasificar_urgencia(
        *,
        estado_stock: str,
        dias_cobertura: float | None,
        consumo_diario_real: float | None,
    ) -> str:
        if estado_stock == "sin_conteo":
            return "sin_conteo"
        if estado_stock == "agotado" and (consumo_diario_real or 0) > 0:
            return "critico"
        if estado_stock == "agotado":
            return "critico"
        if dias_cobertura is not None and dias_cobertura < UMBRAL_CRITICO_DIAS:
            return "critico"
        if estado_stock == "bajo_minimo":
            return "reponer"
        if dias_cobertura is not None and dias_cobertura <= UMBRAL_REPONER_DIAS:
            return "reponer"
        return "reponer"

    def _en_transito(self, empresa_id: str, sucursal_id: str) -> dict[str, Decimal]:
        from .abastecimiento import Abastecimiento
        try:
            raw = Abastecimiento(self.c)._en_camino(empresa_id, sucursal_id)
        except Exception:  # noqa: BLE001
            return {}
        return {iid: Decimal(str(q)) for iid, q in (raw or {}).items()}

    def _armar_items_compra(
        self,
        empresa_id: str,
        sucursal_id: str,
        *,
        dias_cobertura: int,
        productos_contexto: list[dict] | None,
        incluir_donde_comprar: bool = True,
        incluir_osm: bool = False,
    ) -> tuple[list[dict], list[dict], dict]:
        dias = max(1, min(int(dias_cobertura or DIAS_META_DEFAULT), DIAS_COBERTURA_MAX))
        if productos_contexto is None:
            productos_contexto = self._carta_con_ventas(empresa_id, sucursal_id)
        productos_contexto = self._deduplicar_productos_contexto(productos_contexto)

        self._dias_ventana_ventas = DIAS_VENTAS_VELOCIDAD
        try:
            evaluaciones = self.enriquecer_productos(
                empresa_id, sucursal_id, productos_contexto, dias_cobertura=dias,
            )
        finally:
            self._dias_ventana_ventas = None

        ventas_por_producto = {
            p["producto_id"]: int(p.get("unidades_vendidas_30d") or p.get("unidades_vendidas") or 0)
            for p in productos_contexto if p.get("producto_id")
        }
        en_transito = self._en_transito(empresa_id, sucursal_id)
        minimos = self._minimos_reposicion(empresa_id, sucursal_id)

        demanda_insumo: dict[str, dict] = {}
        desbloquea: dict[str, list[dict]] = {}
        ventas_insumo: dict[str, int] = {}
        consumo_insumo: dict[str, Decimal] = {}
        alertas_producto = []

        for pid, ev in evaluaciones.items():
            if ev.get("tiene_alerta") or ev.get("estado") in (
                "agotado", "bajo_minimo", "sin_conteo", "sin_stock", "stock_bajo",
            ):
                alertas_producto.append(ev)
            for compra in ev.get("compra_sugerida") or []:
                iid = compra["insumo_id"]
                slot = demanda_insumo.setdefault(iid, {
                    "insumo_id": iid,
                    "nombre": compra["nombre"],
                    "unidad": compra["unidad"],
                    "cantidad_sugerida": Decimal(0),
                    "stock_actual": Decimal(str(compra["stock_actual"])),
                    "estado_stock": compra.get("estado_stock") or "agotado",
                    "origen_calculo": compra.get("origen_calculo") or compra.get("base_calculo") or "minimo_base",
                })
                # No sumar cantidades de productos ya deduplicados: tomar el máximo
                # (misma demanda de insumo) para no inflar Burma×2 / Aceitunas×2.
                cant_nueva = Decimal(str(compra["cantidad_sugerida"]))
                if cant_nueva > slot["cantidad_sugerida"]:
                    slot["cantidad_sugerida"] = cant_nueva
                    slot["origen_calculo"] = (
                        compra.get("origen_calculo") or compra.get("base_calculo") or slot["origen_calculo"]
                    )
                if compra.get("consumo_diario_real"):
                    consumo_insumo[iid] = consumo_insumo.get(iid, Decimal(0)) + Decimal(
                        str(compra["consumo_diario_real"])
                    )
                prioridad = {"sin_conteo": 0, "agotado": 1, "bajo_minimo": 2, "ok": 3}
                if prioridad.get(compra.get("estado_stock"), 9) < prioridad.get(slot["estado_stock"], 9):
                    slot["estado_stock"] = compra["estado_stock"]
                desbloquea.setdefault(iid, []).append({
                    "producto_id": pid,
                    "producto": ev.get("producto"),
                    "estado": ev.get("estado"),
                    "tipo": ev.get("tipo"),
                    "origen_evaluacion": ev.get("origen_evaluacion"),
                    "unidades_30d": ventas_por_producto.get(pid, 0),
                    "unidades_14d": ventas_por_producto.get(pid, 0),
                })
                ventas_insumo[iid] = ventas_insumo.get(iid, 0) + ventas_por_producto.get(pid, 0)

        # Recalcular cantidad con ventas reales × BOM − stock − en_tránsito cuando hay consumo.
        for iid, slot in demanda_insumo.items():
            cons = consumo_insumo.get(iid)
            stock = slot["stock_actual"]
            transito = en_transito.get(iid, Decimal(0))
            if cons and cons > 0:
                necesario = cons * Decimal(dias)
                falta = necesario - stock - transito
                if falta < 0:
                    falta = Decimal(0)
                slot["cantidad_sugerida"] = falta
                slot["origen_calculo"] = "ventas_reales_14d"
                slot["consumo_diario_real"] = float(_q(cons, "0.01"))
                slot["dias_cobertura_stock"] = float(_q(stock / cons, "0.1")) if cons > 0 else None
            else:
                minimo = minimos.get(iid)
                if minimo is not None:
                    falta = minimo - stock - transito
                    slot["cantidad_sugerida"] = falta if falta > 0 else Decimal(PISO_MINIMO_BASE_U)
                elif slot["cantidad_sugerida"] <= 0:
                    slot["cantidad_sugerida"] = Decimal(PISO_MINIMO_BASE_U)
                # Cap cold-start: nunca más de 2 u (o 2×unidad BOM ya aplicado aguas arriba)
                if slot["origen_calculo"] == "minimo_base" and slot["unidad"] in ("u", "porcion"):
                    if slot["cantidad_sugerida"] > Decimal(PISO_MINIMO_BASE_U):
                        slot["cantidad_sugerida"] = Decimal(PISO_MINIMO_BASE_U)
                slot["consumo_diario_real"] = 0.0
                slot["dias_cobertura_stock"] = None
            slot["en_transito"] = float(transito)

        from .rutas_compra import (
            asignar_parada_item, clasificar_rubro_compra, construir_ruta_compra, ETIQUETA_RUBRO,
        )
        from .presentacion_compra import enriquecer_item_compra

        items = []
        costo_total_mejor = Decimal(0)
        tiene_precio_completo = True
        con_proveedor = 0
        sin_proveedor = 0
        n_critico = n_reponer = n_sin_conteo = 0
        for iid, base in demanda_insumo.items():
            ranking = self.ranking_proveedores(empresa_id, iid)
            cant = base["cantidad_sugerida"]
            if cant <= 0 and base["estado_stock"] not in ("sin_conteo", "agotado", "bajo_minimo"):
                continue

            barra = []
            comps = ranking.get("comparativa") or []
            max_p = max((c["precio_unitario_clp"] for c in comps), default=0) or 1
            for c in comps:
                barra.append({
                    "proveedor_id": c["proveedor_id"],
                    "proveedor": c["proveedor"],
                    "precio_unitario_clp": c["precio_unitario_clp"],
                    "pct_barra": round(100 * c["precio_unitario_clp"] / max_p, 1),
                    "es_mejor": c.get("es_mejor"),
                    "etiqueta": c.get("etiqueta"),
                })

            donde = None
            if incluir_donde_comprar:
                donde = self._donde_comprar_sin_actor(
                    empresa_id, sucursal_id, iid, base["nombre"], ranking,
                    incluir_osm=False,  # nunca volcar 24 pills OSM en el panel
                )

            if ranking.get("mejor_proveedor"):
                con_proveedor += 1
            else:
                sin_proveedor += 1

            desb = self._deduplicar_desbloquea(desbloquea.get(iid) or [])
            rubro = clasificar_rubro_compra(base["nombre"])
            urgencia = self._clasificar_urgencia(
                estado_stock=base["estado_stock"],
                dias_cobertura=base.get("dias_cobertura_stock"),
                consumo_diario_real=base.get("consumo_diario_real"),
            )
            if urgencia == "critico":
                n_critico += 1
            elif urgencia == "sin_conteo":
                n_sin_conteo += 1
            else:
                n_reponer += 1

            severidad = {"sin_conteo": 0, "critico": 1, "agotado": 1, "reponer": 2, "bajo_minimo": 2}.get(
                urgencia if urgencia != "critico" else "critico", 3,
            )
            if base["estado_stock"] == "sin_conteo":
                severidad = 0

            cantidad_sugerida = float(
                cant.to_integral_value(rounding=ROUND_CEILING)
                if base["unidad"] in ("u", "porcion")
                else _q(cant, "0.01")
            )
            # Pack comercial ANTES de costear: el $/unidad_base aplica al pack
            # (p. ej. Palta 200 g → 1 kg = 1000 g × $5,445/g = $5.445).
            item = enriquecer_item_compra({
                "insumo_id": iid,
                "nombre": base["nombre"],
                "unidad": base["unidad"],
                "cantidad_sugerida": cantidad_sugerida,
                "rubro_compra": rubro,
            })
            cant_compra = Decimal(str(
                item.get("cantidad_compra_base")
                if item.get("cantidad_compra_base") is not None
                else cant
            ))
            mejor_precio = ranking.get("mejor_precio_unitario_clp")
            costo_linea = None
            if mejor_precio is not None:
                costo_linea = _q(cant_compra * Decimal(str(mejor_precio)), "1")
                costo_total_mejor += costo_linea
            else:
                ref = ranking.get("referencia_interna")
                if ref and ref.get("precio_unitario_clp") is not None:
                    costo_linea = _q(cant_compra * Decimal(str(ref["precio_unitario_clp"])), "1")
                    costo_total_mejor += costo_linea
                tiene_precio_completo = False

            item.update({
                "stock_actual": float(base["stock_actual"]),
                "en_transito": base.get("en_transito") or 0.0,
                "estado_stock": base["estado_stock"],
                "urgencia": urgencia,
                "etiqueta_estado": etiqueta_estado_insumo(base["estado_stock"]),
                "origen_calculo": base.get("origen_calculo") or "minimo_base",
                "dias_cobertura": base.get("dias_cobertura_stock"),
                "consumo_diario_real": base.get("consumo_diario_real"),
                "ventas_diarias_14d": (
                    float(_q(Decimal(ventas_insumo.get(iid, 0)) / Decimal(DIAS_VENTAS_VELOCIDAD), "0.01"))
                    if ventas_insumo.get(iid, 0) > 0 else 0.0
                ),
                "ventas_14d": ventas_insumo.get(iid, 0),
                "etiqueta_rubro": ETIQUETA_RUBRO.get(rubro, rubro),
                "desbloquea": desb,
                "productos_desbloqueados": len(desb),
                "ventas_pos_30d": ventas_insumo.get(iid, 0),
                "severidad": severidad,
                "mejor_proveedor": ranking.get("mejor_proveedor"),
                "mejor_precio_unitario_clp": mejor_precio,
                "fecha_ultimo_precio": ranking.get("fecha_ultimo_precio"),
                "ahorro_clp": ranking.get("ahorro_clp"),
                "ahorro_pct_vs_promedio": ranking.get("ahorro_pct_vs_promedio"),
                "ahorro_vs_segundo_clp": ranking.get("ahorro_vs_segundo_clp"),
                "etiqueta_mejor": ranking.get("etiqueta_mejor"),
                "comparativa": ranking.get("comparativa") or [],
                "barra_precios": barra,
                "referencia_interna": ranking.get("referencia_interna"),
                "costo_reposicion_estimado_clp": _entero_clp(costo_linea),
                "precio_parcial": mejor_precio is None,
                "puede_preparar_orden": bool(ranking.get("mejor_proveedor")),
                "donde_comprar": donde,
            })
            item["parada"] = asignar_parada_item(item)
            items.append(item)

        items.sort(key=lambda x: (
            x["severidad"],
            -x["productos_desbloqueados"],
            -x["ventas_pos_30d"],
            0 if x.get("mejor_proveedor") else 1,
            x["nombre"].casefold(),
        ))

        ruta = construir_ruta_compra(items)

        meta = {
            "dias_cobertura": dias,
            "dias_meta": dias,
            "costo_total_estimado_clp": (
                _entero_clp(costo_total_mejor) if items and (tiene_precio_completo or costo_total_mejor > 0) else None
            ),
            "costo_parcial": (not tiene_precio_completo) and bool(items),
            "con_proveedor": con_proveedor,
            "sin_proveedor": sin_proveedor,
            "insumos_a_comprar": len(items),
            "productos_en_alerta": len(alertas_producto),
            "criticos": n_critico,
            "por_reponer": n_reponer,
            "sin_conteo": n_sin_conteo,
            "paradas": ruta.get("total_paradas") or 0,
            "paradas_en_ruta": ruta.get("paradas_en_ruta") or 0,
            "paradas_fuera_ruta": ruta.get("paradas_fuera_ruta") or 0,
            "ruta_compra": ruta,
        }
        return items, alertas_producto, meta

    def _donde_comprar_sin_actor(
        self, empresa_id, sucursal_id, insumo_id, nombre, ranking, *, incluir_osm=False,
    ) -> dict:
        from .donde_comprar import DondeComprar, consultar_tiendas_chillan, enlaces_comerciales
        dc = self.__dict__.setdefault("_c_dc", DondeComprar(self.c))   # una instancia por petición: comparte su caché de precios
        nivel1 = []
        mejor = ranking.get("mejor_proveedor")
        comps = ranking.get("comparativa") or []
        if mejor and comps:
            nivel1.append({
                "nivel": 1,
                "fuente": comps[0].get("origen") or "proveedor_interno",
                "proveedor_id": mejor.get("proveedor_id"),
                "nombre": mejor.get("proveedor"),
                "precio_unitario_clp": ranking.get("mejor_precio_unitario_clp"),
                "fecha": ranking.get("fecha_ultimo_precio"),
                "enlace": None,
                "ahorro_vs_segundo_clp": ranking.get("ahorro_vs_segundo_clp"),
                "etiqueta": ranking.get("etiqueta_mejor"),
                "comparativa": comps,
            })
        nivel2 = dc.precios_mercado_locales(empresa_id, insumo_id)
        nivel2.extend(enlaces_comerciales(nombre))
        osm = []
        osm_error = None
        # OSM solo bajo demanda (lista-compra?incluir_osm=1 o endpoint donde-comprar).
        if incluir_osm:
            try:
                osm = consultar_tiendas_chillan()
                nivel2.extend(osm[:12])
            except TransicionInvalida as e:
                osm_error = str(e)
            except Exception as e:  # red caída: no tumba el panel
                osm_error = f"OpenStreetMap no disponible ({e})"
        ref = ranking.get("referencia_interna")
        ref_bloque = None
        if ref and not mejor:
            ref_bloque = {
                "nivel": 1,
                "fuente": "referencia_interna",
                "nombre": "Costo de referencia interno",
                "precio_unitario_clp": ref.get("precio_unitario_clp"),
                "fecha": None,
                "enlace": None,
                "nota": ref.get("nota"),
            }
        return {
            "insumo_id": insumo_id,
            "nombre": nombre,
            "tiene_proveedor_interno": bool(mejor),
            "nivel1_proveedor_interno": nivel1,
            "referencia_interna": ref_bloque,
            "nivel2_canales_externos": nivel2,
            "tiendas_chillan_osm": osm,
            "osm_error": osm_error,
            "nivel3_accion": {
                "nivel": 3,
                "fuente": "accion",
                "puede_preparar_orden": bool(mejor),
                "puede_registrar_proveedor": not bool(mejor),
                "accion": "preparar_orden" if mejor else "registrar_proveedor_o_buscar_local",
                "fecha": datetime.now(ZONA).date().isoformat(),
                "enlace": None,
            },
        }

    def panel_compra(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
        productos_contexto: list[dict] | None = None,
    ) -> dict:
        """Bloque «Qué comprar y mejor proveedor»."""
        exigir_lectura_abastecimiento(actor, empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        items, alertas_producto, meta = self._armar_items_compra(
            empresa_id, sucursal_id,
            dias_cobertura=dias_cobertura,
            productos_contexto=productos_contexto,
            incluir_donde_comprar=True,
            incluir_osm=False,
        )
        sync_auto = {}
        try:
            from . import scheduler_inteligencia as sch
            sync_auto = sch.resumen_para_api(self.c, empresa_id)
        except Exception:  # noqa: BLE001
            sync_auto = {}
        ruta = meta.get("ruta_compra") or {}
        return {
            "sucursal_id": sucursal_id,
            "dias_cobertura": meta["dias_cobertura"],
            "dias_meta": meta.get("dias_meta") or meta["dias_cobertura"],
            "productos_en_alerta": [
                {
                    "producto_id": e["producto_id"],
                    "producto": e.get("producto"),
                    "estado": e["estado"],
                    "tipo": e["tipo"],
                    "origen_evaluacion": e.get("origen_evaluacion"),
                    "etiqueta": e["etiqueta"],
                    "porciones_disponibles": e.get("porciones_disponibles"),
                    "insumos_faltantes": e.get("insumos_faltantes") or [],
                }
                for e in sorted(
                    alertas_producto,
                    key=lambda x: (
                        {"sin_conteo": 0, "agotado": 1, "bajo_minimo": 2}.get(x["estado"], 3),
                        (x.get("producto") or "").casefold(),
                    ),
                )
            ],
            "items": items,
            "ruta_compra": ruta,
            "google_maps_url": ruta.get("google_maps_url"),
            "costo_total_estimado_clp": meta["costo_total_estimado_clp"],
            "costo_parcial": meta["costo_parcial"],
            "resumen": {
                "insumos_a_comprar": meta["insumos_a_comprar"],
                "productos_en_alerta": meta["productos_en_alerta"],
                "con_mejor_proveedor": meta["con_proveedor"],
                "con_proveedor": meta["con_proveedor"],
                "sin_proveedor": meta["sin_proveedor"],
                "total_estimado_parcial": meta["costo_parcial"],
                "criticos": meta.get("criticos") or 0,
                "por_reponer": meta.get("por_reponer") or 0,
                "sin_conteo": meta.get("sin_conteo") or 0,
                "paradas": meta.get("paradas") or 0,
                "paradas_en_ruta": meta.get("paradas_en_ruta") or 0,
                "paradas_fuera_ruta": meta.get("paradas_fuera_ruta") or 0,
            },
            "ultima_sincronizacion_auto": sync_auto.get("ultima_sincronizacion_auto"),
            "senales_nuevas": sync_auto.get("senales_nuevas"),
            "precios_actualizados": sync_auto.get("precios_actualizados"),
            "nota": (
                "Cantidades según ventas reales de 14 días × receta (BOM), con cobertura objetivo. "
                "Sin ventas recientes se usa un mínimo base (1–2 envases o stock mínimo), nunca un "
                "horizonte inflado. Productos duplicados carta/interludio se consolidan. "
                "«Sin conteo inicial» no es agotado real. "
                "«Preparar orden de compra» crea un borrador; no envía ni aprueba sola."
            ),
            "modifica_stock": False,
            "emite_orden_sola": False,
        }

    def lista_compra_consolidada(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
        incluir_osm: bool = False,
    ) -> dict:
        """Una sola lista consolidada y priorizada, agrupada por proveedor."""
        exigir_lectura_abastecimiento(actor, empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        items, _alertas, meta = self._armar_items_compra(
            empresa_id, sucursal_id,
            dias_cobertura=dias_cobertura,
            productos_contexto=None,
            incluir_donde_comprar=True,
            incluir_osm=incluir_osm,
        )
        grupos_map: dict[str, dict] = {}
        for it in items:
            mp = it.get("mejor_proveedor")
            if mp and mp.get("proveedor_id"):
                clave = mp["proveedor_id"]
                titulo = mp.get("proveedor") or "Proveedor"
                sin_prov = False
            else:
                clave = "__sin_proveedor__"
                titulo = "Sin proveedor registrado"
                sin_prov = True
            g = grupos_map.setdefault(clave, {
                "proveedor_id": None if sin_prov else clave,
                "proveedor": titulo,
                "sin_proveedor_registrado": sin_prov,
                "items": [],
                "costo_estimado_clp": 0,
            })
            g["items"].append(it)
            if it.get("costo_reposicion_estimado_clp"):
                g["costo_estimado_clp"] += int(it["costo_reposicion_estimado_clp"])

        grupos = sorted(
            grupos_map.values(),
            key=lambda g: (1 if g["sin_proveedor_registrado"] else 0, -len(g["items"]), g["proveedor"].casefold()),
        )
        for g in grupos:
            g["insumos"] = len(g["items"])
            if g["costo_estimado_clp"] == 0:
                g["costo_estimado_clp"] = None

        sync_auto = {}
        try:
            from . import scheduler_inteligencia as sch
            sync_auto = sch.resumen_para_api(self.c, empresa_id)
        except Exception:  # noqa: BLE001
            sync_auto = {}
        ruta = meta.get("ruta_compra") or {}
        return {
            "sucursal_id": sucursal_id,
            "dias_cobertura": meta["dias_cobertura"],
            "dias_meta": meta.get("dias_meta") or meta["dias_cobertura"],
            "items": items,
            "grupos": grupos,
            "ruta_compra": ruta,
            "paradas": ruta.get("paradas") or [],
            "google_maps_url": ruta.get("google_maps_url"),
            "resumen": {
                "insumos_a_comprar": meta["insumos_a_comprar"],
                "con_proveedor": meta["con_proveedor"],
                "sin_proveedor": meta["sin_proveedor"],
                "total_estimado_clp": meta["costo_total_estimado_clp"],
                "total_parcial": meta["costo_parcial"],
                "criticos": meta.get("criticos") or 0,
                "por_reponer": meta.get("por_reponer") or 0,
                "sin_conteo": meta.get("sin_conteo") or 0,
                "paradas": meta.get("paradas") or 0,
                "paradas_en_ruta": meta.get("paradas_en_ruta") or 0,
                "paradas_fuera_ruta": meta.get("paradas_fuera_ruta") or 0,
            },
            "ultima_sincronizacion_auto": sync_auto.get("ultima_sincronizacion_auto"),
            "senales_nuevas": sync_auto.get("senales_nuevas"),
            "precios_actualizados": sync_auto.get("precios_actualizados"),
            "nota": (
                "Lista consolidada por demanda real (ventas 14d × BOM), urgencia y "
                "paradas de compra curadas. Duplicados carta/interludio fusionados."
            ),
            "modifica_stock": False,
            "emite_orden_sola": False,
        }

    def _carta_con_ventas(
        self, empresa_id: str, sucursal_id: str, dias: int = DIAS_VENTAS_VELOCIDAD,
    ) -> list[dict]:
        """Carta activa con ventas liquidas (Caja + QR) en la ventana indicada (default 14d)."""
        desde = datetime.now(ZONA) - timedelta(days=dias)
        filas = self.c.execute(
            "SELECT p.id, p.nombre, cs.version, "
            "COALESCE((SELECT sum(l.cantidad) FROM lineas_cuenta l "
            " JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
            " WHERE l.empresa_id = p.empresa_id AND l.producto_id = p.id "
            " AND cu.sucursal_id = %s AND cu.estado = 'liquidada' AND cu.modalidad <> 'credito' "
            " AND COALESCE(cu.liquidada_en, l.creado_en) >= %s), 0) AS unidades "
            "FROM carta_sucursal cs "
            "JOIN productos_venta p ON p.empresa_id = cs.empresa_id AND p.id = cs.producto_id "
            "WHERE cs.empresa_id = %s AND cs.sucursal_id = %s AND cs.disponible",
            (sucursal_id, desde, empresa_id, sucursal_id),
        ).fetchall()
        return self._deduplicar_productos_contexto([
            {
                "producto_id": pid, "nombre": nombre, "version": ver,
                "unidades_vendidas_30d": int(u),
                "unidades_vendidas": int(u),
                "ventana_dias": dias,
            }
            for pid, nombre, ver, u in filas
        ])

    def _cantidad_compra_pack(self, empresa_id: str, ln: dict) -> Decimal:
        """Pack comercial en unidad_base vía enriquecer_item_compra (fuente de verdad).

        La cantidad del cliente se trata como demanda (cantidad_sugerida); el pack
        se deriva en servidor. Si no hay conversión, se usa la cantidad enviada.
        """
        from .presentacion_compra import enriquecer_item_compra
        from .rutas_compra import clasificar_rubro_compra

        iid = ln.get("insumo_id")
        if not iid:
            raise TransicionInvalida("cada línea necesita insumo_id")
        fila = self.c.execute(
            "SELECT nombre, unidad FROM insumos WHERE empresa_id = %s AND id = %s",
            (empresa_id, iid),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        cant_raw = ln.get("cantidad")
        if cant_raw is None:
            cant_raw = ln.get("cantidad_recibida")
        if cant_raw is None:
            cant_raw = ln.get("cantidad_sugerida")
        if cant_raw is None:
            raise TransicionInvalida("cada línea necesita cantidad")
        item = enriquecer_item_compra({
            "nombre": fila[0],
            "unidad": fila[1],
            "cantidad_sugerida": cant_raw,
            "rubro_compra": clasificar_rubro_compra(fila[0]),
        })
        base = item.get("cantidad_compra_base")
        return _dec(base if base is not None else cant_raw)

    def _lineas_con_pack_compra(self, empresa_id: str, lineas: list[dict]) -> list[dict]:
        """Normaliza cantidades de líneas al pack comercial sin cambiar el esquema.

        Devuelve `cantidad` como float (idempotencia / JSON) aunque el cálculo sea Decimal.
        """
        out = []
        for ln in lineas:
            cant = self._cantidad_compra_pack(empresa_id, ln)
            if cant <= 0:
                raise TransicionInvalida("la cantidad debe ser mayor que cero")
            out.append({**ln, "cantidad": float(cant)})
        return out

    def _ingreso_aditivo_sin_proveedor(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        lineas: list[dict],
    ) -> dict:
        """Suma stock comprado (checklist sin proveedor) con lote + kardex de ingreso.

        No usa conteo físico: un conteo sobrescribiría el saldo. Cada línea crea
        un lote y un movimiento de causa «recepcion» (grupo ingresos).
        """
        from . import lotes

        resultado = []
        with self.c.transaction():
            for ln in lineas:
                iid = ln["insumo_id"]
                cant = _dec(ln.get("cantidad") or ln.get("cantidad_recibida"))
                if cant <= 0:
                    raise TransicionInvalida("la cantidad debe ser mayor que cero")
                plazo = self.c.execute(
                    "SELECT plazo_interno_dias, se_guarda_en_bodega, costo_referencia_clp "
                    "FROM insumos WHERE empresa_id = %s AND id = %s",
                    (empresa_id, iid),
                ).fetchone()
                if plazo is None:
                    raise NoEncontrado("recurso no encontrado")
                destino = lotes.ubicacion_valida(
                    self.c, empresa_id, sucursal_id, None,
                    "almacen" if plazo[1] else "operativa",
                )
                costo = ln.get("precio_unitario_clp")
                if costo is None:
                    costo = plazo[2]
                if costo is None:
                    costo = lotes.costo_vigente(self.c, empresa_id, iid)
                costo_d = None if costo is None else _dec(costo)
                hoy = lotes.hoy()
                lote_id, _limite = lotes.crear_lote(
                    self.c, empresa_id, sucursal_id, iid,
                    unidades_compra=cant,
                    fecha_recepcion=hoy,
                    lote_proveedor="compra checklist",
                    plazo_interno_dias=plazo[0],
                    factor=Decimal(1),
                    costo_unitario=costo_d,
                )
                self.c.execute(
                    "INSERT INTO movimientos_kardex ("
                    " empresa_id, sucursal_id, insumo_id, cantidad, causa, lote_id, "
                    " costo_unitario_clp, actor, ubicacion_id"
                    ") VALUES (%s, %s, %s, %s, 'recepcion', %s, %s, %s, %s)",
                    (empresa_id, sucursal_id, iid, cant, lote_id, costo_d,
                     actor.usuario_id, destino),
                )
                self._auditar(
                    actor, empresa_id, sucursal_id, "ingresar_comprados", "lote", lote_id,
                    motivo="ingreso compra checklist sin proveedor",
                    datos={"insumo_id": iid, "cantidad": str(cant)},
                )
                resultado.append({
                    "insumo_id": iid,
                    "cantidad": float(cant),
                    "lote_id": lote_id,
                    "ubicacion_id": destino,
                })
        return {
            "modo": "ingresos",
            "lineas": len(resultado),
            "detalle": resultado,
            "proveedor_id": None,
        }

    def conteo_rapido(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        insumo_id: str,
        cantidad,
        clave: str | None = None,
    ) -> dict:
        """Registra inventario inicial / conteo desde el panel (resuelve «Sin conteo» en 1 paso)."""
        actor.exigir("registrar_conteo", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        cant = _dec(cantidad)
        if cant < 0:
            raise TransicionInvalida("la cantidad no puede ser negativa")
        movs = self._conteo_movimientos(empresa_id, sucursal_id).get(insumo_id, 0)
        conts = self._conteo_fisicos(empresa_id, sucursal_id).get(insumo_id, 0)
        if movs == 0 and conts == 0:
            # Primer ingreso: inventario inicial directo al kardex.
            self.inventario_inicial(actor, empresa_id, sucursal_id, {insumo_id: cant})
            return {
                "insumo_id": insumo_id,
                "cantidad": float(cant),
                "modo": "inventario_inicial",
                "estado_stock": "ok" if cant > 0 else "agotado",
            }
        from .abastecimiento import Abastecimiento
        r = Abastecimiento(self.c).registrar_conteo(
            actor, empresa_id, sucursal_id, insumo_id, cant,
            "conteo rápido desde abastecimiento", clave=clave,
        )
        return {
            "insumo_id": insumo_id,
            "cantidad": float(cant),
            "modo": "conteo",
            "conteo_id": r.get("conteo_id"),
            "diferencia": r.get("diferencia"),
            "pendiente_aprobacion": True,
        }

    def ingresar_comprados(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        proveedor_id: str | None,
        lineas: list[dict],
        clave: str | None = None,
    ) -> dict:
        """Ingreso rápido a bodega de ítems marcados como comprados en el checklist."""
        actor.exigir("registrar_recepcion", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        if not lineas:
            raise TransicionInvalida("indica al menos un insumo comprado")
        lineas_pack = self._lineas_con_pack_compra(empresa_id, lineas)
        from .abastecimiento import Abastecimiento
        a = Abastecimiento(self.c)
        if not proveedor_id:
            # Sin proveedor: ingreso aditivo (no conteo físico que sobrescribe stock).
            def operacion_sin_prov():
                return self._ingreso_aditivo_sin_proveedor(
                    actor, empresa_id, sucursal_id, lineas_pack,
                )

            return self._ejecutar(
                actor, empresa_id, clave, "ingresar_comprados_sin_proveedor",
                {"sucursal": sucursal_id, "lineas": [
                    {"insumo_id": ln["insumo_id"], "cantidad": float(ln["cantidad"])}
                    for ln in lineas_pack
                ]},
                operacion_sin_prov,
            )
        payload = [
            {
                "insumo_id": ln["insumo_id"],
                "recibida": ln["cantidad"],
                "costo_unitario_clp": ln.get("precio_unitario_clp"),
            }
            for ln in lineas_pack
        ]
        return a.registrar_recepcion(
            actor, empresa_id, sucursal_id, proveedor_id, payload, clave=clave,
        )

    def stock_de_sugerencias(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        sugerencias: list[dict],
        *,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
    ) -> list[dict]:
        """Adjunta bloque `stock` a filas de matriz / lanzamientos / huecos que tengan producto_id."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        carta = {p["producto_id"]: p for p in self._carta_con_ventas(empresa_id, sucursal_id)}
        stock = self.stock_por_insumo(empresa_id, sucursal_id)
        movimientos = self._conteo_movimientos(empresa_id, sucursal_id)
        conteos = self._conteo_fisicos(empresa_id, sucursal_id)
        minimos = self._minimos_reposicion(empresa_id, sucursal_id)
        out = []
        for s in sugerencias:
            pid = s.get("producto_id")
            if not pid or pid not in carta:
                fila = {**s, "stock": None}
                out.append(fila)
                continue
            base = carta[pid]
            ev = self.evaluar_producto(
                empresa_id, sucursal_id,
                producto_id=pid,
                version=base["version"],
                nombre=base["nombre"],
                unidades_30d=base["unidades_vendidas_30d"],
                dias_cobertura=dias_cobertura,
                stock=stock,
                movimientos=movimientos,
                conteos=conteos,
                minimos=minimos,
            )
            out.append({**s, "stock": ev})
        return out

    # ------------------------------------------------------------------ borradores (tope seguro)
    def _borradores_radar_hoy(self, empresa_id: str, sucursal_id: str) -> int:
        """Cuenta órdenes origen=sugerida creadas hoy (America/Santiago) en la sucursal."""
        return int(self.c.execute(
            "SELECT count(*) FROM ordenes_compra "
            "WHERE empresa_id = %s AND sucursal_id = %s AND origen = 'sugerida' "
            "AND (creado_en AT TIME ZONE 'America/Santiago')::date "
            "= (clock_timestamp() AT TIME ZONE 'America/Santiago')::date",
            (empresa_id, sucursal_id),
        ).fetchone()[0])

    def _exigir_cupo_borradores(self, empresa_id: str, sucursal_id: str, nuevas: int = 1) -> None:
        """Tras advisory lock / dentro de transacción. 409 si se supera el tope del día."""
        if nuevas <= 0:
            return
        total = self._borradores_radar_hoy(empresa_id, sucursal_id)
        if total + nuevas > MAX_BORRADORES_RADAR_DIA:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Este local ya tiene {total} borrador(es) de compra del radar hoy "
                    f"y el máximo permitido es {MAX_BORRADORES_RADAR_DIA}. No se creó ninguno."
                ),
            )

    def preparar_orden_compra(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        proveedor_id: str,
        lineas: list[dict],
        clave: str | None = None,
    ) -> dict:
        """Crea orden en borrador con proveedor e ítems prellenados. No aprueba ni envía."""
        try:
            actor.exigir("crear_orden", empresa_id, sucursal_id)
        except Denegado:
            actor.exigir("aprobar_orden", empresa_id, sucursal_id)
            actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        if not lineas:
            raise TransicionInvalida("la orden necesita al menos una línea")
        # Pack comercial en servidor (no confiar ciegamente en la cantidad del cliente).
        lineas_pack = self._lineas_con_pack_compra(empresa_id, lineas)
        abast = Abastecimiento(self.c)
        with self.c.transaction():
            # Candado por empresa+sucursal+día para el tope acumulado
            self.c.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                (f"radar-oc:{empresa_id}", sucursal_id),
            )
            self._exigir_cupo_borradores(empresa_id, sucursal_id, 1)

            def operacion():
                orden_id = abast._insertar_orden(
                    actor, empresa_id, sucursal_id, proveedor_id, lineas_pack,
                    canal="directo", origen="sugerida",
                )
                return {"orden_id": orden_id, "estado": "borrador"}

            resultado = abast._ejecutar(
                actor, empresa_id, clave, "crear_orden",
                {"sucursal": sucursal_id, "proveedor": proveedor_id, "lineas": lineas_pack,
                 "desde": "inteligencia_comercial"},
                operacion,
            )
        return {
            **resultado,
            "proveedor_id": proveedor_id,
            "redirigir": (
                f"/bodega?grupo=compras&pestana=compras&orden={resultado['orden_id']}"
            ),
            "mensaje": (
                f"Borrador de orden {resultado['orden_id']} listo. "
                "Revísala en Bodega / Compras; no se envió al proveedor."
            ),
        }

    def preparar_ordenes_lote(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        clave: str | None = None,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
    ) -> dict:
        """Genera un borrador por proveedor con los ítems que tienen proveedor interno."""
        try:
            actor.exigir("crear_orden", empresa_id, sucursal_id)
        except Denegado:
            actor.exigir("aprobar_orden", empresa_id, sucursal_id)
            actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)

        items, _, _meta = self._armar_items_compra(
            empresa_id, sucursal_id,
            dias_cobertura=dias_cobertura,
            productos_contexto=None,
            incluir_donde_comprar=False,
        )
        por_prov: dict[str, list[dict]] = {}
        nombres: dict[str, str] = {}
        for it in items:
            mp = it.get("mejor_proveedor")
            if not mp or not mp.get("proveedor_id"):
                continue
            pid = mp["proveedor_id"]
            nombres[pid] = mp.get("proveedor") or pid
            # Items ya pasan por enriquecer_item_compra en _armar_items_compra.
            cant_pack = it.get("cantidad_compra_base")
            if cant_pack is None:
                cant_pack = it["cantidad_sugerida"]
            por_prov.setdefault(pid, []).append({
                "insumo_id": it["insumo_id"],
                "cantidad": cant_pack,
                "precio_unitario_clp": it.get("mejor_precio_unitario_clp"),
            })
        if not por_prov:
            raise TransicionInvalida("no hay insumos con proveedor registrado para generar borradores")

        n_nuevas = len(por_prov)
        abast = Abastecimiento(self.c)
        creadas = []
        with self.c.transaction():
            self.c.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                (f"radar-oc:{empresa_id}", sucursal_id),
            )
            self._exigir_cupo_borradores(empresa_id, sucursal_id, n_nuevas)

            def operacion():
                out = []
                for i, (pid, lineas) in enumerate(por_prov.items()):
                    orden_id = abast._insertar_orden(
                        actor, empresa_id, sucursal_id, pid, lineas,
                        canal="directo", origen="sugerida",
                    )
                    out.append({
                        "orden_id": orden_id,
                        "estado": "borrador",
                        "proveedor_id": pid,
                        "proveedor": nombres[pid],
                        "lineas": len(lineas),
                    })
                return {"ordenes": out}

            # Idempotencia a nivel lote
            resultado = abast._ejecutar(
                actor, empresa_id, clave, "crear_ordenes_lote_radar",
                {"sucursal": sucursal_id, "proveedores": list(por_prov.keys()),
                 "desde": "inteligencia_comercial_lote"},
                operacion,
            )
            creadas = resultado.get("ordenes") or []

        return {
            **resultado,
            "creadas": len(creadas),
            "omitidos_sin_proveedor": sum(1 for it in items if not it.get("mejor_proveedor")),
            "mensaje": (
                f"Se crearon {len(creadas)} borrador(es) agrupados por proveedor. "
                "Revísalos en Bodega / Compras; no se enviaron."
            ),
            "tope_diario": MAX_BORRADORES_RADAR_DIA,
        }


def etiqueta_estado_insumo(estado: str | None) -> str:
    if estado == "sin_conteo":
        return "Sin conteo inicial"
    if estado == "agotado":
        return "Agotado"
    if estado == "bajo_minimo":
        return "Bajo mínimo"
    if estado == "ok":
        return "Stock OK"
    return "Sin dato"


def semaforo_emoji(estado: str | None) -> str:
    if estado == "ok":
        return "🟢"
    if estado in ("bajo_minimo", "stock_bajo"):
        return "🟡"
    if estado in ("agotado", "sin_stock"):
        return "🔴"
    if estado == "sin_conteo":
        return "⚪"
    return "⚪"
