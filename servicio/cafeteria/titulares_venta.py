"""Titulares de venta: lo que se vende en la cafetería puede ser de Fadwa o de un tercero (la Fundación), que se recauda aquí y se rinde aparte.

El mantenedor define los titulares (nombre, si es propio o de un tercero, si lleva IVA, qué documento respalda la venta); cada producto apunta
a uno; cada línea de venta congela el del momento (trigger de la migración 0165). El dinero de un tercero no es venta propia: se calcula por
turno y por mes repartiendo cada cobro en proporción al valor de lo pedido en la cuenta (así un pago mixto o con descuento queda bien dividido).
"""
from __future__ import annotations

import re
from datetime import date

from .. import iva
from ..core.permisos import Actor
from .caja import DatoInvalido, _texto

_ID = re.compile(r"^[a-z0-9_]{2,40}$")
TIPOS = ("propio", "tercero")

# Reparte cada cobro del turno entre los titulares de lo pedido, en proporción al valor de las unidades no canceladas de la cuenta.
_REPARTO = (
    "SELECT COALESCE(l.titular_id, 'fadwa') AS titular_id, l.producto_id, m.medio, m.turno_id, m.creado_en, "
    "       m.monto_clp::numeric * l.precio_unitario_clp / NULLIF(tot.suma, 0) AS monto, u.id AS unidad_id "
    "FROM caja_movimientos m "
    "JOIN pagos p ON p.empresa_id = m.empresa_id AND p.id = m.pago_id "
    "JOIN unidades_consumo u ON u.empresa_id = p.empresa_id AND u.cuenta_id = p.cuenta_id AND u.estado <> 'cancelada' "
    "JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
    "JOIN LATERAL (SELECT sum(x.precio_unitario_clp) AS suma FROM unidades_consumo y "
    "              JOIN lineas_cuenta x ON x.empresa_id = y.empresa_id AND x.id = y.linea_id "
    "              WHERE y.empresa_id = p.empresa_id AND y.cuenta_id = p.cuenta_id AND y.estado <> 'cancelada') tot ON true "
    "JOIN titulares_venta t ON t.empresa_id = l.empresa_id AND t.id = COALESCE(l.titular_id, 'fadwa') AND t.tipo = 'tercero' "
    "WHERE m.tipo IN ('cobro', 'reversa_cobro') AND {filtro}"
)


class TitularesVenta:
    def asegurar_titulares(self, empresa_id: str) -> None:
        """Siembra Fadwa y la Fundación en una empresa nueva (las existentes ya los traen de la migración)."""
        for id_, nombre, tipo in (("fadwa", "Fadwa", "propio"), ("fundacion", "Fundación", "tercero")):
            self.c.execute("INSERT INTO titulares_venta (empresa_id, id, nombre, tipo, afecta_iva, base) VALUES (%s, %s, %s, %s, true, true) "
                           "ON CONFLICT DO NOTHING", (empresa_id, id_, nombre, tipo))

    def titulares(self, actor: Actor, empresa_id: str, sucursal_id: str, *, incluir_inactivos: bool = False) -> list[dict]:
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        return self._titulares(empresa_id, incluir_inactivos=incluir_inactivos)

    def _titulares(self, empresa_id: str, *, incluir_inactivos: bool = False) -> list[dict]:
        self.asegurar_titulares(empresa_id)
        filas = self.c.execute(
            "SELECT id, nombre, tipo, afecta_iva, documento, activo, base FROM titulares_venta WHERE empresa_id = %s"
            + ("" if incluir_inactivos else " AND activo") + " ORDER BY tipo, nombre", (empresa_id,)).fetchall()
        return [{"titular_id": i, "nombre": n, "tipo": t, "afecta_iva": a, "documento": d, "activo": ac, "base": b} for i, n, t, a, d, ac, b in filas]

    def definir_titular(self, actor: Actor, empresa_id: str, titular_id: str, nombre: str, *, tipo: str | None = None,
                        afecta_iva: bool | None = None, documento: str | None = None, activo: bool | None = None) -> dict:
        """Crea o cambia un titular. Los de fábrica (Fadwa y la Fundación) se renombran y se ajustan, pero no cambian de tipo; Fadwa no se desactiva."""
        actor.exigir("configurar_estructura", empresa_id, None)
        if not isinstance(titular_id, str) or not _ID.match(titular_id):
            raise DatoInvalido("el identificador del titular: 2 a 40 letras minúsculas, números o guion bajo")
        nombre = _texto(nombre, "el nombre del titular", 80, requerido=True)
        documento = _texto(documento, "el documento", 200)
        with self.c.transaction():
            self.asegurar_titulares(empresa_id)
            previo = self.c.execute("SELECT base, tipo, afecta_iva, documento, activo FROM titulares_venta WHERE empresa_id = %s AND id = %s FOR UPDATE",
                                    (empresa_id, titular_id)).fetchone()
            if previo is None:
                if tipo not in TIPOS:
                    raise DatoInvalido("indica si el titular es «propio» o «tercero»")
                self.c.execute("INSERT INTO titulares_venta (empresa_id, id, nombre, tipo, afecta_iva, documento, activo, base) VALUES (%s, %s, %s, %s, %s, %s, %s, false)",
                               (empresa_id, titular_id, nombre, tipo, True if afecta_iva is None else bool(afecta_iva), documento, True if activo is None else bool(activo)))
                accion = "crear"
            else:
                base, tipo_previo, iva_previo, doc_previo, activo_previo = previo
                if tipo not in (None, tipo_previo):
                    if base:
                        raise DatoInvalido("un titular de fábrica no cambia de tipo")
                    if tipo not in TIPOS:
                        raise DatoInvalido("el tipo es «propio» o «tercero»")
                    if self.c.execute("SELECT 1 FROM productos_venta WHERE empresa_id = %s AND titular_id = %s LIMIT 1", (empresa_id, titular_id)).fetchone():
                        raise DatoInvalido("hay productos con este titular: pásalos a otro antes de cambiar su tipo")
                if titular_id == "fadwa" and activo is False:
                    raise DatoInvalido("Fadwa es el titular por defecto y no se desactiva")
                if activo is False and self.c.execute("SELECT 1 FROM productos_venta WHERE empresa_id = %s AND titular_id = %s LIMIT 1", (empresa_id, titular_id)).fetchone():
                    raise DatoInvalido("hay productos con este titular: pásalos a otro antes de desactivarlo")
                self.c.execute("UPDATE titulares_venta SET nombre = %s, tipo = %s, afecta_iva = %s, documento = %s, activo = %s WHERE empresa_id = %s AND id = %s",
                               (nombre, tipo or tipo_previo, iva_previo if afecta_iva is None else bool(afecta_iva),
                                doc_previo if documento is None else documento, activo_previo if activo is None else bool(activo), empresa_id, titular_id))
                accion = "cambiar"
            self._auditar(actor, empresa_id, None, f"{accion}_titular_venta", "titular_venta", titular_id, nombre)
        return next(t for t in self._titulares(empresa_id, incluir_inactivos=True) if t["titular_id"] == titular_id)

    def productos_con_titular(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        filas = self.c.execute("SELECT id, nombre, titular_id FROM productos_venta WHERE empresa_id = %s AND activo ORDER BY nombre", (empresa_id,)).fetchall()
        return [{"producto_id": i, "nombre": n, "titular_id": t} for i, n, t in filas]

    def asignar_titular(self, actor: Actor, empresa_id: str, producto_id: str, titular_id: str) -> dict:
        """A quién pertenece un producto. Rige para lo que se venda desde ahora; lo vendido antes conserva su titular."""
        actor.exigir("configurar_estructura", empresa_id, None)
        with self.c.transaction():
            self.asegurar_titulares(empresa_id)
            if self.c.execute("SELECT 1 FROM titulares_venta WHERE empresa_id = %s AND id = %s AND activo", (empresa_id, titular_id)).fetchone() is None:
                raise DatoInvalido("ese titular no existe o está desactivado")
            anterior = self.c.execute("SELECT titular_id, nombre FROM productos_venta WHERE empresa_id = %s AND id = %s FOR UPDATE", (empresa_id, producto_id)).fetchone()
            if anterior is None:
                raise DatoInvalido("ese producto no existe")
            if anterior[0] != titular_id:
                self.c.execute("UPDATE productos_venta SET titular_id = %s WHERE empresa_id = %s AND id = %s", (titular_id, empresa_id, producto_id))
                self._auditar(actor, empresa_id, None, "asignar_titular_producto", "producto", producto_id, anterior[1],
                              datos={"antes": anterior[0], "despues": titular_id})
        return {"producto_id": producto_id, "titular_id": titular_id}

    # ------------------------------------------------------------------ dinero de terceros
    def terceros_del_turno(self, empresa_id: str, turno: dict) -> list[dict]:
        """Lo cobrado en el turno por productos de terceros (en el POS), por titular y por medio de pago."""
        reparto = _REPARTO.format(filtro=self._FILTRO_TURNO)
        parametros = self._parametros_turno(empresa_id, turno)
        filas = self.c.execute(
            f"SELECT r.titular_id, t.nombre, r.medio, round(sum(r.monto)) FROM ({reparto}) r "
            "JOIN titulares_venta t ON t.empresa_id = %(e)s AND t.id = r.titular_id GROUP BY r.titular_id, t.nombre, r.medio ORDER BY t.nombre, r.medio",
            parametros).fetchall()
        unidades = dict(self.c.execute(f"SELECT r.titular_id, count(DISTINCT r.unidad_id) FROM ({reparto}) r GROUP BY r.titular_id", parametros).fetchall())
        por: dict[str, dict] = {}
        for titular, nombre, medio, monto in filas:
            d = por.setdefault(titular, {"titular_id": titular, "nombre": nombre, "monto_clp": 0, "por_medio_clp": {}, "unidades": int(unidades.get(titular, 0))})
            d["monto_clp"] += int(monto)
            d["por_medio_clp"][medio] = d["por_medio_clp"].get(medio, 0) + int(monto)
        return list(por.values())

    def liquidacion_mes(self, actor: Actor, empresa_id: str, sucursal_id: str, mes: str, titular_id: str) -> dict:
        """Lo recaudado en el mes por cuenta de un tercero, por producto y por día, con la parte de IVA si corresponde. Para rendirle."""
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        if not isinstance(mes, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", mes):
            raise DatoInvalido("el mes se indica como AAAA-MM")
        titular = next((t for t in self._titulares(empresa_id, incluir_inactivos=True) if t["titular_id"] == titular_id and t["tipo"] == "tercero"), None)
        if titular is None:
            raise DatoInvalido("ese titular no existe o no es de un tercero")
        desde = date.fromisoformat(mes + "-01")
        hasta = date(desde.year + (desde.month == 12), desde.month % 12 + 1, 1)
        filtro = ("m.empresa_id = %(e)s AND m.sucursal_id = %(s)s AND COALESCE(l.titular_id, 'fadwa') = %(t)s AND m.turno_id IN "
                  "(SELECT id FROM caja_turnos WHERE empresa_id = %(e)s AND sucursal_id = %(s)s AND fecha_negocio >= %(d)s AND fecha_negocio < %(h)s)")
        reparto = _REPARTO.format(filtro=filtro)
        parametros = {"e": empresa_id, "s": sucursal_id, "t": titular_id, "d": desde, "h": hasta}
        filas = self.c.execute(
            f"SELECT r.producto_id, p.nombre, ct.fecha_negocio, round(sum(r.monto)) FROM ({reparto}) r "
            "JOIN productos_venta p ON p.empresa_id = %(e)s AND p.id = r.producto_id JOIN caja_turnos ct ON ct.empresa_id = %(e)s AND ct.id = r.turno_id "
            "GROUP BY r.producto_id, p.nombre, ct.fecha_negocio ORDER BY ct.fecha_negocio, p.nombre", parametros).fetchall()
        unidades_por_producto = dict(self.c.execute(f"SELECT r.producto_id, count(DISTINCT r.unidad_id) FROM ({reparto}) r GROUP BY r.producto_id", parametros).fetchall())
        por_producto: dict[str, dict] = {}
        por_dia: dict[str, int] = {}
        total = 0
        for pid, nombre, fecha, monto in filas:
            monto = int(monto)
            d = por_producto.setdefault(pid, {"producto_id": pid, "nombre": nombre, "unidades": int(unidades_por_producto.get(pid, 0)), "monto_clp": 0})
            d["monto_clp"] += monto
            por_dia[fecha.isoformat()] = por_dia.get(fecha.isoformat(), 0) + monto
            total += monto
        unidades = sum(unidades_por_producto.values())
        out = {"mes": mes, "sucursal_id": sucursal_id, "titular": titular, "total_clp": total, "unidades": unidades,
               "productos": sorted(por_producto.values(), key=lambda x: -x["monto_clp"]), "por_dia": [{"fecha": f, "monto_clp": m} for f, m in sorted(por_dia.items())]}
        if titular["afecta_iva"]:
            tasa = iva.tasa(self.c)
            neto = iva.neto_desde_precio(total, tasa) if total else 0
            out["neto_clp"], out["iva_clp"] = neto, total - neto
        return out
