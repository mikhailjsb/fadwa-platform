"""Operación en vivo del salón: estado fino, tiempos, responsable y Club Fadwa.

Deriva el estado operativo desde la cuenta/unidades cuando no hay override manual.
Los umbrales de alerta (permanencia / espera / cocina) son configurables por constantes
de sucursal en código; no inventan conclusiones con pocos datos.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ..core.permisos import Actor, NoEncontrado
from .fidelizacion_match import socio_id_por_telefono
from .operacion import Nucleo, TransicionInvalida

ESTADOS_FINOS = (
    "libre",
    "esperando_atencion",
    "en_preparacion",
    "lista_retiro",
    "servida",
    "por_limpiar",
)
ESTADOS_CUENTA = ("esperando_atencion", "en_preparacion", "lista_retiro", "servida")

# Umbrales suaves (minutos). Permanencia: verde < ámbar < alerta.
UMBRAL_PERMANENCIA_AMBAR = 45
UMBRAL_PERMANENCIA_ALERTA = 75
UMBRAL_ESPERA_SIN_PEDIDO = 10
UMBRAL_COCINA = 15

ROLES_EQUIPO_SALON = frozenset({"caja", "produccion", "administracion", "gerencia"})
# Datos personales del cliente en el plano: solo atención y gestión.
ROLES_PII_SALON = frozenset({"caja", "administracion", "finanzas", "gerencia"})


def _minutos(desde: datetime | None, ahora: datetime | None = None) -> int | None:
    if desde is None:
        return None
    if desde.tzinfo is None:
        desde = desde.replace(tzinfo=timezone.utc)
    ref = ahora or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    return max(0, int((ref - desde).total_seconds() // 60))


def _alerta_permanencia(minutos: int | None) -> str | None:
    if minutos is None:
        return None
    if minutos >= UMBRAL_PERMANENCIA_ALERTA:
        return "alerta"
    if minutos >= UMBRAL_PERMANENCIA_AMBAR:
        return "ambar"
    return "normal"


def derivar_estado(por_limpiar: bool, cuenta_id: str | None, override: str | None, estados_unidad: list[str]) -> str:
    """Estado fino de la mesa. Override manual en cuenta abierta gana sobre la derivación."""
    if por_limpiar and not cuenta_id:
        return "por_limpiar"
    if not cuenta_id:
        return "libre"
    if override in ESTADOS_CUENTA:
        return override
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


def enmascarar_telefono(e164: str | None) -> str | None:
    """Mínimo necesario: +569****XX78 (últimos 4)."""
    if not e164 or len(e164) < 8:
        return None
    return e164[:4] + "****" + e164[-4:]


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

    def _cuenta_abierta_mesa(self, empresa_id: str, sucursal_id: str, mesa_id: str) -> dict | None:
        f = self.c.execute(
            "SELECT id, abierta_en, atendido_por, comensales, socio_fidelizacion_id, preferencias_cliente, "
            "estado_operativo, total_clp - pagado_clp, responsable "
            "FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND estado = 'abierta'",
            (empresa_id, sucursal_id, mesa_id),
        ).fetchone()
        if f is None:
            return None
        keys = (
            "cuenta_id", "abierta_en", "atendido_por", "comensales", "socio_fidelizacion_id",
            "preferencias_cliente", "estado_operativo", "saldo_clp", "responsable",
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

    def _socio(self, empresa_id: str, socio_id: str | None, *, con_pii: bool) -> dict | None:
        if not socio_id:
            return None
        f = self.c.execute(
            "SELECT id, nombre, nivel, saldo_puntos, identificador FROM fidelizacion_socios "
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
        base = {"socio_id": f[0], "es_club": True, "visitas_mes": int(visitas)}
        if not con_pii:
            return base
        return {
            **base,
            "nombre": f[1],
            "nivel": f[2],
            "saldo_puntos": f[3],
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

    def enriquecer_mesas(self, actor: Actor, empresa_id: str, sucursal_id: str, mesas: list[dict]) -> list[dict]:
        """Agrega señales en vivo a la lista de mesas del GET /salon. Permiso: ver."""
        actor.exigir("ver", empresa_id, sucursal_id)
        ve_pii = self._ve_pii(actor, empresa_id, sucursal_id)
        out = []
        for m in mesas:
            fila = dict(m)
            # Solo lectura: el auto-match Club ocurre al crear el pedido web o en POST …/cliente.
            cuenta = self._cuenta_abierta_mesa(empresa_id, sucursal_id, m["mesa_id"]) if m.get("cuenta_id") else None
            estados = self._estados_unidad(empresa_id, m["cuenta_id"]) if m.get("cuenta_id") else []
            override = cuenta.get("estado_operativo") if cuenta else None
            estado = derivar_estado(bool(m.get("por_limpiar")), m.get("cuenta_id"), override, estados)
            abierta_en = cuenta["abierta_en"] if cuenta else None
            minutos = _minutos(abierta_en) if abierta_en else None
            tiempos = self._tiempos_etapa(empresa_id, cuenta["cuenta_id"], abierta_en) if cuenta else None
            socio = self._socio(
                empresa_id,
                cuenta.get("socio_fidelizacion_id") if cuenta else None,
                con_pii=ve_pii,
            )
            telefono = self._telefono_visita(empresa_id, m.get("cuenta_id")) if ve_pii else None
            alerta_sla = None
            if tiempos and tiempos.get("minutos_espera_pedido") is not None and tiempos["pedido"] is None:
                if tiempos["minutos_espera_pedido"] >= UMBRAL_ESPERA_SIN_PEDIDO:
                    alerta_sla = "espera_pedido"
            if tiempos and tiempos.get("minutos_en_cocina") is not None and tiempos.get("listo") is None:
                if (tiempos["minutos_en_cocina"] or 0) >= UMBRAL_COCINA:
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
                "alerta_permanencia": _alerta_permanencia(minutos),
                "alerta_sla": alerta_sla,
                "comensales": cuenta.get("comensales") if cuenta else None,
                "atendido_por": cuenta.get("atendido_por") if cuenta else None,
                "atendido_nombre": self._nombre_atendido(cuenta.get("atendido_por") if cuenta else None),
                "fidelizacion": fidelizacion,
                "tiempos": tiempos,
                "por_limpiar": bool(m.get("por_limpiar")),
            })
            out.append(fila)
        return out

    def resumen_vivo(self, actor: Actor, empresa_id: str, sucursal_id: str, mesas: list[dict]) -> dict:
        actor.exigir("ver", empresa_id, sucursal_id)
        activas = [m for m in mesas if m.get("activa") is not False and m.get("pos_x") is not None]
        ocupadas = [m for m in activas if m.get("cuenta_id") or m.get("estado_operativo") == "por_limpiar"]
        con_tiempo = [m["minutos_abierta"] for m in ocupadas if m.get("minutos_abierta") is not None]
        esperas = []
        for m in ocupadas:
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
            "umbrales": {
                "permanencia_ambar_min": UMBRAL_PERMANENCIA_AMBAR,
                "permanencia_alerta_min": UMBRAL_PERMANENCIA_ALERTA,
                "espera_sin_pedido_min": UMBRAL_ESPERA_SIN_PEDIDO,
                "cocina_min": UMBRAL_COCINA,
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
            "SELECT id, identificador, nombre, nivel, saldo_puntos FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND ("
            " lower(coalesce(nombre, '')) LIKE %s OR lower(coalesce(identificador, '')) LIKE %s "
            " OR identificador = ANY(%s)"
            ") ORDER BY nombre NULLS LAST LIMIT %s",
            (empresa_id, like, like, variantes, limite),
        ).fetchall()
        return [
            {
                "socio_id": r[0],
                "identificador": enmascarar_telefono(r[1]) if (r[1] or "").startswith("+") else r[1],
                "nombre": r[2],
                "nivel": r[3],
                "saldo_puntos": int(r[4] or 0),
            }
            for r in filas
        ]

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
            previo = derivar_estado(bool(mesa[1]), cuenta["cuenta_id"] if cuenta else None,
                                    cuenta.get("estado_operativo") if cuenta else None, estados)

            if estado == "por_limpiar":
                if cuenta is not None:
                    raise TransicionInvalida("cierra la cuenta antes de marcar la mesa por limpiar")
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = true WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                )
            elif estado == "libre":
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = false WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                )
                if cuenta is not None:
                    raise TransicionInvalida("la mesa tiene cuenta abierta: no puede quedar libre")
            else:
                if cuenta is None:
                    raise TransicionInvalida("la mesa no tiene cuenta abierta")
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
                cuenta_id=cuenta["cuenta_id"] if cuenta else None, tipo="estado",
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
