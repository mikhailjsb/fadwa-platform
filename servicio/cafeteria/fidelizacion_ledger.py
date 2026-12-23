"""Ledger Club Fadwa: lotes FIFO, canje con bloqueo, reversa compensatoria inmutable.

Absorbe fadwa-fidelizacion-main (lotes 12m, canje $5/pt mín. 200, FOR UPDATE) y
catálogo/niveles del Club vía `fidelizacion_reglas`. Nunca DELETE de movimientos.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..core.permisos import Actor, NoEncontrado
from .. import fidelizacion as fid_reglas
from .operacion import Nucleo, TransicionInvalida, _id
from .telefono_cl import es_telefono_cl, normalizar_telefono_cl

PESOS_POR_PUNTO = 5
MIN_PUNTOS_CANJE_PESOS = 200
MESES_VENCIMIENTO = 12



def saldo_vigente_sql(alias: str = "fidelizacion_socios") -> str:
    """Saldo sin los lotes ya vencidos que el barrido todavía no descontó: lo que el socio puede usar ahora."""
    return (f"GREATEST(0, {alias}.saldo_puntos - COALESCE((SELECT SUM(l.puntos_disponibles) FROM fidelizacion_lotes_puntos l "
            f"WHERE l.empresa_id = {alias}.empresa_id AND l.socio_id = {alias}.id AND l.puntos_disponibles > 0 "
            f"AND l.vence_en <= clock_timestamp()), 0))")


class FidelizacionLedger(Nucleo):
    """Socios, acumulación/canje/reversa idempotentes con lotes FIFO y opt-out."""

    def registrar_socio(self, actor: Actor, empresa_id: str, identificador: str, nombre: str, *,
                        nivel: str = "bronce", opt_out_campanas: bool = False, clave: str | None = None) -> dict:
        actor.exigir("operar_fidelizacion", empresa_id, None)
        ident = (identificador or "").strip().lower()
        nom = (nombre or "").strip()
        if not ident or not nom:
            raise TransicionInvalida("identificador y nombre son obligatorios")
        if es_telefono_cl(ident):
            ident = normalizar_telefono_cl(ident).lower()

        def operacion():
            existe = self.c.execute(
                "SELECT id, saldo_puntos, opt_out_campanas FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND identificador = %s",
                (empresa_id, ident),
            ).fetchone()
            if existe is not None:
                return {
                    "socio_id": existe[0], "saldo_puntos": int(existe[1]),
                    "opt_out_campanas": bool(existe[2]), "repetido": True,
                }
            sid = _id("SOC")
            self.c.execute(
                "INSERT INTO fidelizacion_socios "
                "(empresa_id, id, identificador, nombre, nivel, opt_out_campanas, codigo_socio) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, sid, ident, nom, nivel, bool(opt_out_campanas),
                 "CF-" + sid.replace("SOC-", "")[:10].upper()),
            )
            self._auditar(actor, empresa_id, None, "registrar_socio_fidelizacion", "socio_fidelizacion", sid,
                          datos={"nivel": nivel, "opt_out_campanas": bool(opt_out_campanas)})
            return {"socio_id": sid, "saldo_puntos": 0, "opt_out_campanas": bool(opt_out_campanas), "repetido": False}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "registrar_socio_fidelizacion",
                                  {"identificador": ident, "nombre": nom, "nivel": nivel}, operacion)

    def _recalcular_nivel(self, empresa_id: str, socio_id: str, reglas: dict) -> str | None:
        if not reglas or "niveles" not in reglas:
            return None
        gasto = self.c.execute(
            "SELECT COALESCE(SUM(pagado_clp), 0) FROM cuentas "
            "WHERE empresa_id = %s AND socio_fidelizacion_id = %s AND estado = 'liquidada'",
            (empresa_id, socio_id),
        ).fetchone()[0]
        nivel = fid_reglas.nivel_por_gasto(reglas, int(gasto or 0))
        clave = nivel["clave"]
        self.c.execute(
            "UPDATE fidelizacion_socios SET nivel = %s, actualizado_en = clock_timestamp() "
            "WHERE empresa_id = %s AND id = %s",
            (clave, empresa_id, socio_id),
        )
        return clave

    def _crear_lote(
        self, empresa_id: str, socio_id: str, puntos: int, *,
        referencia_venta: str | None, movimiento_id: str | None,
        meses: int = MESES_VENCIMIENTO,
    ) -> str:
        lid = _id("FLP")
        # Meses de calendario como DATE_ADD del PHP de referencia (29-feb + 12 meses = 28-feb), no 30 días por mes.
        self.c.execute(
            """
            INSERT INTO fidelizacion_lotes_puntos (
              empresa_id, id, socio_id, puntos_iniciales, puntos_disponibles,
              vence_en, referencia_venta, movimiento_id
            ) VALUES (%s, %s, %s, %s, %s, clock_timestamp() + make_interval(months => %s), %s, %s)
            """,
            (empresa_id, lid, socio_id, puntos, puntos, int(meses), referencia_venta, movimiento_id),
        )
        return lid

    def _consumir_lotes_fifo(self, empresa_id: str, socio_id: str, puntos: int, movimiento_id: str) -> None:
        """Consume puntos del lote más próximo a vencer. Requiere socio bloqueado FOR UPDATE."""
        restante = int(puntos)
        if restante <= 0:
            return
        lotes = self.c.execute(
            """
            SELECT id, puntos_disponibles FROM fidelizacion_lotes_puntos
            WHERE empresa_id = %s AND socio_id = %s AND puntos_disponibles > 0
              AND vence_en > clock_timestamp()
            ORDER BY vence_en ASC, creado_en ASC
            FOR UPDATE
            """,
            (empresa_id, socio_id),
        ).fetchall()
        for lote_id, disponibles in lotes:
            if restante <= 0:
                break
            tomar = min(int(disponibles), restante)
            self.c.execute(
                "UPDATE fidelizacion_lotes_puntos SET puntos_disponibles = puntos_disponibles - %s "
                "WHERE empresa_id = %s AND id = %s",
                (tomar, empresa_id, lote_id),
            )
            self.c.execute(
                "INSERT INTO fidelizacion_consumo_lotes "
                "(empresa_id, id, lote_id, movimiento_id, puntos) VALUES (%s, %s, %s, %s, %s)",
                (empresa_id, _id("FCL"), lote_id, movimiento_id, tomar),
            )
            restante -= tomar
        if restante > 0:
            # Saldo legacy sin lotes: crea lote sintético ya consumido para trazabilidad.
            raise TransicionInvalida(
                f"saldo en lotes insuficiente para canjear ({puntos - restante} de {puntos})"
            )

    def _restaurar_consumo_canje(self, empresa_id: str, movimiento_canje_id: str) -> int:
        """Restaura puntos_disponibles de los lotes consumidos por un canje. Retorna puntos."""
        consumos = self.c.execute(
            """
            SELECT lote_id, puntos FROM fidelizacion_consumo_lotes
            WHERE empresa_id = %s AND movimiento_id = %s
            """,
            (empresa_id, movimiento_canje_id),
        ).fetchall()
        # Bloquea lotes afectados antes de restaurar.
        for lote_id, _pts in consumos:
            self.c.execute(
                "SELECT id FROM fidelizacion_lotes_puntos "
                "WHERE empresa_id = %s AND id = %s FOR UPDATE",
                (empresa_id, lote_id),
            )
        total = 0
        for lote_id, pts in consumos:
            self.c.execute(
                "UPDATE fidelizacion_lotes_puntos SET puntos_disponibles = puntos_disponibles + %s "
                "WHERE empresa_id = %s AND id = %s",
                (int(pts), empresa_id, lote_id),
            )
            total += int(pts)
        return total

    def _expirar_lotes(self, actor: Actor, empresa_id: str, socio_id: str) -> int:
        """Descuenta del saldo los puntos de lotes vencidos, con un movimiento `vencimiento` por lote.

        Requiere el socio bloqueado FOR UPDATE. Idempotente: el lote queda en 0 y la referencia `vence:<lote>` es única.
        Devuelve los puntos vencidos en esta pasada."""
        lotes = self.c.execute(
            """
            SELECT id, puntos_disponibles FROM fidelizacion_lotes_puntos
            WHERE empresa_id = %s AND socio_id = %s AND puntos_disponibles > 0
              AND vence_en <= clock_timestamp()
            ORDER BY vence_en, id FOR UPDATE
            """,
            (empresa_id, socio_id),
        ).fetchall()
        total = 0
        for lote_id, disponibles in lotes:
            pts = int(disponibles)
            self.c.execute(
                "INSERT INTO fidelizacion_movimientos "
                "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, motivo, actor) "
                "VALUES (%s, %s, %s, 'vencimiento', %s, %s, %s, %s)",
                (empresa_id, _id("FMO"), socio_id, -pts, f"vence:{lote_id}", "vencimiento de puntos (12 meses)",
                 actor.usuario_id),
            )
            self.c.execute(
                "UPDATE fidelizacion_lotes_puntos SET puntos_disponibles = 0 WHERE empresa_id = %s AND id = %s",
                (empresa_id, lote_id),
            )
            total += pts
        if total:
            self.c.execute(
                "UPDATE fidelizacion_socios SET saldo_puntos = GREATEST(0, saldo_puntos - %s), "
                "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s",
                (total, empresa_id, socio_id),
            )
        return total

    def expirar_vencidos(self, actor: Actor, empresa_id: str) -> dict:
        """Barrido de vencimientos de toda la empresa (para una tarea programada o a pedido)."""
        actor.exigir("gestionar_fidelizacion", empresa_id, None)
        with self.c.transaction():
            socios = self.c.execute(
                "SELECT DISTINCT socio_id FROM fidelizacion_lotes_puntos "
                "WHERE empresa_id = %s AND puntos_disponibles > 0 AND vence_en <= clock_timestamp()",
                (empresa_id,),
            ).fetchall()
            puntos = lotes = 0
            for (sid,) in socios:
                self.c.execute(
                    "SELECT 1 FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s FOR UPDATE",
                    (empresa_id, sid),
                )
                antes = self.c.execute(
                    "SELECT count(*) FROM fidelizacion_lotes_puntos WHERE empresa_id = %s AND socio_id = %s "
                    "AND puntos_disponibles > 0 AND vence_en <= clock_timestamp()", (empresa_id, sid),
                ).fetchone()[0]
                vencidos = self._expirar_lotes(actor, empresa_id, sid)
                if vencidos:
                    puntos += vencidos
                    lotes += int(antes)
            if puntos:
                self._auditar(actor, empresa_id, None, "expirar_puntos", "fidelizacion_lotes", empresa_id,
                              datos={"puntos_vencidos": puntos, "lotes": lotes})
            return {"puntos_vencidos": puntos, "lotes": lotes}

    def puntos_por_vencer_30d(self, empresa_id: str, socio_id: str) -> int:
        fila = self.c.execute(
            """
            SELECT COALESCE(SUM(puntos_disponibles), 0)
            FROM fidelizacion_lotes_puntos
            WHERE empresa_id = %s AND socio_id = %s
              AND puntos_disponibles > 0
              AND vence_en > clock_timestamp()
              AND vence_en <= clock_timestamp() + interval '30 days'
            """,
            (empresa_id, socio_id),
        ).fetchone()
        return int(fila[0] or 0)

    def acumular_lote(
        self, actor: Actor, empresa_id: str, socio_id: str, puntos: int, *,
        referencia_venta: str, motivo: str = "acumulación",
        version_reglas: int | None = None,
    ) -> dict:
        """Acredita puntos + lote FIFO. Idempotente por referencia_venta+tipo acumulacion."""
        ref = (referencia_venta or "").strip()
        if not ref or puntos <= 0:
            return {"movimiento_id": None, "puntos": 0, "saldo_puntos": 0, "repetido": False}
        previa = self.c.execute(
            "SELECT id, puntos FROM fidelizacion_movimientos "
            "WHERE empresa_id = %s AND tipo = 'acumulacion' AND referencia_venta = %s",
            (empresa_id, ref),
        ).fetchone()
        socio = self.c.execute(
            "SELECT saldo_puntos FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND id = %s FOR UPDATE",
            (empresa_id, socio_id),
        ).fetchone()
        if socio is None:
            raise NoEncontrado("recurso no encontrado")
        if previa is not None:
            return {
                "movimiento_id": previa[0], "puntos": int(previa[1]),
                "saldo_puntos": int(socio[0]), "repetido": True,
            }
        mid = _id("FMO")
        self.c.execute(
            "INSERT INTO fidelizacion_movimientos "
            "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, version_reglas, motivo, actor) "
            "VALUES (%s, %s, %s, 'acumulacion', %s, %s, %s, %s, %s)",
            (empresa_id, mid, socio_id, puntos, ref, version_reglas, motivo, actor.usuario_id),
        )
        self._crear_lote(empresa_id, socio_id, puntos, referencia_venta=ref, movimiento_id=mid)
        nuevo_saldo = self.c.execute(
            "UPDATE fidelizacion_socios SET saldo_puntos = saldo_puntos + %s, "
            "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s RETURNING saldo_puntos",
            (puntos, empresa_id, socio_id),
        ).fetchone()[0]
        return {
            "movimiento_id": mid, "puntos": puntos, "saldo_puntos": int(nuevo_saldo), "repetido": False,
        }

    def acumular_por_liquidacion(
        self, actor: Actor, empresa_id: str, socio_id: str, monto_clp: int, referencia_venta: str,
    ) -> dict | None:
        """Acredita puntos al liquidar. Idempotente. Crea lote FIFO 12 meses."""
        ref = (referencia_venta or "").strip()
        if not ref or monto_clp <= 0:
            return None
        previa = self.c.execute(
            "SELECT id, puntos FROM fidelizacion_movimientos "
            "WHERE empresa_id = %s AND tipo = 'acumulacion' AND referencia_venta = %s",
            (empresa_id, ref),
        ).fetchone()
        socio = self.c.execute(
            "SELECT saldo_puntos, nivel FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND id = %s FOR UPDATE",
            (empresa_id, socio_id),
        ).fetchone()
        if socio is None:
            return None
        if previa is not None:
            return {
                "movimiento_id": previa[0], "puntos": int(previa[1]), "saldo_puntos": int(socio[0]),
                "nivel": socio[1], "repetido": True,
            }
        activa = fid_reglas.obtener_activa(self.c, empresa_id)
        if activa is None:
            return None
        nivel_clave = socio[1] or "bronce"
        try:
            calc = fid_reglas.calcular_puntos_compra(
                activa.reglas, int(monto_clp), nivel_clave, datetime.now(timezone.utc),
            )
        except ValueError:
            return None
        puntos = int(calc["puntos"])
        if puntos <= 0:
            return {
                "movimiento_id": None, "puntos": 0, "saldo_puntos": int(socio[0]),
                "nivel": nivel_clave, "repetido": False,
            }
        mid = _id("FMO")
        self.c.execute(
            "INSERT INTO fidelizacion_movimientos "
            "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, version_reglas, motivo, actor) "
            "VALUES (%s, %s, %s, 'acumulacion', %s, %s, %s, %s, %s)",
            (empresa_id, mid, socio_id, puntos, ref, activa.version,
             "acumulación automática por cobro", actor.usuario_id),
        )
        self._crear_lote(empresa_id, socio_id, puntos, referencia_venta=ref, movimiento_id=mid)
        nuevo_saldo = self.c.execute(
            "UPDATE fidelizacion_socios SET saldo_puntos = saldo_puntos + %s, "
            "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s RETURNING saldo_puntos",
            (puntos, empresa_id, socio_id),
        ).fetchone()[0]
        nuevo_nivel = self._recalcular_nivel(empresa_id, socio_id, activa.reglas) or nivel_clave
        self._auditar(actor, empresa_id, None, "acumular_puntos_cobro", "socio_fidelizacion", socio_id,
                      datos={"movimiento_id": mid, "puntos": puntos, "referencia_venta": ref, "nivel": nuevo_nivel})
        return {
            "movimiento_id": mid, "puntos": puntos, "saldo_puntos": int(nuevo_saldo),
            "nivel": nuevo_nivel, "repetido": False,
            "detalle_calculo": calc, "version_reglas": activa.version,
            "puntos_por_vencer_30d": self.puntos_por_vencer_30d(empresa_id, socio_id),
        }

    def revertir_por_referencia(self, actor: Actor, empresa_id: str, referencia_venta: str, motivo: str) -> dict:
        """Reversa compensatoria inmutable: restaura lotes de canje y anula lotes de acumulación."""
        ref = (referencia_venta or "").strip()
        if not ref:
            return {"revertidos": [], "repetido": True}
        movs = self.c.execute(
            "SELECT id, socio_id, tipo, puntos FROM fidelizacion_movimientos "
            "WHERE empresa_id = %s AND referencia_venta = %s AND tipo IN ('acumulacion', 'canje') "
            "ORDER BY creado_en",
            (empresa_id, ref),
        ).fetchall()
        if not movs:
            return {"revertidos": [], "repetido": False}
        socio_id = movs[0][1]
        socio = self.c.execute(
            "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s FOR UPDATE",
            (empresa_id, socio_id),
        ).fetchone()
        if socio is None:
            return {"revertidos": [], "repetido": False}
        previas = self.c.execute(
            "SELECT id, puntos FROM fidelizacion_movimientos "
            "WHERE empresa_id = %s AND tipo = 'reversa' AND referencia_venta = %s "
            "ORDER BY creado_en",
            (empresa_id, ref),
        ).fetchall()
        if previas:
            return {
                "movimiento_id": previas[0][0],
                "puntos": sum(int(p[1]) for p in previas),
                "saldo_puntos": int(socio[0]),
                "revertidos": [{"tipo": m[2], "puntos": int(m[3])} for m in movs],
                "repetido": True,
            }
        total_acumulado = sum(int(m[3]) for m in movs if m[2] == "acumulacion")
        total_canjeado = sum(-int(m[3]) for m in movs if m[2] == "canje")
        neto = total_acumulado - total_canjeado
        delta = -neto
        saldo = int(socio[0])
        if saldo + delta < 0:
            raise TransicionInvalida("saldo insuficiente para revertir puntos de la venta")

        # Restaurar lotes siempre (también si neto==0: canje+acumulación cancelados).
        # Canjes → devolver consumo; acumulaciones → vaciar disponibles del lote.
        for mid, _sid, tipo, pts in movs:
            if tipo == "canje":
                self._restaurar_consumo_canje(empresa_id, mid)
            elif tipo == "acumulacion" and int(pts) > 0:
                self.c.execute(
                    """
                    UPDATE fidelizacion_lotes_puntos
                    SET puntos_disponibles = GREATEST(0, puntos_disponibles - %s)
                    WHERE empresa_id = %s AND movimiento_id = %s
                    """,
                    (int(pts), empresa_id, mid),
                )

        motivo_rev = (motivo or "reversa de venta").strip()
        # Nunca insertar puntos=0 (CHECK). Si neto==0, dos reversas no nulas por signo.
        if delta == 0:
            if total_acumulado <= 0 or total_canjeado <= 0:
                raise TransicionInvalida("reversa neta cero requiere acumulación y canje en la referencia")
            compensaciones = (-total_acumulado, total_canjeado)
        else:
            compensaciones = (delta,)

        mids: list[str] = []
        for puntos_rev in compensaciones:
            if puntos_rev == 0:
                raise TransicionInvalida("la reversa de puntos no puede ser cero")
            mid_r = _id("FMO")
            self.c.execute(
                "INSERT INTO fidelizacion_movimientos "
                "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, motivo, actor) "
                "VALUES (%s, %s, %s, 'reversa', %s, %s, %s, %s)",
                (empresa_id, mid_r, socio_id, puntos_rev, ref, motivo_rev, actor.usuario_id),
            )
            mids.append(mid_r)
        nuevo_saldo = self.c.execute(
            "UPDATE fidelizacion_socios SET saldo_puntos = saldo_puntos + %s, "
            "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s RETURNING saldo_puntos",
            (delta, empresa_id, socio_id),
        ).fetchone()[0]
        self._auditar(actor, empresa_id, None, "revertir_puntos_venta", "socio_fidelizacion", socio_id,
                      motivo=(motivo or "").strip(),
                      datos={"movimiento_id": mids[0], "movimientos_reversa": mids,
                             "puntos": delta, "referencia_venta": ref})
        return {
            "movimiento_id": mids[0], "puntos": delta, "saldo_puntos": int(nuevo_saldo),
            "revertidos": [{"tipo": m[2], "puntos": int(m[3])} for m in movs], "repetido": False,
        }

    def canjear_en_cuenta(
        self, actor: Actor, empresa_id: str, socio_id: str, puntos: int, recompensa: str, referencia_venta: str,
    ) -> dict:
        """Canje idempotente ligado a cuenta: FOR UPDATE + consumo FIFO de lotes."""
        from ..core.permisos import PERMISOS, Denegado
        aplicables = [m for m in actor.membresias if m.empresa_id == empresa_id]
        if not any(
            "canjear_en_caja" in PERMISOS.get(m.rol, ()) or "operar_fidelizacion" in PERMISOS.get(m.rol, ())
            for m in aplicables
        ):
            raise Denegado("el rol no permite 'canjear_en_caja'")
        if isinstance(puntos, bool) or not isinstance(puntos, int) or puntos <= 0:
            raise TransicionInvalida("los puntos a canjear deben ser entero positivo")
        rec = (recompensa or "").strip()
        ref = (referencia_venta or "").strip()
        if not rec or not ref:
            raise TransicionInvalida("recompensa y referencia de venta son obligatorias")
        previo = self.c.execute(
            "SELECT id, puntos FROM fidelizacion_movimientos "
            "WHERE empresa_id = %s AND tipo = 'canje' AND referencia_venta = %s",
            (empresa_id, ref),
        ).fetchone()
        socio = self.c.execute(
            "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s FOR UPDATE",
            (empresa_id, socio_id),
        ).fetchone()
        if socio is None:
            raise NoEncontrado("recurso no encontrado")
        if previo is not None:
            return {
                "movimiento_id": previo[0], "puntos": int(previo[1]), "saldo_puntos": int(socio[0]),
                "recompensa": rec, "repetido": True,
            }
        # Primero descontar lo vencido (no se resucita), luego completar lotes solo de saldo migrado sin lotes.
        self._expirar_lotes(actor, empresa_id, socio_id)
        socio = self.c.execute(
            "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s", (empresa_id, socio_id),
        ).fetchone()
        self._asegurar_lotes_para_saldo(empresa_id, socio_id, int(socio[0]))
        if int(socio[0]) < puntos:
            raise TransicionInvalida(f"saldo insuficiente ({socio[0]} < {puntos})")
        mid = _id("FMO")
        self.c.execute(
            "INSERT INTO fidelizacion_movimientos "
            "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, motivo, actor) "
            "VALUES (%s, %s, %s, 'canje', %s, %s, %s, %s)",
            (empresa_id, mid, socio_id, -puntos, ref, f"canje: {rec}", actor.usuario_id),
        )
        self._consumir_lotes_fifo(empresa_id, socio_id, puntos, mid)
        nuevo_saldo = self.c.execute(
            "UPDATE fidelizacion_socios SET saldo_puntos = saldo_puntos - %s, "
            "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s RETURNING saldo_puntos",
            (puntos, empresa_id, socio_id),
        ).fetchone()[0]
        self._auditar(actor, empresa_id, None, "canjear_puntos_caja", "socio_fidelizacion", socio_id,
                      datos={"movimiento_id": mid, "puntos": -puntos, "recompensa": rec, "referencia_venta": ref})
        return {
            "movimiento_id": mid, "puntos": -puntos, "saldo_puntos": int(nuevo_saldo),
            "recompensa": rec, "repetido": False,
            "descuento_pesos_clp": puntos * PESOS_POR_PUNTO if rec.startswith("pesos:") else None,
        }

    def _asegurar_lotes_para_saldo(self, empresa_id: str, socio_id: str, saldo: int) -> None:
        """Si el saldo supera lo que explican los lotes, crea lote puente (solo saldo migrado sin lotes).

        Cuenta también los lotes vencidos aún sin descontar: lo vencido NO se resucita con un lote nuevo; se descuenta
        con `_expirar_lotes` antes de llamar aquí."""
        if saldo <= 0:
            return
        en_lotes = self.c.execute(
            """
            SELECT COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos
            WHERE empresa_id = %s AND socio_id = %s AND puntos_disponibles > 0
            """,
            (empresa_id, socio_id),
        ).fetchone()[0]
        falta = int(saldo) - int(en_lotes or 0)
        if falta > 0:
            self._crear_lote(
                empresa_id, socio_id, falta,
                referencia_venta=f"bridge-saldo:{socio_id}", movimiento_id=None,
            )

    def configurar_opt_out(self, actor: Actor, empresa_id: str, socio_id: str, opt_out: bool) -> dict:
        actor.exigir("operar_fidelizacion", empresa_id, None)
        with self.c.transaction():
            fila = self.c.execute(
                "UPDATE fidelizacion_socios SET opt_out_campanas = %s, actualizado_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s RETURNING id, opt_out_campanas",
                (bool(opt_out), empresa_id, socio_id),
            ).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            self._auditar(actor, empresa_id, None, "opt_out_fidelizacion", "socio_fidelizacion", socio_id,
                          datos={"opt_out_campanas": bool(opt_out)})
            return {"socio_id": fila[0], "opt_out_campanas": bool(fila[1])}

    def acumular(self, actor: Actor, empresa_id: str, socio_id: str, puntos: int, referencia_venta: str, *,
                 version_reglas: int | None = None, motivo: str = "acumulación por compra", clave: str | None = None) -> dict:
        actor.exigir("operar_fidelizacion", empresa_id, None)
        if isinstance(puntos, bool) or not isinstance(puntos, int) or puntos <= 0:
            raise TransicionInvalida("los puntos a acumular deben ser entero positivo")
        ref = (referencia_venta or "").strip()
        if not ref:
            raise TransicionInvalida("referencia_venta obligatoria")

        def operacion():
            return self.acumular_lote(
                actor, empresa_id, socio_id, puntos,
                referencia_venta=ref, motivo=motivo.strip(), version_reglas=version_reglas,
            )

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "acumular_puntos",
                                  {"socio_id": socio_id, "puntos": puntos, "referencia_venta": ref}, operacion)

    def revertir_venta(self, actor: Actor, empresa_id: str, socio_id: str, referencia_venta: str, motivo: str, *,
                       clave: str | None = None) -> dict:
        actor.exigir("operar_fidelizacion", empresa_id, None)
        ref = (referencia_venta or "").strip()
        if not ref or len((motivo or "").strip()) < 5:
            raise TransicionInvalida("referencia_venta y motivo (>= 5 caracteres) son obligatorios")

        def operacion():
            # Asegura que el socio exista y sea el de la referencia.
            orig = self.c.execute(
                "SELECT socio_id FROM fidelizacion_movimientos "
                "WHERE empresa_id = %s AND tipo = 'acumulacion' AND referencia_venta = %s",
                (empresa_id, ref),
            ).fetchone()
            if orig is None:
                raise NoEncontrado("no existe acumulación para esa referencia de venta")
            if orig[0] != socio_id:
                raise TransicionInvalida("la referencia no pertenece a ese socio")
            return self.revertir_por_referencia(actor, empresa_id, ref, motivo.strip())

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "revertir_puntos",
                                  {"socio_id": socio_id, "referencia_venta": ref}, operacion)

    def canjear(self, actor: Actor, empresa_id: str, socio_id: str, puntos: int, recompensa: str, *,
                clave: str | None = None) -> dict:
        """Canje con FOR UPDATE + FIFO. Canjes concurrentes no sobregiran."""
        actor.exigir("operar_fidelizacion", empresa_id, None)
        if isinstance(puntos, bool) or not isinstance(puntos, int) or puntos <= 0:
            raise TransicionInvalida("los puntos a canjear deben ser entero positivo")
        rec = (recompensa or "").strip()
        if not rec:
            raise TransicionInvalida("recompensa obligatoria")

        def operacion():
            socio = self.c.execute(
                "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s FOR UPDATE",
                (empresa_id, socio_id),
            ).fetchone()
            if socio is None:
                raise NoEncontrado("recurso no encontrado")
            self._expirar_lotes(actor, empresa_id, socio_id)
            socio = self.c.execute(
                "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
                (empresa_id, socio_id),
            ).fetchone()
            self._asegurar_lotes_para_saldo(empresa_id, socio_id, int(socio[0]))
            if int(socio[0]) < puntos:
                raise TransicionInvalida(f"saldo insuficiente ({socio[0]} < {puntos})")
            mid = _id("FMO")
            self.c.execute(
                "INSERT INTO fidelizacion_movimientos "
                "(empresa_id, id, socio_id, tipo, puntos, motivo, actor, clave) "
                "VALUES (%s, %s, %s, 'canje', %s, %s, %s, %s)",
                (empresa_id, mid, socio_id, -puntos, f"canje: {rec}", actor.usuario_id, clave),
            )
            self._consumir_lotes_fifo(empresa_id, socio_id, puntos, mid)
            nuevo_saldo = self.c.execute(
                "UPDATE fidelizacion_socios SET saldo_puntos = saldo_puntos - %s, "
                "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s RETURNING saldo_puntos",
                (puntos, empresa_id, socio_id),
            ).fetchone()[0]
            self._auditar(actor, empresa_id, None, "canjear_puntos", "socio_fidelizacion", socio_id,
                          datos={"movimiento_id": mid, "puntos": -puntos, "recompensa": rec})
            return {"movimiento_id": mid, "puntos": -puntos, "saldo_puntos": int(nuevo_saldo)}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "canjear_puntos",
                                  {"socio_id": socio_id, "puntos": puntos, "recompensa": rec}, operacion)

    def listar_socios(self, actor: Actor, empresa_id: str) -> list[dict]:
        actor.exigir("ver_fidelizacion", empresa_id, None)
        filas = self.c.execute(
            f"SELECT id, identificador, nombre, nivel, {saldo_vigente_sql()}, opt_out_campanas, "
            "telefono_e164, run_normalizado, codigo_socio, consentimiento_whatsapp "
            "FROM fidelizacion_socios WHERE empresa_id = %s ORDER BY creado_en DESC, id DESC LIMIT 200",
            (empresa_id,),
        ).fetchall()
        return [
            {
                "socio_id": r[0], "identificador": r[1], "nombre": r[2], "nivel": r[3],
                "saldo_puntos": int(r[4]), "opt_out_campanas": bool(r[5]),
                "telefono_e164": r[6], "run_normalizado": r[7], "codigo_socio": r[8],
                "consentimiento_whatsapp": bool(r[9]),
                "equivalente_pesos_clp": int(r[4] or 0) * PESOS_POR_PUNTO,
                "puntos_por_vencer_30d": self.puntos_por_vencer_30d(empresa_id, r[0]),
            }
            for r in filas
        ]

    def exportar_socios(self, actor: Actor, empresa_id: str, limite: int = 50_000) -> tuple[list[str], list[list]]:
        """Filas para el CSV de socios. Datos personales **enmascarados** (teléfono y RUN: solo los últimos 4); el saldo es el
        vigente y la exportación queda auditada. Exige `gestionar_fidelizacion`."""
        actor.exigir("gestionar_fidelizacion", empresa_id, None)
        filas = self.c.execute(
            f"""
            SELECT s.codigo_socio, s.nombre, s.nivel, {saldo_vigente_sql('s')}, s.opt_out_campanas, s.consentimiento_whatsapp,
                   s.telefono_e164, s.run_normalizado, s.creado_en,
                   COALESCE((SELECT SUM(l.puntos_disponibles) FROM fidelizacion_lotes_puntos l
                             WHERE l.empresa_id = s.empresa_id AND l.socio_id = s.id AND l.puntos_disponibles > 0
                               AND l.vence_en > clock_timestamp() AND l.vence_en <= clock_timestamp() + interval '30 days'), 0)
            FROM fidelizacion_socios s WHERE s.empresa_id = %s ORDER BY s.creado_en, s.id LIMIT %s
            """,
            (empresa_id, int(limite)),
        ).fetchall()

        def ult4(valor):
            texto = "".join(ch for ch in str(valor or "") if ch.isalnum())
            return f"****{texto[-4:]}" if texto else ""

        encabezado = ["código socio", "nombre", "nivel", "puntos vigentes", "equivalente CLP", "por vencer 30 días",
                      "no recibir campañas", "consentimiento WhatsApp", "teléfono", "RUN", "alta"]
        datos = [[r[0], r[1], r[2], int(r[3]), int(r[3]) * PESOS_POR_PUNTO, int(r[9]), bool(r[4]),
                  bool(r[5]), ult4(r[6]), ult4(r[7]), r[8].date().isoformat() if r[8] else ""] for r in filas]
        self._auditar(actor, empresa_id, None, "exportar_fidelizacion", "fidelizacion_socios", empresa_id,
                      datos={"filas": len(datos), "datos_personales": "enmascarados"})
        return encabezado, datos

    def elegibles_campana(self, actor: Actor, empresa_id: str, canal: str | None = None) -> list[dict]:
        """Socios elegibles para campañas. `canal="whatsapp"` exige además consentimiento explícito (no por defecto)."""
        actor.exigir("ver_fidelizacion", empresa_id, None)
        if canal not in (None, "whatsapp"):
            raise TransicionInvalida("canal de campaña no válido (use whatsapp o déjelo vacío)")
        filtro = " AND consentimiento_whatsapp" if canal == "whatsapp" else ""
        filas = self.c.execute(
            "SELECT id, nombre, nivel, saldo_puntos FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND NOT opt_out_campanas" + filtro + " ORDER BY id",
            (empresa_id,),
        ).fetchall()
        return [{"socio_id": r[0], "nombre": r[1], "nivel": r[2], "saldo_puntos": int(r[3])} for r in filas]

    def ensayar_migracion(self, actor: Actor, empresa_id: str, origen: str, registros: list[dict],
                          *, puntos_esperados_total: int) -> dict:
        actor.exigir("gestionar_fidelizacion", empresa_id, None)
        migrados_pts = 0
        with self.c.transaction():
            for reg in registros:
                ident = str(reg["identificador"]).strip().lower()
                nom = str(reg["nombre"]).strip()
                pts = int(reg["saldo_puntos"])
                if pts < 0:
                    raise TransicionInvalida("saldo negativo inválido en migración")
                opt_out = bool(reg.get("opt_out_campanas", False))
                migrados_pts += pts
                existe = self.c.execute(
                    "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND identificador = %s",
                    (empresa_id, ident),
                ).fetchone()
                if existe is None:
                    sid = _id("SOC")
                    self.c.execute(
                        "INSERT INTO fidelizacion_socios "
                        "(empresa_id, id, identificador, nombre, saldo_puntos, opt_out_campanas, codigo_socio) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (empresa_id, sid, ident, nom, pts, opt_out, "CF-" + sid.replace("SOC-", "")[:10].upper()),
                    )
                    if pts > 0:
                        mid = _id("FMO")
                        self.c.execute(
                            "INSERT INTO fidelizacion_movimientos "
                            "(empresa_id, id, socio_id, tipo, puntos, motivo, actor) "
                            "VALUES (%s, %s, %s, 'migracion', %s, %s, %s)",
                            (empresa_id, mid, sid, pts, f"migración desde {origen}", actor.usuario_id),
                        )
                        self._crear_lote(
                            empresa_id, sid, pts,
                            referencia_venta=f"migracion:{sid}", movimiento_id=mid,
                        )
            disc = migrados_pts - int(puntos_esperados_total)
            estado = "ensayo_ok" if disc == 0 else "bloqueada_discrepancia"
            mig_id = _id("FMG")
            self.c.execute(
                "INSERT INTO fidelizacion_migraciones "
                "(empresa_id, id, origen, socios_esperados, socios_migrados, puntos_esperados, puntos_migrados, "
                "discrepancia_puntos, estado, creado_por) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, mig_id, origen.strip(), len(registros), len(registros),
                 int(puntos_esperados_total), migrados_pts, disc, estado, actor.usuario_id),
            )
            self._auditar(actor, empresa_id, None, "ensayar_migracion_fidelizacion", "fidelizacion_migracion", mig_id,
                          datos={"estado": estado, "discrepancia_puntos": disc})
            return {
                "migracion_id": mig_id, "estado": estado,
                "puntos_esperados": int(puntos_esperados_total), "puntos_migrados": migrados_pts,
                "discrepancia_puntos": disc,
            }

    def activar_migracion(self, actor: Actor, empresa_id: str, migracion_id: str) -> dict:
        actor.exigir("gestionar_fidelizacion", empresa_id, None)
        with self.c.transaction():
            fila = self.c.execute(
                "SELECT estado, discrepancia_puntos FROM fidelizacion_migraciones "
                "WHERE empresa_id = %s AND id = %s FOR UPDATE",
                (empresa_id, migracion_id),
            ).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            if fila[0] != "ensayo_ok" or int(fila[1]) != 0:
                raise TransicionInvalida("no se puede activar una migración con discrepancia de saldos")
            self.c.execute(
                "UPDATE fidelizacion_migraciones SET estado = 'activada', aprobado_por = %s "
                "WHERE empresa_id = %s AND id = %s",
                (actor.usuario_id, empresa_id, migracion_id),
            )
            self._auditar(actor, empresa_id, None, "activar_migracion_fidelizacion", "fidelizacion_migracion", migracion_id)
            return {"migracion_id": migracion_id, "estado": "activada"}
