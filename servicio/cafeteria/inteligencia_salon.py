"""Inteligencia de Salón: métricas de permanencia, rotación, ticket y Club (#223).

Consulta cuentas liquidadas con mesa, eventos de sesión y el plano (zonas geométricas).
Cada indicador expone tamaño de muestra y marca si es insuficiente. No inventa conclusiones.
Zona horaria: America/Santiago. Ventas brutas sin descuentos ni devoluciones (misma regla D-14).
"""
from __future__ import annotations

import statistics
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .fidelizacion_ledger import saldo_vigente_sql
from ..core.permisos import Actor, NoEncontrado
from .inteligencia_interna import _rango_fechas
from .operacion import Nucleo, TransicionInvalida

ZONA_CHILE = ZoneInfo("America/Santiago")
MUESTRA_MINIMA = 5
DIAS_SEMANA = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")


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


def _punto_en_rect(px: float, py: float, x: float, y: float, w: float, h: float) -> bool:
    return x <= px <= x + w and y <= py <= y + h


def _zona_de_mesa(mesa: dict, zonas: list[dict]) -> str:
    if mesa.get("pos_x") is None or mesa.get("pos_y") is None:
        return "Sin ubicar"
    cx = mesa["pos_x"] + (mesa.get("ancho_cm") or 80) / 2
    cy = mesa["pos_y"] + (mesa.get("alto_cm") or 80) / 2
    for z in zonas:
        if _punto_en_rect(cx, cy, z["x"], z["y"], z["ancho"], z["alto"]):
            return z.get("nombre") or "Zona"
    return "Sin zona"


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
            "SELECT id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos FROM mesas "
            "WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchall()
        return {
            r[0]: {
                "mesa_id": r[0], "nombre": r[1], "pos_x": r[2], "pos_y": r[3],
                "ancho_cm": r[4], "alto_cm": r[5], "asientos": r[6],
            }
            for r in filas
        }

    def _visitas(self, empresa_id: str, sucursal_id: str, ini: datetime, fin: datetime) -> list[dict]:
        """Cuentas liquidadas del período (Chile): salón, mostrador, para llevar y web."""
        filas = self.c.execute(
            "SELECT c.id, c.mesa_id, c.abierta_en, c.liquidada_en, c.total_clp, c.pagado_clp, "
            "c.atendido_por, c.comensales, c.socio_fidelizacion_id, u.nombre, "
            "EXISTS (SELECT 1 FROM pedidos_web_contacto pw "
            "        WHERE pw.empresa_id = c.empresa_id AND pw.cuenta_id = c.id) AS es_web "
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
            # Primera comanda enviada → tiempo de respuesta
            respuesta = self.c.execute(
                "SELECT min(e.creado_en) FROM comanda_eventos e "
                "JOIN comandas co ON co.empresa_id = e.empresa_id AND co.id = e.comanda_id "
                "WHERE e.empresa_id = %s AND co.cuenta_id = %s AND e.evento = 'enviada'",
                (empresa_id, r[0]),
            ).fetchone()[0]
            min_resp = None
            if respuesta and abierta:
                if respuesta.tzinfo is None:
                    respuesta = respuesta.replace(tzinfo=ZONA_CHILE)
                min_resp = max(0.0, (respuesta - abierta).total_seconds() / 60.0)
            liquidada_cl = liquidada.astimezone(ZONA_CHILE) if liquidada else None
            if r[10]:
                canal = "web"
            elif r[1]:
                canal = "salon"
            else:
                canal = "mostrador"
            out.append({
                "cuenta_id": r[0],
                "mesa_id": r[1],
                "abierta_en": abierta,
                "liquidada_en": liquidada,
                "total_clp": int(r[4] or 0),
                "atendido_por": r[6],
                "atendido_nombre": r[9],
                "comensales": r[7],
                "socio_id": r[8],
                "es_club": bool(r[8]),
                "canal": canal,
                "permanencia_min": permanencia if r[1] else None,
                "respuesta_min": min_resp if r[1] else None,
                "hora": liquidada_cl.hour if liquidada_cl else None,
                "dow": liquidada_cl.weekday() if liquidada_cl else None,
            })
        return out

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
        for v in visitas:
            if v["mesa_id"]:
                m = mesas.get(v["mesa_id"], {})
                v["mesa_nombre"] = m.get("nombre") or v["mesa_id"]
                v["zona"] = _zona_de_mesa(m, zonas)
                v["asientos"] = m.get("asientos") or 2
            else:
                v["mesa_nombre"] = "Mostrador" if v.get("canal") == "mostrador" else "Pedido web"
                v["zona"] = "Mostrador / web"
                v["asientos"] = v.get("comensales") or 1

        if zona:
            visitas = [v for v in visitas if v["zona"] == zona]
        if turno and turno != "todo":
            rangos = {"manana": range(6, 12), "tarde": range(12, 18), "noche": range(18, 24)}
            hr = rangos.get(turno, range(0, 24))
            visitas = [v for v in visitas if v["hora"] is not None and v["hora"] in hr]

        return self._armar(visitas, mesas, zonas, desde_iso, hasta_iso, sucursal_id, empresa_id)

    def _armar(self, visitas: list[dict], mesas: dict, zonas: list[dict], desde_iso: str, hasta_iso: str,
               sucursal_id: str, empresa_id: str) -> dict:
        n = len(visitas)
        permanencias = [v["permanencia_min"] for v in visitas if v["permanencia_min"] is not None]
        respuestas = [v["respuesta_min"] for v in visitas if v["respuesta_min"] is not None]
        tickets = [v["total_clp"] for v in visitas]
        personas = [v["comensales"] or v["asientos"] for v in visitas]
        club = [v for v in visitas if v["es_club"]]
        nuevos = [v for v in visitas if not v["es_club"]]
        horas_mesa = sum(p / 60.0 for p in permanencias) or 0.0
        venta_total = sum(tickets)
        dolares_hora = round(venta_total / horas_mesa, 0) if horas_mesa > 0 else None
        ticket_persona = round(venta_total / sum(personas), 0) if personas and sum(personas) > 0 else None
        ticket_prom = round(venta_total / n, 0) if n else None

        kpis = {
            "venta_hora_mesa_clp": dolares_hora,
            "ticket_persona_clp": ticket_persona,
            "ticket_promedio_clp": ticket_prom,
            "permanencia_p50_min": _percentil(permanencias, 50),
            "permanencia_p90_min": _percentil(permanencias, 90),
            "servicio_p50_min": _percentil(respuestas, 50),
            "servicio_p90_min": _percentil(respuestas, 90),
            "pct_club": round(100.0 * len(club) / n, 1) if n else None,
            "venta_total_clp": venta_total,
            "muestra": _muestra(n),
        }

        # Por zona
        por_zona: dict[str, list] = {}
        for v in visitas:
            por_zona.setdefault(v["zona"], []).append(v)
        # Incluye zonas del plano aunque no tengan visitas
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

        # Mapa de calor día × hora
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

        # Fidelización (toda la operación: salón + mostrador + web)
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
        fidelizacion = {
            "visitas_club": len(club),
            "visitas_nuevos": len(nuevos),
            "pct_ventas_club": round(100.0 * venta_club / venta_total, 1) if venta_total else None,
            "ticket_club_clp": round(venta_club / len(club), 0) if club else None,
            "ticket_nuevos_clp": round(venta_nuevos / len(nuevos), 0) if nuevos else None,
            "venta_club_clp": venta_club,
            "venta_nuevos_clp": venta_nuevos,
            "recompra_30d": self._recompra_30d(visitas),
            "top_clientes": top_clientes,
            "canales": {
                "salon": sum(1 for v in visitas if v.get("canal") == "salon"),
                "mostrador": sum(1 for v in visitas if v.get("canal") == "mostrador"),
                "web": sum(1 for v in visitas if v.get("canal") == "web"),
            },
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

    def _recompra_30d(self, visitas: list[dict]) -> dict:
        """Cohorte simple: socios con ≥2 visitas en el período (proxy de recompra)."""
        por_socio: dict[str, int] = {}
        for v in visitas:
            if v["socio_id"]:
                por_socio[v["socio_id"]] = por_socio.get(v["socio_id"], 0) + 1
        recurrentes = sum(1 for n in por_socio.values() if n >= 2)
        total = len(por_socio)
        return {
            "socios_con_visita": total,
            "socios_recurrentes": recurrentes,
            "pct_recurrentes": round(100.0 * recurrentes / total, 1) if total else None,
            "muestra": _muestra(total),
        }

    def _insights(self, kpis, zonas, calor, fidelizacion, n) -> list[dict]:
        out = []
        if n < MUESTRA_MINIMA:
            out.append({
                "tipo": "aviso",
                "texto": (
                    f"Aún hay pocas visitas con mesa liquidada en el período ({n}). "
                    "Las cifras son orientativas; no conviene tomar decisiones con esta muestra."
                ),
            })
            return out

        # Hora punta del mapa
        maximo = calor["maximo"]
        if maximo > 0:
            mejores = []
            for d, fila in enumerate(calor["valores"]):
                for h, v in enumerate(fila):
                    if v == maximo:
                        mejores.append((d, h, v))
            if mejores:
                d, h, v = mejores[0]
                out.append({
                    "tipo": "hora_punta",
                    "texto": (
                        f"La franja con más rotación es {DIAS_SEMANA[d]} entre "
                        f"{h:02d}:00 y {h + 1:02d}:00 ({v} mesas). Conviene reforzar el turno."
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
        if p90 is not None and p90 >= 15 and kpis["muestra"]["suficiente"]:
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
