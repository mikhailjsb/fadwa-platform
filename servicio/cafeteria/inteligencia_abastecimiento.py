"""Inteligencia de stock, recetas (preparados) y mejor proveedor para el panel comercial.

Cruza carta/recomendaciones con kardex real, BOM (`receta_lineas` / `receta_variante_lineas`)
e historial de `precios_compra` + proveedores. Solo lectura analítica salvo «Preparar orden
de compra», que crea un borrador vía Abastecimiento (nunca emite sola).

Textos de interfaz sin códigos internos.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, Denegado, NoEncontrado
from .abastecimiento import Abastecimiento
from .operacion import Nucleo, TransicionInvalida

ZONA = ZoneInfo("America/Santiago")
DIAS_COBERTURA_DEFAULT = 14
DIAS_COBERTURA_MAX = 30
UMBRAL_STOCK_BAJO_DIAS = 7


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


class InteligenciaAbastecimiento(Nucleo):
    """Stock + explosión de receta + ranking de proveedores para Inteligencia Comercial."""

    def _verificar_sucursal(self, empresa_id: str, sucursal_id: str) -> None:
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s",
            (empresa_id, sucursal_id),
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

    # ------------------------------------------------------------------ stock / recetas
    def stock_por_insumo(self, empresa_id: str, sucursal_id: str) -> dict[str, Decimal]:
        """Saldo físico reconocido por kardex (bodega + cocina), sin filtrar cuarentena aquí:
        el cuello de botella operativo se marca aparte si hace falta."""
        return {
            ins: Decimal(saldo)
            for ins, saldo in self.c.execute(
                "SELECT insumo_id, COALESCE(sum(cantidad), 0) FROM movimientos_kardex "
                "WHERE empresa_id = %s AND sucursal_id = %s GROUP BY insumo_id",
                (empresa_id, sucursal_id),
            ).fetchall()
        }

    def _nombres_insumos(self, empresa_id: str, ids: set[str]) -> dict[str, dict]:
        if not ids:
            return {}
        filas = self.c.execute(
            "SELECT id, nombre, unidad FROM insumos WHERE empresa_id = %s AND id = ANY(%s)",
            (empresa_id, list(ids)),
        ).fetchall()
        return {i: {"insumo_id": i, "nombre": n, "unidad": u} for i, n, u in filas}

    def _receta_base(self, empresa_id: str, producto_id: str, version: int) -> list[tuple[str, Decimal]]:
        return [
            (ins, Decimal(cant))
            for ins, cant in self.c.execute(
                "SELECT insumo_id, cantidad FROM receta_lineas "
                "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                (empresa_id, producto_id, version),
            ).fetchall()
        ]

    def _receta_variante(
        self, empresa_id: str, producto_id: str, variante_id: str,
    ) -> list[tuple[str, Decimal]]:
        return [
            (ins, Decimal(cant))
            for ins, cant in self.c.execute(
                "SELECT r.insumo_id, r.cantidad FROM receta_variante_lineas r "
                "WHERE r.empresa_id = %s AND r.producto_id = %s AND r.variante_id = %s "
                "AND r.rev = (SELECT max(x.rev) FROM receta_variante_lineas x "
                "WHERE x.empresa_id = r.empresa_id AND x.producto_id = r.producto_id "
                "AND x.variante_id = r.variante_id)",
                (empresa_id, producto_id, variante_id),
            ).fetchall()
        ]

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
        """Devuelve (porciones_disponibles, insumos_detalle, estado)."""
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
    ) -> dict:
        """Estado de stock para un producto de carta (directo o preparado)."""
        dias = max(1, min(int(dias_cobertura or DIAS_COBERTURA_DEFAULT), DIAS_COBERTURA_MAX))
        stock = stock if stock is not None else self.stock_por_insumo(empresa_id, sucursal_id)
        receta = self._receta_efectiva(empresa_id, producto_id, version, variante_id)
        meta = self._nombres_insumos(empresa_id, {i for i, _ in receta})

        tipo = "sin_receta"
        if len(receta) == 1:
            tipo = "directo"
        elif len(receta) >= 2:
            tipo = "preparado"

        porciones, detalles_raw, estado_base = self._porciones_y_cuellos(receta, stock)
        demanda_ref = demanda_proyectada_30d if demanda_proyectada_30d is not None else unidades_30d
        demanda_diaria = None
        if demanda_ref is not None and demanda_ref > 0:
            # Unidades 30d → diaria; proyección 30d también se normaliza a diaria.
            demanda_diaria = Decimal(demanda_ref) / Decimal(30)

        cobertura_dias = None
        if porciones is not None and demanda_diaria and demanda_diaria > 0:
            cobertura_dias = float(_q(Decimal(porciones) / demanda_diaria, "0.1"))

        estado = estado_base
        if estado == "ok" and cobertura_dias is not None and cobertura_dias < UMBRAL_STOCK_BAJO_DIAS:
            estado = "stock_bajo"
        elif estado == "ok" and porciones is not None and porciones > 0 and demanda_diaria is None:
            # Sin demanda conocida: stock positivo = ok; si es muy bajo en absoluto no inventamos.
            estado = "ok"

        insumos = []
        cuellos = []
        faltantes = []
        comprar_para_demanda: list[dict] = []
        porciones_objetivo = None
        base_demanda = "pos"
        if demanda_diaria and demanda_diaria > 0:
            porciones_objetivo = int(
                (demanda_diaria * Decimal(dias)).to_integral_value(rounding=ROUND_CEILING)
            )
        elif estado in ("sin_stock", "stock_bajo"):
            # Sin histórico POS no se inventa demanda de marketing: piso operativo
            # de 1 porción/día × horizonte para salir del quiebre y poder operar.
            porciones_objetivo = max(dias, 1)
            base_demanda = "piso_operativo"

        for d in detalles_raw:
            info = meta.get(d["insumo_id"]) or {
                "insumo_id": d["insumo_id"], "nombre": d["insumo_id"], "unidad": "u",
            }
            fila = {
                **info,
                "cantidad_por_porcion": float(d["cantidad_por_porcion"]),
                "stock_actual": float(d["stock_actual"]),
                "porciones_con_este": d["porciones_con_este"],
                "es_cuello": bool(d["es_cuello"]),
            }
            insumos.append(fila)
            if d["porciones_con_este"] <= 0:
                faltantes.append(info["nombre"])
            if d["es_cuello"] and (estado in ("sin_stock", "stock_bajo") or d["porciones_con_este"] == 0):
                cuellos.append(info["nombre"])

            if porciones_objetivo is not None:
                necesario = Decimal(porciones_objetivo) * d["cantidad_por_porcion"]
                falta = necesario - d["stock_actual"]
                if falta > 0:
                    comprar_para_demanda.append({
                        "insumo_id": info["insumo_id"],
                        "nombre": info["nombre"],
                        "unidad": info["unidad"],
                        "cantidad_sugerida": float(
                            falta.to_integral_value(rounding=ROUND_CEILING)
                            if info["unidad"] in ("u", "porcion")
                            else _q(falta, "0.01")
                        ),
                        "stock_actual": float(d["stock_actual"]),
                        "necesario_para_demanda": float(_q(necesario, "0.01")),
                        "base_calculo": base_demanda,
                    })

        etiqueta = self._etiqueta_stock(
            estado=estado, tipo=tipo, porciones=porciones,
            faltantes=faltantes, cuellos=cuellos, cobertura_dias=cobertura_dias,
        )
        return {
            "producto_id": producto_id,
            "producto": nombre,
            "tipo": tipo,
            "estado": estado,
            "porciones_disponibles": porciones,
            "cobertura_dias": cobertura_dias,
            "demanda_diaria": float(_q(demanda_diaria, "0.01")) if demanda_diaria else None,
            "dias_cobertura_objetivo": dias,
            "porciones_objetivo": porciones_objetivo,
            "insumos": insumos,
            "insumos_faltantes": faltantes,
            "cuellos_botella": cuellos,
            "compra_sugerida": comprar_para_demanda,
            "base_demanda": base_demanda if porciones_objetivo is not None else None,
            "etiqueta": etiqueta,
            "tiene_alerta": estado in ("sin_stock", "stock_bajo"),
        }

    @staticmethod
    def _etiqueta_stock(
        *, estado: str, tipo: str, porciones: int | None,
        faltantes: list[str], cuellos: list[str], cobertura_dias: float | None,
    ) -> str:
        if estado == "sin_dato" or tipo == "sin_receta":
            return "Sin receta · stock no evaluable"
        if estado == "sin_stock":
            if faltantes:
                if len(faltantes) == 1:
                    return f"Sin stock · falta {faltantes[0]}"
                return f"Sin stock · faltan {len(faltantes)} insumos"
            return "Sin stock"
        if estado == "stock_bajo":
            detalle = ""
            if cuellos:
                detalle = f" · falta {cuellos[0]}" if len(cuellos) == 1 else f" · cuello: {cuellos[0]}"
            elif cobertura_dias is not None:
                detalle = f" · {cobertura_dias:g} días"
            if tipo == "directo" and porciones is not None:
                return f"Stock bajo · {porciones} u{detalle}"
            if porciones is not None:
                return f"Stock bajo · {porciones} porciones{detalle}"
            return f"Stock bajo{detalle}"
        # ok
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
            )
        return out

    # ------------------------------------------------------------------ proveedores
    def ranking_proveedores(self, empresa_id: str, insumo_id: str) -> dict:
        """Ranking del menor al mayor precio unitario histórico por proveedor."""
        filas = self.c.execute(
            "SELECT DISTINCT ON (pc.proveedor_id) "
            "pc.proveedor_id, COALESCE(p.razon_social, 'Proveedor sin nombre'), "
            "pc.costo_unitario_clp, pc.vigente_desde, pc.origen, pc.referencia "
            "FROM precios_compra pc "
            "LEFT JOIN proveedores p ON p.empresa_id = pc.empresa_id AND p.id = pc.proveedor_id "
            "WHERE pc.empresa_id = %s AND pc.insumo_id = %s AND pc.proveedor_id IS NOT NULL "
            "ORDER BY pc.proveedor_id, pc.vigente_desde DESC, pc.id DESC",
            (empresa_id, insumo_id),
        ).fetchall()
        # También precios sin proveedor (referencia interna): no entran al ranking competitivo.
        comparativa = []
        for pid, nombre, costo, vigente, origen, ref in filas:
            comparativa.append({
                "proveedor_id": pid,
                "proveedor": nombre,
                "precio_unitario_clp": float(costo),
                "fecha_ultimo_precio": vigente.isoformat() if vigente else None,
                "origen": origen,
                "referencia": ref,
            })
        comparativa.sort(key=lambda x: (x["precio_unitario_clp"], x["proveedor"].casefold()))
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
                "etiqueta_mejor": None,
            }
        precios = [Decimal(str(x["precio_unitario_clp"])) for x in comparativa]
        promedio = sum(precios) / Decimal(len(precios))
        mejor = comparativa[0]
        mejor_precio = Decimal(str(mejor["precio_unitario_clp"]))
        ahorro = promedio - mejor_precio
        ahorro_pct = None
        if promedio > 0:
            ahorro_pct = float(_q(ahorro * 100 / promedio, "0.1"))
        for i, c in enumerate(comparativa):
            c["es_mejor"] = i == 0
            if promedio > 0 and i > 0:
                delta = Decimal(str(c["precio_unitario_clp"])) - mejor_precio
                c["pct_mas_caro_vs_mejor"] = float(_q(delta * 100 / mejor_precio, "0.1")) if mejor_precio else None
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
            },
            "mejor_precio_unitario_clp": float(mejor_precio),
            "fecha_ultimo_precio": mejor["fecha_ultimo_precio"],
            "precio_promedio_clp": float(_q(promedio, "0.01")),
            "ahorro_clp": float(_q(ahorro, "0.01")) if ahorro > 0 else 0.0,
            "ahorro_pct_vs_promedio": ahorro_pct if (ahorro_pct or 0) > 0 else 0.0,
            "etiqueta_mejor": etiqueta_mejor,
        }

    # ------------------------------------------------------------------ panel compra
    def panel_compra(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        dias_cobertura: int = DIAS_COBERTURA_DEFAULT,
        productos_contexto: list[dict] | None = None,
    ) -> dict:
        """Bloque «Qué comprar y mejor proveedor»: insumos en alerta con ranking y OC estimada."""
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        dias = max(1, min(int(dias_cobertura or DIAS_COBERTURA_DEFAULT), DIAS_COBERTURA_MAX))

        if productos_contexto is None:
            productos_contexto = self._carta_con_ventas(empresa_id, sucursal_id)

        evaluaciones = self.enriquecer_productos(
            empresa_id, sucursal_id, productos_contexto, dias_cobertura=dias,
        )

        # Agregar demanda de insumos desde todos los productos con alerta o con compra sugerida.
        demanda_insumo: dict[str, dict] = {}
        desbloquea: dict[str, list[dict]] = {}
        alertas_producto = []

        for pid, ev in evaluaciones.items():
            if ev.get("tiene_alerta") or ev.get("estado") in ("sin_stock", "stock_bajo"):
                alertas_producto.append(ev)
            for compra in ev.get("compra_sugerida") or []:
                iid = compra["insumo_id"]
                slot = demanda_insumo.setdefault(iid, {
                    "insumo_id": iid,
                    "nombre": compra["nombre"],
                    "unidad": compra["unidad"],
                    "cantidad_sugerida": Decimal(0),
                    "stock_actual": Decimal(str(compra["stock_actual"])),
                })
                slot["cantidad_sugerida"] += Decimal(str(compra["cantidad_sugerida"]))
                desbloquea.setdefault(iid, []).append({
                    "producto_id": pid,
                    "producto": ev.get("producto"),
                    "estado": ev.get("estado"),
                    "tipo": ev.get("tipo"),
                })

        items = []
        costo_total_mejor = Decimal(0)
        tiene_precio_completo = True
        for iid, base in sorted(demanda_insumo.items(), key=lambda kv: kv[1]["nombre"].casefold()):
            ranking = self.ranking_proveedores(empresa_id, iid)
            cant = base["cantidad_sugerida"]
            mejor_precio = ranking.get("mejor_precio_unitario_clp")
            costo_linea = None
            if mejor_precio is not None:
                costo_linea = _q(cant * Decimal(str(mejor_precio)), "1")
                costo_total_mejor += costo_linea
            else:
                tiene_precio_completo = False
            # Escala visual 0–100 relativa al más caro de la comparativa.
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
            items.append({
                "insumo_id": iid,
                "nombre": base["nombre"],
                "unidad": base["unidad"],
                "stock_actual": float(base["stock_actual"]),
                "cantidad_sugerida": float(
                    cant.to_integral_value(rounding=ROUND_CEILING)
                    if base["unidad"] in ("u", "porcion")
                    else _q(cant, "0.01")
                ),
                "desbloquea": desbloquea.get(iid) or [],
                "mejor_proveedor": ranking.get("mejor_proveedor"),
                "mejor_precio_unitario_clp": mejor_precio,
                "fecha_ultimo_precio": ranking.get("fecha_ultimo_precio"),
                "ahorro_clp": ranking.get("ahorro_clp"),
                "ahorro_pct_vs_promedio": ranking.get("ahorro_pct_vs_promedio"),
                "etiqueta_mejor": ranking.get("etiqueta_mejor"),
                "comparativa": ranking.get("comparativa") or [],
                "barra_precios": barra,
                "costo_reposicion_estimado_clp": _entero_clp(costo_linea),
                "puede_preparar_orden": bool(ranking.get("mejor_proveedor")),
            })

        items.sort(key=lambda x: (
            0 if x.get("mejor_proveedor") else 1,
            -(x.get("ahorro_pct_vs_promedio") or 0),
            x["nombre"].casefold(),
        ))

        return {
            "sucursal_id": sucursal_id,
            "dias_cobertura": dias,
            "productos_en_alerta": [
                {
                    "producto_id": e["producto_id"],
                    "producto": e.get("producto"),
                    "estado": e["estado"],
                    "tipo": e["tipo"],
                    "etiqueta": e["etiqueta"],
                    "porciones_disponibles": e.get("porciones_disponibles"),
                    "insumos_faltantes": e.get("insumos_faltantes") or [],
                }
                for e in sorted(
                    alertas_producto,
                    key=lambda x: (0 if x["estado"] == "sin_stock" else 1, (x.get("producto") or "").casefold()),
                )
            ],
            "items": items,
            "costo_total_estimado_clp": (
                _entero_clp(costo_total_mejor) if items and tiene_precio_completo else None
            ),
            "resumen": {
                "insumos_a_comprar": len(items),
                "productos_en_alerta": len(alertas_producto),
                "con_mejor_proveedor": sum(1 for i in items if i.get("mejor_proveedor")),
            },
            "nota": (
                "Cantidades para cubrir la demanda proyectada del horizonte indicado. "
                "Sin ventas POS se usa un piso operativo (1 porción/día × horizonte) solo en quiebres. "
                "«Preparar orden de compra» crea un borrador; no envía ni aprueba sola."
            ),
            "modifica_stock": False,
            "emite_orden_sola": False,
        }

    def _carta_con_ventas(self, empresa_id: str, sucursal_id: str, dias: int = 30) -> list[dict]:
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
        return [
            {
                "producto_id": pid, "nombre": nombre, "version": ver,
                "unidades_vendidas_30d": int(u),
            }
            for pid, nombre, ver, u in filas
        ]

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
            )
            out.append({**s, "stock": ev})
        return out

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
        # Administración crea órdenes; gerencia (aprueba y ve inteligencia) también puede
        # dejar un borrador desde este panel, sin emitir ni aprobar sola.
        try:
            actor.exigir("crear_orden", empresa_id, sucursal_id)
        except Denegado:
            actor.exigir("aprobar_orden", empresa_id, sucursal_id)
            actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        if not lineas:
            raise TransicionInvalida("la orden necesita al menos una línea")
        abast = Abastecimiento(self.c)
        # Inserta borrador directo (origen sugerida): gerencia puede dejar borrador
        # sin el permiso crear_orden de Administración; jamás aprueba ni envía sola.
        with self.c.transaction():
            def operacion():
                orden_id = abast._insertar_orden(
                    actor, empresa_id, sucursal_id, proveedor_id, lineas,
                    canal="directo", origen="sugerida",
                )
                return {"orden_id": orden_id, "estado": "borrador"}

            resultado = abast._ejecutar(
                actor, empresa_id, clave, "crear_orden",
                {"sucursal": sucursal_id, "proveedor": proveedor_id, "lineas": lineas,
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


def _fmt_clp(valor) -> str:
    n = int(Decimal(str(valor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return f"{n:,}".replace(",", ".")


def semaforo_emoji(estado: str | None) -> str:
    if estado == "ok":
        return "🟢"
    if estado == "stock_bajo":
        return "🟡"
    if estado == "sin_stock":
        return "🔴"
    return "⚪"
