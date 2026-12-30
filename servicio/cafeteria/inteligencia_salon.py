"""Inteligencia de Salón: permanencia, rotación, ticket, RevPASH y Club.

Consulta cuentas liquidadas, eventos de sesión y el plano. Cada indicador expone
tamaño de muestra y marca si es insuficiente. No inventa conclusiones.
Zona horaria: America/Santiago. Ventas brutas sin descuentos ni devoluciones (misma regla D-14).

Canales: mesa, mostrador, llevar, web_retiro, web_mesa (columna `canal_servicio` o el
mismo respaldo que `v_ds_visita_salon`). El mapa de calor y los turnos usan la hora
de llegada (`abierta_en` en Chile). RevPASH = venta de mesas / (asientos disponibles
× horas de apertura del período según `salon_parametros.horarios`).
"""
from __future__ import annotations

import statistics
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .fidelizacion_ledger import saldo_vigente_sql
from ..core.permisos import Actor, NoEncontrado
from .inteligencia_interna import _rango_fechas
from .operacion import Nucleo, TransicionInvalida
from .salon_vivo import HORARIOS_POR_DEFECTO, zona_de_mesa

ZONA_CHILE = ZoneInfo("America/Santiago")
MUESTRA_MINIMA = 5
# Una visita con la cuenta abierta más de 12 h no mide permanencia ni servicio: es una mesa que quedó abierta. Se cuenta como
# «atípica», sigue en ventas y ticket, y queda fuera de permanencia, servicio y RevPASH (que usan horas-mesa).
PERMANENCIA_MAXIMA_MIN = 12 * 60
# Una «hora punta» necesita al menos esta cantidad de llegadas en la misma franja para recomendar algo.
FRANJA_MIN_VISITAS = 3
DIAS_SEMANA = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")
CANALES = ("mesa", "mostrador", "llevar", "web_retiro", "web_mesa")


def _percentil(valores: list[float], p: float) -> float | None:
    if not valores:
        return None
    orden = sorted(valores)
    if len(orden) == 1:
        return round(orden[0], 1)
    k = (len(orden) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(orden) - 1)
    if f == c:
        return round(orden[f], 1)
    return round(orden[f] + (orden[c] - orden[f]) * (k - f), 1)


def _muestra(n: int) -> dict:
    return {"n": n, "suficiente": n >= MUESTRA_MINIMA}


def _canal_visita(canal_servicio: str | None, mesa_id: str | None, es_web: bool) -> str:
    if canal_servicio in CANALES:
        return canal_servicio
    if es_web and mesa_id:
        return "web_mesa"
    if es_web:
        return "web_retiro"
    if mesa_id:
        return "mesa"
    return "mostrador"


def _hhmm_a_horas(texto: str | None) -> float | None:
    if not texto or not isinstance(texto, str):
        return None
    partes = texto.strip().split(":")
    try:
        h = int(partes[0])
        m = int(partes[1]) if len(partes) > 1 else 0
    except (TypeError, ValueError):
        return None
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return h + m / 60.0


def _horas_dia(horario: dict | None) -> float:
    if not horario or horario.get("cerrado"):
        return 0.0
    apertura = _hhmm_a_horas(horario.get("apertura"))
    cierre = _hhmm_a_horas(horario.get("cierre"))
    if apertura is None or cierre is None:
        return 0.0
    if cierre <= apertura:
        return max(0.0, (24.0 - apertura) + cierre)
    return cierre - apertura


def horas_apertura_periodo(horarios: list, desde: date, hasta: date) -> float:
    """Suma de horas abiertas de cada día del rango (lun=0 … dom=6)."""
    if not horarios or len(horarios) < 7:
        horarios = HORARIOS_POR_DEFECTO
    total = 0.0
    dia = desde
    while dia <= hasta:
        total += _horas_dia(horarios[dia.weekday()] if dia.weekday() < len(horarios) else None)
        dia += timedelta(days=1)
    return total


def _iso(valor) -> str | None:
    if valor is None:
        return None
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    return str(valor)


class InteligenciaSalon(Nucleo):
    def _verificar_sucursal(self, empresa_id: str, sucursal_id: str) -> None:
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)
        ).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

    def _zonas(self, empresa_id: str, sucursal_id: str) -> list[dict]:
        f = self.c.execute(
            "SELECT elementos FROM planos_salon WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        if f is None or not f[0]:
            return []
        return [e for e in f[0] if e.get("tipo") in ("zona", "zona_espera")]

    def _mesas_geo(self, empresa_id: str, sucursal_id: str) -> dict[str, dict]:
        filas = self.c.execute(
            "SELECT id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos, activa FROM mesas "
            "WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchall()
        return {
            r[0]: {
                "mesa_id": r[0], "nombre": r[1], "pos_x": r[2], "pos_y": r[3],
                "ancho_cm": r[4], "alto_cm": r[5], "asientos": r[6], "activa": r[7],
            }
            for r in filas
        }

    def _parametros(self, empresa_id: str, sucursal_id: str) -> dict:
        fila = self.c.execute(
            "SELECT horarios FROM salon_parametros WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        horarios = fila[0] if fila and fila[0] else HORARIOS_POR_DEFECTO
        return {"horarios": horarios}

    def _visitas(self, empresa_id: str, sucursal_id: str, ini: datetime, fin: datetime) -> list[dict]:
        """Cuentas liquidadas del período (Chile): mesa, mostrador, llevar y web.

        Primera comanda enviada en el mismo SQL (sin N+1). Incluye canal, zona y
        asientos congelados, comensales y cuenta_pedida_en.
        """
        filas = self.c.execute(
            "SELECT c.id, c.mesa_id, c.abierta_en, c.liquidada_en, c.total_clp, c.pagado_clp, "
            "c.atendido_por, c.comensales, c.socio_fidelizacion_id, u.nombre, "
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
            "c.canal_servicio, c.zona_snapshot, c.asientos_snapshot, c.cuenta_pedida_en, "
            "(SELECT min(e.creado_en) FROM comanda_eventos e "
            " JOIN comandas co ON co.empresa_id = e.empresa_id AND co.id = e.comanda_id "
            " WHERE e.empresa_id = c.empresa_id AND co.cuenta_id = c.id AND e.evento = 'enviada') "
            " AS primera_comanda "
            "FROM cuentas c "
            "LEFT JOIN usuarios u ON u.id = c.atendido_por "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND c.estado = 'liquidada' "
            "AND c.liquidada_en >= %s AND c.liquidada_en < %s "
            "ORDER BY c.liquidada_en",
            (empresa_id, sucursal_id, ini, fin),
        ).fetchall()
        out = []
        for r in filas:
            abierta, liquidada = r[2], r[3]
            if abierta and abierta.tzinfo is None:
                abierta = abierta.replace(tzinfo=ZONA_CHILE)
            if liquidada and liquidada.tzinfo is None:
                liquidada = liquidada.replace(tzinfo=ZONA_CHILE)
            permanencia = None
            if abierta and liquidada:
                permanencia = max(0.0, (liquidada - abierta).total_seconds() / 60.0)
            respuesta = r[15]
            min_resp = None
            if respuesta and abierta:
                if respuesta.tzinfo is None:
                    respuesta = respuesta.replace(tzinfo=ZONA_CHILE)
                min_resp = max(0.0, (respuesta - abierta).total_seconds() / 60.0)
            atipica = (permanencia is not None and permanencia > PERMANENCIA_MAXIMA_MIN) or (
                min_resp is not None and min_resp > PERMANENCIA_MAXIMA_MIN)
            if atipica:
                permanencia = None
                min_resp = None
            llegada_cl = abierta.astimezone(ZONA_CHILE) if abierta else None
            canal = _canal_visita(r[11], r[1], bool(r[10]))
            con_mesa = canal in ("mesa", "web_mesa") or bool(r[1])
            out.append({
                "cuenta_id": r[0],
                "mesa_id": r[1],
                "abierta_en": abierta,
                "liquidada_en": liquidada,
                "total_clp": int(r[4] or 0),
                "pagado_clp": int(r[5] or 0),
                "atendido_por": r[6],
                "atendido_nombre": r[9],
                "comensales": r[7],
                "socio_id": r[8],
                "es_club": bool(r[8]),
                "canal": canal,
                "zona_snapshot": r[12],
                "asientos_snapshot": r[13],
                "cuenta_pedida_en": r[14],
                "atipica": bool(atipica and con_mesa),
                "permanencia_min": permanencia if con_mesa else None,
                "respuesta_min": min_resp if con_mesa else None,
                "hora": llegada_cl.hour if llegada_cl else None,
                "dow": llegada_cl.weekday() if llegada_cl else None,
            })
        return out

    def _filtrar_visitas(self, visitas, mesas, zonas, zona, turno):
        for v in visitas:
            if v["mesa_id"]:
                m = mesas.get(v["mesa_id"], {})
                v["mesa_nombre"] = m.get("nombre") or v["mesa_id"]
                v["zona"] = v.get("zona_snapshot") or zona_de_mesa(m, zonas)
                v["asientos"] = v.get("asientos_snapshot") or m.get("asientos") or 2
            else:
                v["mesa_nombre"] = {
                    "mostrador": "Mostrador",
                    "llevar": "Para llevar",
                    "web_retiro": "Pedido web",
                    "web_mesa": "Pedido web",
                }.get(v.get("canal"), "Mostrador")
                v["zona"] = v.get("zona_snapshot") or "Mostrador / web"
                v["asientos"] = v.get("comensales") or 1
        if zona:
            visitas = [v for v in visitas if v["zona"] == zona]
        if turno and turno != "todo":
            rangos = {"manana": range(6, 12), "tarde": range(12, 18), "noche": range(18, 24)}
            hr = rangos.get(turno, range(0, 24))
            visitas = [v for v in visitas if v["hora"] is not None and v["hora"] in hr]
        return visitas

    def reporte(
        self,
        actor: Actor,
        empresa_id: str,
        sucursal_id: str,
        *,
        desde: date | None = None,
        hasta: date | None = None,
        zona: str | None = None,
        turno: str | None = None,
    ) -> dict:
        actor.exigir("ver_inteligencia_interna", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        if turno is not None and turno not in ("manana", "tarde", "noche", "todo"):
            raise TransicionInvalida("turno inválido")
        ini, fin, desde_iso, hasta_iso = _rango_fechas(desde, hasta)
        visitas = self._visitas(empresa_id, sucursal_id, ini, fin)
        mesas = self._mesas_geo(empresa_id, sucursal_id)
        zonas = self._zonas(empresa_id, sucursal_id)
        visitas = self._filtrar_visitas(visitas, mesas, zonas, zona, turno)
        return self._armar(
            visitas, mesas, zonas, desde_iso, hasta_iso, sucursal_id, empresa_id, ini,
        )

    def _armar(self, visitas: list[dict], mesas: dict, zonas: list[dict], desde_iso: str, hasta_iso: str,
               sucursal_id: str, empresa_id: str, ini: datetime) -> dict:
        n = len(visitas)
        permanencias = [v["permanencia_min"] for v in visitas if v["permanencia_min"] is not None]
        respuestas = [v["respuesta_min"] for v in visitas if v["respuesta_min"] is not None]
        tickets = [v["total_clp"] for v in visitas]
        con_comensales = [v for v in visitas if v.get("comensales")]
        club = [v for v in visitas if v["es_club"]]
        nuevos = [v for v in visitas if not v["es_club"]]
        horas_mesa = sum(p / 60.0 for p in permanencias) or 0.0
        venta_total = sum(tickets)
        dolares_hora = round(venta_total / horas_mesa, 0) if horas_mesa > 0 else None
        venta_con_pax = sum(v["total_clp"] for v in con_comensales)
        pax = sum(int(v["comensales"]) for v in con_comensales)
        ticket_persona = round(venta_con_pax / pax, 0) if pax > 0 else None
        ticket_prom = round(venta_total / n, 0) if n else None
        cobertura = round(100.0 * len(con_comensales) / n, 1) if n else None

        asientos_disponibles = sum(
            int(m.get("asientos") or 0) for m in mesas.values() if m.get("activa") is not False
        )
        params = self._parametros(empresa_id, sucursal_id)
        desde_d = date.fromisoformat(desde_iso)
        hasta_d = date.fromisoformat(hasta_iso)
        horas_apertura = horas_apertura_periodo(params["horarios"], desde_d, hasta_d)
        venta_mesas = sum(v["total_clp"] for v in visitas if v.get("mesa_id"))
        denom = asientos_disponibles * horas_apertura
        revpash = round(venta_mesas / denom, 0) if denom > 0 else None

        kpis = {
            "revpash_clp": revpash,
            "venta_hora_mesa_clp": dolares_hora,
            "ticket_persona_clp": ticket_persona,
            "cobertura_comensales_pct": cobertura,
            "cobertura_comensales_n": len(con_comensales),
            "ticket_promedio_clp": ticket_prom,
            "permanencia_p50_min": _percentil(permanencias, 50),
            "permanencia_p90_min": _percentil(permanencias, 90),
            "visitas_atipicas": sum(1 for v in visitas if v.get("atipica")),
            "servicio_n": len(respuestas),
            "servicio_p50_min": _percentil(respuestas, 50),
            "servicio_p90_min": _percentil(respuestas, 90),
            "pct_club": round(100.0 * len(club) / n, 1) if n else None,
            "venta_total_clp": venta_total,
            "asientos_disponibles": asientos_disponibles,
            "horas_apertura": round(horas_apertura, 2),
            "muestra": _muestra(n),
        }

        # Por zona
        por_zona: dict[str, list] = {}
        for v in visitas:
            por_zona.setdefault(v["zona"], []).append(v)
        for z in zonas:
            por_zona.setdefault(z.get("nombre") or "Zona", [])
        comparativa_zona = []
        for nombre, vs in sorted(por_zona.items(), key=lambda x: -sum(i["total_clp"] for i in x[1])):
            perms = [i["permanencia_min"] for i in vs if i["permanencia_min"] is not None]
            hrs = sum(p / 60.0 for p in perms)
            venta = sum(i["total_clp"] for i in vs)
            comparativa_zona.append({
                "zona": nombre,
                "visitas": len(vs),
                "venta_clp": venta,
                "venta_hora_mesa_clp": round(venta / hrs, 0) if hrs > 0 else None,
                "permanencia_media_min": round(statistics.mean(perms), 1) if perms else None,
                "ticket_promedio_clp": round(venta / len(vs), 0) if vs else None,
                "muestra": _muestra(len(vs)),
            })

        # Por mesa
        por_mesa: dict[str, list] = {}
        for v in visitas:
            por_mesa.setdefault(v["mesa_id"], []).append(v)
        ranking_mesas = []
        for mid, vs in por_mesa.items():
            venta = sum(i["total_clp"] for i in vs)
            perms = [i["permanencia_min"] for i in vs if i["permanencia_min"] is not None]
            ranking_mesas.append({
                "mesa_id": mid,
                "nombre": vs[0]["mesa_nombre"],
                "zona": vs[0]["zona"],
                "visitas": len(vs),
                "venta_clp": venta,
                "ticket_promedio_clp": round(venta / len(vs), 0),
                "permanencia_media_min": round(statistics.mean(perms), 1) if perms else None,
                "muestra": _muestra(len(vs)),
            })
        ranking_mesas.sort(key=lambda x: -x["venta_clp"])

        # Por responsable
        por_resp: dict[str, list] = {}
        for v in visitas:
            key = v["atendido_por"] or "_sin_asignar"
            por_resp.setdefault(key, []).append(v)
        equipo = []
        for key, vs in por_resp.items():
            resps = [i["respuesta_min"] for i in vs if i["respuesta_min"] is not None]
            equipo.append({
                "usuario_id": None if key == "_sin_asignar" else key,
                "nombre": vs[0]["atendido_nombre"] if key != "_sin_asignar" else "Sin asignar",
                "mesas_atendidas": len(vs),
                "venta_clp": sum(i["total_clp"] for i in vs),
                "ticket_promedio_clp": round(sum(i["total_clp"] for i in vs) / len(vs), 0),
                "respuesta_p50_min": _percentil(resps, 50),
                "muestra": _muestra(len(vs)),
            })
        equipo.sort(key=lambda x: -x["venta_clp"])

        # Mapa de calor día × hora de llegada
        calor = [[0 for _ in range(24)] for _ in range(7)]
        for v in visitas:
            if v["dow"] is not None and v["hora"] is not None:
                calor[v["dow"]][v["hora"]] += 1
        mapa_calor = {
            "dias": list(DIAS_SEMANA),
            "horas": list(range(24)),
            "valores": calor,
            "maximo": max((max(fila) for fila in calor), default=0),
        }

        venta_club = sum(v["total_clp"] for v in club)
        venta_nuevos = sum(v["total_clp"] for v in nuevos)
        por_socio_gasto: dict[str, dict] = {}
        for v in club:
            sid = v["socio_id"]
            if not sid:
                continue
            agg = por_socio_gasto.setdefault(sid, {"visitas": 0, "gasto_clp": 0})
            agg["visitas"] += 1
            agg["gasto_clp"] += v["total_clp"]
        top_clientes = []
        if por_socio_gasto:
            nombres = {
                r[0]: r for r in self.c.execute(
                    f"SELECT id, nombre, nivel, {saldo_vigente_sql()} FROM fidelizacion_socios "
                    "WHERE empresa_id = %s AND id = ANY(%s)",
                    (empresa_id, list(por_socio_gasto.keys())),
                ).fetchall()
            }
            for sid, agg in sorted(por_socio_gasto.items(), key=lambda x: -x[1]["gasto_clp"])[:10]:
                info = nombres.get(sid)
                top_clientes.append({
                    "socio_id": sid,
                    "nombre": info[1] if info else "Socio Club",
                    "nivel": info[2] if info else None,
                    "saldo_puntos": int(info[3] or 0) if info else None,
                    "visitas": agg["visitas"],
                    "gasto_clp": agg["gasto_clp"],
                })
        canales = {c: sum(1 for v in visitas if v.get("canal") == c) for c in CANALES}
        fidelizacion = {
            "visitas_club": len(club),
            "visitas_nuevos": len(nuevos),
            "pct_ventas_club": round(100.0 * venta_club / venta_total, 1) if venta_total else None,
            "ticket_club_clp": round(venta_club / len(club), 0) if club else None,
            "ticket_nuevos_clp": round(venta_nuevos / len(nuevos), 0) if nuevos else None,
            "venta_club_clp": venta_club,
            "venta_nuevos_clp": venta_nuevos,
            "recompra_30d": self._recompra_30d(empresa_id, sucursal_id, visitas, ini),
            "top_clientes": top_clientes,
            "canales": canales,
            "muestra": _muestra(n),
        }

        insights = self._insights(kpis, comparativa_zona, mapa_calor, fidelizacion, n)

        return {
            "sucursal_id": sucursal_id,
            "periodo": {"desde": desde_iso, "hasta": hasta_iso, "zona_horaria": "America/Santiago"},
            "kpis": kpis,
            "por_zona": comparativa_zona,
            "ranking_mesas": ranking_mesas,
            "equipo": equipo,
            "mapa_calor": mapa_calor,
            "fidelizacion": fidelizacion,
            "insights": insights,
            "muestra_minima": MUESTRA_MINIMA,
        }

    def _recompra_30d(self, empresa_id: str, sucursal_id: str, visitas: list[dict], ini: datetime) -> dict:
        """Recompra real a 30 días.

        De los socios que visitaron en el período, cuenta cuántos tienen al menos
        una visita liquidada en los 30 días anteriores al inicio del período.
        No usa «≥2 visitas en el mismo período» como aproximación.
        """
        socios = {v["socio_id"] for v in visitas if v.get("socio_id")}
        total = len(socios)
        if not socios:
            return {
                "socios_con_visita": 0,
                "socios_recurrentes": 0,
                "pct_recurrentes": None,
                "muestra": _muestra(0),
            }
        ventana_ini = ini - timedelta(days=30)
        previos = {
            r[0]
            for r in self.c.execute(
                "SELECT DISTINCT socio_fidelizacion_id FROM cuentas "
                "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'liquidada' "
                "AND socio_fidelizacion_id = ANY(%s) "
                "AND liquidada_en >= %s AND liquidada_en < %s",
                (empresa_id, sucursal_id, list(socios), ventana_ini, ini),
            ).fetchall()
        }
        recurrentes = len(socios & previos)
        return {
            "socios_con_visita": total,
            "socios_recurrentes": recurrentes,
            "pct_recurrentes": round(100.0 * recurrentes / total, 1) if total else None,
            "muestra": _muestra(total),
        }

    def _insights(self, kpis, zonas, calor, fidelizacion, n) -> list[dict]:
        out = []
        if kpis.get("visitas_atipicas"):
            out.append({
                "tipo": "aviso",
                "texto": (
                    f"{kpis['visitas_atipicas']} visita(s) tuvieron la cuenta abierta más de {PERMANENCIA_MAXIMA_MIN // 60} h "
                    "(mesas que quedaron abiertas): cuentan en ventas y ticket, pero no en permanencia ni en tiempo de servicio."
                ),
            })
        if n < MUESTRA_MINIMA:
            out.append({
                "tipo": "aviso",
                "texto": (
                    f"Aún hay pocas visitas liquidadas en el período ({n}). "
                    "Las cifras son orientativas; no conviene tomar decisiones con esta muestra."
                ),
            })
            return out

        maximo = calor["maximo"]
        if maximo > 0:
            mejores = []
            for d, fila in enumerate(calor["valores"]):
                for h, v in enumerate(fila):
                    if v == maximo:
                        mejores.append((d, h, v))
            if mejores and mejores[0][2] >= FRANJA_MIN_VISITAS:
                d, h, v = mejores[0]
                out.append({
                    "tipo": "hora_punta",
                    "texto": (
                        f"La franja con más llegadas es {DIAS_SEMANA[d]} entre "
                        f"{h:02d}:00 y {h + 1:02d}:00 ({v} visitas). Conviene reforzar el turno."
                    ),
                })

        if zonas:
            con_datos = [z for z in zonas if z["muestra"]["suficiente"]]
            if con_datos:
                mejor = max(con_datos, key=lambda z: z.get("venta_hora_mesa_clp") or 0)
                peor = min(con_datos, key=lambda z: z.get("venta_hora_mesa_clp") or 0)
                if mejor["zona"] != peor["zona"] and mejor.get("venta_hora_mesa_clp") and peor.get("venta_hora_mesa_clp") is not None:
                    out.append({
                        "tipo": "zona",
                        "texto": (
                            f"«{mejor['zona']}» rinde ${int(mejor['venta_hora_mesa_clp']):,} "
                            f"por hora-mesa; «{peor['zona']}» queda en "
                            f"${int(peor['venta_hora_mesa_clp'] or 0):,} (promedio del período)."
                        ).replace(",", "."),
                    })

        if fidelizacion["muestra"]["suficiente"] and fidelizacion.get("ticket_club_clp") and fidelizacion.get("ticket_nuevos_clp"):
            if fidelizacion["ticket_club_clp"] > fidelizacion["ticket_nuevos_clp"]:
                out.append({
                    "tipo": "club",
                    "texto": (
                        f"El Club Fadwa gasta en promedio "
                        f"${int(fidelizacion['ticket_club_clp']):,} vs "
                        f"${int(fidelizacion['ticket_nuevos_clp']):,} de clientes nuevos."
                    ).replace(",", "."),
                })

        p90 = kpis.get("servicio_p90_min")
        if p90 is not None and p90 >= 15 and kpis["muestra"]["suficiente"] and kpis.get("servicio_n", 0) >= MUESTRA_MINIMA:
            out.append({
                "tipo": "sla",
                "texto": (
                    f"El 90 % de las mesas recibe el primer pedido en hasta {p90} min. "
                    "Revisa la espera sin pedido en horas punta."
                ),
            })
        return out

    def filas_exportacion(self, actor, empresa_id, sucursal_id, **kwargs) -> tuple[list[str], list[list]]:
        rep = self.reporte(actor, empresa_id, sucursal_id, **kwargs)
        actor.exigir("exportar_inteligencia_interna", empresa_id, sucursal_id)
        encabezado = [
            "Ámbito", "Nombre", "Zona", "Visitas", "Venta CLP", "Ticket promedio CLP",
            "Permanencia media min", "Venta/hora-mesa CLP", "Muestra suficiente",
        ]
        filas = []
        for z in rep["por_zona"]:
            filas.append([
                "zona", z["zona"], z["zona"], z["visitas"], z["venta_clp"],
                z["ticket_promedio_clp"], z["permanencia_media_min"], z["venta_hora_mesa_clp"],
                "Sí" if z["muestra"]["suficiente"] else "No",
            ])
        for m in rep["ranking_mesas"]:
            filas.append([
                "mesa", m["nombre"], m["zona"], m["visitas"], m["venta_clp"],
                m["ticket_promedio_clp"], m["permanencia_media_min"], None,
                "Sí" if m["muestra"]["suficiente"] else "No",
            ])
        for e in rep["equipo"]:
            filas.append([
                "responsable", e["nombre"], "", e["mesas_atendidas"], e["venta_clp"],
                e["ticket_promedio_clp"], None, None,
                "Sí" if e["muestra"]["suficiente"] else "No",
            ])
        return encabezado, filas

    def _visitas_filtradas(self, actor, empresa_id, sucursal_id, **kwargs):
        actor.exigir("exportar_inteligencia_interna", empresa_id, sucursal_id)
        self._verificar_sucursal(empresa_id, sucursal_id)
        turno = kwargs.get("turno")
        if turno is not None and turno not in ("manana", "tarde", "noche", "todo"):
            raise TransicionInvalida("turno inválido")
        ini, fin, desde_iso, hasta_iso = _rango_fechas(kwargs.get("desde"), kwargs.get("hasta"))
        visitas = self._visitas(empresa_id, sucursal_id, ini, fin)
        mesas = self._mesas_geo(empresa_id, sucursal_id)
        zonas = self._zonas(empresa_id, sucursal_id)
        visitas = self._filtrar_visitas(visitas, mesas, zonas, kwargs.get("zona"), turno)
        return visitas, desde_iso, hasta_iso

    def exportar_visitas(self, actor, empresa_id, sucursal_id, **kwargs) -> tuple[list[str], list[list], list[dict]]:
        """Una fila por visita liquidada del período."""
        visitas, _, _ = self._visitas_filtradas(actor, empresa_id, sucursal_id, **kwargs)
        encabezado = [
            "cuenta_id", "canal", "mesa_id", "mesa", "zona", "asientos", "comensales",
            "socio_id", "atendido", "abierta_en", "liquidada_en", "cuenta_pedida_en",
            "total_clp", "permanencia_min", "respuesta_min",
        ]
        filas = []
        dicts = []
        for v in visitas:
            fila = [
                v["cuenta_id"], v["canal"], v["mesa_id"], v.get("mesa_nombre"), v.get("zona"),
                v.get("asientos"), v.get("comensales"), v.get("socio_id"), v.get("atendido_nombre"),
                _iso(v.get("abierta_en")), _iso(v.get("liquidada_en")), _iso(v.get("cuenta_pedida_en")),
                v["total_clp"],
                round(v["permanencia_min"], 1) if v.get("permanencia_min") is not None else None,
                round(v["respuesta_min"], 1) if v.get("respuesta_min") is not None else None,
            ]
            filas.append(fila)
            dicts.append(dict(zip(encabezado, fila)))
        return encabezado, filas, dicts

    def exportar_lineas(self, actor, empresa_id, sucursal_id, **kwargs) -> tuple[list[str], list[list], list[dict]]:
        """Una fila por línea de las visitas liquidadas del período."""
        visitas, _, _ = self._visitas_filtradas(actor, empresa_id, sucursal_id, **kwargs)
        ids = [v["cuenta_id"] for v in visitas]
        encabezado = [
            "cuenta_id", "linea_id", "producto_id", "producto", "cantidad",
            "precio_unitario_clp", "subtotal_clp", "canal", "zona", "mesa_id",
            "socio_id", "creado_en",
        ]
        if not ids:
            return encabezado, [], []
        por_cuenta = {v["cuenta_id"]: v for v in visitas}
        filas_sql = self.c.execute(
            "SELECT l.cuenta_id, l.id, l.producto_id, p.nombre, l.cantidad, l.precio_unitario_clp, "
            "l.precio_unitario_clp * l.cantidad, l.creado_en "
            "FROM lineas_cuenta l "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "WHERE l.empresa_id = %s AND l.cuenta_id = ANY(%s) "
            "ORDER BY l.cuenta_id, l.creado_en, l.id",
            (empresa_id, ids),
        ).fetchall()
        filas, dicts = [], []
        for r in filas_sql:
            v = por_cuenta.get(r[0], {})
            fila = [
                r[0], r[1], r[2], r[3], int(r[4]), int(r[5]), int(r[6]),
                v.get("canal"), v.get("zona"), v.get("mesa_id"), v.get("socio_id"), _iso(r[7]),
            ]
            filas.append(fila)
            dicts.append(dict(zip(encabezado, fila)))
        return encabezado, filas, dicts
