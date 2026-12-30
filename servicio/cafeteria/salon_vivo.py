"""Operación en vivo del salón: estado fino, tiempos, responsable y Club Fadwa.

Deriva el estado operativo desde la cuenta/unidades. El override manual no tapa
un avance real de cocina. Los umbrales de alerta se leen de `salon_parametros`
de la sucursal (con respaldo 45/75, 10 y 15 minutos).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from ..core.permisos import Actor, NoEncontrado
from .fidelizacion_ledger import saldo_vigente_sql
from .fidelizacion_match import socio_id_por_telefono
from .operacion import Nucleo, TransicionInvalida

_HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

ESTADOS_FINOS = (
    "libre",
    "esperando_atencion",
    "en_preparacion",
    "lista_retiro",
    "servida",
    "cuenta_pedida",
    "por_limpiar",
)
ESTADOS_CUENTA = (
    "esperando_atencion",
    "en_preparacion",
    "lista_retiro",
    "servida",
    "cuenta_pedida",
)
ORDEN_ESTADO_CUENTA = {
    "esperando_atencion": 0,
    "en_preparacion": 1,
    "lista_retiro": 2,
    "servida": 3,
    "cuenta_pedida": 4,
}

# Umbrales suaves (minutos). Permanencia: verde < ámbar < alerta.
UMBRAL_PERMANENCIA_AMBAR = 45
UMBRAL_PERMANENCIA_ALERTA = 75
UMBRAL_ESPERA_SIN_PEDIDO = 10
UMBRAL_COCINA = 15
# Una cuenta abierta más de 12 h no es una permanencia real sino una mesa que quedó abierta (cuenta olvidada o de prueba):
# se cuenta aparte y no entra a los promedios de permanencia ni de espera.
UMBRAL_SESION_OLVIDADA_MIN = 12 * 60

HORARIOS_POR_DEFECTO = [
    {"apertura": "08:00", "cierre": "22:00", "cerrado": False},
    {"apertura": "08:00", "cierre": "22:00", "cerrado": False},
    {"apertura": "08:00", "cierre": "22:00", "cerrado": False},
    {"apertura": "08:00", "cierre": "22:00", "cerrado": False},
    {"apertura": "08:00", "cierre": "22:00", "cerrado": False},
    {"apertura": "09:00", "cierre": "22:00", "cerrado": False},
    {"apertura": "09:00", "cierre": "21:00", "cerrado": False},
]

ROLES_EQUIPO_SALON = frozenset({"caja", "produccion", "administracion", "gerencia"})
# Datos personales del cliente en el plano: solo atención y gestión.
ROLES_PII_SALON = frozenset({"caja", "administracion", "finanzas", "gerencia"})

SQL_PUNTOS_POR_VENCER_30D = """
SELECT COALESCE(SUM(puntos_disponibles), 0)
FROM fidelizacion_lotes_puntos
WHERE empresa_id = %s AND socio_id = %s
  AND puntos_disponibles > 0
  AND vence_en > clock_timestamp()
  AND vence_en <= clock_timestamp() + interval '30 days'
"""


def _minutos(desde: datetime | None, ahora: datetime | None = None) -> int | None:
    if desde is None:
        return None
    if desde.tzinfo is None:
        desde = desde.replace(tzinfo=timezone.utc)
    ref = ahora or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    return max(0, int((ref - desde).total_seconds() // 60))


def _alerta_permanencia(minutos: int | None, umbral_ambar: int = UMBRAL_PERMANENCIA_AMBAR,
                        umbral_alerta: int = UMBRAL_PERMANENCIA_ALERTA) -> str | None:
    if minutos is None:
        return None
    if minutos >= umbral_alerta:
        return "alerta"
    if minutos >= umbral_ambar:
        return "ambar"
    return "normal"


def _estado_desde_unidades(estados_unidad: list[str]) -> str:
    activos = [e for e in estados_unidad if e not in ("cancelada", "baja")]
    if not activos:
        return "esperando_atencion"
    if any(e == "enviada" for e in activos):
        return "en_preparacion"
    if any(e == "preparada" for e in activos):
        return "lista_retiro"
    if activos and all(e == "entregada" for e in activos):
        return "servida"
    if any(e == "registrada" for e in activos):
        return "esperando_atencion"
    return "esperando_atencion"


def derivar_estado(
    por_limpiar: bool,
    cuenta_id: str | None,
    override: str | None,
    estados_unidad: list[str],
    cuenta_pedida_en=None,
) -> str:
    """Estado fino de la mesa.

    Orden de avance: esperando_atencion < en_preparacion < lista_retiro < servida < cuenta_pedida.
    El override manual no tapa un avance real de cocina: si las unidades van más adelante, gana el derivado.
    Si `cuenta_pedida_en` está seteado, el estado fino es `cuenta_pedida` (salvo por_limpiar/libre).
    """
    if por_limpiar and not cuenta_id:
        return "por_limpiar"
    if not cuenta_id:
        return "libre"
    if cuenta_pedida_en:
        return "cuenta_pedida"
    derivado = _estado_desde_unidades(estados_unidad)
    if override in ESTADOS_CUENTA:
        if ORDEN_ESTADO_CUENTA.get(derivado, 0) > ORDEN_ESTADO_CUENTA.get(override, 0):
            return derivado
        return override
    return derivado


def enmascarar_telefono(e164: str | None) -> str | None:
    """Mínimo necesario: +569****XX78 (últimos 4)."""
    if not e164 or len(e164) < 8:
        return None
    return e164[:4] + "****" + e164[-4:]


def _punto_en_rect(px: float, py: float, x: float, y: float, w: float, h: float) -> bool:
    return x <= px <= x + w and y <= py <= y + h


def zona_de_mesa(mesa: dict, zonas: list[dict]) -> str:
    if mesa.get("pos_x") is None or mesa.get("pos_y") is None:
        return "Sin ubicar"
    cx = mesa["pos_x"] + (mesa.get("ancho_cm") or 80) / 2
    cy = mesa["pos_y"] + (mesa.get("alto_cm") or 80) / 2
    for z in zonas:
        if _punto_en_rect(cx, cy, z["x"], z["y"], z["ancho"], z["alto"]):
            return z.get("nombre") or "Zona"
    return "Sin zona"


def snapshots_mesa(conexion, empresa_id: str, sucursal_id: str, mesa_id: str | None) -> tuple[str | None, int | None]:
    """Zona (desde el plano) y asientos de la mesa al abrir o trasladar la cuenta."""
    if not mesa_id:
        return None, None
    mesa = conexion.execute(
        "SELECT pos_x, pos_y, ancho_cm, alto_cm, asientos FROM mesas "
        "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
        (empresa_id, sucursal_id, mesa_id),
    ).fetchone()
    if mesa is None:
        return None, None
    plano = conexion.execute(
        "SELECT elementos FROM planos_salon WHERE empresa_id = %s AND sucursal_id = %s",
        (empresa_id, sucursal_id),
    ).fetchone()
    zonas = []
    if plano and plano[0]:
        zonas = [e for e in plano[0] if e.get("tipo") in ("zona", "zona_espera")]
    zona = zona_de_mesa(
        {"pos_x": mesa[0], "pos_y": mesa[1], "ancho_cm": mesa[2], "alto_cm": mesa[3]},
        zonas,
    )
    asientos = mesa[4]
    if asientos is not None:
        asientos = max(1, min(int(asientos), 30))
    return zona, asientos


def parametros_por_defecto() -> dict[str, Any]:
    return {
        "horarios": [dict(h) for h in HORARIOS_POR_DEFECTO],
        "permanencia_ambar_min": UMBRAL_PERMANENCIA_AMBAR,
        "permanencia_alerta_min": UMBRAL_PERMANENCIA_ALERTA,
        "espera_sin_pedido_min": UMBRAL_ESPERA_SIN_PEDIDO,
        "cocina_min": UMBRAL_COCINA,
    }


class SalonVivo(Nucleo):
    """Consultas y mutaciones de operación en vivo del salón."""

    def _registrar_evento(
        self,
        empresa_id: str,
        sucursal_id: str,
        mesa_id: str,
        *,
        cuenta_id: str | None,
        tipo: str,
        valor: str | None,
        valor_previo: str | None,
        actor: Actor,
    ) -> None:
        self.c.execute(
            "INSERT INTO mesa_sesion_eventos "
            "(empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, valor_previo, actor) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, valor_previo, actor.usuario_id),
        )

    def _bloquear_mesa(self, empresa_id: str, sucursal_id: str, mesa_id: str) -> None:
        self.c.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
            (empresa_id, f"mesa:{sucursal_id}:{mesa_id}"),
        )

    def _bloquear_mesas(self, empresa_id: str, sucursal_id: str, mesa_ids: list[str]) -> None:
        for mesa_id in sorted(set(mesa_ids)):
            self._bloquear_mesa(empresa_id, sucursal_id, mesa_id)

    def _cuenta_abierta_mesa(self, empresa_id: str, sucursal_id: str, mesa_id: str) -> dict | None:
        f = self.c.execute(
            "SELECT id, abierta_en, atendido_por, comensales, socio_fidelizacion_id, preferencias_cliente, "
            "estado_operativo, total_clp - pagado_clp, responsable, cuenta_pedida_en, total_clp, pagado_clp, "
            "COALESCE(descuento_fidelizacion_clp, 0), canal_servicio, zona_snapshot, asientos_snapshot, mesa_origen_id "
            "FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND estado = 'abierta'",
            (empresa_id, sucursal_id, mesa_id),
        ).fetchone()
        if f is None:
            return None
        keys = (
            "cuenta_id", "abierta_en", "atendido_por", "comensales", "socio_fidelizacion_id",
            "preferencias_cliente", "estado_operativo", "saldo_clp", "responsable", "cuenta_pedida_en",
            "total_clp", "pagado_clp", "descuento_fidelizacion_clp", "canal_servicio",
            "zona_snapshot", "asientos_snapshot", "mesa_origen_id",
        )
        return dict(zip(keys, f))

    def _estados_unidad(self, empresa_id: str, cuenta_id: str) -> list[str]:
        return [
            r[0]
            for r in self.c.execute(
                "SELECT estado FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s",
                (empresa_id, cuenta_id),
            ).fetchall()
        ]

    def _tiempos_etapa(self, empresa_id: str, cuenta_id: str, abierta_en: datetime) -> dict[str, Any]:
        primera_linea = self.c.execute(
            "SELECT min(creado_en) FROM lineas_cuenta WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()[0]
        # comanda_eventos no tiene cuenta_id: se une por comandas.
        enviada = self.c.execute(
            "SELECT min(e.creado_en) FROM comanda_eventos e "
            "JOIN comandas c ON c.empresa_id = e.empresa_id AND c.id = e.comanda_id "
            "WHERE e.empresa_id = %s AND c.cuenta_id = %s AND e.evento = 'enviada'",
            (empresa_id, cuenta_id),
        ).fetchone()[0]
        preparada = self.c.execute(
            "SELECT min(e.creado_en) FROM comanda_eventos e "
            "JOIN comandas c ON c.empresa_id = e.empresa_id AND c.id = e.comanda_id "
            "WHERE e.empresa_id = %s AND c.cuenta_id = %s AND e.evento = 'preparada'",
            (empresa_id, cuenta_id),
        ).fetchone()[0]
        entregada = self.c.execute(
            "SELECT min(e.creado_en) FROM comanda_eventos e "
            "JOIN comandas c ON c.empresa_id = e.empresa_id AND c.id = e.comanda_id "
            "WHERE e.empresa_id = %s AND c.cuenta_id = %s AND e.evento = 'entregada'",
            (empresa_id, cuenta_id),
        ).fetchone()[0]
        return self._armar_tiempos(abierta_en, primera_linea, enviada, preparada, entregada)

    def _armar_tiempos(self, abierta_en, primera_linea, enviada, preparada, entregada) -> dict[str, Any]:
        return {
            "apertura": abierta_en.isoformat() if abierta_en else None,
            "pedido": primera_linea.isoformat() if primera_linea else None,
            "cocina": enviada.isoformat() if enviada else None,
            "listo": preparada.isoformat() if preparada else None,
            "entrega": entregada.isoformat() if entregada else None,
            "minutos_espera_pedido": _minutos(abierta_en) if primera_linea is None else _minutos(abierta_en, primera_linea),
            "minutos_en_cocina": _minutos(enviada) if enviada and not preparada else (
                _minutos(enviada, preparada) if enviada and preparada else None
            ),
        }

    def _ve_pii(self, actor: Actor, empresa_id: str, sucursal_id: str) -> bool:
        aplicables = [
            m for m in actor.membresias
            if m.empresa_id == empresa_id and (m.sucursal_id is None or m.sucursal_id == sucursal_id)
        ]
        return any(m.rol in ROLES_PII_SALON for m in aplicables)

    def _saldo_vigente(self, empresa_id: str, socio_id: str) -> int:
        """Saldo usable ahora (misma regla que caja/ficha: descuenta lotes vencidos aún no barridos)."""
        fila = self.c.execute(
            f"SELECT {saldo_vigente_sql()} FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
            (empresa_id, socio_id),
        ).fetchone()
        return int(fila[0] or 0) if fila else 0

    def _puntos_por_vencer_30d(self, empresa_id: str, socio_id: str) -> int:
        fila = self.c.execute(SQL_PUNTOS_POR_VENCER_30D, (empresa_id, socio_id)).fetchone()
        return int(fila[0] or 0)

    def _saldos_vigentes_lote(self, empresa_id: str, socio_ids: list[str]) -> dict[str, int]:
        if not socio_ids:
            return {}
        return {
            r[0]: int(r[1] or 0)
            for r in self.c.execute(
                f"SELECT id, {saldo_vigente_sql()} FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND id = ANY(%s)",
                (empresa_id, socio_ids),
            ).fetchall()
        }

    def _socio(self, empresa_id: str, socio_id: str | None, *, con_pii: bool) -> dict | None:
        if not socio_id:
            return None
        f = self.c.execute(
            f"SELECT id, nombre, nivel, {saldo_vigente_sql()}, identificador FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND id = %s",
            (empresa_id, socio_id),
        ).fetchone()
        if f is None:
            return None
        visitas = self.c.execute(
            "SELECT count(*) FROM cuentas "
            "WHERE empresa_id = %s AND socio_fidelizacion_id = %s "
            "AND abierta_en >= date_trunc('month', now() AT TIME ZONE 'America/Santiago') "
            "AT TIME ZONE 'America/Santiago'",
            (empresa_id, socio_id),
        ).fetchone()[0]
        saldo = int(f[3] or 0)
        por_vencer = self._puntos_por_vencer_30d(empresa_id, socio_id)
        base = {"socio_id": f[0], "es_club": True, "visitas_mes": int(visitas)}
        if not con_pii:
            return base
        return {
            **base,
            "nombre": f[1],
            "nivel": f[2],
            "saldo_puntos": saldo,
            "puntos_por_vencer_30d": por_vencer,
            "identificador": enmascarar_telefono(f[4]) if (f[4] or "").startswith("+") else None,
        }

    def _telefono_visita(self, empresa_id: str, cuenta_id: str | None) -> str | None:
        if not cuenta_id:
            return None
        f = self.c.execute(
            "SELECT telefono_e164 FROM pedidos_web_contacto WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()
        return f[0] if f else None

    def _nombre_atendido(self, usuario_id: str | None) -> str | None:
        if not usuario_id:
            return None
        f = self.c.execute("SELECT nombre FROM usuarios WHERE id = %s", (usuario_id,)).fetchone()
        return f[0] if f else None

    def _leer_parametros(self, empresa_id: str, sucursal_id: str) -> dict[str, Any]:
        fila = self.c.execute(
            "SELECT horarios, permanencia_ambar_min, permanencia_alerta_min, espera_sin_pedido_min, cocina_min, "
            "actualizado_en, actualizado_por FROM salon_parametros "
            "WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        base = parametros_por_defecto()
        if fila is None:
            return {**base, "actualizado_en": None, "actualizado_por": None, "por_defecto": True}
        horarios = fila[0] if fila[0] else base["horarios"]
        return {
            "horarios": horarios,
            "permanencia_ambar_min": int(fila[1]),
            "permanencia_alerta_min": int(fila[2]),
            "espera_sin_pedido_min": int(fila[3]),
            "cocina_min": int(fila[4]),
            "actualizado_en": fila[5].isoformat() if fila[5] else None,
            "actualizado_por": fila[6],
            "por_defecto": False,
        }

    def _snapshots_mesa(self, empresa_id: str, sucursal_id: str, mesa_id: str | None) -> tuple[str | None, int | None]:
        return snapshots_mesa(self.c, empresa_id, sucursal_id, mesa_id)

    def _exigir_mesa(self, empresa_id: str, sucursal_id: str, mesa_id: str) -> tuple:
        mesa = self.c.execute(
            "SELECT id, nombre, activa, por_limpiar FROM mesas "
            "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
            (empresa_id, sucursal_id, mesa_id),
        ).fetchone()
        if mesa is None:
            raise NoEncontrado("recurso no encontrado")
        return mesa

    def enriquecer_mesas(self, actor: Actor, empresa_id: str, sucursal_id: str, mesas: list[dict]) -> list[dict]:
        """Agrega señales en vivo a la lista de mesas del GET /salon. Permiso: ver."""
        actor.exigir("ver", empresa_id, sucursal_id)
        ve_pii = self._ve_pii(actor, empresa_id, sucursal_id)
        params = self._leer_parametros(empresa_id, sucursal_id)
        cuenta_ids = [m["cuenta_id"] for m in mesas if m.get("cuenta_id")]

        cuentas: dict[str, dict] = {}
        if cuenta_ids:
            for f in self.c.execute(
                "SELECT id, abierta_en, atendido_por, comensales, socio_fidelizacion_id, preferencias_cliente, "
                "estado_operativo, total_clp - pagado_clp, responsable, cuenta_pedida_en "
                "FROM cuentas WHERE empresa_id = %s AND id = ANY(%s) AND estado = 'abierta'",
                (empresa_id, cuenta_ids),
            ).fetchall():
                cuentas[f[0]] = {
                    "cuenta_id": f[0], "abierta_en": f[1], "atendido_por": f[2], "comensales": f[3],
                    "socio_fidelizacion_id": f[4], "preferencias_cliente": f[5], "estado_operativo": f[6],
                    "saldo_clp": f[7], "responsable": f[8], "cuenta_pedida_en": f[9],
                }

        estados_por_cuenta: dict[str, list[str]] = {cid: [] for cid in cuenta_ids}
        if cuenta_ids:
            for cid, estado in self.c.execute(
                "SELECT cuenta_id, estado FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = ANY(%s)",
                (empresa_id, cuenta_ids),
            ).fetchall():
                estados_por_cuenta.setdefault(cid, []).append(estado)

        primera_linea: dict[str, datetime] = {}
        eventos_comanda: dict[str, dict[str, datetime]] = {cid: {} for cid in cuenta_ids}
        if cuenta_ids:
            for cid, creado in self.c.execute(
                "SELECT cuenta_id, min(creado_en) FROM lineas_cuenta "
                "WHERE empresa_id = %s AND cuenta_id = ANY(%s) GROUP BY cuenta_id",
                (empresa_id, cuenta_ids),
            ).fetchall():
                primera_linea[cid] = creado
            for cid, evento, creado in self.c.execute(
                "SELECT c.cuenta_id, e.evento, min(e.creado_en) FROM comanda_eventos e "
                "JOIN comandas c ON c.empresa_id = e.empresa_id AND c.id = e.comanda_id "
                "WHERE e.empresa_id = %s AND c.cuenta_id = ANY(%s) "
                "AND e.evento IN ('enviada', 'preparada', 'entregada') "
                "GROUP BY c.cuenta_id, e.evento",
                (empresa_id, cuenta_ids),
            ).fetchall():
                eventos_comanda.setdefault(cid, {})[evento] = creado

        socio_ids = list({
            c["socio_fidelizacion_id"] for c in cuentas.values() if c.get("socio_fidelizacion_id")
        })
        socios_info: dict[str, tuple] = {}
        visitas_mes: dict[str, int] = {}
        saldos: dict[str, int] = {}
        por_vencer: dict[str, int] = {}
        if socio_ids:
            for f in self.c.execute(
                f"SELECT id, nombre, nivel, {saldo_vigente_sql()}, identificador FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND id = ANY(%s)",
                (empresa_id, socio_ids),
            ).fetchall():
                socios_info[f[0]] = f
            for sid, n in self.c.execute(
                "SELECT socio_fidelizacion_id, count(*) FROM cuentas "
                "WHERE empresa_id = %s AND socio_fidelizacion_id = ANY(%s) "
                "AND abierta_en >= date_trunc('month', now() AT TIME ZONE 'America/Santiago') "
                "AT TIME ZONE 'America/Santiago' GROUP BY socio_fidelizacion_id",
                (empresa_id, socio_ids),
            ).fetchall():
                visitas_mes[sid] = int(n)
            saldos = self._saldos_vigentes_lote(empresa_id, socio_ids)
            for sid, n in self.c.execute(
                "SELECT socio_id, COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos "
                "WHERE empresa_id = %s AND socio_id = ANY(%s) AND puntos_disponibles > 0 "
                "AND vence_en > clock_timestamp() "
                "AND vence_en <= clock_timestamp() + interval '30 days' GROUP BY socio_id",
                (empresa_id, socio_ids),
            ).fetchall():
                por_vencer[sid] = int(n or 0)

        telefonos: dict[str, str] = {}
        if ve_pii and cuenta_ids:
            for cid, tel in self.c.execute(
                "SELECT cuenta_id, telefono_e164 FROM pedidos_web_contacto "
                "WHERE empresa_id = %s AND cuenta_id = ANY(%s)",
                (empresa_id, cuenta_ids),
            ).fetchall():
                telefonos[cid] = tel

        atendidos = list({c["atendido_por"] for c in cuentas.values() if c.get("atendido_por")})
        nombres: dict[str, str] = {}
        if atendidos:
            for uid, nombre in self.c.execute(
                "SELECT id, nombre FROM usuarios WHERE id = ANY(%s)", (atendidos,)
            ).fetchall():
                nombres[uid] = nombre

        out = []
        for m in mesas:
            fila = dict(m)
            cuenta = cuentas.get(m["cuenta_id"]) if m.get("cuenta_id") else None
            estados = estados_por_cuenta.get(m["cuenta_id"], []) if m.get("cuenta_id") else []
            override = cuenta.get("estado_operativo") if cuenta else None
            pedida = cuenta.get("cuenta_pedida_en") if cuenta else None
            estado = derivar_estado(
                bool(m.get("por_limpiar")), m.get("cuenta_id"), override, estados, pedida,
            )
            abierta_en = cuenta["abierta_en"] if cuenta else None
            minutos = _minutos(abierta_en) if abierta_en else None
            tiempos = None
            if cuenta:
                ev = eventos_comanda.get(cuenta["cuenta_id"], {})
                tiempos = self._armar_tiempos(
                    abierta_en,
                    primera_linea.get(cuenta["cuenta_id"]),
                    ev.get("enviada"),
                    ev.get("preparada"),
                    ev.get("entregada"),
                )
            socio = None
            sid = cuenta.get("socio_fidelizacion_id") if cuenta else None
            if sid and sid in socios_info:
                f = socios_info[sid]
                socio = {"socio_id": f[0], "es_club": True, "visitas_mes": visitas_mes.get(sid, 0)}
                if ve_pii:
                    socio.update({
                        "nombre": f[1],
                        "nivel": f[2],
                        "saldo_puntos": saldos.get(sid, 0),
                        "puntos_por_vencer_30d": por_vencer.get(sid, 0),
                        "identificador": enmascarar_telefono(f[4]) if (f[4] or "").startswith("+") else None,
                    })
            telefono = telefonos.get(m.get("cuenta_id")) if ve_pii else None
            alerta_sla = None
            if tiempos and tiempos.get("minutos_espera_pedido") is not None and tiempos["pedido"] is None:
                if tiempos["minutos_espera_pedido"] >= params["espera_sin_pedido_min"]:
                    alerta_sla = "espera_pedido"
            if tiempos and tiempos.get("minutos_en_cocina") is not None and tiempos.get("listo") is None:
                if (tiempos["minutos_en_cocina"] or 0) >= params["cocina_min"]:
                    alerta_sla = "cocina"

            fidelizacion = None
            if cuenta:
                fidelizacion = {"tipo": "club" if socio else "nuevo"}
                if ve_pii:
                    fidelizacion.update({
                        "club": socio,
                        "telefono_enmascarado": enmascarar_telefono(telefono),
                        "preferencias": cuenta.get("preferencias_cliente"),
                    })
                elif socio:
                    # Solo el distintivo anónimo (sin nombre, puntos ni celular).
                    fidelizacion["club"] = {"es_club": True}

            fila.update({
                "estado_operativo": estado,
                "abierta_en": abierta_en.isoformat() if abierta_en else None,
                "minutos_abierta": minutos,
                "sesion_olvidada": minutos is not None and minutos > UMBRAL_SESION_OLVIDADA_MIN,
                "alerta_permanencia": _alerta_permanencia(
                    minutos, params["permanencia_ambar_min"], params["permanencia_alerta_min"],
                ),
                "alerta_sla": alerta_sla,
                "comensales": cuenta.get("comensales") if cuenta else None,
                "atendido_por": cuenta.get("atendido_por") if cuenta else None,
                "atendido_nombre": nombres.get(cuenta.get("atendido_por")) if cuenta else None,
                "fidelizacion": fidelizacion,
                "tiempos": tiempos,
                "por_limpiar": bool(m.get("por_limpiar")),
                "cuenta_pedida_en": pedida.isoformat() if pedida else None,
            })
            out.append(fila)
        return out

    def resumen_vivo(self, actor: Actor, empresa_id: str, sucursal_id: str, mesas: list[dict]) -> dict:
        actor.exigir("ver", empresa_id, sucursal_id)
        params = self._leer_parametros(empresa_id, sucursal_id)
        activas = [m for m in mesas if m.get("activa") is not False and m.get("pos_x") is not None]
        ocupadas = [m for m in activas if m.get("cuenta_id") or m.get("estado_operativo") == "por_limpiar"]
        olvidadas = [m for m in ocupadas if (m.get("minutos_abierta") or 0) > UMBRAL_SESION_OLVIDADA_MIN]
        vigentes = [m for m in ocupadas if m not in olvidadas]
        con_tiempo = [m["minutos_abierta"] for m in vigentes if m.get("minutos_abierta") is not None]
        esperas = []
        for m in vigentes:
            t = m.get("tiempos") or {}
            if t.get("minutos_espera_pedido") is not None and t.get("pedido") is None:
                esperas.append(t["minutos_espera_pedido"])
            elif t.get("minutos_en_cocina") is not None and t.get("listo") is None:
                esperas.append(t["minutos_en_cocina"])
        return {
            "mesas_activas": len(activas),
            "mesas_ocupadas": len([m for m in activas if m.get("cuenta_id")]),
            "mesas_por_limpiar": len([m for m in activas if m.get("estado_operativo") == "por_limpiar"]),
            "ocupacion_pct": round(100.0 * len([m for m in activas if m.get("cuenta_id")]) / max(1, len(activas)), 1),
            "permanencia_promedio_min": round(sum(con_tiempo) / len(con_tiempo), 1) if con_tiempo else None,
            "espera_servicio_promedio_min": round(sum(esperas) / len(esperas), 1) if esperas else None,
            "mesas_sesion_olvidada": len(olvidadas),
            "umbral_sesion_olvidada_min": UMBRAL_SESION_OLVIDADA_MIN,
            "umbrales": {
                "permanencia_ambar_min": params["permanencia_ambar_min"],
                "permanencia_alerta_min": params["permanencia_alerta_min"],
                "espera_sin_pedido_min": params["espera_sin_pedido_min"],
                "cocina_min": params["cocina_min"],
            },
        }

    def equipo_salon(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        """Personas del local que pueden atender mesas (caja/producción/admin/gerencia)."""
        actor.exigir("ver", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT DISTINCT u.id, u.nombre, m.rol FROM usuarios u "
            "JOIN membresias m ON m.usuario_id = u.id AND m.empresa_id = u.empresa_id "
            "WHERE u.empresa_id = %s AND m.rol = ANY(%s) "
            "AND (m.sucursal_id IS NULL OR m.sucursal_id = %s) "
            "ORDER BY u.nombre",
            (empresa_id, list(ROLES_EQUIPO_SALON), sucursal_id),
        ).fetchall()
        # Agrupa roles por usuario
        por_id: dict[str, dict] = {}
        for uid, nombre, rol in filas:
            if uid not in por_id:
                por_id[uid] = {"usuario_id": uid, "nombre": nombre, "roles": []}
            por_id[uid]["roles"].append(rol)
        return list(por_id.values())

    def buscar_socios_club(self, actor: Actor, empresa_id: str, sucursal_id: str, consulta: str, *, limite: int = 15) -> list[dict]:
        """Búsqueda rápida de socios del Club para vincular en la ficha de mesa."""
        actor.exigir("operar_salon", empresa_id, sucursal_id)
        q = (consulta or "").strip()
        if len(q) < 2:
            raise TransicionInvalida("escribe al menos 2 letras o dígitos para buscar")
        limite = max(1, min(int(limite or 15), 40))
        like = f"%{q.lower()}%"
        # También prueba E.164 si parece celular.
        variantes = []
        try:
            from .telefono_cl import normalizar_telefono_cl
            variantes = [normalizar_telefono_cl(q).lower()]
        except TransicionInvalida:
            variantes = []
        filas = self.c.execute(
            f"SELECT id, identificador, nombre, nivel, {saldo_vigente_sql()} FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND ("
            " lower(coalesce(nombre, '')) LIKE %s OR lower(coalesce(identificador, '')) LIKE %s "
            " OR identificador = ANY(%s)"
            ") ORDER BY nombre NULLS LAST LIMIT %s",
            (empresa_id, like, like, variantes, limite),
        ).fetchall()
        ids = [r[0] for r in filas]
        por_vencer = {}
        if ids:
            for sid, n in self.c.execute(
                "SELECT socio_id, COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos "
                "WHERE empresa_id = %s AND socio_id = ANY(%s) AND puntos_disponibles > 0 "
                "AND vence_en > clock_timestamp() "
                "AND vence_en <= clock_timestamp() + interval '30 days' GROUP BY socio_id",
                (empresa_id, ids),
            ).fetchall():
                por_vencer[sid] = int(n or 0)
        return [
            {
                "socio_id": r[0],
                "identificador": enmascarar_telefono(r[1]) if (r[1] or "").startswith("+") else r[1],
                "nombre": r[2],
                "nivel": r[3],
                "saldo_puntos": int(r[4] or 0),
                "puntos_por_vencer_30d": por_vencer.get(r[0], 0),
            }
            for r in filas
        ]

    def ficha_socio_salon(self, actor: Actor, empresa_id: str, sucursal_id: str, socio_id: str) -> dict:
        """Ficha rápida de un socio para el salón: saldo vigente, visitas, gasto y favoritos."""
        actor.exigir("operar_salon", empresa_id, sucursal_id)
        f = self.c.execute(
            "SELECT id, identificador, nombre, nivel, notas_preferencias FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND id = %s",
            (empresa_id, socio_id),
        ).fetchone()
        if f is None:
            raise NoEncontrado("recurso no encontrado")
        visitas_mes = self.c.execute(
            "SELECT count(*) FROM cuentas "
            "WHERE empresa_id = %s AND socio_fidelizacion_id = %s AND estado = 'liquidada' "
            "AND abierta_en >= date_trunc('month', now() AT TIME ZONE 'America/Santiago') "
            "AT TIME ZONE 'America/Santiago'",
            (empresa_id, socio_id),
        ).fetchone()[0]
        tot = self.c.execute(
            "SELECT count(*), COALESCE(SUM(total_clp), 0) FROM cuentas "
            "WHERE empresa_id = %s AND socio_fidelizacion_id = %s AND estado = 'liquidada'",
            (empresa_id, socio_id),
        ).fetchone()
        canal = self.c.execute(
            "SELECT COALESCE(canal_servicio, CASE WHEN mesa_id IS NOT NULL THEN 'mesa' ELSE 'mostrador' END) AS canal, "
            "count(*) FROM cuentas WHERE empresa_id = %s AND socio_fidelizacion_id = %s AND estado = 'liquidada' "
            "GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
            (empresa_id, socio_id),
        ).fetchone()
        prefs_cuenta = self.c.execute(
            "SELECT preferencias_cliente FROM cuentas "
            "WHERE empresa_id = %s AND socio_fidelizacion_id = %s AND preferencias_cliente IS NOT NULL "
            "ORDER BY abierta_en DESC LIMIT 1",
            (empresa_id, socio_id),
        ).fetchone()
        favoritos = [
            {"producto_id": r[0], "nombre": r[1], "cantidad": int(r[2])}
            for r in self.c.execute(
                "SELECT l.producto_id, p.nombre, SUM(l.cantidad) AS cant "
                "FROM lineas_cuenta l "
                "JOIN cuentas c ON c.empresa_id = l.empresa_id AND c.id = l.cuenta_id "
                "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
                "WHERE l.empresa_id = %s AND c.socio_fidelizacion_id = %s AND c.estado = 'liquidada' "
                "GROUP BY l.producto_id, p.nombre ORDER BY cant DESC, p.nombre LIMIT 3",
                (empresa_id, socio_id),
            ).fetchall()
        ]
        preferencias = (prefs_cuenta[0] if prefs_cuenta else None) or f[4]
        return {
            "socio_id": f[0],
            "identificador": enmascarar_telefono(f[1]) if (f[1] or "").startswith("+") else f[1],
            "nombre": f[2],
            "nivel": f[3],
            "saldo_puntos": self._saldo_vigente(empresa_id, socio_id),
            "puntos_por_vencer_30d": self._puntos_por_vencer_30d(empresa_id, socio_id),
            "visitas_mes": int(visitas_mes or 0),
            "visitas_totales": int(tot[0] or 0),
            "gasto_historico_clp": int(tot[1] or 0),
            "canal_habitual": canal[0] if canal else None,
            "preferencias": preferencias,
            "productos_favoritos": favoritos,
        }

    def obtener_parametros(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("ver", empresa_id, sucursal_id)
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")
        return self._leer_parametros(empresa_id, sucursal_id)

    def actualizar_parametros(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        horarios=None,
        permanencia_ambar_min: int | None = None,
        permanencia_alerta_min: int | None = None,
        espera_sin_pedido_min: int | None = None,
        cocina_min: int | None = None,
        clave: str | None = None,
    ) -> dict:
        actor.exigir("configurar_estructura", empresa_id, sucursal_id)

        def operacion():
            if self.c.execute(
                "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)
            ).fetchone() is None:
                raise NoEncontrado("recurso no encontrado")
            actual = self._leer_parametros(empresa_id, sucursal_id)
            nuevos_horarios = actual["horarios"] if horarios is None else self._validar_horarios(horarios)
            ambar = actual["permanencia_ambar_min"] if permanencia_ambar_min is None else int(permanencia_ambar_min)
            alerta = actual["permanencia_alerta_min"] if permanencia_alerta_min is None else int(permanencia_alerta_min)
            espera = actual["espera_sin_pedido_min"] if espera_sin_pedido_min is None else int(espera_sin_pedido_min)
            cocina = actual["cocina_min"] if cocina_min is None else int(cocina_min)
            if not (5 <= ambar <= 240):
                raise TransicionInvalida("la permanencia ámbar debe estar entre 5 y 240 minutos")
            if not (10 <= alerta <= 480):
                raise TransicionInvalida("la permanencia de alerta debe estar entre 10 y 480 minutos")
            if alerta < ambar:
                raise TransicionInvalida("la alerta de permanencia no puede ser menor que el umbral ámbar")
            if not (1 <= espera <= 120):
                raise TransicionInvalida("la espera sin pedido debe estar entre 1 y 120 minutos")
            if not (1 <= cocina <= 180):
                raise TransicionInvalida("el umbral de cocina debe estar entre 1 y 180 minutos")
            import json
            self.c.execute(
                "INSERT INTO salon_parametros (empresa_id, sucursal_id, horarios, permanencia_ambar_min, "
                "permanencia_alerta_min, espera_sin_pedido_min, cocina_min, actualizado_por) "
                "VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s, %s) "
                "ON CONFLICT (empresa_id, sucursal_id) DO UPDATE SET "
                "horarios = EXCLUDED.horarios, permanencia_ambar_min = EXCLUDED.permanencia_ambar_min, "
                "permanencia_alerta_min = EXCLUDED.permanencia_alerta_min, "
                "espera_sin_pedido_min = EXCLUDED.espera_sin_pedido_min, cocina_min = EXCLUDED.cocina_min, "
                "actualizado_en = clock_timestamp(), actualizado_por = EXCLUDED.actualizado_por",
                (empresa_id, sucursal_id, json.dumps(nuevos_horarios), ambar, alerta, espera, cocina, actor.usuario_id),
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "actualizar_parametros_salon", "salon_parametros", sucursal_id,
                datos={"ambar": ambar, "alerta": alerta, "espera": espera, "cocina": cocina},
            )
            return self._leer_parametros(empresa_id, sucursal_id)

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "actualizar_parametros_salon",
                {
                    "sucursal": sucursal_id, "horarios": horarios,
                    "ambar": permanencia_ambar_min, "alerta": permanencia_alerta_min,
                    "espera": espera_sin_pedido_min, "cocina": cocina_min,
                },
                operacion,
            )

    def _validar_horarios(self, horarios) -> list[dict]:
        if not isinstance(horarios, list) or len(horarios) != 7:
            raise TransicionInvalida("los horarios deben tener 7 días (lunes a domingo)")
        out = []
        for dia in horarios:
            if not isinstance(dia, dict):
                raise TransicionInvalida("cada día del horario debe indicar apertura y cierre")
            cerrado = bool(dia.get("cerrado"))
            apertura = str(dia.get("apertura") or "08:00")
            cierre = str(dia.get("cierre") or "22:00")
            if not cerrado:
                if not _HHMM.match(apertura) or not _HHMM.match(cierre):
                    raise TransicionInvalida("indica apertura y cierre en formato HH:MM (00:00–23:59)")
                if cierre <= apertura:
                    raise TransicionInvalida("el cierre debe ser posterior a la apertura")
            out.append({"apertura": apertura, "cierre": cierre, "cerrado": cerrado})
        return out

    def asignar_responsable(
        self, actor: Actor, empresa_id: str, sucursal_id: str, mesa_id: str, usuario_id: str | None, *, clave: str | None = None
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)

        def operacion():
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_id)
            if cuenta is None:
                raise TransicionInvalida("la mesa no tiene cuenta abierta")
            if usuario_id is not None:
                ok = self.c.execute(
                    "SELECT 1 FROM usuarios u JOIN membresias m ON m.usuario_id = u.id AND m.empresa_id = u.empresa_id "
                    "WHERE u.id = %s AND u.empresa_id = %s AND m.rol = ANY(%s) "
                    "AND (m.sucursal_id IS NULL OR m.sucursal_id = %s)",
                    (usuario_id, empresa_id, list(ROLES_EQUIPO_SALON), sucursal_id),
                ).fetchone()
                if ok is None:
                    raise TransicionInvalida("esa persona no atiende este local")
            previo = cuenta.get("atendido_por")
            self.c.execute(
                "UPDATE cuentas SET atendido_por = %s, version = version + 1 WHERE empresa_id = %s AND id = %s",
                (usuario_id, empresa_id, cuenta["cuenta_id"]),
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_id,
                cuenta_id=cuenta["cuenta_id"], tipo="asignacion",
                valor=usuario_id, valor_previo=previo, actor=actor,
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "asignar_responsable_mesa", "cuenta", cuenta["cuenta_id"],
                datos={"mesa_id": mesa_id, "atendido_por": usuario_id},
            )
            return {
                "mesa_id": mesa_id,
                "cuenta_id": cuenta["cuenta_id"],
                "atendido_por": usuario_id,
                "atendido_nombre": self._nombre_atendido(usuario_id),
            }

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "asignar_responsable_mesa",
                                  {"mesa": mesa_id, "usuario": usuario_id}, operacion)

    def fijar_estado(
        self, actor: Actor, empresa_id: str, sucursal_id: str, mesa_id: str, estado: str, *, clave: str | None = None
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)
        if estado not in ESTADOS_FINOS:
            raise TransicionInvalida("estado operativo inválido")

        def operacion():
            mesa = self.c.execute(
                "SELECT id, por_limpiar FROM mesas WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                (empresa_id, sucursal_id, mesa_id),
            ).fetchone()
            if mesa is None:
                raise NoEncontrado("recurso no encontrado")
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_id)
            estados = self._estados_unidad(empresa_id, cuenta["cuenta_id"]) if cuenta else []
            previo = derivar_estado(
                bool(mesa[1]), cuenta["cuenta_id"] if cuenta else None,
                cuenta.get("estado_operativo") if cuenta else None, estados,
                cuenta.get("cuenta_pedida_en") if cuenta else None,
            )

            estaba_por_limpiar = bool(mesa[1])
            cuenta_evento = cuenta["cuenta_id"] if cuenta else None
            tipo_evento = "estado"

            if estado == "por_limpiar":
                if cuenta is not None:
                    raise TransicionInvalida("cierra la cuenta antes de marcar la mesa por limpiar")
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = true WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                )
            elif estado == "libre":
                if cuenta is not None:
                    raise TransicionInvalida("la mesa tiene cuenta abierta: no puede quedar libre")
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = false WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                )
                if estaba_por_limpiar:
                    # Solo asocia cuenta si el último cierre/limpieza de ESTA mesa
                    # es un cierre real. Traslado/unión deja 'limpieza': no heredar
                    # una visita cerrada anterior de la misma mesa.
                    ultimo = self.c.execute(
                        "SELECT tipo, cuenta_id FROM mesa_sesion_eventos "
                        "WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s "
                        "AND tipo IN ('cierre', 'limpieza') "
                        "ORDER BY creado_en DESC, id DESC LIMIT 1",
                        (empresa_id, sucursal_id, mesa_id),
                    ).fetchone()
                    if ultimo and ultimo[0] == "cierre" and ultimo[1]:
                        cuenta_evento = ultimo[1]
                    else:
                        cuenta_evento = None
                    tipo_evento = "liberacion"
            else:
                if cuenta is None:
                    raise TransicionInvalida("la mesa no tiene cuenta abierta")
                if estado == "cuenta_pedida":
                    self.c.execute(
                        "UPDATE cuentas SET estado_operativo = %s, "
                        "cuenta_pedida_en = COALESCE(cuenta_pedida_en, clock_timestamp()), "
                        "version = version + 1 WHERE empresa_id = %s AND id = %s",
                        (estado, empresa_id, cuenta["cuenta_id"]),
                    )
                else:
                    self.c.execute(
                        "UPDATE cuentas SET estado_operativo = %s, version = version + 1 WHERE empresa_id = %s AND id = %s",
                        (estado, empresa_id, cuenta["cuenta_id"]),
                    )
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = false WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                )

            self._registrar_evento(
                empresa_id, sucursal_id, mesa_id,
                cuenta_id=cuenta_evento, tipo=tipo_evento,
                valor=estado, valor_previo=previo, actor=actor,
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "fijar_estado_mesa", "mesa", mesa_id,
                datos={"estado": estado, "previo": previo},
            )
            return {"mesa_id": mesa_id, "estado_operativo": estado, "previo": previo}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "fijar_estado_mesa",
                                  {"mesa": mesa_id, "estado": estado}, operacion)

    def cuenta_pedida(
        self, actor: Actor, empresa_id: str, sucursal_id: str, mesa_id: str, *, clave: str | None = None
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)

        def operacion():
            self._bloquear_mesa(empresa_id, sucursal_id, mesa_id)
            self._exigir_mesa(empresa_id, sucursal_id, mesa_id)
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_id)
            if cuenta is None:
                raise TransicionInvalida("la mesa no tiene cuenta abierta")
            previo = cuenta.get("estado_operativo")
            self.c.execute(
                "UPDATE cuentas SET cuenta_pedida_en = COALESCE(cuenta_pedida_en, clock_timestamp()), "
                "estado_operativo = 'cuenta_pedida', version = version + 1 "
                "WHERE empresa_id = %s AND id = %s",
                (empresa_id, cuenta["cuenta_id"]),
            )
            pedida = self.c.execute(
                "SELECT cuenta_pedida_en FROM cuentas WHERE empresa_id = %s AND id = %s",
                (empresa_id, cuenta["cuenta_id"]),
            ).fetchone()[0]
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_id,
                cuenta_id=cuenta["cuenta_id"], tipo="cuenta_pedida",
                valor="cuenta_pedida", valor_previo=previo, actor=actor,
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "cuenta_pedida_mesa", "cuenta", cuenta["cuenta_id"],
                datos={"mesa_id": mesa_id},
            )
            return {
                "mesa_id": mesa_id,
                "cuenta_id": cuenta["cuenta_id"],
                "estado_operativo": "cuenta_pedida",
                "cuenta_pedida_en": pedida.isoformat() if pedida else None,
            }

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "cuenta_pedida_mesa",
                                  {"mesa": mesa_id}, operacion)

    def trasladar_mesa(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        mesa_origen_id: str,
        mesa_destino_id: str,
        *,
        clave: str | None = None,
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)
        if not mesa_destino_id or mesa_origen_id == mesa_destino_id:
            raise TransicionInvalida("elige una mesa destino distinta")

        def operacion():
            self._bloquear_mesas(empresa_id, sucursal_id, [mesa_origen_id, mesa_destino_id])
            origen = self._exigir_mesa(empresa_id, sucursal_id, mesa_origen_id)
            destino = self._exigir_mesa(empresa_id, sucursal_id, mesa_destino_id)
            if destino[2] is False:
                raise TransicionInvalida("la mesa destino no está activa")
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_origen_id)
            if cuenta is None:
                raise TransicionInvalida("la mesa de origen no tiene cuenta abierta")
            if self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_destino_id) is not None:
                raise TransicionInvalida("la mesa destino ya tiene una cuenta abierta")
            zona, asientos = self._snapshots_mesa(empresa_id, sucursal_id, mesa_destino_id)
            origen_previo = cuenta.get("mesa_origen_id") or mesa_origen_id
            self.c.execute(
                "UPDATE cuentas SET mesa_id = %s, mesa_origen_id = COALESCE(mesa_origen_id, %s), "
                "zona_snapshot = %s, asientos_snapshot = %s, version = version + 1 "
                "WHERE empresa_id = %s AND id = %s",
                (mesa_destino_id, mesa_origen_id, zona, asientos, empresa_id, cuenta["cuenta_id"]),
            )
            # Origen queda por limpiar: el grupo se fue y hay que sanitizar antes de sentar otro.
            self.c.execute(
                "UPDATE mesas SET por_limpiar = true WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                (empresa_id, sucursal_id, mesa_origen_id),
            )
            self.c.execute(
                "UPDATE mesas SET por_limpiar = false WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                (empresa_id, sucursal_id, mesa_destino_id),
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_origen_id,
                cuenta_id=cuenta["cuenta_id"], tipo="traslado",
                valor=mesa_destino_id, valor_previo=mesa_origen_id, actor=actor,
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_origen_id,
                cuenta_id=cuenta["cuenta_id"], tipo="limpieza",
                valor="por_limpiar", valor_previo=mesa_origen_id, actor=actor,
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_destino_id,
                cuenta_id=cuenta["cuenta_id"], tipo="traslado",
                valor=mesa_destino_id, valor_previo=mesa_origen_id, actor=actor,
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "trasladar_mesa", "cuenta", cuenta["cuenta_id"],
                datos={"origen": mesa_origen_id, "destino": mesa_destino_id, "mesa_origen_id": origen_previo},
            )
            return {
                "cuenta_id": cuenta["cuenta_id"],
                "mesa_origen_id": mesa_origen_id,
                "mesa_destino_id": mesa_destino_id,
                "zona_snapshot": zona,
                "asientos_snapshot": asientos,
                "origen_nombre": origen[1],
                "destino_nombre": destino[1],
            }

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "trasladar_mesa",
                {"origen": mesa_origen_id, "destino": mesa_destino_id}, operacion,
            )

    def _mover_consumo_a_cuenta(self, empresa_id: str, cuenta_origen_id: str, cuenta_destino_id: str) -> None:
        """Reasigna líneas y unidades en una sola sentencia para respetar la FK compuesta."""
        self.c.execute(
            "WITH movidas AS ("
            "  UPDATE lineas_cuenta SET cuenta_id = %s "
            "  WHERE empresa_id = %s AND cuenta_id = %s RETURNING id"
            ") "
            "UPDATE unidades_consumo SET cuenta_id = %s "
            "WHERE empresa_id = %s AND cuenta_id = %s "
            "AND (SELECT count(*) FROM movidas) >= 0",
            (cuenta_destino_id, empresa_id, cuenta_origen_id, cuenta_destino_id, empresa_id, cuenta_origen_id),
        )
        self.c.execute(
            "UPDATE comandas SET cuenta_id = %s WHERE empresa_id = %s AND cuenta_id = %s",
            (cuenta_destino_id, empresa_id, cuenta_origen_id),
        )
        self.c.execute(
            "UPDATE pagos SET cuenta_id = %s WHERE empresa_id = %s AND cuenta_id = %s",
            (cuenta_destino_id, empresa_id, cuenta_origen_id),
        )
        self.c.execute(
            "UPDATE documentos_venta SET cuenta_id = %s WHERE empresa_id = %s AND cuenta_id = %s",
            (cuenta_destino_id, empresa_id, cuenta_origen_id),
        )

    def _pedido_web_pendiente(self, empresa_id: str, cuenta_id: str) -> bool:
        fila = self.c.execute(
            "SELECT pago_confirmado FROM pedidos_web_contacto "
            "WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()
        return fila is not None and not bool(fila[0])

    def _tiene_canje_fidelizacion(self, empresa_id: str, cuenta_id: str, descuento_clp: int) -> bool:
        if int(descuento_clp or 0) > 0:
            return True
        return self.c.execute(
            "SELECT 1 FROM fidelizacion_movimientos "
            "WHERE empresa_id = %s AND tipo = 'canje' "
            "AND referencia_venta IN (%s, %s) LIMIT 1",
            (empresa_id, cuenta_id, f"{cuenta_id}:pesos"),
        ).fetchone() is not None

    def unir_cuentas(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        mesa_ids: list[str],
        mesa_destino_id: str,
        *,
        clave: str | None = None,
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)
        ids = [m for m in (mesa_ids or []) if m]
        if mesa_destino_id and mesa_destino_id not in ids:
            ids.append(mesa_destino_id)
        ids = list(dict.fromkeys(ids))
        if len(ids) < 2:
            raise TransicionInvalida("elige al menos dos mesas para unir las cuentas")
        if not mesa_destino_id:
            raise TransicionInvalida("indica la mesa destino")

        def operacion():
            self._bloquear_mesas(empresa_id, sucursal_id, ids)
            for mid in ids:
                self._exigir_mesa(empresa_id, sucursal_id, mid)
            destino = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_destino_id)
            if destino is None:
                raise TransicionInvalida("la mesa destino no tiene cuenta abierta")
            origenes = []
            for mid in ids:
                if mid == mesa_destino_id:
                    continue
                cta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mid)
                if cta is None:
                    raise TransicionInvalida(f"la mesa {mid} no tiene cuenta abierta")
                origenes.append((mid, cta))

            involucradas = [destino] + [c for _, c in origenes]
            for cta in involucradas:
                if self._pedido_web_pendiente(empresa_id, cta["cuenta_id"]):
                    raise TransicionInvalida(
                        "no se puede unir: hay un pedido web pendiente de pago; "
                        "confirma o anula el pago antes de unir las cuentas"
                    )
            for _, cta in origenes:
                if self._tiene_canje_fidelizacion(
                    empresa_id, cta["cuenta_id"], int(cta.get("descuento_fidelizacion_clp") or 0)
                ):
                    raise TransicionInvalida(
                        "no se puede unir: la cuenta de origen tiene canjes del Club Fadwa; "
                        "revierte el canje antes de unir"
                    )
            socios_distintos = {
                cta.get("socio_fidelizacion_id")
                for cta in involucradas
                if cta.get("socio_fidelizacion_id")
            }
            if len(socios_distintos) > 1:
                raise TransicionInvalida(
                    "no se puede unir: las cuentas tienen socios distintos del Club Fadwa; "
                    "unifica el socio antes de unir"
                )

            dest_id = destino["cuenta_id"]
            comensales = int(destino.get("comensales") or 0)
            socio = destino.get("socio_fidelizacion_id")
            prefs = destino.get("preferencias_cliente")
            atendido = destino.get("atendido_por")
            pedida = destino.get("cuenta_pedida_en")
            canal_destino = destino.get("canal_servicio")
            for mid, cta in origenes:
                self._mover_consumo_a_cuenta(empresa_id, cta["cuenta_id"], dest_id)
                comensales += int(cta.get("comensales") or 0)
                if socio is None and cta.get("socio_fidelizacion_id"):
                    socio = cta["socio_fidelizacion_id"]
                if not prefs and cta.get("preferencias_cliente"):
                    prefs = cta["preferencias_cliente"]
                if atendido is None and cta.get("atendido_por"):
                    atendido = cta["atendido_por"]
                if pedida is None and cta.get("cuenta_pedida_en"):
                    pedida = cta["cuenta_pedida_en"]
                # Conserva canal web si la origen ya era pedido QR / web.
                canal_origen = cta.get("canal_servicio")
                if canal_destino not in ("web_mesa", "web_retiro") and canal_origen in ("web_mesa", "web_retiro"):
                    canal_destino = canal_origen
                self.c.execute(
                    "UPDATE cuentas SET estado = 'anulada', mesa_id = NULL, cuenta_unida_en_id = %s, "
                    "total_clp = 0, pagado_clp = 0, version = version + 1 "
                    "WHERE empresa_id = %s AND id = %s",
                    (dest_id, empresa_id, cta["cuenta_id"]),
                )
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = true WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mid),
                )
                self._registrar_evento(
                    empresa_id, sucursal_id, mid,
                    cuenta_id=cta["cuenta_id"], tipo="union_cuentas",
                    valor=dest_id, valor_previo=cta["cuenta_id"], actor=actor,
                )
                self._registrar_evento(
                    empresa_id, sucursal_id, mid,
                    cuenta_id=cta["cuenta_id"], tipo="limpieza",
                    valor="por_limpiar", valor_previo=mid, actor=actor,
                )
            # Conserva los totales ya neteados de cada cuenta (cancelaciones y canjes incluidos).
            total_neto = int(destino.get("total_clp") or 0) + sum(int(c.get("total_clp") or 0) for _, c in origenes)
            descuento = int(destino.get("descuento_fidelizacion_clp") or 0) + sum(
                int(c.get("descuento_fidelizacion_clp") or 0) for _, c in origenes
            )
            pagado = int(destino.get("pagado_clp") or 0) + sum(int(c.get("pagado_clp") or 0) for _, c in origenes)
            if pagado > total_neto:
                raise TransicionInvalida("los pagos de las cuentas unidas superan el total: revierte un pago antes")
            if comensales > 30:
                comensales = 30
            self.c.execute(
                "UPDATE cuentas SET total_clp = %s, pagado_clp = %s, descuento_fidelizacion_clp = %s, "
                "comensales = CASE WHEN %s > 0 THEN %s ELSE comensales END, "
                "socio_fidelizacion_id = COALESCE(socio_fidelizacion_id, %s), "
                "preferencias_cliente = COALESCE(preferencias_cliente, %s), "
                "atendido_por = COALESCE(atendido_por, %s), "
                "cuenta_pedida_en = COALESCE(cuenta_pedida_en, %s), "
                "canal_servicio = COALESCE(%s, canal_servicio), "
                "version = version + 1 WHERE empresa_id = %s AND id = %s",
                (
                    total_neto, pagado, descuento, comensales, comensales or None,
                    socio, prefs, atendido, pedida, canal_destino, empresa_id, dest_id,
                ),
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_destino_id,
                cuenta_id=dest_id, tipo="union_cuentas",
                valor=dest_id, valor_previo=",".join(c["cuenta_id"] for _, c in origenes), actor=actor,
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "unir_cuentas_mesa", "cuenta", dest_id,
                datos={"destino": mesa_destino_id, "origenes": [m for m, _ in origenes], "total_clp": total_neto},
            )
            return {
                "cuenta_id": dest_id,
                "mesa_destino_id": mesa_destino_id,
                "mesas_unidas": [m for m, _ in origenes],
                "total_clp": total_neto,
                "pagado_clp": pagado,
                "comensales": comensales or destino.get("comensales"),
            }

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "unir_cuentas_mesa",
                {"mesas": ids, "destino": mesa_destino_id}, operacion,
            )

    def fijar_comensales(
        self, actor: Actor, empresa_id: str, sucursal_id: str, mesa_id: str, comensales: int, *, clave: str | None = None
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)
        if not isinstance(comensales, int) or isinstance(comensales, bool) or not (1 <= comensales <= 30):
            raise TransicionInvalida("comensales debe ser entre 1 y 30")

        def operacion():
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_id)
            if cuenta is None:
                raise TransicionInvalida("la mesa no tiene cuenta abierta")
            previo = cuenta.get("comensales")
            self.c.execute(
                "UPDATE cuentas SET comensales = %s, version = version + 1 WHERE empresa_id = %s AND id = %s",
                (comensales, empresa_id, cuenta["cuenta_id"]),
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_id,
                cuenta_id=cuenta["cuenta_id"], tipo="comensales",
                valor=str(comensales), valor_previo=str(previo) if previo is not None else None, actor=actor,
            )
            return {"mesa_id": mesa_id, "cuenta_id": cuenta["cuenta_id"], "comensales": comensales}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "fijar_comensales_mesa",
                                  {"mesa": mesa_id, "comensales": comensales}, operacion)

    def vincular_cliente(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        mesa_id: str,
        *,
        socio_id: str | None = None,
        cliente_id: str | None = None,
        telefono: str | None = None,
        nombre: str | None = None,
        run: str | None = None,
        correo: str | None = None,
        consentimiento_whatsapp: bool | None = None,
        inscribir_club: bool | None = None,
        preferencias: str | None = None,
        clave: str | None = None,
    ) -> dict:
        actor.exigir("operar_salon", empresa_id, sucursal_id)

        def operacion():
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, mesa_id)
            if cuenta is None:
                raise TransicionInvalida("la mesa no tiene cuenta abierta")
            # cliente_id es alias de socio_id (canónico fidelizacion_socios).
            destino = socio_id or cliente_id
            e164 = None
            if telefono:
                from .telefono_cl import normalizar_telefono_cl
                e164 = normalizar_telefono_cl(telefono)
            quiere_alta = bool(inscribir_club) or (
                destino is None and nombre and (e164 or run or correo)
            )
            if destino is None and e164 and not quiere_alta:
                destino = socio_id_por_telefono(self.c, empresa_id, e164)
                if destino is None:
                    fila = self.c.execute(
                        "SELECT id FROM fidelizacion_socios "
                        "WHERE empresa_id = %s AND telefono_e164 = %s",
                        (empresa_id, e164),
                    ).fetchone()
                    destino = fila[0] if fila else None
            if destino is None and quiere_alta:
                nom = (nombre or "").strip()
                if len(nom) < 2:
                    raise TransicionInvalida(
                        "indica el nombre para inscribir al Club Fadwa"
                    )
                if not e164 and not run and not correo:
                    raise TransicionInvalida(
                        "para inscribir indica celular, RUN o correo"
                    )
                from .clientes import Clientes
                alta = Clientes(self.c).alta_rapida(
                    actor, empresa_id, nom,
                    telefono=e164, run=run, correo=correo,
                    consentimiento_whatsapp=bool(consentimiento_whatsapp),
                    inscribir_club=True,
                    sucursal_id=sucursal_id,
                )
                destino = (alta.get("club") or {}).get("socio_id") or alta.get("cliente_id")
                if not destino:
                    raise TransicionInvalida("no se pudo inscribir al Club Fadwa")
            elif destino is None and e164:
                # Teléfono sin coincidencia y sin datos de alta.
                nom = (nombre or "").strip()
                if len(nom) < 2:
                    raise TransicionInvalida(
                        "ese celular no está en el Club; indica nombre para inscribirlo ahora"
                    )
                from .clientes import Clientes
                alta = Clientes(self.c).alta_rapida(
                    actor, empresa_id, nom, telefono=e164, inscribir_club=True,
                    sucursal_id=sucursal_id,
                )
                destino = (alta.get("club") or {}).get("socio_id") or alta.get("cliente_id")
                if not destino:
                    raise TransicionInvalida("no se pudo inscribir al Club Fadwa")
            if destino is not None:
                ok = self.c.execute(
                    "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
                    (empresa_id, destino),
                ).fetchone()
                if ok is None:
                    raise NoEncontrado("recurso no encontrado")
            previo = cuenta.get("socio_fidelizacion_id")
            self.c.execute(
                "UPDATE cuentas SET socio_fidelizacion_id = %s, "
                "preferencias_cliente = COALESCE(%s, preferencias_cliente), "
                "version = version + 1 WHERE empresa_id = %s AND id = %s",
                (destino, preferencias, empresa_id, cuenta["cuenta_id"]),
            )
            self._registrar_evento(
                empresa_id, sucursal_id, mesa_id,
                cuenta_id=cuenta["cuenta_id"], tipo="cliente",
                valor=destino or "nuevo", valor_previo=previo, actor=actor,
            )
            return {
                "mesa_id": mesa_id,
                "cuenta_id": cuenta["cuenta_id"],
                "socio_fidelizacion_id": destino,
                "cliente_id": destino,
                "fidelizacion": self._socio(empresa_id, destino, con_pii=True),
            }

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "vincular_cliente_mesa",
                {
                    "mesa": mesa_id, "socio": socio_id or cliente_id,
                    "telefono": telefono, "nombre": nombre, "run": run,
                },
                operacion,
            )

    def marcar_por_limpiar_al_liquidar(self, empresa_id: str, sucursal_id: str, mesa_id: str | None, actor: Actor) -> None:
        """Hook post-liquidación: la mesa queda por limpiar y se registra el cierre."""
        if not mesa_id:
            return
        self.c.execute(
            "UPDATE mesas SET por_limpiar = true WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
            (empresa_id, sucursal_id, mesa_id),
        )
        self._registrar_evento(
            empresa_id, sucursal_id, mesa_id,
            cuenta_id=None, tipo="limpieza", valor="por_limpiar", valor_previo="servida", actor=actor,
        )
