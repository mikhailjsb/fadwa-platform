"""Pedidos públicos: el borde envía, el núcleo real recibe.

El pedido crea una cuenta con las mismas tablas que usa la caja. Con pago online
obligatorio (#221): unidades quedan `registrada` (sin comanda) y el QR/código de
retiro solo se expone tras confirmar el pago (pasarela o caja).
"""
from __future__ import annotations

import os
import re
import secrets

from ..cafeteria.aviso_pedido import aviso_de_cuenta
from ..cafeteria.operacion import Nucleo, TransicionInvalida, _id
from ..cafeteria.pasarelas import Pasarelas
from ..cafeteria.telefono_cl import normalizar_telefono_cl
from ..core.permisos import Actor, NoEncontrado
from . import eventos_seguridad, mesa_qr

AUTOR = "servicio:landing"
MAX_LINEAS = 30
MAX_CANTIDAD = 20
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_TOKEN = re.compile(r"^[A-Za-z0-9_.-]{20,300}$")
_PIN = re.compile(r"^\d{4}$")
_CAMPOS = {"items", "name", "phone", "telefono", "mesaToken", "mesaPin"}
_CAMPOS_ITEM = {"id", "quantity", "variantId"}


class PagoPendiente(Exception):
    """El pedido existe pero el pago aún no está confirmado: no hay QR ni cocina."""

    def __init__(self, mensaje: str = "Pago pendiente de confirmación"):
        self.mensaje = mensaje
        super().__init__(mensaje)


def normalizar(cuerpo: dict) -> tuple[list[dict], str, str, str | None, str | None]:
    """Valida y normaliza. Devuelve (items, nombre, telefono_e164, token_mesa, pin).

    Exige celular chileno (+56 9). No admite RUT ni GPS. La mesa NUNCA viaja como id en claro.
    """
    if not isinstance(cuerpo, dict) or set(cuerpo) - _CAMPOS:
        raise TransicionInvalida("el pedido solo admite items, name, phone, mesaToken y mesaPin")
    items = cuerpo.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_LINEAS:
        raise TransicionInvalida("el pedido debe traer entre 1 y 30 productos")
    agregado: dict[tuple[str, str | None], int] = {}
    for item in items:
        if not isinstance(item, dict) or set(item) - _CAMPOS_ITEM:
            raise TransicionInvalida("producto o cantidad inválidos")
        producto, cantidad = item.get("id"), item.get("quantity")
        variante = item.get("variantId")
        if variante in (None, ""):
            variante = None
        elif not isinstance(variante, str):
            raise TransicionInvalida("producto o cantidad inválidos")
        if not isinstance(producto, str) or not producto or isinstance(cantidad, bool) \
                or not isinstance(cantidad, int) or not 1 <= cantidad <= MAX_CANTIDAD:
            raise TransicionInvalida("producto o cantidad inválidos")
        clave = (producto, variante)
        agregado[clave] = agregado.get(clave, 0) + cantidad
    if any(c > MAX_CANTIDAD for c in agregado.values()):
        raise TransicionInvalida("cantidad inválida")
    nombre = _CONTROL.sub("", str(cuerpo.get("name") or "")).strip()[:40]
    if not nombre:
        raise TransicionInvalida("indica tu nombre para el pedido")
    telefono_raw = cuerpo.get("phone", cuerpo.get("telefono"))
    telefono = normalizar_telefono_cl(telefono_raw)
    token, pin = cuerpo.get("mesaToken"), cuerpo.get("mesaPin")
    if token in (None, ""):
        if pin not in (None, ""):
            raise TransicionInvalida("el PIN solo se usa junto con el QR de la mesa")
        token = pin = None
    else:
        if not isinstance(token, str) or not _TOKEN.match(token):
            raise mesa_qr.QrInvalido("QR no válido")
        if not isinstance(pin, str) or not _PIN.match(pin):
            raise TransicionInvalida("falta el PIN de 4 dígitos de la mesa")
    normalizados = [
        {"id": pid, "quantity": qty, **({"variantId": vid} if vid else {})}
        for (pid, vid), qty in sorted(agregado.items(), key=lambda x: (x[0][0], x[0][1] or ""))
    ]
    return normalizados, nombre, telefono, token, pin


# Código de retiro: 5 caracteres de un alfabeto de 31 sin I, L, O, 0 ni 1.
ALFABETO_RETIRO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LARGO_RETIRO = 5
_RETIRO = re.compile(r"^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{5}$")


def nuevo_codigo_retiro() -> str:
    return "".join(secrets.choice(ALFABETO_RETIRO) for _ in range(LARGO_RETIRO))


def normalizar_codigo_retiro(texto) -> str | None:
    """Lo que escribe o escanea el personal: mayúsculas, sin espacios ni guiones ni prefijo."""
    if not isinstance(texto, str):
        return None
    limpio = re.sub(r"[\s\-_.]", "", texto.upper())
    limpio = limpio.removeprefix("FADWA:").removeprefix("FADWA")
    return limpio if _RETIRO.match(limpio) else None


def estado_publico(estados: list[str], *, pago_confirmado: bool = True) -> str:
    if not pago_confirmado:
        return "pendiente_pago"
    vivos = [e for e in estados if e not in ("cancelada", "baja")]
    if not vivos:
        return "cancelado"
    if all(e == "entregada" for e in vivos):
        return "entregado"
    if all(e in ("preparada", "entregada") for e in vivos):
        return "listo"
    if all(e == "registrada" for e in vivos):
        return "pendiente_pago"
    return "en_preparacion"


def _max_monto_qr_clp() -> int:
    try:
        return max(0, int(os.environ.get("PUBLIC_QR_MAX_MONTO_CLP") or "150000"))
    except ValueError:
        return 150000


def _expira_qr_minutos() -> int:
    try:
        return max(1, int(os.environ.get("PUBLIC_QR_EXPIRA_MINUTOS") or "20"))
    except ValueError:
        return 20


class PedidosPublicos(Nucleo):
    def recibir(
        self,
        empresa_id: str,
        sucursal_id: str,
        cuerpo: dict,
        clave: str,
        secreto_qr: str | None = None,
        *,
        contexto: dict | None = None,
    ) -> dict:
        items, nombre, telefono, token, pin = normalizar(cuerpo)
        ctx = contexto or {}
        ip = (ctx.get("ip") or "desconocida")[:64]

        # Enforcement geográfico autónomo: país conocido fuera de la lista → 403.
        # País vacío (tests locales / staging sin Cloudflare) se deja pasar.
        if not eventos_seguridad.pais_permitido(ctx.get("pais")):
            eventos_seguridad.registrar_evento(
                self.c,
                tipo="geo_bloqueado",
                ip=ip,
                sucursal_id=sucursal_id,
                pais=ctx.get("pais"),
                region=ctx.get("region"),
                ciudad=ctx.get("ciudad"),
                ruta="/api/v1/public/orders",
                detalle="país no permitido para pedidos públicos",
                puntaje=6,
                bloqueado=True,
                severidad="alta",
            )
            raise mesa_qr.GeoBloqueado(
                "los pedidos solo están habilitados desde Chile"
            )

        mesa_id = (
            mesa_qr.verificar(
                self.c, secreto_qr, empresa_id, sucursal_id, token, pin, ip=ip,
            )
            if token else None
        )
        actor = Actor(usuario_id=AUTOR, membresias=())
        exige_pago = Pasarelas(self.c).pago_online_obligatorio(empresa_id)

        # Telemetría geo (no bloqueante): fuera de Ñuble/Biobío/CL.
        fuera, sev_geo = eventos_seguridad.geo_fuera_zona(ctx.get("pais"), ctx.get("region"))
        if fuera:
            eventos_seguridad.registrar_evento(
                self.c,
                tipo="geo_fuera_zona",
                ip=ip,
                sucursal_id=sucursal_id,
                pais=ctx.get("pais"),
                region=ctx.get("region"),
                ciudad=ctx.get("ciudad"),
                ruta="/api/v1/public/orders",
                mesa_id=mesa_id,
                severidad=sev_geo,
                bloqueado=False,
                detalle="origen geográfico fuera de la zona habitual",
            )

        # Saturación y caducidad fuera de la transacción del pedido: el evento
        # autónomo no debe perderse si luego se aborta la operación.
        if mesa_id is not None:
            activa = self.c.execute(
                "SELECT COALESCE(activa, true) FROM mesas "
                "WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                (empresa_id, sucursal_id, mesa_id),
            ).fetchone()
            if activa is None or not activa[0]:
                raise mesa_qr.MesaInactiva(
                    "esta mesa no está habilitada para pedidos QR"
                )
            self._expirar_pedidos_qr_viejos(empresa_id, sucursal_id, mesa_id=None)
            self._exigir_capacidad_sucursal(empresa_id, sucursal_id, ip=ip, ctx=ctx)

        def operacion():
            revision = self.c.execute(
                "SELECT COALESCE(max(revision), 0) FROM catalogo_revisiones WHERE empresa_id = %s AND sucursal_id = %s",
                (empresa_id, sucursal_id),
            ).fetchone()[0]
            if not revision:
                raise TransicionInvalida("no hay carta publicada")
            if mesa_id is not None:
                self.c.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, f"mesa:{sucursal_id}:{mesa_id}"))
                if self.c.execute("SELECT 1 FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND estado = 'abierta'",
                                  (empresa_id, sucursal_id, mesa_id)).fetchone():
                    raise mesa_qr.MesaOcupada("La mesa ya tiene una cuenta abierta; pide en caja")
            lineas = []
            for item in items:
                fila = self.c.execute(
                    "SELECT v.version, v.precio_clp, v.estacion, COALESCE(c.disponible, false) "
                    "FROM catalogo_revision_items i "
                    "JOIN producto_versiones v ON v.empresa_id = i.empresa_id AND v.producto_id = i.producto_id AND v.version = i.version "
                    "LEFT JOIN carta_sucursal c ON c.empresa_id = i.empresa_id AND c.sucursal_id = i.sucursal_id AND c.producto_id = i.producto_id "
                    "WHERE i.empresa_id = %s AND i.sucursal_id = %s AND i.revision = %s AND i.producto_id = %s",
                    (empresa_id, sucursal_id, revision, item["id"]),
                ).fetchone()
                if fila is None or not fila[3]:
                    raise TransicionInvalida(f"producto no disponible: {item['id']}")
                version, precio, estacion = fila[0], fila[1], fila[2]
                variante_id = item.get("variantId")
                if variante_id:
                    var = self.c.execute(
                        "SELECT precio_clp FROM catalogo_revision_variantes "
                        "WHERE empresa_id = %s AND sucursal_id = %s AND revision = %s "
                        "AND producto_id = %s AND variante_id = %s",
                        (empresa_id, sucursal_id, revision, item["id"], variante_id),
                    ).fetchone()
                    if var is None:
                        raise TransicionInvalida(f"variante no disponible: {variante_id}")
                    precio = var[0]
                lineas.append((item, version, precio, estacion, variante_id))

            total_previsto = sum(precio * item["quantity"] for item, _v, precio, _e, _vid in lineas)
            tope = _max_monto_qr_clp()
            if mesa_id is not None and tope > 0 and total_previsto > tope:
                raise mesa_qr.MontoExcedido(
                    "el monto excede el máximo permitido para pedido QR; solicita asistencia en caja"
                )

            cuenta_id = _id("CTA")
            etiqueta = ("Pedido web " + nombre).strip() or "Pedido web"
            zona_snapshot, asientos_snapshot = None, None
            if mesa_id:
                etiqueta = f"{etiqueta} · mesa {mesa_id}"[:80]
                from ..cafeteria.salon_vivo import snapshots_mesa
                zona_snapshot, asientos_snapshot = snapshots_mesa(self.c, empresa_id, sucursal_id, mesa_id)
                canal_servicio = "web_mesa"
            else:
                canal_servicio = "web_retiro"
            self.c.execute(
                "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, mesa_id, responsable, abierta_por, "
                "canal_servicio, zona_snapshot, asientos_snapshot) "
                "VALUES (%s, %s, %s, 'ordinaria', %s, %s, %s, %s, %s, %s)",
                (empresa_id, sucursal_id, cuenta_id, mesa_id, etiqueta, AUTOR,
                 canal_servicio, zona_snapshot, asientos_snapshot),
            )
            if mesa_id:
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = false WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                )
                self.c.execute(
                    "INSERT INTO mesa_sesion_eventos "
                    "(empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, actor) "
                    "VALUES (%s, %s, %s, %s, 'apertura', 'esperando_atencion', %s)",
                    (empresa_id, sucursal_id, mesa_id, cuenta_id, AUTOR),
                )
            total, por_estacion = 0, {}
            estado_unidad = "registrada" if exige_pago else "enviada"
            for item, version, precio, estacion, variante_id in lineas:
                linea_id = _id("LIN")
                self.c.execute(
                    "INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, "
                    "precio_unitario_clp, cantidad, creado_por, variante_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (empresa_id, linea_id, sucursal_id, cuenta_id, item["id"], version, precio, item["quantity"],
                     AUTOR, variante_id),
                )
                for _ in range(item["quantity"]):
                    unidad_id = _id("UC")
                    self.c.execute(
                        "INSERT INTO unidades_consumo (empresa_id, sucursal_id, id, cuenta_id, linea_id, estacion, estado) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (empresa_id, sucursal_id, unidad_id, cuenta_id, linea_id, estacion, estado_unidad),
                    )
                    por_estacion.setdefault(estacion, []).append(unidad_id)
                total += precio * item["quantity"]
            self._tocar_cuenta(empresa_id, cuenta_id, total_delta=total)
            comandas = {}
            if not exige_pago:
                for estacion, unidades in sorted(por_estacion.items()):
                    comanda_id = _id("COM")
                    self.c.execute(
                        "INSERT INTO comandas (empresa_id, id, sucursal_id, cuenta_id, estacion, creado_por) "
                        "VALUES (%s, %s, %s, %s, %s, %s)", (empresa_id, comanda_id, sucursal_id, cuenta_id, estacion, AUTOR),
                    )
                    for unidad_id in unidades:
                        self.c.execute(
                            "INSERT INTO comanda_eventos (empresa_id, comanda_id, revision, unidad_id, evento, actor) "
                            "VALUES (%s, %s, 1, %s, 'enviada', %s)", (empresa_id, comanda_id, unidad_id, AUTOR),
                        )
                    self._evento(empresa_id, "ComandaEnviada", comanda_id, cuenta_id,
                                 {"comanda_id": comanda_id, "estacion": estacion, "unidades": unidades, "revision": 1})
                    comandas[estacion] = {"comanda_id": comanda_id, "unidades": unidades}
            order_token = secrets.token_urlsafe(24)
            for _ in range(12):
                codigo = nuevo_codigo_retiro()
                if self.c.execute(
                    "INSERT INTO pedidos_publicos (empresa_id, token, sucursal_id, cuenta_id, catalogo_revision, codigo_retiro) "
                    "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (empresa_id, sucursal_id, codigo_retiro) WHERE codigo_retiro IS NOT NULL DO NOTHING "
                    "RETURNING 1", (empresa_id, order_token, sucursal_id, cuenta_id, revision, codigo),
                ).fetchone():
                    break
            else:
                raise RuntimeError("no se pudo asignar un código de retiro único")
            self.c.execute(
                "INSERT INTO pedidos_web_contacto (empresa_id, cuenta_id, token, telefono_e164, pago_confirmado, comanda_liberada) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (empresa_id, cuenta_id, order_token, telefono, not exige_pago, not exige_pago),
            )
            # Club Fadwa (#223): si el celular coincide con un socio, la mesa queda marcada como Club.
            from ..cafeteria.fidelizacion_match import vincular_cuenta_si_club
            socio_id = vincular_cuenta_si_club(self.c, empresa_id, cuenta_id, telefono)
            if socio_id and mesa_id:
                ya = self.c.execute(
                    "SELECT 1 FROM mesa_sesion_eventos "
                    "WHERE empresa_id = %s AND cuenta_id = %s AND tipo = 'cliente' AND valor = %s",
                    (empresa_id, cuenta_id, socio_id),
                ).fetchone()
                if ya is None:
                    self.c.execute(
                        "INSERT INTO mesa_sesion_eventos "
                        "(empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, actor) "
                        "VALUES (%s, %s, %s, %s, 'cliente', %s, %s)",
                        (empresa_id, sucursal_id, mesa_id, cuenta_id, socio_id, AUTOR),
                    )
            self._auditar(actor, empresa_id, sucursal_id, "recibir_pedido_publico", "cuenta", cuenta_id,
                          datos={"items": items, "total": total, "catalogo_revision": revision,
                                 "mesa_id": mesa_id, "comandas": comandas, "exige_pago": exige_pago,
                                 "telefono": True})
            self._evento(empresa_id, "PedidoPublicoRecibido", cuenta_id, cuenta_id,
                         {"cuenta_id": cuenta_id, "sucursal_id": sucursal_id, "total": total,
                          "mesa_id": mesa_id, "pendiente_pago": exige_pago})
            respuesta = {
                "orderToken": order_token,
                "status": "pendiente_pago" if exige_pago else "recibido",
                "total": total,
                "currency": "CLP",
                "catalogRevision": revision,
            }
            if not exige_pago:
                respuesta["pickupCode"] = codigo
            return respuesta

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, "pub:" + clave, "recibir_pedido_publico",
                                  {"sucursal": sucursal_id, "items": items, "name": nombre,
                                   "phone": telefono, "mesa": mesa_id},
                                  operacion)

    def _expirar_pedidos_qr_viejos(
        self, empresa_id: str, sucursal_id: str, mesa_id: str | None = None,
    ) -> int:
        """Anula cuentas abiertas de pedidos QR sin pago confirmado más allá del TTL.

        Si `mesa_id` es None, limpia toda la sucursal (necesario antes del tope acumulativo).
        """
        minutos = _expira_qr_minutos()
        if mesa_id is None:
            filas = self.c.execute(
                "SELECT c.id FROM cuentas c "
                "JOIN pedidos_web_contacto p ON p.empresa_id = c.empresa_id AND p.cuenta_id = c.id "
                "WHERE c.empresa_id = %s AND c.sucursal_id = %s "
                "AND c.mesa_id IS NOT NULL AND c.canal_servicio = 'web_mesa' "
                "AND c.estado = 'abierta' AND COALESCE(p.pago_confirmado, false) = false "
                "AND c.abierta_en < NOW() - make_interval(mins => %s)",
                (empresa_id, sucursal_id, minutos),
            ).fetchall()
        else:
            filas = self.c.execute(
                "SELECT c.id FROM cuentas c "
                "JOIN pedidos_web_contacto p ON p.empresa_id = c.empresa_id AND p.cuenta_id = c.id "
                "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND c.mesa_id = %s "
                "AND c.estado = 'abierta' AND COALESCE(p.pago_confirmado, false) = false "
                "AND c.abierta_en < NOW() - make_interval(mins => %s)",
                (empresa_id, sucursal_id, mesa_id, minutos),
            ).fetchall()
        for (cuenta_id,) in filas:
            self.c.execute(
                "UPDATE cuentas SET estado = 'anulada' "
                "WHERE empresa_id = %s AND id = %s AND estado = 'abierta'",
                (empresa_id, cuenta_id),
            )
            self.c.execute(
                "UPDATE unidades_consumo SET estado = 'cancelada' "
                "WHERE empresa_id = %s AND cuenta_id = %s AND estado = 'registrada'",
                (empresa_id, cuenta_id),
            )
        return len(filas)

    def _contar_qr_impagos_sucursal(self, empresa_id: str, sucursal_id: str) -> int:
        """Pedidos QR activos sin pago (cuenta abierta + contacto impago)."""
        fila = self.c.execute(
            "SELECT COUNT(*) FROM cuentas c "
            "JOIN pedidos_web_contacto p ON p.empresa_id = c.empresa_id AND p.cuenta_id = c.id "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s "
            "AND c.mesa_id IS NOT NULL AND c.canal_servicio = 'web_mesa' "
            "AND c.estado = 'abierta' AND COALESCE(p.pago_confirmado, false) = false",
            (empresa_id, sucursal_id),
        ).fetchone()
        return int(fila[0]) if fila else 0

    def _exigir_capacidad_sucursal(
        self, empresa_id: str, sucursal_id: str, *, ip: str, ctx: dict,
    ) -> None:
        """Tope acumulativo de pedidos QR impagos por sucursal (circuit breaker de saturación)."""
        tope = eventos_seguridad.max_abiertos_sucursal()
        if tope <= 0:
            return
        abiertos = self._contar_qr_impagos_sucursal(empresa_id, sucursal_id)
        if abiertos < tope:
            return
        eventos_seguridad.registrar_evento(
            self.c,
            tipo="saturacion_sucursal",
            ip=ip,
            sucursal_id=sucursal_id,
            pais=ctx.get("pais"),
            region=ctx.get("region"),
            ciudad=ctx.get("ciudad"),
            ruta="/api/v1/public/orders",
            detalle=f"sucursal saturada: {abiertos}/{tope} pedidos QR impagos",
            puntaje=abiertos,
            bloqueado=True,
            severidad="critica",
            evaluar_autoban=False,
        )
        raise mesa_qr.SaturacionSucursal(
            "el local tiene demasiados pedidos en espera; pide asistencia en caja"
        )

    def liberar_tras_pago(self, empresa_id: str, cuenta_id: str) -> dict | None:
        """Tras pago confirmado: marca contacto, envía comanda y habilita el QR. Idempotente."""
        fila = self.c.execute(
            "SELECT token, telefono_e164, pago_confirmado, comanda_liberada FROM pedidos_web_contacto "
            "WHERE empresa_id = %s AND cuenta_id = %s FOR UPDATE",
            (empresa_id, cuenta_id),
        ).fetchone()
        if fila is None:
            return None
        token, telefono, pagado, liberada = fila
        if not pagado:
            self.c.execute(
                "UPDATE pedidos_web_contacto SET pago_confirmado = true, pago_confirmado_en = clock_timestamp() "
                "WHERE empresa_id = %s AND cuenta_id = %s",
                (empresa_id, cuenta_id),
            )
        if liberada:
            codigo = self.c.execute(
                "SELECT codigo_retiro FROM pedidos_publicos WHERE empresa_id = %s AND cuenta_id = %s",
                (empresa_id, cuenta_id),
            ).fetchone()
            return {"cuenta_id": cuenta_id, "orderToken": token, "pickupCode": codigo[0] if codigo else None,
                    "telefono_e164": telefono, "liberada": True, "repetida": True}
        # Enviar unidades registradas a cocina (misma lógica que enviar_comanda).
        actor = Actor(usuario_id=AUTOR, membresias=())
        sucursal_id = self.c.execute(
            "SELECT sucursal_id FROM cuentas WHERE empresa_id = %s AND id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()[0]
        filas = self.c.execute(
            "SELECT id, estacion FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s AND estado = 'registrada' "
            "ORDER BY estacion, id",
            (empresa_id, cuenta_id),
        ).fetchall()
        por_estacion: dict[str, list[str]] = {}
        for unidad_id, estacion in filas:
            por_estacion.setdefault(estacion, []).append(unidad_id)
        for estacion, unidades in sorted(por_estacion.items()):
            comanda_id = _id("COM")
            self.c.execute(
                "INSERT INTO comandas (empresa_id, id, sucursal_id, cuenta_id, estacion, creado_por) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (empresa_id, comanda_id, sucursal_id, cuenta_id, estacion, AUTOR),
            )
            for unidad_id in unidades:
                self.c.execute(
                    "UPDATE unidades_consumo SET estado = 'enviada', actualizado_en = now() "
                    "WHERE empresa_id = %s AND id = %s",
                    (empresa_id, unidad_id),
                )
                self.c.execute(
                    "INSERT INTO comanda_eventos (empresa_id, comanda_id, revision, unidad_id, evento, actor) "
                    "VALUES (%s, %s, 1, %s, 'enviada', %s)",
                    (empresa_id, comanda_id, unidad_id, AUTOR),
                )
            self._evento(empresa_id, "ComandaEnviada", comanda_id, cuenta_id,
                         {"comanda_id": comanda_id, "estacion": estacion, "unidades": unidades, "revision": 1})
        self.c.execute(
            "UPDATE pedidos_web_contacto SET pago_confirmado = true, pago_confirmado_en = COALESCE(pago_confirmado_en, clock_timestamp()), "
            "comanda_liberada = true, liberado_en = clock_timestamp() "
            "WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        )
        codigo = self.c.execute(
            "SELECT codigo_retiro FROM pedidos_publicos WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()
        self._evento(empresa_id, "PedidoPublicoPagado", cuenta_id, cuenta_id,
                     {"cuenta_id": cuenta_id, "pickupCode": codigo[0] if codigo else None})
        self._auditar(actor, empresa_id, sucursal_id, "liberar_pedido_publico", "cuenta", cuenta_id,
                      datos={"telefono": True})
        return {"cuenta_id": cuenta_id, "orderToken": token, "pickupCode": codigo[0] if codigo else None,
                "telefono_e164": telefono, "liberada": True, "repetida": False}

    def _pago_de(self, empresa_id: str, token: str | None = None, cuenta_id: str | None = None) -> tuple[bool, str | None]:
        if token:
            fila = self.c.execute(
                "SELECT pago_confirmado, cuenta_id FROM pedidos_web_contacto WHERE empresa_id = %s AND token = %s",
                (empresa_id, token),
            ).fetchone()
        else:
            fila = self.c.execute(
                "SELECT pago_confirmado, cuenta_id FROM pedidos_web_contacto WHERE empresa_id = %s AND cuenta_id = %s",
                (empresa_id, cuenta_id),
            ).fetchone()
        if fila is None:
            # Pedidos anteriores a 0149: se consideran liberados (compatibilidad).
            return True, cuenta_id
        return bool(fila[0]), fila[1]

    def _cuenta_seguimiento(self, empresa_id: str, cuenta_id: str) -> str:
        """Sigue `cuenta_unida_en_id` hasta la cuenta viva tras unir mesas."""
        visto: set[str] = set()
        actual = cuenta_id
        while actual and actual not in visto:
            visto.add(actual)
            fila = self.c.execute(
                "SELECT cuenta_unida_en_id FROM cuentas WHERE empresa_id = %s AND id = %s",
                (empresa_id, actual),
            ).fetchone()
            if fila is None or not fila[0]:
                return actual
            actual = fila[0]
        return cuenta_id

    def ver(self, empresa_id: str, token: str) -> dict:
        fila = self.c.execute(
            "SELECT cuenta_id, catalogo_revision, creado_en, codigo_retiro FROM pedidos_publicos WHERE empresa_id = %s AND token = %s",
            (empresa_id, token),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("pedido no encontrado")
        cuenta_origen, revision, creado_en, codigo = fila
        cuenta_id = self._cuenta_seguimiento(empresa_id, cuenta_origen)
        pagado, _ = self._pago_de(empresa_id, token=token)
        estados = [e for (e,) in self.c.execute(
            "SELECT estado FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s", (empresa_id, cuenta_id)).fetchall()]
        items = [{"id": p, "title": t, "quantity": int(q)} for p, t, q in self.c.execute(
            "SELECT l.producto_id, p.nombre, l.cantidad FROM lineas_cuenta l "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "WHERE l.empresa_id = %s AND l.cuenta_id = %s ORDER BY l.producto_id", (empresa_id, cuenta_id)).fetchall()]
        out = {"status": estado_publico(estados, pago_confirmado=pagado), "items": items, "catalogRevision": revision,
               "createdAt": creado_en.isoformat()}
        if pagado:
            out["pickupCode"] = codigo
        return out

    def codigo_de(self, empresa_id: str, token: str) -> str:
        fila = self.c.execute(
            "SELECT codigo_retiro FROM pedidos_publicos WHERE empresa_id = %s AND token = %s",
            (empresa_id, token),
        ).fetchone()
        if fila is None or fila[0] is None:
            raise NoEncontrado("pedido sin código de retiro")
        pagado, _ = self._pago_de(empresa_id, token=token)
        if not pagado:
            raise PagoPendiente("Pago pendiente de confirmación")
        return fila[0]

    def listar_pendientes(self, empresa_id: str, sucursal_id: str) -> list[dict]:
        """Pedidos web abiertos del local. Incluye pendientes de pago (sin código) para cobrar en caja."""
        filas = self.c.execute(
            "SELECT p.codigo_retiro, p.cuenta_id, p.creado_en, c.responsable, c.total_clp, c.pagado_clp, "
            "COALESCE(w.pago_confirmado, true), w.telefono_e164 FROM pedidos_publicos p "
            "JOIN cuentas c ON c.empresa_id = p.empresa_id AND c.id = p.cuenta_id AND c.estado = 'abierta' "
            "LEFT JOIN pedidos_web_contacto w ON w.empresa_id = p.empresa_id AND w.cuenta_id = p.cuenta_id "
            "WHERE p.empresa_id = %s AND p.sucursal_id = %s ORDER BY p.creado_en LIMIT 200",
            (empresa_id, sucursal_id),
        ).fetchall()
        salida = []
        for codigo, cuenta_id, creado_en, nombre, total, pagado_clp, pago_ok, telefono in filas:
            estados = [e for (e,) in self.c.execute(
                "SELECT estado FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s",
                (empresa_id, cuenta_id)).fetchall()]
            estado = estado_publico(estados, pago_confirmado=bool(pago_ok))
            aviso = aviso_de_cuenta(self.c, empresa_id, cuenta_id)
            item = {
                "codigo": codigo if pago_ok else None,
                "cuenta_id": cuenta_id,
                "nombre": nombre or "",
                "estado": estado,
                "total_clp": total,
                "por_cobrar_clp": max(total - pagado_clp, 0),
                "pago_confirmado": bool(pago_ok),
                "telefono_e164": telefono,
                "creado_en": creado_en.isoformat(),
            }
            if aviso:
                item["aviso"] = {
                    "estado": aviso["estado"],
                    "wa_me": aviso["wa_me"],
                    "mensaje": aviso["mensaje"],
                    "id": aviso["id"],
                }
            salida.append(item)
        return salida

    def buscar_por_codigo(self, empresa_id: str, sucursal_id: str, codigo: str) -> dict:
        """Pedido de ese local con ese código. No expone el token. Exige pago confirmado."""
        fila = self.c.execute(
            "SELECT p.cuenta_id, p.creado_en, c.responsable, c.estado, c.total_clp, c.pagado_clp, "
            "COALESCE(w.pago_confirmado, true), w.telefono_e164 FROM pedidos_publicos p "
            "JOIN cuentas c ON c.empresa_id = p.empresa_id AND c.id = p.cuenta_id "
            "LEFT JOIN pedidos_web_contacto w ON w.empresa_id = p.empresa_id AND w.cuenta_id = p.cuenta_id "
            "WHERE p.empresa_id = %s AND p.sucursal_id = %s AND p.codigo_retiro = %s",
            (empresa_id, sucursal_id, codigo),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("pedido no encontrado")
        cuenta_id, creado_en, nombre, estado_cuenta, total, pagado, pago_ok, telefono = fila
        if not pago_ok:
            raise PagoPendiente("Pago pendiente de confirmación")
        cuenta_viva = self._cuenta_seguimiento(empresa_id, cuenta_id)
        estados = [e for (e,) in self.c.execute(
            "SELECT estado FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_viva)).fetchall()]
        items = [{"title": t, "quantity": int(q)} for t, q in self.c.execute(
            "SELECT p.nombre, l.cantidad FROM lineas_cuenta l JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "WHERE l.empresa_id = %s AND l.cuenta_id = %s ORDER BY l.creado_en, l.id", (empresa_id, cuenta_viva)).fetchall()]
        aviso = aviso_de_cuenta(self.c, empresa_id, cuenta_viva)
        out = {"codigo": codigo, "cuenta_id": cuenta_id, "nombre": nombre or "",
               "estado": estado_publico(estados, pago_confirmado=True), "estado_cuenta": estado_cuenta,
               "total_clp": total, "pagado_clp": pagado, "por_cobrar_clp": max(total - pagado, 0),
               "telefono_e164": telefono, "items": items, "creado_en": creado_en.isoformat()}
        if aviso:
            out["aviso"] = {"estado": aviso["estado"], "wa_me": aviso["wa_me"], "mensaje": aviso["mensaje"], "id": aviso["id"]}
        return out
