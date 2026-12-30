"""Inteligencia comercial interna y estadísticas de ventas (RF-075, RF-053, SDD-12 CA-12.01, D-14).

Construye métricas exclusivamente desde el núcleo real (ventas liquidadas, devoluciones/bajas, salidas de inventario,
kardex y carta) sin alterar datos operativos:
* SDD-12 (CA-12.01): calcula unidades netas, ventas netas, margen de contribución de referencia (usando el precio y
  el costo congelados en cada transacción histórica: un cambio posterior de precio o costo no altera períodos pasados),
  rotación, merma, disponibilidad y demanda por producto, sucursal, período, canal y hora. Separa explícitamente
  venta, consumo, devoluciones y cobranza diferida (nunca contabiliza cobranza diferida como venta nueva). Expone
  denominador, origen, cobertura y datos faltantes; el ranking incluye productos disponibles sin ventas y distingue
  baja rotación de quiebre de stock.
* D-14 (RF-053 / RF-080): estadísticas de ventas por día, semana, mes, hora y tipo (estación), en unidades y dinero,
  con ranking, SIN descuentos ni devoluciones (caja, contabilidad e inventario sí los registran).
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from .. import formato_numerico
from .fidelizacion_ledger import saldo_vigente_sql
from ..core.permisos import Actor, NoEncontrado
from .operacion import Nucleo, TransicionInvalida

ZONA_CHILE = ZoneInfo("America/Santiago")
AGRUPACIONES_D14 = ("dia", "semana", "mes", "hora", "tipo")
CANALES_VALIDOS = ("pos", "qr_publico", "virtual", "credito")
INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _celda(valor) -> str:
    """Neutraliza celdas que una planilla interpretaría como fórmula (CSV injection)."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, (int, float, Decimal)):
        return formato_numerico.numero_archivo(valor, formato_numerico.actual())
    texto = str(valor)
    if texto[:1] in INICIO_FORMULA:
        return "'" + texto
    return texto


def _rango_fechas(desde: date | None, hasta: date | None) -> tuple[datetime, datetime, str, str]:
    hoy = datetime.now(ZONA_CHILE).date()
    d_ini = desde or (hoy - timedelta(days=29))
    d_fin = hasta or hoy
    if d_fin < d_ini:
        raise TransicionInvalida("la fecha 'hasta' no puede ser anterior a 'desde'")
    if (d_fin - d_ini).days > 366:
        raise TransicionInvalida("el período consultado no puede superar 366 días")
    ini_dt = datetime.combine(d_ini, time.min, tzinfo=ZONA_CHILE)
    fin_dt = datetime.combine(d_fin + timedelta(days=1), time.min, tzinfo=ZONA_CHILE)
    return ini_dt, fin_dt, d_ini.isoformat(), d_fin.isoformat()


def _q2(valor: Decimal) -> str:
    return str(valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class InteligenciaInterna(Nucleo):
    """Consultas reproducibles de inteligencia comercial interna (SDD-12) y estadísticas D-14."""

    def _verificar_sucursal(self, empresa_id: str, sucursal_id: str) -> None:
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

    def _canal_expr(self) -> str:
        return (
            "CASE "
            "WHEN EXISTS (SELECT 1 FROM pedidos_publicos pp WHERE pp.empresa_id = cu.empresa_id AND pp.cuenta_id = cu.id) THEN 'qr_publico' "
            "WHEN cu.modalidad = 'virtual' THEN 'virtual' "
            "WHEN cu.modalidad = 'credito' THEN 'credito' "
            "ELSE 'pos' END"
        )

    def _stock_por_insumo(self, empresa_id: str, sucursal_id: str) -> dict[str, Decimal]:
        return {
            ins: Decimal(saldo)
            for ins, saldo in self.c.execute(
                "SELECT insumo_id, COALESCE(sum(cantidad), 0) FROM movimientos_kardex "
                "WHERE empresa_id = %s AND sucursal_id = %s GROUP BY insumo_id",
                (empresa_id, sucursal_id),
            ).fetchall()
        }

    def _productos_sucursal(self, empresa_id: str, sucursal_id: str) -> dict[str, dict]:
        filas = self.c.execute(
            "SELECT c.producto_id, p.nombre, c.version, c.disponible, p.activo, v.estacion, v.precio_clp "
            "FROM carta_sucursal c "
            "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
            "JOIN producto_versiones v ON v.empresa_id = c.empresa_id AND v.producto_id = c.producto_id AND v.version = c.version "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s "
            "AND NOT EXISTS (SELECT 1 FROM titulares_venta t WHERE t.empresa_id = p.empresa_id AND t.id = p.titular_id AND t.tipo = 'tercero') "
            "ORDER BY c.producto_id",
            (empresa_id, sucursal_id),
        ).fetchall()
        recetas: dict[tuple[str, int], list[tuple[str, Decimal]]] = {}
        for pid, ver, ins, cant in self.c.execute(
            "SELECT r.producto_id, r.version, r.insumo_id, r.cantidad "
            "FROM receta_lineas r "
            "JOIN carta_sucursal c ON c.empresa_id = r.empresa_id AND c.producto_id = r.producto_id AND c.version = r.version "
            "WHERE r.empresa_id = %s AND c.sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchall():
            recetas.setdefault((pid, ver), []).append((ins, Decimal(cant)))
        stock = self._stock_por_insumo(empresa_id, sucursal_id)
        out: dict[str, dict] = {}
        for pid, nombre, ver, disponible, activo, estacion, precio_actual in filas:
            rec = recetas.get((pid, ver), [])
            insumos_quiebre = [ins for ins, cant in rec if stock.get(ins, Decimal(0)) < cant]
            out[pid] = {
                "producto_id": pid,
                "nombre": nombre,
                "estacion": estacion,
                "precio_vigente_clp": precio_actual,
                "disponible_carta": bool(disponible and activo),
                "tiene_receta": bool(rec),
                "quiebre_stock": bool(disponible and activo and insumos_quiebre),
                "insumos_sin_stock": insumos_quiebre,
            }
        return out

    def reporte_comercial(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        desde: date | None = None,
        hasta: date | None = None,
        canal: str | None = None,
        hora: int | None = None,
        estacion: str | None = None,
    ) -> dict:
        """Reporte integral SDD-12 (CA-12.01) por sucursal y período, con trazabilidad y cobertura."""
        actor.exigir("ver_inteligencia_interna", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        if canal is not None and canal not in CANALES_VALIDOS:
            raise TransicionInvalida("canal inválido")
        if hora is not None and (isinstance(hora, bool) or not isinstance(hora, int) or not (0 <= hora <= 23)):
            raise TransicionInvalida("la hora debe ser un entero entre 0 y 23")
        if estacion is not None and estacion not in ("barra", "cocina", "vitrina"):
            raise TransicionInvalida("estación inválida")

        ini_dt, fin_dt, desde_iso, hasta_iso = _rango_fechas(desde, hasta)
        dias_periodo = max(1, (date.fromisoformat(hasta_iso) - date.fromisoformat(desde_iso)).days + 1)
        catalogo = self._productos_sucursal(empresa_id, sucursal_id)

        # Unidades vendidas en cuentas liquidadas o entregadas (excluyendo cuentas anuladas y crédito diferido de venta ordinaria).
        # Cada unidad conserva su precio congelado en `lineas_cuenta.precio_unitario_clp` y su costo congelado en `movimientos_kardex`.
        canal_sql = self._canal_expr()
        filas_u = self.c.execute(
            f"SELECT u.id, l.producto_id, p.nombre, l.producto_version, l.precio_unitario_clp, u.estacion, u.estado, "
            f"cu.modalidad, {canal_sql} AS canal, COALESCE(cu.liquidada_en, l.creado_en) AS fecha_evento "
            f"FROM unidades_consumo u "
            f"JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
            f"JOIN cuentas cu ON cu.empresa_id = u.empresa_id AND cu.id = u.cuenta_id "
            f"JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            f"WHERE u.empresa_id = %s AND u.sucursal_id = %s "
            f"AND cu.estado <> 'anulada' "
            f"AND COALESCE(l.titular_id, 'fadwa') NOT IN (SELECT t.id FROM titulares_venta t WHERE t.empresa_id = l.empresa_id AND t.tipo = 'tercero') "
            f"AND (cu.estado = 'liquidada' OR (cu.modalidad = 'virtual' AND u.estado = 'entregada')) "
            f"AND u.estado <> 'cancelada' "
            f"AND COALESCE(cu.liquidada_en, l.creado_en) >= %s AND COALESCE(cu.liquidada_en, l.creado_en) < %s",
            (empresa_id, sucursal_id, ini_dt, fin_dt),
        ).fetchall()

        # Costo histórico real congelado por unidad de consumo vía salidas_inventario -> movimientos_kardex.
        costos_unidad: dict[str, tuple[Decimal, bool]] = {}
        for uid, costo_total, n_nulos, n_movs in self.c.execute(
            "SELECT s.unidad_id, COALESCE(sum(-mk.cantidad * mk.costo_unitario_clp), 0), "
            "count(*) FILTER (WHERE mk.costo_unitario_clp IS NULL), count(*) "
            "FROM salidas_inventario s "
            "JOIN movimientos_kardex mk ON mk.empresa_id = s.empresa_id AND mk.salida_id = s.id "
            "WHERE s.empresa_id = %s AND s.sucursal_id = %s "
            "GROUP BY s.unidad_id",
            (empresa_id, sucursal_id),
        ).fetchall():
            costos_unidad[uid] = (Decimal(costo_total), n_movs > 0 and n_nulos == 0)

        # Cobranza diferida (pagos confirmados de cuentas de crédito en el período): NUNCA se mezcla con venta nueva.
        cobranza_row = self.c.execute(
            "SELECT COALESCE(sum(p.aplicado_clp), 0), count(*) FROM pagos p "
            "JOIN cuentas cu ON cu.empresa_id = p.empresa_id AND cu.id = p.cuenta_id "
            "WHERE p.empresa_id = %s AND p.sucursal_id = %s AND cu.modalidad = 'credito' "
            "AND p.estado = 'confirmado' AND COALESCE(p.confirmado_en, p.creado_en) >= %s "
            "AND COALESCE(p.confirmado_en, p.creado_en) < %s",
            (empresa_id, sucursal_id, ini_dt, fin_dt),
        ).fetchone()
        cobranza_diferida_clp, cobranza_pagos = int(cobranza_row[0]), int(cobranza_row[1])

        # Consumo de inventario (salidas) y merma del período.
        consumo_rows = self.c.execute(
            "SELECT causa, COALESCE(sum(-cantidad), 0), COALESCE(sum(-cantidad * costo_unitario_clp), 0), "
            "count(*) FILTER (WHERE costo_unitario_clp IS NULL), count(*) "
            "FROM movimientos_kardex "
            "WHERE empresa_id = %s AND sucursal_id = %s AND cantidad < 0 "
            "AND creado_en >= %s AND creado_en < %s GROUP BY causa",
            (empresa_id, sucursal_id, ini_dt, fin_dt),
        ).fetchall()
        consumo_por_causa = {}
        merma_unidades = Decimal(0)
        merma_clp: Decimal | None = Decimal(0)
        merma_sin_costo = False
        for causa, cant, monto, n_nulos, n_tot in consumo_rows:
            consumo_por_causa[causa] = {
                "unidades_insumo": str(Decimal(cant).normalize()),
                "costo_clp": None if n_nulos > 0 else int(Decimal(monto).quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
                "movimientos": int(n_tot),
                "movimientos_sin_costo": int(n_nulos),
            }
            if causa == "merma":
                merma_unidades += Decimal(cant)
                if n_nulos > 0:
                    merma_sin_costo = True
                elif merma_clp is not None:
                    merma_clp += Decimal(monto)
        if merma_sin_costo:
            merma_clp = None

        por_prod: dict[str, dict] = {}
        for pid, meta in catalogo.items():
            por_prod[pid] = {
                "producto_id": pid,
                "nombre": meta["nombre"],
                "estacion": meta["estacion"],
                "unidades_brutas": 0,
                "unidades_devueltas": 0,
                "unidades_netas": 0,
                "ventas_brutas_clp": 0,
                "devoluciones_clp": 0,
                "ventas_netas_clp": 0,
                "costo_historico_clp": Decimal(0),
                "unidades_con_costo": 0,
                "unidades_sin_costo": 0,
                "disponible_carta": meta["disponible_carta"],
                "quiebre_stock": meta["quiebre_stock"],
                "insumos_sin_stock": meta["insumos_sin_stock"],
            }

        unidades_filtradas_totales = 0
        unidades_con_costo_totales = 0
        datos_faltantes: set[str] = set()

        for uid, pid, nombre, _ver, precio, est, estado_u, modalidad, ch, fecha_ev in filas_u:
            # Excluir cuentas de crédito del ingreso de venta ordinaria; se reportan en bloque de cobranza/crédito.
            if modalidad == "credito" and canal != "credito":
                continue
            if canal is not None and ch != canal:
                continue
            if estacion is not None and est != estacion:
                continue
            hora_local = fecha_ev.astimezone(ZONA_CHILE).hour
            if hora is not None and hora_local != hora:
                continue

            entry = por_prod.setdefault(pid, {
                "producto_id": pid, "nombre": nombre, "estacion": est,
                "unidades_brutas": 0, "unidades_devueltas": 0, "unidades_netas": 0,
                "ventas_brutas_clp": 0, "devoluciones_clp": 0, "ventas_netas_clp": 0,
                "costo_historico_clp": Decimal(0), "unidades_con_costo": 0, "unidades_sin_costo": 0,
                "disponible_carta": False, "quiebre_stock": False, "insumos_sin_stock": [],
            })
            entry["unidades_brutas"] += 1
            entry["ventas_brutas_clp"] += int(precio)
            if estado_u == "baja":
                entry["unidades_devueltas"] += 1
                entry["devoluciones_clp"] += int(precio)
            else:
                entry["unidades_netas"] += 1
                entry["ventas_netas_clp"] += int(precio)
                unidades_filtradas_totales += 1
                costo_info = costos_unidad.get(uid)
                if costo_info is not None and costo_info[1]:
                    entry["costo_historico_clp"] += costo_info[0]
                    entry["unidades_con_costo"] += 1
                    unidades_con_costo_totales += 1
                else:
                    entry["unidades_sin_costo"] += 1
                    datos_faltantes.add("costo_historico_desconocido_en_algunas_unidades")

        if estacion is not None:
            por_prod = {k: v for k, v in por_prod.items() if v["estacion"] == estacion}

        ranking: list[dict] = []
        for entry in por_prod.values():
            if entry["quiebre_stock"]:
                estado_disp = "quiebre_stock"
            elif not entry["disponible_carta"]:
                estado_disp = "no_disponible"
            elif entry["unidades_netas"] == 0:
                estado_disp = "disponible_sin_ventas"
            else:
                estado_disp = "disponible"

            if entry["unidades_netas"] > 0 and entry["unidades_sin_costo"] == 0:
                costo_int = int(entry["costo_historico_clp"].quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                margen_clp: int | None = entry["ventas_netas_clp"] - costo_int
                margen_pct: str | None = (
                    _q2(Decimal(margen_clp) * Decimal(100) / Decimal(entry["ventas_netas_clp"]))
                    if entry["ventas_netas_clp"] > 0 else None
                )
            else:
                costo_int = None
                margen_clp = None
                margen_pct = None

            rotacion_diaria = _q2(Decimal(entry["unidades_netas"]) / Decimal(dias_periodo))
            ranking.append({
                "producto_id": entry["producto_id"],
                "nombre": entry["nombre"],
                "estacion": entry["estacion"],
                "unidades_brutas": entry["unidades_brutas"],
                "unidades_devueltas": entry["unidades_devueltas"],
                "unidades_netas": entry["unidades_netas"],
                "ventas_brutas_clp": entry["ventas_brutas_clp"],
                "devoluciones_clp": entry["devoluciones_clp"],
                "ventas_netas_clp": entry["ventas_netas_clp"],
                "costo_historico_clp": costo_int,
                "margen_contribucion_ref_clp": margen_clp,
                "margen_contribucion_pct": margen_pct,
                "rotacion_diaria": rotacion_diaria,
                "disponibilidad": estado_disp,
                "insumos_sin_stock": entry["insumos_sin_stock"],
            })

        ranking.sort(key=lambda x: (-x["unidades_netas"], -x["ventas_netas_clp"], x["producto_id"]))
        for idx, item in enumerate(ranking, start=1):
            item["posicion"] = idx

        cobertura_costo_pct = (
            _q2(Decimal(unidades_con_costo_totales) * Decimal(100) / Decimal(unidades_filtradas_totales))
            if unidades_filtradas_totales > 0 else None   # sin ventas no hay cobertura que medir: antes decía 100.00
        )
        if merma_sin_costo:
            datos_faltantes.add("costo_merma_desconocido")

        totales = {
            "unidades_brutas": sum(r["unidades_brutas"] for r in ranking),
            "unidades_devueltas": sum(r["unidades_devueltas"] for r in ranking),
            "unidades_netas": sum(r["unidades_netas"] for r in ranking),
            "ventas_brutas_clp": sum(r["ventas_brutas_clp"] for r in ranking),
            "devoluciones_clp": sum(r["devoluciones_clp"] for r in ranking),
            "ventas_netas_clp": sum(r["ventas_netas_clp"] for r in ranking),
            "margen_contribucion_ref_clp": (
                sum(r["margen_contribucion_ref_clp"] for r in ranking if r["margen_contribucion_ref_clp"] is not None)
                if all(r["margen_contribucion_ref_clp"] is not None for r in ranking if r["unidades_netas"] > 0)
                else None
            ),
            "cobranza_diferida_clp": cobranza_diferida_clp,
            "cobranza_diferida_pagos": cobranza_pagos,
            "merma_unidades": str(merma_unidades.normalize() if merma_unidades else Decimal(0)),
            "merma_clp": None if merma_clp is None else int(merma_clp.quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
        }

        # Clientes / Club Fadwa sobre toda la operación (mesas + mostrador + web).
        filas_cli = self.c.execute(
            "SELECT c.id, c.socio_fidelizacion_id, c.pagado_clp, "
            "EXISTS (SELECT 1 FROM pedidos_web_contacto pw "
            "        WHERE pw.empresa_id = c.empresa_id AND ("
            "          pw.cuenta_id = c.id"
            "          OR EXISTS ("
            "            SELECT 1 FROM cuentas origen"
            "            WHERE origen.empresa_id = c.empresa_id"
            "              AND origen.cuenta_unida_en_id = c.id"
            "              AND pw.cuenta_id = origen.id"
            "          )"
            "        )) AS es_web, "
            "c.mesa_id "
            "FROM cuentas c "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND c.estado = 'liquidada' "
            "AND c.liquidada_en >= %s AND c.liquidada_en < %s",
            (empresa_id, sucursal_id, ini_dt, fin_dt),
        ).fetchall()
        club_rows = [r for r in filas_cli if r[1]]
        nuevos_rows = [r for r in filas_cli if not r[1]]
        venta_club = sum(int(r[2] or 0) for r in club_rows)
        venta_nuevos = sum(int(r[2] or 0) for r in nuevos_rows)
        venta_cli = venta_club + venta_nuevos
        por_socio: dict[str, dict] = {}
        for _, sid, pagado, *_rest in club_rows:
            agg = por_socio.setdefault(sid, {"visitas": 0, "gasto_clp": 0})
            agg["visitas"] += 1
            agg["gasto_clp"] += int(pagado or 0)
        recurrentes = sum(1 for a in por_socio.values() if a["visitas"] >= 2)
        top = []
        if por_socio:
            nombres = {
                r[0]: r for r in self.c.execute(
                    f"SELECT id, nombre, nivel, {saldo_vigente_sql()} FROM fidelizacion_socios "
                    "WHERE empresa_id = %s AND id = ANY(%s)",
                    (empresa_id, list(por_socio.keys())),
                ).fetchall()
            }
            for sid, agg in sorted(por_socio.items(), key=lambda x: -x[1]["gasto_clp"])[:10]:
                info = nombres.get(sid)
                top.append({
                    "socio_id": sid,
                    "nombre": _celda(info[1]) if info else "Socio Club",
                    "nivel": info[2] if info else None,
                    "saldo_puntos": int(info[3] or 0) if info else None,
                    "visitas": agg["visitas"],
                    "gasto_clp": agg["gasto_clp"],
                })
        clientes_club = {
            "ventas_club": len(club_rows),
            "ventas_nuevos": len(nuevos_rows),
            "pct_ventas_club": round(100.0 * venta_club / venta_cli, 1) if venta_cli else None,
            "ticket_club_clp": round(venta_club / len(club_rows), 0) if club_rows else None,
            "ticket_nuevos_clp": round(venta_nuevos / len(nuevos_rows), 0) if nuevos_rows else None,
            "tasa_recurrencia_pct": round(100.0 * recurrentes / len(por_socio), 1) if por_socio else None,
            "top_clientes": top,
            "canales": {
                "salon": sum(1 for r in filas_cli if r[4] and not r[3]),
                "mostrador": sum(1 for r in filas_cli if not r[4] and not r[3]),
                "web": sum(1 for r in filas_cli if r[3]),
            },
        }

        return {
            "sucursal_id": sucursal_id,
            "periodo": {"desde": desde_iso, "hasta": hasta_iso, "dias": dias_periodo, "zona": "America/Santiago"},
            "filtros": {"canal": canal, "hora": hora, "estacion": estacion},
            "separacion": {
                "ventas_liquidadas_clp": totales["ventas_netas_clp"],
                "devoluciones_clp": totales["devoluciones_clp"],
                "cobranza_diferida_clp": cobranza_diferida_clp,
                "cobranza_excluida_de_ventas": True,
                "consumo_inventario": consumo_por_causa,
            },
            "totales": totales,
            "ranking": ranking,
            "clientes_club": clientes_club,
            "metadatos": {
                "denominador": f"{dias_periodo} días en período; {len(ranking)} productos en catálogo/período",
                "origen": "cuentas+lineas_cuenta+unidades_consumo+salidas_inventario+movimientos_kardex",
                "cobertura_costo_pct": cobertura_costo_pct,
                "datos_faltantes": sorted(datos_faltantes),
            },
        }

    def estadisticas_d14(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        agrupar_por: str = "dia",
        desde: date | None = None,
        hasta: date | None = None,
    ) -> dict:
        """Estadísticas de ventas D-14 (RF-053 / RF-080): por día, semana, mes, hora y tipo, en unidades y dinero,
        con ranking. Regla aprobada: SIN descuentos ni devoluciones."""
        actor.exigir("ver_inteligencia_interna", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        if agrupar_por not in AGRUPACIONES_D14:
            raise TransicionInvalida(f"agrupar_por debe ser uno de {AGRUPACIONES_D14}")
        ini_dt, fin_dt, desde_iso, hasta_iso = _rango_fechas(desde, hasta)

        filas = self.c.execute(
            "SELECT l.producto_id, p.nombre, u.estacion, l.precio_unitario_clp, COALESCE(cu.liquidada_en, l.creado_en) "
            "FROM unidades_consumo u "
            "JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
            "JOIN cuentas cu ON cu.empresa_id = u.empresa_id AND cu.id = u.cuenta_id "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "WHERE u.empresa_id = %s AND u.sucursal_id = %s "
            "AND cu.estado = 'liquidada' AND cu.modalidad <> 'credito' "
            "AND COALESCE(l.titular_id, 'fadwa') NOT IN (SELECT t.id FROM titulares_venta t WHERE t.empresa_id = l.empresa_id AND t.tipo = 'tercero') "
            "AND u.estado <> 'cancelada' "
            "AND COALESCE(cu.liquidada_en, l.creado_en) >= %s AND COALESCE(cu.liquidada_en, l.creado_en) < %s",
            (empresa_id, sucursal_id, ini_dt, fin_dt),
        ).fetchall()

        buckets: dict[str, dict] = {}
        por_producto: dict[str, dict] = {}
        for pid, nombre, est, precio, fecha_ev in filas:
            local = fecha_ev.astimezone(ZONA_CHILE)
            if agrupar_por == "dia":
                clave = local.date().isoformat()
            elif agrupar_por == "semana":
                iso = local.isocalendar()
                clave = f"{iso.year}-W{iso.week:02d}"
            elif agrupar_por == "mes":
                clave = local.strftime("%Y-%m")
            elif agrupar_por == "hora":
                clave = f"{local.hour:02d}:00"
            else:
                clave = est
            b = buckets.setdefault(clave, {"clave": clave, "unidades": 0, "ventas_clp": 0})
            b["unidades"] += 1
            b["ventas_clp"] += int(precio)

            pr = por_producto.setdefault(pid, {"producto_id": pid, "nombre": nombre, "tipo": est, "unidades": 0, "ventas_clp": 0})
            pr["unidades"] += 1
            pr["ventas_clp"] += int(precio)

        series = sorted(buckets.values(), key=lambda x: x["clave"])
        ranking = sorted(por_producto.values(), key=lambda x: (-x["unidades"], -x["ventas_clp"], x["producto_id"]))
        for idx, item in enumerate(ranking, start=1):
            item["posicion"] = idx

        return {
            "sucursal_id": sucursal_id,
            "periodo": {"desde": desde_iso, "hasta": hasta_iso, "zona": "America/Santiago"},
            "agrupar_por": agrupar_por,
            "regla_d14": "sin_descuentos_ni_devoluciones",
            "totales": {
                "unidades": sum(s["unidades"] for s in series),
                "ventas_clp": sum(s["ventas_clp"] for s in series),
            },
            "series": series,
            "ranking": ranking,
        }

    def exportar_csv(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        desde: date | None = None,
        hasta: date | None = None,
        canal: str | None = None,
    ) -> str:
        """Exporta el ranking comercial con cobertura y metadatos en CSV, auditando la exportación."""
        actor.exigir("exportar_inteligencia_interna", empresa_id, sucursal_id)
        rep = self.reporte_comercial(actor, empresa_id, sucursal_id, desde=desde, hasta=hasta, canal=canal)
        with self.c.transaction():
            self._auditar(
                actor, empresa_id, sucursal_id, "exportar_inteligencia_interna", "sucursal", sucursal_id,
                datos={"desde": rep["periodo"]["desde"], "hasta": rep["periodo"]["hasta"], "canal": canal,
                       "cobertura_costo_pct": rep["metadatos"]["cobertura_costo_pct"]},
            )
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=formato_numerico.actual().archivo_separador, lineterminator="\r\n")
        w.writerow([_celda("# origen"), _celda(rep["metadatos"]["origen"])])
        w.writerow([_celda("# periodo"), _celda(f"{rep['periodo']['desde']}..{rep['periodo']['hasta']}")])
        w.writerow([_celda("# denominador"), _celda(rep["metadatos"]["denominador"])])
        w.writerow([_celda("# cobertura_costo_pct"), _celda(rep["metadatos"]["cobertura_costo_pct"] if rep["metadatos"]["cobertura_costo_pct"] is not None else "sin ventas en el período")])
        w.writerow([_celda("# datos_faltantes"), _celda(";".join(rep["metadatos"]["datos_faltantes"]) or "ninguno")])
        w.writerow([
            "Posición", "Código", "Producto", "Estación", "Unidades brutas", "Unidades devueltas",
            "Unidades netas", "Ventas netas ($)", "Costo histórico ($)", "Margen contribución ($)",
            "Rotación diaria", "Disponibilidad",
        ])
        for r in rep["ranking"]:
            w.writerow([
                _celda(r["posicion"]), _celda(r["producto_id"]), _celda(r["nombre"]), _celda(r["estacion"]),
                _celda(r["unidades_brutas"]), _celda(r["unidades_devueltas"]), _celda(r["unidades_netas"]),
                _celda(r["ventas_netas_clp"]),
                "" if r["costo_historico_clp"] is None else _celda(r["costo_historico_clp"]),
                "" if r["margen_contribucion_ref_clp"] is None else _celda(r["margen_contribucion_ref_clp"]),
                _celda(r["rotacion_diaria"]), _celda(r["disponibilidad"]),
            ])
        return "\ufeff" + buf.getvalue()

    def filas_exportacion(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        desde: date | None = None,
        hasta: date | None = None,
        canal: str | None = None,
    ) -> tuple[list[str], list[list]]:
        """Encabezado y filas del ranking comercial (para Excel/PDF). La neutralización va en exportaciones.celda."""
        actor.exigir("exportar_inteligencia_interna", empresa_id, sucursal_id)
        rep = self.reporte_comercial(actor, empresa_id, sucursal_id, desde=desde, hasta=hasta, canal=canal)
        encabezado = [
            "Posición", "Código", "Producto", "Estación", "Unidades brutas", "Unidades devueltas",
            "Unidades netas", "Ventas netas ($)", "Costo histórico ($)", "Margen contribución ($)",
            "Rotación diaria", "Disponibilidad",
        ]
        filas = []
        for r in rep["ranking"]:
            filas.append([
                r["posicion"], r["producto_id"], r["nombre"], r["estacion"], r["unidades_brutas"],
                r["unidades_devueltas"], r["unidades_netas"], r["ventas_netas_clp"],
                "" if r["costo_historico_clp"] is None else r["costo_historico_clp"],
                "" if r["margen_contribucion_ref_clp"] is None else r["margen_contribucion_ref_clp"],
                r["rotacion_diaria"], r["disponibilidad"],
            ])
        return encabezado, filas

    def resumen_diario(self, actor: Actor, empresa_id: str, sucursal_id: str, *, fecha: date | None = None) -> dict:
        """Cinco señales accionables del día: venta vs promedio semanal, hora punta, top 5, quiebres y mermas."""
        actor.exigir("ver_inteligencia_interna", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        dia = fecha or datetime.now(ZONA_CHILE).date()
        semana_ini = dia - timedelta(days=6)
        comercial_hoy = self.reporte_comercial(actor, empresa_id, sucursal_id, desde=dia, hasta=dia)
        comercial_sem = self.reporte_comercial(actor, empresa_id, sucursal_id, desde=semana_ini, hasta=dia)
        d14_hora = self.estadisticas_d14(actor, empresa_id, sucursal_id, agrupar_por="hora", desde=dia, hasta=dia)
        venta_hoy = int(comercial_hoy["totales"]["ventas_netas_clp"] or 0)
        venta_sem = int(comercial_sem["totales"]["ventas_netas_clp"] or 0)
        promedio_semana = int(round(venta_sem / 7)) if venta_sem else 0
        hora_punta = None
        if d14_hora["series"]:
            mejor = max(d14_hora["series"], key=lambda s: (s["ventas_clp"], s["unidades"]))
            hora_punta = {"hora": mejor["clave"], "ventas_clp": mejor["ventas_clp"], "unidades": mejor["unidades"]}
        top5 = [
            {"producto_id": r["producto_id"], "nombre": r["nombre"], "unidades_netas": r["unidades_netas"],
             "ventas_netas_clp": r["ventas_netas_clp"]}
            for r in comercial_hoy["ranking"][:5] if r["unidades_netas"] > 0
        ]
        quiebres = [
            {"producto_id": r["producto_id"], "nombre": r["nombre"], "disponibilidad": r["disponibilidad"]}
            for r in comercial_hoy["ranking"]
            if r.get("disponibilidad") == "quiebre_stock" or (r.get("insumos_sin_stock") or [])
        ][:10]
        # Insumos bajo el mínimo de reposición (stock bajo operativo).
        bajo_minimo = self.c.execute(
            "SELECT i.id, i.nombre, COALESCE(sum(k.cantidad), 0), r.minimo FROM insumos i "
            "JOIN cafeteria_reposicion r ON r.empresa_id = i.empresa_id AND r.sucursal_id = %s AND r.insumo_id = i.id "
            "LEFT JOIN movimientos_kardex k ON k.empresa_id = i.empresa_id AND k.sucursal_id = r.sucursal_id "
            " AND k.insumo_id = i.id AND k.causa <> 'regularizacion' "
            "WHERE i.empresa_id = %s AND r.minimo IS NOT NULL "
            "GROUP BY i.id, i.nombre, r.minimo "
            "HAVING COALESCE(sum(k.cantidad), 0) <= r.minimo "
            "ORDER BY i.nombre LIMIT 10",
            (sucursal_id, empresa_id),
        ).fetchall()
        for iid, nom, saldo, minimo in bajo_minimo:
            if not any(q["producto_id"] == iid for q in quiebres):
                quiebres.append({
                    "producto_id": iid, "nombre": nom, "disponibilidad": "stock_bajo",
                    "saldo": float(saldo), "minimo": float(minimo),
                })
        quiebres = quiebres[:10]
        # Mermas del día (unidades).
        ini_dt = datetime.combine(dia, time.min, tzinfo=ZONA_CHILE)
        fin_dt = datetime.combine(dia + timedelta(days=1), time.min, tzinfo=ZONA_CHILE)
        merma = self.c.execute(
            "SELECT COALESCE(sum(-cantidad), 0), count(*) FROM movimientos_kardex "
            "WHERE empresa_id = %s AND sucursal_id = %s AND causa = 'merma' "
            "AND creado_en >= %s AND creado_en < %s",
            (empresa_id, sucursal_id, ini_dt, fin_dt),
        ).fetchone()
        return {
            "sucursal_id": sucursal_id,
            "fecha": dia.isoformat(),
            "venta_dia_clp": venta_hoy,
            "promedio_semana_clp": promedio_semana,
            "delta_vs_promedio_clp": venta_hoy - promedio_semana,
            "hora_punta": hora_punta,
            "top5": top5,
            "quiebres_stock": quiebres,
            "mermas_dia": {"unidades": float(merma[0] or 0), "movimientos": int(merma[1] or 0)},
        }
