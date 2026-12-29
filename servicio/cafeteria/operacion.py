"""Operación de Cafetería Fadwa: cuentas, comandas, pagos e inventario (Diseño de Arquitectura y Datos, cap. 4 y 5).

Módulo propio de cafetería: no lo usa el hotel. Usa los servicios comunes de `servicio/core`
(permisos por ámbito, outbox, auditoría) y la idempotencia de Herencia.

Cada comando corre en una transacción PostgreSQL: valida ámbito y permiso,
bloquea la cuenta (SELECT ... FOR UPDATE), cambia estado, escribe kardex,
outbox y auditoría, y confirma todo junto. Con clave de idempotencia, la misma
clave y el mismo contenido devuelven el resultado original; otro contenido da
ConflictoIdempotencia (servicio/idempotencia.py, reutilizado de Herencia).

Tres disparadores excluyentes de salida definitiva (RF-020):
- ordinaria: el pago confirmado que cubre el saldo;
- virtual: la confirmación de entrega de cada unidad;
- crédito: la guía emitida que documenta el consumo (SIMULADA hasta VT-02).
La restricción `salida_unica_por_unidad` garantiza una sola salida por unidad (RF-021).

La conexión debe abrirse con autocommit=True: cada comando abre su propia transacción.
"""
from __future__ import annotations

import json
import uuid
from decimal import Decimal

from .. import idempotencia
from ..core.permisos import Actor, Denegado, NoEncontrado
from . import asientos_caja, lotes, sin_conexion
from .mesas_constantes import ORDEN_NATURAL_MESAS_SQL

MEDIOS = ("efectivo", "tarjeta", "transferencia")


class TransicionInvalida(RuntimeError):
    """El estado actual no admite la operación."""


class ConflictoVersion(RuntimeError):
    """La versión esperada no coincide con la vigente."""


def _id(prefijo: str) -> str:
    return f"{prefijo}-{uuid.uuid4().hex}"


def aplicar_modificadores(receta: dict, lineas: list[dict]) -> dict:
    """Receta de una unidad con sus extras aplicados. Cada línea de un extra es:
    - `suma`: agrega `cantidad` (unidad base) del insumo (shot extra: +9 g de café).
    - `reemplaza`: quita el insumo `reemplaza_insumo_id` y pone `insumo_id` en `cantidad` veces lo que la receta llevaba del reemplazado
      (leche de avena en lugar de leche: la misma cantidad que lleva ese producto y tamaño). Si la receta no lleva el reemplazado, no hace nada.
    Devuelve una receta nueva; la original no se toca."""
    out = {i: Decimal(c) for i, c in receta.items()}
    for ln in lineas:
        if ln["modo"] == "suma":
            out[ln["insumo_id"]] = out.get(ln["insumo_id"], Decimal(0)) + Decimal(ln["cantidad"])
        else:
            original = out.pop(ln["reemplaza_insumo_id"], None)
            if original is not None:
                out[ln["insumo_id"]] = out.get(ln["insumo_id"], Decimal(0)) + original * Decimal(ln["cantidad"])
    return {i: c for i, c in out.items() if c > 0}


class Nucleo:
    def __init__(self, conexion):
        if not conexion.autocommit:
            raise ValueError("el núcleo exige una conexión con autocommit=True")
        self.c = conexion

    # ------------------------------------------------------------------ utilidades
    def _ejecutar(self, actor: Actor, empresa_id: str, clave: str | None, comando: str, cuerpo: dict, operacion):
        if clave is None:
            return operacion()
        _, respuesta = idempotencia.ejecutar(
            self.c, empresa_id, clave, {"comando": comando, **cuerpo},
            lambda: (200, operacion()),
            usuario_id=actor.usuario_id,
        )
        return respuesta if isinstance(respuesta, dict) else json.loads(respuesta)

    def _auditar(self, actor: Actor, empresa_id, sucursal_id, accion, entidad, entidad_id, motivo="", datos=None):
        self.c.execute(
            "INSERT INTO auditoria_operaciones (empresa_id, sucursal_id, actor, accion, entidad, entidad_id, motivo, datos) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (empresa_id, sucursal_id, actor.usuario_id, accion, entidad, entidad_id, motivo,
             json.dumps(sin_conexion.anotar(datos), ensure_ascii=False, default=str)),
        )

    def _evento(self, empresa_id, tipo, agregado_id, correlacion, carga):
        self.c.execute(
            "INSERT INTO outbox_eventos (empresa_id, tipo, agregado_id, correlacion, carga) VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (empresa_id, tipo, agregado_id) DO NOTHING",
            (empresa_id, tipo, agregado_id, correlacion, json.dumps(carga, ensure_ascii=False, default=str)),
        )

    def _cuenta(self, actor: Actor, empresa_id: str, cuenta_id: str, accion: str, bloquear: bool = True) -> dict:
        fila = self.c.execute(
            "SELECT id, sucursal_id, modalidad, estado, total_clp, pagado_clp, version, cliente_id, mesa_id, "
            "socio_fidelizacion_id, COALESCE(descuento_fidelizacion_clp, 0) "
            "FROM cuentas WHERE empresa_id = %s AND id = %s" + (" FOR UPDATE" if bloquear else ""),
            (empresa_id, cuenta_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        cuenta = dict(zip(
            ("id", "sucursal_id", "modalidad", "estado", "total_clp", "pagado_clp", "version", "cliente_id", "mesa_id",
             "socio_fidelizacion_id", "descuento_fidelizacion_clp"),
            fila,
        ))
        actor.exigir(accion, empresa_id, cuenta["sucursal_id"])
        return cuenta

    def _unidad_y_cuenta(self, actor: Actor, empresa_id: str, unidad_id: str, accion: str) -> tuple[dict, dict]:
        """Bloquea en orden cuenta -> unidad (mismo orden que el cobro) para evitar interbloqueos."""
        fila = self.c.execute("SELECT cuenta_id, sucursal_id FROM unidades_consumo WHERE empresa_id = %s AND id = %s",
                              (empresa_id, unidad_id)).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        actor.exigir(accion, empresa_id, fila[1])
        cuenta = self._cuenta(actor, empresa_id, fila[0], accion)
        fila = self.c.execute(
            "SELECT id, sucursal_id, cuenta_id, linea_id, estacion, estado FROM unidades_consumo "
            "WHERE empresa_id = %s AND id = %s FOR NO KEY UPDATE",
            (empresa_id, unidad_id),
        ).fetchone()
        return dict(zip(("id", "sucursal_id", "cuenta_id", "linea_id", "estacion", "estado"), fila)), cuenta

    def _descontar_precio(self, empresa_id, cuenta, linea_id) -> None:
        precio = self.c.execute("SELECT precio_unitario_clp FROM lineas_cuenta WHERE empresa_id = %s AND id = %s",
                                (empresa_id, linea_id)).fetchone()[0]
        if cuenta["pagado_clp"] > cuenta["total_clp"] - precio:
            raise TransicionInvalida("el descuento deja lo pagado sobre el total: requiere reverso de pago autorizado")
        self._tocar_cuenta(empresa_id, cuenta["id"], total_delta=-precio)

    def _tocar_cuenta(self, empresa_id, cuenta_id, total_delta=0, pagado_delta=0, estado=None):
        self.c.execute(
            "UPDATE cuentas SET total_clp = total_clp + %s, pagado_clp = pagado_clp + %s, version = version + 1, "
            "estado = COALESCE(%s, estado), liquidada_en = CASE WHEN %s = 'liquidada' THEN now() ELSE liquidada_en END "
            "WHERE empresa_id = %s AND id = %s",
            (total_delta, pagado_delta, estado, estado, empresa_id, cuenta_id),
        )

    def _receta_de_unidad(self, empresa_id, unidad_id) -> list[tuple]:
        """Receta que se descuenta de una unidad vendida, en la unidad base del insumo (g, ml, u o porción).

        Parte de la receta del tamaño elegido (la vigente cuando se creó la línea) o, si no tiene propia, de la base de la versión que se vendió;
        luego aplica los extras que pidió la línea con la revisión que congelaron. Vale igual para el mostrador y para los pedidos web."""
        fila = self.c.execute(
            "SELECT l.producto_id, l.producto_version, l.variante_id, l.creado_en, l.id FROM unidades_consumo u "
            "JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id WHERE u.empresa_id = %s AND u.id = %s",
            (empresa_id, unidad_id)).fetchone()
        if fila is None:
            return []
        producto_id, version, variante_id, creada, linea_id = fila
        base = None
        if variante_id:
            propia = self.c.execute(
                "SELECT r.insumo_id, r.cantidad FROM receta_variante_lineas r WHERE r.empresa_id = %s AND r.producto_id = %s AND r.variante_id = %s "
                "AND r.rev = (SELECT max(x.rev) FROM receta_variante_lineas x WHERE x.empresa_id = r.empresa_id AND x.producto_id = r.producto_id "
                "AND x.variante_id = r.variante_id AND x.definida_en <= %s) ORDER BY r.insumo_id",
                (empresa_id, producto_id, variante_id, creada)).fetchall()
            if propia:
                base = propia
        if base is None:
            base = self.c.execute(
                "SELECT insumo_id, cantidad FROM receta_lineas WHERE empresa_id = %s AND producto_id = %s AND version = %s ORDER BY insumo_id",
                (empresa_id, producto_id, version)).fetchall()
        receta = {i: Decimal(c) for i, c in base}
        for modificador_id, rev in self.c.execute(
                "SELECT modificador_id, rev FROM lineas_cuenta_modificadores WHERE empresa_id = %s AND linea_id = %s AND rev IS NOT NULL "
                "ORDER BY modificador_id", (empresa_id, linea_id)).fetchall():
            lineas = [{"modo": m, "insumo_id": i, "cantidad": c, "reemplaza_insumo_id": r} for m, i, c, r in self.c.execute(
                "SELECT modo, insumo_id, cantidad, reemplaza_insumo_id FROM modificador_receta_lineas "
                "WHERE empresa_id = %s AND modificador_id = %s AND rev = %s ORDER BY linea", (empresa_id, modificador_id, rev)).fetchall()]
            receta = aplicar_modificadores(receta, lineas)
        return sorted(receta.items())

    def _registrar_salida(self, actor: Actor, empresa_id, sucursal_id, unidad_id, causa, referencia) -> bool:
        """Salida definitiva de una unidad con todas sus líneas de receta. False si ya existía."""
        salida_id = _id("SAL")
        fila = self.c.execute(
            "INSERT INTO salidas_inventario (empresa_id, sucursal_id, id, unidad_id, causa, referencia, actor) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT ON CONSTRAINT salida_unica_por_unidad DO NOTHING RETURNING id",
            (empresa_id, sucursal_id, salida_id, unidad_id, causa, referencia, actor.usuario_id),
        ).fetchone()
        if fila is None:
            return False
        # Receta congelada. Consumo por lote (FEFO), insumos en orden fijo para que dos salidas simultáneas bloqueen lotes en el mismo orden.
        for insumo_id, cantidad in self._receta_de_unidad(empresa_id, unidad_id):
            lotes.consumir(self.c, empresa_id, sucursal_id, insumo_id, cantidad, causa, actor.usuario_id, salida_id=salida_id)
        return True

    # ------------------------------------------------------------------ catálogo (RF-010)
    def publicar_producto(self, actor: Actor, empresa_id: str, producto_id: str, nombre: str, precio_clp: int,
                          estacion: str, receta: dict[str, Decimal | str | int], sucursales: list[str]) -> dict:
        """Crea una versión inmutable con precio, estación y receta, y la deja vigente en las sucursales."""
        actor.exigir("publicar_producto", empresa_id, None)
        with self.c.transaction():
            self.c.execute(
                "INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, %s) "
                "ON CONFLICT (empresa_id, id) DO UPDATE SET nombre = EXCLUDED.nombre",
                (empresa_id, producto_id, nombre),
            )
            self.c.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, producto_id))
            version = self.c.execute(
                "SELECT COALESCE(max(version), 0) + 1 FROM producto_versiones WHERE empresa_id = %s AND producto_id = %s",
                (empresa_id, producto_id),
            ).fetchone()[0]
            self.c.execute(
                "INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (empresa_id, producto_id, version, precio_clp, estacion, actor.usuario_id),
            )
            for insumo_id, cantidad in receta.items():
                self.c.execute(
                    "INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) VALUES (%s, %s, %s, %s, %s)",
                    (empresa_id, producto_id, version, insumo_id, Decimal(str(cantidad))),
                )
            for sucursal_id in sucursales:
                self.c.execute(
                    "INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version) VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET version = EXCLUDED.version",
                    (empresa_id, sucursal_id, producto_id, version),
                )
            self._auditar(actor, empresa_id, None, "publicar_producto", "producto", producto_id,
                          datos={"version": version, "precio_clp": precio_clp, "receta": receta})
        return {"producto_id": producto_id, "version": version}

    def definir_modificador(self, actor: Actor, empresa_id: str, modificador_id: str, nombre: str, precio_extra_clp: int, *,
                            receta: list[dict] | None = None, productos: list[str] | None = None, activo: bool = True, orden: int = 0) -> dict:
        """Crea o actualiza un extra: su nombre, lo que cobra, a qué productos aplica y lo que descuenta del inventario.

        `receta`: líneas {modo: suma|reemplaza, insumo_id, cantidad, reemplaza_insumo_id}. Es inmutable y numerada: una receta distinta crea una revisión
        nueva y las líneas ya vendidas conservan la que usaron. `productos`: lista que REEMPLAZA a los productos habilitados (None = no cambia)."""
        actor.exigir("publicar_producto", empresa_id, None)
        nombre = (nombre or "").strip()
        if not modificador_id or not (1 <= len(nombre) <= 60):
            raise TransicionInvalida("el extra necesita identificador y un nombre de hasta 60 caracteres")
        if isinstance(precio_extra_clp, bool) or not isinstance(precio_extra_clp, int) or precio_extra_clp < 0:
            raise TransicionInvalida("el precio del extra debe ser un entero en pesos, cero o más")
        lineas = []
        for n, ln in enumerate(receta or [], start=1):
            modo = ln.get("modo")
            if modo not in ("suma", "reemplaza"):
                raise TransicionInvalida(f"línea {n}: el modo debe ser «suma» o «reemplaza»")
            try:
                cantidad = Decimal(str(ln.get("cantidad")))
            except Exception:  # noqa: BLE001
                raise TransicionInvalida(f"línea {n}: cantidad inválida") from None
            if not cantidad.is_finite() or cantidad <= 0:
                raise TransicionInvalida(f"línea {n}: la cantidad debe ser mayor que cero")
            reemplaza = ln.get("reemplaza_insumo_id") or None
            if (modo == "reemplaza") != (reemplaza is not None):
                raise TransicionInvalida(f"línea {n}: «reemplaza» exige reemplaza_insumo_id y «suma» no lo lleva")
            if not ln.get("insumo_id"):
                raise TransicionInvalida(f"línea {n}: falta el insumo")
            lineas.append((n, modo, ln["insumo_id"], cantidad, reemplaza))
        if len(lineas) > 30:
            raise TransicionInvalida("un extra admite hasta 30 líneas de receta")
        with self.c.transaction():
            for n, _, insumo, _, reemplaza in lineas:
                for i in {insumo, reemplaza} - {None}:
                    if self.c.execute("SELECT 1 FROM insumos WHERE empresa_id = %s AND id = %s", (empresa_id, i)).fetchone() is None:
                        raise TransicionInvalida(f"línea {n}: el insumo {i} no existe")
            for pid in productos or []:
                if self.c.execute("SELECT 1 FROM productos_venta WHERE empresa_id = %s AND id = %s", (empresa_id, pid)).fetchone() is None:
                    raise TransicionInvalida(f"el producto {pid} no existe")
            self.c.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, f"mod:{modificador_id}"))
            self.c.execute(
                "INSERT INTO modificadores (empresa_id, id, nombre, precio_extra_clp, activo, orden) VALUES (%s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (empresa_id, id) DO UPDATE SET nombre = EXCLUDED.nombre, precio_extra_clp = EXCLUDED.precio_extra_clp, "
                "activo = EXCLUDED.activo, orden = EXCLUDED.orden", (empresa_id, modificador_id, nombre, precio_extra_clp, bool(activo), int(orden)))
            actual = self.c.execute(
                "SELECT rev, modo, insumo_id, cantidad, reemplaza_insumo_id FROM modificador_receta_lineas WHERE empresa_id = %s AND modificador_id = %s "
                "AND rev = (SELECT max(rev) FROM modificador_receta_lineas WHERE empresa_id = %s AND modificador_id = %s) ORDER BY linea",
                (empresa_id, modificador_id, empresa_id, modificador_id)).fetchall()
            rev_actual = actual[0][0] if actual else 0
            sin_cambio = True
            if receta is not None:
                if not lineas and actual:
                    raise TransicionInvalida("la receta de un extra no puede vaciarse: desactívalo si ya no descuenta inventario")
                nuevas = [(m, i, c, r) for _, m, i, c, r in lineas]
                previas = [(m, i, Decimal(c), r) for _, m, i, c, r in actual]
                if nuevas and nuevas != previas:
                    rev_actual += 1
                    sin_cambio = False
                    for n, modo, insumo, cantidad, reemplaza in lineas:
                        self.c.execute(
                            "INSERT INTO modificador_receta_lineas (empresa_id, modificador_id, rev, linea, modo, insumo_id, cantidad, reemplaza_insumo_id, definida_por) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", (empresa_id, modificador_id, rev_actual, n, modo, insumo, cantidad, reemplaza, actor.usuario_id))
            if productos is not None:
                self.c.execute("DELETE FROM producto_modificadores WHERE empresa_id = %s AND modificador_id = %s", (empresa_id, modificador_id))
                for pid in dict.fromkeys(productos):
                    self.c.execute("INSERT INTO producto_modificadores (empresa_id, producto_id, modificador_id) VALUES (%s, %s, %s)", (empresa_id, pid, modificador_id))
            self._auditar(actor, empresa_id, None, "definir_modificador", "modificador", modificador_id,
                          datos={"nombre": nombre, "precio_extra_clp": precio_extra_clp, "rev": rev_actual or None, "productos": productos, "activo": bool(activo)})
        return {"modificador_id": modificador_id, "rev": rev_actual or None, "receta_sin_cambio": sin_cambio}

    def listar_modificadores(self, actor: Actor, empresa_id: str) -> list[dict]:
        """Los extras de la empresa con su precio, su receta vigente y los productos donde se ofrecen. Solo quien publica productos."""
        actor.exigir("publicar_producto", empresa_id, None)
        salida = []
        for mid, nombre, precio, activo, orden in self.c.execute(
                "SELECT id, nombre, precio_extra_clp, activo, orden FROM modificadores WHERE empresa_id = %s ORDER BY orden, nombre", (empresa_id,)).fetchall():
            filas = self.c.execute(
                "SELECT rev, modo, insumo_id, cantidad, reemplaza_insumo_id FROM modificador_receta_lineas WHERE empresa_id = %s AND modificador_id = %s "
                "AND rev = (SELECT max(rev) FROM modificador_receta_lineas WHERE empresa_id = %s AND modificador_id = %s) ORDER BY linea",
                (empresa_id, mid, empresa_id, mid)).fetchall()
            salida.append({
                "modificador_id": mid, "nombre": nombre, "precio_extra_clp": precio, "activo": activo, "orden": orden,
                "rev": filas[0][0] if filas else None,
                "receta": [{"modo": m, "insumo_id": i, "cantidad": str(c), "reemplaza_insumo_id": r} for _, m, i, c, r in filas],
                "productos": [p for (p,) in self.c.execute("SELECT producto_id FROM producto_modificadores WHERE empresa_id = %s AND modificador_id = %s ORDER BY producto_id",
                                                           (empresa_id, mid)).fetchall()],
            })
        return salida

    def definir_receta_variante(self, actor: Actor, empresa_id: str, producto_id: str, variante_id: str,
                                receta: dict[str, Decimal | str | int]) -> dict:
        """Receta COMPLETA de una variante (tamaño): lo que se descuenta del inventario cada vez que se vende. Las cantidades van en la unidad
        base del insumo (g, ml, u o porción). Es inmutable y numerada: cada línea de venta usa la vigente cuando se creó. Sin cambios, no crea otra."""
        actor.exigir("publicar_producto", empresa_id, None)
        if not receta:
            raise TransicionInvalida("la receta de la variante necesita al menos un insumo")
        cantidades: dict[str, Decimal] = {}
        for insumo_id, cantidad in receta.items():
            try:
                valor = Decimal(str(cantidad))
            except Exception:  # noqa: BLE001
                raise TransicionInvalida(f"cantidad inválida para {insumo_id}") from None
            if not valor.is_finite() or valor <= 0:
                raise TransicionInvalida(f"la cantidad de {insumo_id} debe ser mayor que cero")
            cantidades[insumo_id] = valor
        with self.c.transaction():
            if self.c.execute("SELECT 1 FROM producto_variantes WHERE empresa_id = %s AND producto_id = %s AND id = %s AND activo",
                              (empresa_id, producto_id, variante_id)).fetchone() is None:
                raise NoEncontrado("variante no encontrada o inactiva")
            faltan = [i for i in cantidades if self.c.execute("SELECT 1 FROM insumos WHERE empresa_id = %s AND id = %s", (empresa_id, i)).fetchone() is None]
            if faltan:
                raise TransicionInvalida("insumos que no existen: " + ", ".join(faltan[:5]))
            self.c.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, f"{producto_id}:{variante_id}"))
            actual = self.receta_de_variante(actor, empresa_id, producto_id, variante_id)
            if actual["receta"] and {k: Decimal(v) for k, v in actual["receta"].items()} == cantidades:
                return {"producto_id": producto_id, "variante_id": variante_id, "rev": actual["rev"], "sin_cambio": True}
            rev = (actual["rev"] or 0) + 1
            for insumo_id, valor in cantidades.items():
                self.c.execute(
                    "INSERT INTO receta_variante_lineas (empresa_id, producto_id, variante_id, rev, insumo_id, cantidad, definida_por) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)", (empresa_id, producto_id, variante_id, rev, insumo_id, valor, actor.usuario_id))
            self._auditar(actor, empresa_id, None, "definir_receta_variante", "producto", producto_id,
                          datos={"variante_id": variante_id, "rev": rev, "receta": {k: str(v) for k, v in cantidades.items()}})
        return {"producto_id": producto_id, "variante_id": variante_id, "rev": rev, "sin_cambio": False}

    def receta_de_variante(self, actor: Actor, empresa_id: str, producto_id: str, variante_id: str) -> dict:
        """Receta vigente de una variante: {rev, receta {insumo: cantidad}}; sin receta propia, rev None (usa la base del producto)."""
        actor.exigir("ver", empresa_id, None)
        filas = self.c.execute(
            "SELECT insumo_id, cantidad, rev FROM receta_variante_lineas WHERE empresa_id = %s AND producto_id = %s AND variante_id = %s "
            "AND rev = (SELECT max(rev) FROM receta_variante_lineas WHERE empresa_id = %s AND producto_id = %s AND variante_id = %s) ORDER BY insumo_id",
            (empresa_id, producto_id, variante_id, empresa_id, producto_id, variante_id)).fetchall()
        return {"rev": filas[0][2] if filas else None, "receta": {i: str(c) for i, c, _ in filas}}

    def cambiar_precio(self, actor: Actor, empresa_id: str, sucursal_id: str, producto_id: str, precio_clp: int,
                       motivo: str = "", *, clave: str | None = None) -> dict:
        """Nueva versión del producto con otro precio SOLO en esta sucursal; conserva estación y receta.

        Caja y cocina la usan al instante; el público no la ve hasta publicar la carta (RF-010). Las cuentas abiertas
        conservan la versión con que se pidieron. Mismo precio: no crea versión.
        """
        actor.exigir("publicar_producto", empresa_id, sucursal_id)
        if isinstance(precio_clp, bool) or not isinstance(precio_clp, int) or precio_clp <= 0:
            raise TransicionInvalida("el precio debe ser un entero en pesos mayor que cero")

        def operacion():
            self.c.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, producto_id))
            actual = self.c.execute(
                "SELECT c.version, v.precio_clp, v.estacion FROM carta_sucursal c "
                "JOIN producto_versiones v ON v.empresa_id = c.empresa_id AND v.producto_id = c.producto_id AND v.version = c.version "
                "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND c.producto_id = %s FOR UPDATE OF c",
                (empresa_id, sucursal_id, producto_id),
            ).fetchone()
            if actual is None:
                raise NoEncontrado("recurso no encontrado")
            version_actual, precio_actual, estacion = actual
            if precio_actual == precio_clp:
                return {"producto_id": producto_id, "version": version_actual, "precio_clp": precio_clp, "cambio": False}
            version = self.c.execute(
                "SELECT max(version) + 1 FROM producto_versiones WHERE empresa_id = %s AND producto_id = %s",
                (empresa_id, producto_id),
            ).fetchone()[0]
            self.c.execute(
                "INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
                "VALUES (%s, %s, %s, %s, %s, %s)", (empresa_id, producto_id, version, precio_clp, estacion, actor.usuario_id),
            )
            self.c.execute(
                "INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) "
                "SELECT empresa_id, producto_id, %s, insumo_id, cantidad FROM receta_lineas "
                "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                (version, empresa_id, producto_id, version_actual),
            )
            self.c.execute(
                "UPDATE carta_sucursal SET version = %s WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = %s",
                (version, empresa_id, sucursal_id, producto_id),
            )
            self._auditar(actor, empresa_id, sucursal_id, "cambiar_precio", "producto", producto_id, motivo=motivo,
                          datos={"version": version, "precio_anterior_clp": precio_actual, "precio_clp": precio_clp})
            return {"producto_id": producto_id, "version": version, "precio_clp": precio_clp, "cambio": True}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "cambiar_precio",
                                  {"sucursal": sucursal_id, "producto": producto_id, "precio": precio_clp, "motivo": motivo}, operacion)

    def estado_carta_publica(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        """Última revisión pública y qué productos de la carta operativa difieren de ella (precio o altas/bajas)."""
        actor.exigir("ver", empresa_id, sucursal_id)
        if self.c.execute("SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")
        rev = self.c.execute(
            "SELECT revision, publicada_por, publicada_en, motivo FROM catalogo_revisiones "
            "WHERE empresa_id = %s AND sucursal_id = %s ORDER BY revision DESC LIMIT 1", (empresa_id, sucursal_id),
        ).fetchone()
        publicados = {}
        if rev:
            publicados = {p: (v, pr) for p, v, pr in self.c.execute(
                "SELECT i.producto_id, i.version, v.precio_clp FROM catalogo_revision_items i "
                "JOIN producto_versiones v ON v.empresa_id = i.empresa_id AND v.producto_id = i.producto_id AND v.version = i.version "
                "WHERE i.empresa_id = %s AND i.sucursal_id = %s AND i.revision = %s", (empresa_id, sucursal_id, rev[0]))}
        productos = []
        for f in self.carta(actor, empresa_id, sucursal_id):
            pub = publicados.pop(f["producto_id"], None)
            productos.append({**f, "precio_publicado_clp": pub[1] if pub else None, "pendiente": pub is None or pub[0] != f["version"]})
        return {
            "sucursal_id": sucursal_id,
            "revision": ({"numero": rev[0], "publicada_por": rev[1], "publicada_en": rev[2].isoformat(), "motivo": rev[3]} if rev else None),
            "productos": productos,
            "retirados": len(publicados),  # en la revisión pública pero ya no en la carta operativa
            "pendientes": sum(p["pendiente"] for p in productos) + len(publicados),
        }

    def estado_qr_mesas(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        """Estado del canal QR de cada mesa. Nunca devuelve token ni PIN: solo se ven al emitir."""
        actor.exigir("ver", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT m.id, m.nombre, q.epoca, q.activo, q.bloqueada_hasta > clock_timestamp(), q.actualizado_en FROM mesas m "
            "LEFT JOIN mesas_qr q ON q.empresa_id = m.empresa_id AND q.sucursal_id = m.sucursal_id AND q.mesa_id = m.id "
            f"WHERE m.empresa_id = %s AND m.sucursal_id = %s ORDER BY {ORDEN_NATURAL_MESAS_SQL}",
            (empresa_id, sucursal_id),
        ).fetchall()
        return [{"mesa_id": i, "nombre": nom, "emitido": ep is not None, "epoca": ep, "canal": None if ep is None else ("abierto" if act else "cerrado"),
                 "bloqueada": bool(blo), "actualizado_en": en.isoformat() if en else None} for i, nom, ep, act, blo, en in filas]

    def publicar_catalogo_publico(self, actor: Actor, empresa_id: str, sucursal_id: str, motivo: str = "",
                                  *, clave: str | None = None) -> dict:
        """Congela la carta operativa vigente de la sucursal como una revisión pública inmutable (RF-010, CP-01.03).

        Si la carta no cambió desde la última revisión devuelve esa misma revisión (sin duplicar).
        """
        actor.exigir("publicar_catalogo_publico", empresa_id, sucursal_id)
        if self.c.execute("SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)).fetchone() is None:
            raise NoEncontrado("recurso no encontrado")

        def operacion():
            self.c.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, "catalogo:" + sucursal_id))
            vigente = self.c.execute(
                "SELECT producto_id, version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s ORDER BY producto_id",
                (empresa_id, sucursal_id),
            ).fetchall()
            if not vigente:
                raise TransicionInvalida("la carta de la sucursal no tiene productos que publicar")
            ultima = self.c.execute(
                "SELECT COALESCE(max(revision), 0) FROM catalogo_revisiones WHERE empresa_id = %s AND sucursal_id = %s",
                (empresa_id, sucursal_id),
            ).fetchone()[0]
            if ultima:
                previa = self.c.execute(
                    "SELECT producto_id, version FROM catalogo_revision_items WHERE empresa_id = %s AND sucursal_id = %s "
                    "AND revision = %s ORDER BY producto_id", (empresa_id, sucursal_id, ultima),
                ).fetchall()
                prev_vars = self.c.execute(
                    "SELECT producto_id, variante_id, name, precio_clp, orden FROM catalogo_revision_variantes "
                    "WHERE empresa_id = %s AND sucursal_id = %s AND revision = %s "
                    "ORDER BY producto_id, orden, variante_id",
                    (empresa_id, sucursal_id, ultima),
                ).fetchall()
                vig_vars = self.c.execute(
                    "SELECT v.producto_id, v.id, v.name, v.precio_clp, v.orden FROM producto_variantes v "
                    "JOIN carta_sucursal c ON c.empresa_id = v.empresa_id AND c.producto_id = v.producto_id "
                    "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND v.activo "
                    "ORDER BY v.producto_id, v.orden, v.id",
                    (empresa_id, sucursal_id),
                ).fetchall()
                if ([tuple(f) for f in previa] == [tuple(f) for f in vigente]
                        and [tuple(f) for f in prev_vars] == [tuple(f) for f in vig_vars]):
                    return {"sucursal_id": sucursal_id, "revision": ultima, "cambio": False}
            revision = ultima + 1
            self.c.execute(
                "INSERT INTO catalogo_revisiones (empresa_id, sucursal_id, revision, publicada_por, motivo) "
                "VALUES (%s, %s, %s, %s, %s)", (empresa_id, sucursal_id, revision, actor.usuario_id, motivo),
            )
            for producto_id, version in vigente:
                self.c.execute(
                    "INSERT INTO catalogo_revision_items (empresa_id, sucursal_id, revision, producto_id, version) "
                    "VALUES (%s, %s, %s, %s, %s)", (empresa_id, sucursal_id, revision, producto_id, version),
                )
                for variante_id, name, precio_clp, orden in self.c.execute(
                    "SELECT id, name, precio_clp, orden FROM producto_variantes "
                    "WHERE empresa_id = %s AND producto_id = %s AND activo ORDER BY orden, id",
                    (empresa_id, producto_id),
                ):
                    self.c.execute(
                        "INSERT INTO catalogo_revision_variantes "
                        "(empresa_id, sucursal_id, revision, producto_id, variante_id, name, precio_clp, orden) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (empresa_id, sucursal_id, revision, producto_id, variante_id, name, precio_clp, orden),
                    )
            self._auditar(actor, empresa_id, sucursal_id, "publicar_catalogo_publico", "catalogo", f"{sucursal_id}:{revision}",
                          motivo=motivo, datos={"revision": revision, "productos": len(vigente)})
            self._evento(empresa_id, "CatalogoPublicado", f"{sucursal_id}:{revision}", sucursal_id,
                         {"sucursal_id": sucursal_id, "revision": revision})
            return {"sucursal_id": sucursal_id, "revision": revision, "cambio": True}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "publicar_catalogo_publico",
                                  {"sucursal": sucursal_id, "motivo": motivo}, operacion)

    # ------------------------------------------------------------------ cuentas y líneas
    def abrir_cuenta(self, actor: Actor, empresa_id: str, sucursal_id: str, modalidad: str, *, mesa_id=None,
                     responsable=None, cliente_id=None, clave: str | None = None) -> dict:
        accion = {"ordinaria": "abrir_cuenta", "virtual": "abrir_cuenta_virtual", "credito": "abrir_cuenta_credito"}.get(modalidad)
        if accion is None:
            raise TransicionInvalida(f"modalidad desconocida: {modalidad}")
        actor.exigir(accion, empresa_id, sucursal_id)

        def operacion():
            if modalidad == "credito":
                cliente = self.c.execute(
                    "SELECT tipo, credito_autorizado FROM clientes_credito WHERE empresa_id = %s AND id = %s",
                    (empresa_id, cliente_id),
                ).fetchone()
                if cliente is None or cliente[0] != "empresa" or not cliente[1]:
                    raise Denegado("crédito solo para empresas autorizadas")
            zona_snapshot, asientos_snapshot = None, None
            canal_servicio = "mostrador"
            if mesa_id:
                self.c.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                    (empresa_id, f"mesa:{sucursal_id}:{mesa_id}"),
                )
                if self.c.execute(
                    "SELECT 1 FROM mesas WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, sucursal_id, mesa_id),
                ).fetchone() is None:
                    raise NoEncontrado("recurso no encontrado")
                if self.c.execute(
                    "SELECT 1 FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND estado = 'abierta'",
                    (empresa_id, sucursal_id, mesa_id),
                ).fetchone():
                    raise TransicionInvalida("la mesa ya tiene una cuenta abierta")
                from .salon_vivo import snapshots_mesa
                zona_snapshot, asientos_snapshot = snapshots_mesa(self.c, empresa_id, sucursal_id, mesa_id)
                canal_servicio = "mesa"
            cuenta_id = _id("CTA")
            self.c.execute(
                "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, mesa_id, responsable, cliente_id, abierta_por, "
                "canal_servicio, zona_snapshot, asientos_snapshot) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, sucursal_id, cuenta_id, modalidad, mesa_id, responsable, cliente_id, actor.usuario_id,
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
                    (empresa_id, sucursal_id, mesa_id, cuenta_id, actor.usuario_id),
                )
            self._auditar(actor, empresa_id, sucursal_id, "abrir_cuenta", "cuenta", cuenta_id, datos={"modalidad": modalidad})
            return {"cuenta_id": cuenta_id, "version": 0}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "abrir_cuenta",
                                  {"sucursal": sucursal_id, "modalidad": modalidad, "mesa": mesa_id,
                                   "responsable": responsable, "cliente": cliente_id}, operacion)

    def agregar_lineas(self, actor: Actor, empresa_id: str, cuenta_id: str, items: list[dict], *,
                       version_esperada: int | None = None, clave: str | None = None) -> dict:
        """Congela precio y versión de receta por línea y crea una unidad de consumo por cantidad."""
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "agregar_lineas")

            def operacion():
                if cuenta["estado"] != "abierta":
                    raise TransicionInvalida("la cuenta no está abierta")
                if version_esperada is not None and version_esperada != cuenta["version"]:
                    raise ConflictoVersion(f"versión {cuenta['version']} != {version_esperada}")
                total, unidades = 0, []
                for item in items:
                    cantidad = int(item["cantidad"])
                    if cantidad <= 0:
                        raise TransicionInvalida("cantidad inválida")
                    fila = self.c.execute(
                        "SELECT c.version, v.precio_clp, v.estacion, p.nombre FROM carta_sucursal c "
                        "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
                        "JOIN producto_versiones v ON v.empresa_id = c.empresa_id AND v.producto_id = c.producto_id AND v.version = c.version "
                        "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND c.producto_id = %s AND c.disponible AND p.activo",
                        (empresa_id, cuenta["sucursal_id"], item["producto_id"]),
                    ).fetchone()
                    if fila is None:
                        raise TransicionInvalida(f"producto no disponible: {item['producto_id']}")
                    version, precio, estacion, nombre_producto = fila
                    variantes = self.c.execute(
                        "SELECT id, name, precio_clp FROM producto_variantes WHERE empresa_id = %s AND producto_id = %s AND activo ORDER BY orden, id",
                        (empresa_id, item["producto_id"])).fetchall()
                    variante_id = item.get("variante_id") or None
                    if variante_id is not None:
                        elegida = next((v for v in variantes if v[0] == variante_id), None)
                        if elegida is None:
                            raise TransicionInvalida(f"variante no disponible: {variante_id}")
                        precio = elegida[2]          # el precio es el del tamaño elegido, congelado en la línea
                    elif variantes:
                        raise TransicionInvalida(f"elige el tamaño de {nombre_producto}: " + ", ".join(f"{v[1]} (${v[2]})" for v in variantes))
                    pedidos = item.get("modificadores") or []
                    if not isinstance(pedidos, list) or any(not isinstance(m, str) for m in pedidos):
                        raise TransicionInvalida("modificadores debe ser una lista de identificadores")
                    pedidos = list(dict.fromkeys(pedidos))
                    extras = []
                    if pedidos:
                        extras = self.c.execute(
                            "SELECT m.id, m.nombre, m.precio_extra_clp, (SELECT max(r.rev) FROM modificador_receta_lineas r "
                            "WHERE r.empresa_id = m.empresa_id AND r.modificador_id = m.id) FROM modificadores m "
                            "JOIN producto_modificadores pm ON pm.empresa_id = m.empresa_id AND pm.modificador_id = m.id AND pm.producto_id = %s "
                            "WHERE m.empresa_id = %s AND m.activo AND m.id = ANY(%s) ORDER BY m.id",
                            (item["producto_id"], empresa_id, pedidos)).fetchall()
                        if len(extras) != len(pedidos):
                            raise TransicionInvalida(f"extra no disponible para {nombre_producto}: " + ", ".join(sorted(set(pedidos) - {e[0] for e in extras})))
                        precio += sum(e[2] for e in extras)       # el precio de la línea ya incluye los extras
                    linea_id = _id("LIN")
                    self.c.execute(
                        "INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, "
                        "precio_unitario_clp, cantidad, observacion, creado_por, variante_id) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (empresa_id, linea_id, cuenta["sucursal_id"], cuenta_id, item["producto_id"], version, precio,
                         cantidad, item.get("observacion", ""), actor.usuario_id, variante_id),
                    )
                    for mid, mnombre, mprecio, mrev in extras:
                        self.c.execute(
                            "INSERT INTO lineas_cuenta_modificadores (empresa_id, linea_id, modificador_id, nombre, precio_extra_clp, rev) "
                            "VALUES (%s, %s, %s, %s, %s, %s)", (empresa_id, linea_id, mid, mnombre, mprecio, mrev))
                    for _ in range(cantidad):
                        unidad_id = _id("UC")
                        self.c.execute(
                            "INSERT INTO unidades_consumo (empresa_id, sucursal_id, id, cuenta_id, linea_id, estacion, reemplaza_a) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                            (empresa_id, cuenta["sucursal_id"], unidad_id, cuenta_id, linea_id, estacion, item.get("reemplaza_a")),
                        )
                        unidades.append(unidad_id)
                    total += precio * cantidad
                self._tocar_cuenta(empresa_id, cuenta_id, total_delta=total)
                self._auditar(actor, empresa_id, cuenta["sucursal_id"], "agregar_lineas", "cuenta", cuenta_id,
                              datos={"items": items, "total_agregado": total})
                return {"cuenta_id": cuenta_id, "unidades": unidades, "version": cuenta["version"] + 1}

            return self._ejecutar(actor, empresa_id, clave, "agregar_lineas", {"cuenta": cuenta_id, "items": items}, operacion)

    # ------------------------------------------------------------------ comandas (RF-011)
    def enviar_comanda(self, actor: Actor, empresa_id: str, cuenta_id: str, *, clave: str | None = None) -> dict:
        """Envía las unidades registradas a su estación. Una comanda por estación y envío."""
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "enviar_comanda")

            def operacion():
                # Pedido web (#221): no entra a cocina mientras el pago no esté confirmado.
                web = self.c.execute(
                    "SELECT pago_confirmado FROM pedidos_web_contacto WHERE empresa_id = %s AND cuenta_id = %s",
                    (empresa_id, cuenta_id),
                ).fetchone()
                if web is not None and not web[0]:
                    raise TransicionInvalida("Pago pendiente de confirmación")
                filas = self.c.execute(
                    "SELECT id, estacion FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s AND estado = 'registrada' "
                    "ORDER BY estacion, id",
                    (empresa_id, cuenta_id),
                ).fetchall()
                if not filas:
                    raise TransicionInvalida("no hay unidades por enviar")
                por_estacion: dict[str, list[str]] = {}
                for unidad_id, estacion in filas:
                    por_estacion.setdefault(estacion, []).append(unidad_id)
                comandas = {}
                for estacion, unidades in por_estacion.items():
                    comanda_id = _id("COM")
                    self.c.execute(
                        "INSERT INTO comandas (empresa_id, id, sucursal_id, cuenta_id, estacion, creado_por) VALUES (%s, %s, %s, %s, %s, %s)",
                        (empresa_id, comanda_id, cuenta["sucursal_id"], cuenta_id, estacion, actor.usuario_id),
                    )
                    for unidad_id in unidades:
                        self.c.execute(
                            "UPDATE unidades_consumo SET estado = 'enviada', actualizado_en = now() WHERE empresa_id = %s AND id = %s",
                            (empresa_id, unidad_id),
                        )
                        self.c.execute(
                            "INSERT INTO comanda_eventos (empresa_id, comanda_id, revision, unidad_id, evento, actor) "
                            "VALUES (%s, %s, 1, %s, 'enviada', %s)",
                            (empresa_id, comanda_id, unidad_id, actor.usuario_id),
                        )
                    self._evento(empresa_id, "ComandaEnviada", comanda_id, cuenta_id,
                                 {"comanda_id": comanda_id, "estacion": estacion, "unidades": unidades, "revision": 1})
                    comandas[estacion] = {"comanda_id": comanda_id, "unidades": unidades}
                self._tocar_cuenta(empresa_id, cuenta_id)
                self._auditar(actor, empresa_id, cuenta["sucursal_id"], "enviar_comanda", "cuenta", cuenta_id, datos=comandas)
                return {"cuenta_id": cuenta_id, "comandas": comandas}

            return self._ejecutar(actor, empresa_id, clave, "enviar_comanda", {"cuenta": cuenta_id}, operacion)

    def _comanda_de(self, empresa_id, unidad_id):
        return self.c.execute(
            "SELECT e.comanda_id, c.revision FROM comanda_eventos e JOIN comandas c ON c.empresa_id = e.empresa_id AND c.id = e.comanda_id "
            "WHERE e.empresa_id = %s AND e.unidad_id = %s AND e.evento = 'enviada' ORDER BY e.id DESC LIMIT 1",
            (empresa_id, unidad_id),
        ).fetchone()

    def cancelar_unidad(self, actor: Actor, empresa_id: str, unidad_id: str, motivo: str, *, revision_esperada: int | None = None,
                        clave: str | None = None) -> dict:
        """Cancela una unidad no preparada. Si ya estaba en la estación, publica una revisión de la comanda (CP-01.02)."""
        with self.c.transaction():
            unidad, cuenta = self._unidad_y_cuenta(actor, empresa_id, unidad_id, "cancelar_unidad")

            def operacion():
                if unidad["estado"] not in ("registrada", "enviada") or cuenta["estado"] != "abierta":
                    raise TransicionInvalida("solo se cancela una unidad no preparada de una cuenta abierta")
                resultado = {"unidad_id": unidad_id, "revision": None}
                if unidad["estado"] == "enviada":
                    comanda_id, revision = self._comanda_de(empresa_id, unidad_id)
                    if revision_esperada is not None and revision_esperada != revision:
                        raise ConflictoVersion(f"revisión {revision} != {revision_esperada}")
                    nueva = revision + 1
                    self.c.execute("UPDATE comandas SET revision = %s WHERE empresa_id = %s AND id = %s", (nueva, empresa_id, comanda_id))
                    self.c.execute(
                        "INSERT INTO comanda_eventos (empresa_id, comanda_id, revision, unidad_id, evento, actor, motivo) "
                        "VALUES (%s, %s, %s, %s, 'cancelada', %s, %s)",
                        (empresa_id, comanda_id, nueva, unidad_id, actor.usuario_id, motivo),
                    )
                    self._evento(empresa_id, "ComandaRevisada", f"{comanda_id}:{nueva}", cuenta["id"],
                                 {"comanda_id": comanda_id, "revision": nueva, "unidad_cancelada": unidad_id})
                    resultado["revision"] = nueva
                self._descontar_precio(empresa_id, cuenta, unidad["linea_id"])
                self.c.execute("UPDATE unidades_consumo SET estado = 'cancelada', actualizado_en = now() WHERE empresa_id = %s AND id = %s",
                               (empresa_id, unidad_id))
                self._auditar(actor, empresa_id, unidad["sucursal_id"], "cancelar_unidad", "unidad", unidad_id, motivo)
                return resultado

            return self._ejecutar(actor, empresa_id, clave, "cancelar_unidad", {"unidad": unidad_id, "motivo": motivo}, operacion)

    def anular_cuenta(self, actor: Actor, empresa_id: str, cuenta_id: str, motivo: str, *, clave: str | None = None) -> dict:
        """Anula una cuenta abierta SIN consumo ni cobros (total 0): libera la mesa y queda auditada con su motivo.

        Una cuenta a la que se le canceló todo quedaba abierta en 0 y bloqueaba la mesa para siempre. No sirve para cuentas con consumo
        (eso se cancela unidad por unidad), con cobros (eso es una reversa) ni para dar cortesías: no mueve dinero ni stock."""
        motivo_limpio = (motivo or "").strip() if isinstance(motivo, str) else ""
        if len(motivo_limpio) < 5:
            raise TransicionInvalida("anular una cuenta exige un motivo (mínimo 5 caracteres)")
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "cancelar_unidad")

            def operacion():
                if cuenta["estado"] != "abierta":
                    raise TransicionInvalida("solo se anula una cuenta abierta")
                if cuenta["total_clp"] != 0 or cuenta["pagado_clp"] != 0:
                    raise TransicionInvalida("la cuenta tiene consumo o cobros: cancela sus unidades o revierte el pago antes de anularla")
                pendiente = self.c.execute(
                    "SELECT 1 FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s AND estado NOT IN ('cancelada', 'baja') LIMIT 1",
                    (empresa_id, cuenta_id)).fetchone()
                pagos = self.c.execute("SELECT 1 FROM pagos WHERE empresa_id = %s AND cuenta_id = %s AND estado = 'pendiente' LIMIT 1",
                                       (empresa_id, cuenta_id)).fetchone()
                if pendiente or pagos:
                    raise TransicionInvalida("la cuenta aún tiene consumo o un pago pendiente: no se puede anular")
                self._tocar_cuenta(empresa_id, cuenta_id, estado="anulada")
                self._auditar(actor, empresa_id, cuenta["sucursal_id"], "anular_cuenta", "cuenta", cuenta_id, motivo_limpio)
                self._evento(empresa_id, "CuentaAnulada", cuenta_id, cuenta_id, {"cuenta_id": cuenta_id, "mesa_id": cuenta["mesa_id"]})
                return {"cuenta_id": cuenta_id, "estado": "anulada"}

            return self._ejecutar(actor, empresa_id, clave, "anular_cuenta", {"cuenta": cuenta_id, "motivo": motivo_limpio}, operacion)

    def marcar_preparada(self, actor: Actor, empresa_id: str, unidad_id: str) -> dict:
        with self.c.transaction():
            unidad, cuenta = self._unidad_y_cuenta(actor, empresa_id, unidad_id, "marcar_preparada")
            if unidad["estado"] == "preparada":
                return {"unidad_id": unidad_id, "estado": "preparada"}
            if unidad["estado"] != "enviada":
                raise TransicionInvalida("solo se prepara una unidad enviada")
            comanda_id, revision = self._comanda_de(empresa_id, unidad_id)
            self.c.execute("UPDATE unidades_consumo SET estado = 'preparada', actualizado_en = now() WHERE empresa_id = %s AND id = %s",
                           (empresa_id, unidad_id))
            self.c.execute(
                "INSERT INTO comanda_eventos (empresa_id, comanda_id, revision, unidad_id, evento, actor) VALUES (%s, %s, %s, %s, 'preparada', %s)",
                (empresa_id, comanda_id, revision, unidad_id, actor.usuario_id),
            )
            from .aviso_pedido import registrar_aviso_listo
            aviso = registrar_aviso_listo(self.c, empresa_id, cuenta["id"])
            out = {"unidad_id": unidad_id, "estado": "preparada"}
            if aviso:
                out["aviso"] = {"id": aviso["id"], "estado": aviso["estado"], "wa_me": aviso.get("wa_me")}
            return out

    def confirmar_entrega(self, actor: Actor, empresa_id: str, unidad_id: str, *, clave: str | None = None) -> dict:
        """Registra la entrega. Solo en cuenta virtual dispara la salida definitiva (RF-013, RF-020)."""
        with self.c.transaction():
            unidad, cuenta = self._unidad_y_cuenta(actor, empresa_id, unidad_id, "confirmar_entrega")

            def operacion():
                if unidad["estado"] == "entregada":
                    return {"unidad_id": unidad_id, "salida": False, "repetida": True}
                if unidad["estado"] not in ("enviada", "preparada"):
                    raise TransicionInvalida("solo se entrega una unidad enviada o preparada")
                comanda_id, revision = self._comanda_de(empresa_id, unidad_id)
                self.c.execute("UPDATE unidades_consumo SET estado = 'entregada', actualizado_en = now() WHERE empresa_id = %s AND id = %s",
                               (empresa_id, unidad_id))
                self.c.execute(
                    "INSERT INTO comanda_eventos (empresa_id, comanda_id, revision, unidad_id, evento, actor) "
                    "VALUES (%s, %s, %s, %s, 'entregada', %s)",
                    (empresa_id, comanda_id, revision, unidad_id, actor.usuario_id),
                )
                salida = False
                if cuenta["modalidad"] == "virtual":
                    salida = self._registrar_salida(actor, empresa_id, unidad["sucursal_id"], unidad_id, "entrega_virtual", comanda_id)
                    self._evento(empresa_id, "EntregaConfirmada", unidad_id, cuenta["id"], {"unidad_id": unidad_id, "salida": salida})
                self._auditar(actor, empresa_id, unidad["sucursal_id"], "confirmar_entrega", "unidad", unidad_id, datos={"salida": salida})
                return {"unidad_id": unidad_id, "salida": salida, "repetida": False}

            return self._ejecutar(actor, empresa_id, clave, "confirmar_entrega", {"unidad": unidad_id}, operacion)

    # ------------------------------------------------------------------ pagos y liquidación (RF-012)
    def registrar_pago(self, actor: Actor, empresa_id: str, cuenta_id: str, medio: str, monto_clp: int, referencia_externa: str,
                       estado: str = "confirmado", *, clave: str | None = None) -> dict:
        """Registra un pago. Solo un pago confirmado se aplica al saldo; pendiente o rechazado no lo cambian.

        La referencia externa es única por medio: repetir el aviso confirmado no aplica dos veces (CP-02.02, CP-06.01).
        """
        if medio not in MEDIOS or estado not in ("pendiente", "confirmado", "rechazado") or monto_clp <= 0:
            raise TransicionInvalida("pago inválido")
        referencia_externa = (referencia_externa or "").strip()
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "registrar_pago")
            if cuenta["modalidad"] == "credito" and self.c.execute(
                    "SELECT 1 FROM guias WHERE empresa_id = %s AND cuenta_id = %s LIMIT 1", (empresa_id, cuenta_id)).fetchone():
                # Con guía emitida la cuenta se factura al cliente (factura mensual): cobrarla además en caja era un doble cobro.
                raise TransicionInvalida("una cuenta de crédito con guía no se cobra en caja: se factura al cliente")

            def operacion():
                # Sin referencia (un pago en efectivo no la trae) el pago NO se puede confundir con otro: antes dos pagos iguales sin
                # referencia se tomaban por repetición y el segundo se descartaba en silencio. La repetición de una petición la cubre la
                # Idempotency-Key; aquí solo hay repetición cuando la pasarela o el POS entrega una referencia propia.
                previo = self.c.execute(
                    "SELECT id, cuenta_id, estado, monto_clp FROM pagos WHERE empresa_id = %s AND medio = %s AND referencia_externa = %s",
                    (empresa_id, medio, referencia_externa),
                ).fetchone() if referencia_externa else None
                if previo is not None:
                    if previo[1] != cuenta_id or previo[3] != monto_clp:
                        raise TransicionInvalida("la referencia externa ya pertenece a otro pago")
                    if previo[2] != "pendiente" or estado == "pendiente":
                        return self._estado_pago(empresa_id, previo[0], repetido=True)
                    return self._resolver_pago(actor, empresa_id, cuenta, previo[0], estado)
                pago_id = _id("PAG")
                ref = referencia_externa or f"sin-ref-{pago_id}"   # única por pago: la base exige referencia única por medio
                self.c.execute(
                    "INSERT INTO pagos (empresa_id, id, sucursal_id, cuenta_id, medio, monto_clp, estado, referencia_externa, registrado_por) "
                    "VALUES (%s, %s, %s, %s, %s, %s, 'pendiente', %s, %s)",
                    (empresa_id, pago_id, cuenta["sucursal_id"], cuenta_id, medio, monto_clp, ref, actor.usuario_id),
                )
                if estado == "pendiente":
                    self._auditar(actor, empresa_id, cuenta["sucursal_id"], "pago_pendiente", "pago", pago_id)
                    return self._estado_pago(empresa_id, pago_id)
                return self._resolver_pago(actor, empresa_id, cuenta, pago_id, estado)

            return self._ejecutar(actor, empresa_id, clave, "registrar_pago",
                                  {"cuenta": cuenta_id, "medio": medio, "monto": monto_clp, "ref": referencia_externa, "estado": estado},
                                  operacion)

    def _resolver_pago(self, actor: Actor, empresa_id, cuenta, pago_id, estado) -> dict:
        if estado == "rechazado":
            self.c.execute("UPDATE pagos SET estado = 'rechazado' WHERE empresa_id = %s AND id = %s", (empresa_id, pago_id))
            self._auditar(actor, empresa_id, cuenta["sucursal_id"], "pago_rechazado", "pago", pago_id)
            return self._estado_pago(empresa_id, pago_id)
        if cuenta["estado"] != "abierta":
            raise TransicionInvalida("la cuenta no admite pagos")
        medio, monto = self.c.execute("SELECT medio, monto_clp FROM pagos WHERE empresa_id = %s AND id = %s",
                                      (empresa_id, pago_id)).fetchone()
        saldo = cuenta["total_clp"] - cuenta["pagado_clp"]
        if saldo <= 0:
            raise TransicionInvalida("la cuenta no tiene saldo")
        if monto > saldo and medio != "efectivo":
            raise TransicionInvalida("el pago excede el saldo")
        aplicado, cambio = min(monto, saldo), max(0, monto - saldo)
        self.c.execute(
            "UPDATE pagos SET estado = 'confirmado', aplicado_clp = %s, cambio_clp = %s, confirmado_en = now() "
            "WHERE empresa_id = %s AND id = %s",
            (aplicado, cambio, empresa_id, pago_id),
        )
        liquida = aplicado == saldo
        self._tocar_cuenta(empresa_id, cuenta["id"], pagado_delta=aplicado, estado="liquidada" if liquida else None)
        # Incremento 3 (RF-040): lo aplicado entra a la caja del turno abierto en la sucursal, o queda sin turno.
        asientos_caja.asentar_cobro(self.c, empresa_id, cuenta["sucursal_id"], pago_id, medio, aplicado, actor.usuario_id)
        salidas = 0
        if liquida and cuenta["modalidad"] == "ordinaria":
            unidades = self.c.execute(
                "SELECT id FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s AND estado NOT IN ('cancelada', 'baja') ORDER BY id",
                (empresa_id, cuenta["id"]),
            ).fetchall()
            for (unidad_id,) in unidades:
                salidas += self._registrar_salida(actor, empresa_id, cuenta["sucursal_id"], unidad_id, "venta", pago_id)
            self._evento(empresa_id, "VentaLiquidada", cuenta["id"], cuenta["id"],
                         {"cuenta_id": cuenta["id"], "total_clp": cuenta["total_clp"], "pago_final": pago_id})
            # Salón (#223): al liquidar una mesa ordinaria queda «por limpiar».
            if cuenta.get("mesa_id"):
                self.c.execute(
                    "UPDATE mesas SET por_limpiar = true WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
                    (empresa_id, cuenta["sucursal_id"], cuenta["mesa_id"]),
                )
                self.c.execute(
                    "INSERT INTO mesa_sesion_eventos "
                    "(empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, valor_previo, actor) "
                    "VALUES (%s, %s, %s, %s, 'cierre', 'por_limpiar', 'servida', %s)",
                    (empresa_id, cuenta["sucursal_id"], cuenta["mesa_id"], cuenta["id"], actor.usuario_id),
                )
        self._auditar(actor, empresa_id, cuenta["sucursal_id"], "pago_confirmado", "pago", pago_id,
                      datos={"aplicado": aplicado, "cambio": cambio, "liquida": liquida, "salidas": salidas})
        # Pedido web (#221): con el saldo cubierto se libera cocina y el QR de retiro.
        nuevo_pagado = cuenta["pagado_clp"] + aplicado
        if nuevo_pagado >= cuenta["total_clp"]:
            self._liberar_pedido_web_si_aplica(empresa_id, cuenta["id"])
        resultado = self._estado_pago(empresa_id, pago_id)
        resultado.update(liquidada=liquida, salidas=salidas)
        # Club Fadwa: acumulación automática e idempotente al liquidar.
        if liquida and cuenta.get("socio_fidelizacion_id"):
            from .fidelizacion_ledger import FidelizacionLedger
            monto_puntos = int(cuenta["total_clp"])  # total vigente (ya neteado de canjes)
            fid = FidelizacionLedger(self.c).acumular_por_liquidacion(
                actor, empresa_id, cuenta["socio_fidelizacion_id"], monto_puntos, cuenta["id"],
            )
            if fid:
                resultado["fidelizacion"] = {
                    "puntos_ganados": int(fid.get("puntos") or 0),
                    "saldo_puntos": int(fid.get("saldo_puntos") or 0),
                    "nivel": fid.get("nivel"),
                    "repetido": bool(fid.get("repetido")),
                    "socio_id": cuenta["socio_fidelizacion_id"],
                }
        return resultado

    def _liberar_pedido_web_si_aplica(self, empresa_id: str, cuenta_id: str) -> None:
        if self.c.execute(
            "SELECT 1 FROM pedidos_web_contacto WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        ).fetchone() is None:
            return
        from ..public.pedidos import PedidosPublicos
        PedidosPublicos(self.c).liberar_tras_pago(empresa_id, cuenta_id)

    def _estado_pago(self, empresa_id, pago_id, repetido=False) -> dict:
        estado, aplicado, cambio, cuenta_id = self.c.execute(
            "SELECT estado, aplicado_clp, cambio_clp, cuenta_id FROM pagos WHERE empresa_id = %s AND id = %s", (empresa_id, pago_id)
        ).fetchone()
        total, pagado = self.c.execute("SELECT total_clp, pagado_clp FROM cuentas WHERE empresa_id = %s AND id = %s",
                                       (empresa_id, cuenta_id)).fetchone()
        return {"pago_id": pago_id, "estado": estado, "aplicado_clp": aplicado, "cambio_clp": cambio,
                "saldo_clp": total - pagado, "repetido": repetido}

    # ------------------------------------------------------------------ reversa de pago (RF-012, SDD-02)
    def revertir_pago(self, actor: Actor, empresa_id: str, pago_id: str, motivo: str, *, clave: str | None = None) -> dict:
        """Revierte un pago confirmado con autorización y motivo. El pago original no se modifica.

        Si la cuenta estaba liquidada vuelve a quedar abierta con saldo. Las salidas de inventario ya
        registradas se conservan (la mercadería se consumió) y un nuevo cobro no las duplica.
        """
        if not motivo or not motivo.strip():
            raise TransicionInvalida("la reversa exige motivo")
        with self.c.transaction():
            fila = self.c.execute("SELECT cuenta_id FROM pagos WHERE empresa_id = %s AND id = %s", (empresa_id, pago_id)).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            cuenta = self._cuenta(actor, empresa_id, fila[0], "revertir_pago")

            def operacion():
                estado, aplicado = self.c.execute(
                    "SELECT estado, aplicado_clp FROM pagos WHERE empresa_id = %s AND id = %s", (empresa_id, pago_id)
                ).fetchone()
                previa = self.c.execute("SELECT id FROM reversas_pago WHERE empresa_id = %s AND pago_id = %s",
                                        (empresa_id, pago_id)).fetchone()
                if previa is not None:
                    return {"reversa_id": previa[0], "repetida": True, **self._saldo(empresa_id, cuenta["id"])}
                if estado != "confirmado" or aplicado <= 0:
                    raise TransicionInvalida("solo se revierte un pago confirmado")
                reversa_id = _id("REV")
                self.c.execute(
                    "INSERT INTO reversas_pago (empresa_id, id, pago_id, monto_clp, motivo, actor) VALUES (%s, %s, %s, %s, %s, %s)",
                    (empresa_id, reversa_id, pago_id, aplicado, motivo.strip(), actor.usuario_id),
                )
                self._tocar_cuenta(empresa_id, cuenta["id"], pagado_delta=-aplicado,
                                   estado="abierta" if cuenta["estado"] == "liquidada" else None)
                asientos_caja.asentar_reversa(self.c, empresa_id, cuenta["sucursal_id"], pago_id, reversa_id, aplicado,
                                              motivo.strip(), actor.usuario_id)
                self._evento(empresa_id, "PagoRevertido", reversa_id, cuenta["id"],
                             {"pago_id": pago_id, "monto_clp": aplicado, "cuenta_id": cuenta["id"]})
                # Club Fadwa: solo si este pago cerró la cuenta (estaba liquidada).
                # Revierte acumulación (ref=cuenta) y canje en pesos (ref=cuenta:pesos).
                fidelizacion = None
                estaba_liquidada = cuenta["estado"] == "liquidada"
                if estaba_liquidada:
                    from .fidelizacion_ledger import FidelizacionLedger
                    ledger = FidelizacionLedger(self.c)
                    motivo_rev = motivo.strip()
                    rev_acum = ledger.revertir_por_referencia(
                        actor, empresa_id, cuenta["id"], motivo_rev,
                    )
                    rev_pesos = ledger.revertir_por_referencia(
                        actor, empresa_id, f"{cuenta['id']}:pesos", motivo_rev,
                    )
                    fidelizacion = {
                        "acumulacion": rev_acum,
                        "canje_pesos": rev_pesos,
                        "puntos": int(rev_acum.get("puntos") or 0) + int(rev_pesos.get("puntos") or 0),
                        "saldo_puntos": rev_pesos.get("saldo_puntos")
                        if rev_pesos.get("movimiento_id") or rev_pesos.get("revertidos")
                        else rev_acum.get("saldo_puntos"),
                    }
                    desc = int(cuenta.get("descuento_fidelizacion_clp") or 0)
                    if desc > 0:
                        self.c.execute(
                            "UPDATE cuentas SET total_clp = total_clp + %s, descuento_fidelizacion_clp = 0, "
                            "version = version + 1 WHERE empresa_id = %s AND id = %s",
                            (desc, empresa_id, cuenta["id"]),
                        )
                self._auditar(actor, empresa_id, cuenta["sucursal_id"], "revertir_pago", "pago", pago_id, motivo.strip(),
                              datos={"monto": aplicado, "reversa_id": reversa_id, "fidelizacion": fidelizacion})
                out = {"reversa_id": reversa_id, "repetida": False, **self._saldo(empresa_id, cuenta["id"])}
                if fidelizacion:
                    out["fidelizacion"] = fidelizacion
                return out

            return self._ejecutar(actor, empresa_id, clave, "revertir_pago", {"pago": pago_id, "motivo": motivo}, operacion)

    def _saldo(self, empresa_id, cuenta_id) -> dict:
        total, pagado, estado = self.c.execute(
            "SELECT total_clp, pagado_clp, estado FROM cuentas WHERE empresa_id = %s AND id = %s", (empresa_id, cuenta_id)
        ).fetchone()
        return {"saldo_clp": total - pagado, "estado_cuenta": estado}

    # ------------------------------------------------------------------ crédito empresarial (RF-014) · SIMULATED
    def registrar_guia_emitida(self, actor: Actor, empresa_id: str, cuenta_id: str, folio: str, unidades: list[str], *,
                               clave: str | None = None) -> dict:
        """Registra una guía SIMULADA y dispara una salida por consumo. Sin emisión real hasta VT-02."""
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "registrar_guia")

            def operacion():
                if cuenta["modalidad"] != "credito":
                    raise TransicionInvalida("la guía solo aplica a cuentas de crédito")
                existente = self.c.execute("SELECT id, cuenta_id FROM guias WHERE empresa_id = %s AND folio = %s",
                                           (empresa_id, folio)).fetchone()
                if existente is not None:
                    if existente[1] != cuenta_id:
                        raise TransicionInvalida("el folio pertenece a otra cuenta")
                    return {"guia_id": existente[0], "salidas": 0, "repetida": True}
                monto, guia_id, salidas = 0, _id("GUI"), 0
                validas = self.c.execute(
                    "SELECT u.id, l.precio_unitario_clp FROM unidades_consumo u JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id "
                    "AND l.id = u.linea_id WHERE u.empresa_id = %s AND u.cuenta_id = %s AND u.id = ANY(%s) "
                    "AND u.estado NOT IN ('cancelada', 'baja')",
                    (empresa_id, cuenta_id, unidades),
                ).fetchall()
                if len(validas) != len(set(unidades)) or not validas:
                    raise TransicionInvalida("unidades inválidas para la guía")
                monto = sum(p for _, p in validas)
                self.c.execute(
                    "INSERT INTO guias (empresa_id, id, sucursal_id, cuenta_id, cliente_id, folio, monto_clp, creado_por) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (empresa_id, guia_id, cuenta["sucursal_id"], cuenta_id, cuenta["cliente_id"], folio, monto, actor.usuario_id),
                )
                for unidad_id, _ in validas:
                    self.c.execute("INSERT INTO guia_unidades (empresa_id, guia_id, unidad_id) VALUES (%s, %s, %s)",
                                   (empresa_id, guia_id, unidad_id))
                    salidas += self._registrar_salida(actor, empresa_id, cuenta["sucursal_id"], unidad_id, "guia_emitida", guia_id)
                self._evento(empresa_id, "GuiaEmitida", guia_id, cuenta_id, {"guia_id": guia_id, "folio": folio, "monto_clp": monto,
                                                                             "simulada": True})
                self._auditar(actor, empresa_id, cuenta["sucursal_id"], "guia_emitida", "guia", guia_id,
                              datos={"folio": folio, "monto": monto, "simulada": True})
                return {"guia_id": guia_id, "salidas": salidas, "repetida": False}

            return self._ejecutar(actor, empresa_id, clave, "registrar_guia", {"cuenta": cuenta_id, "folio": folio, "unidades": sorted(unidades)},
                                  operacion)

    # ------------------------------------------------------------------ bajas (RF-015)
    def dar_de_baja_unidad(self, actor: Actor, empresa_id: str, unidad_id: str, motivo: str, *, clave: str | None = None) -> dict:
        """Baja de una unidad preparada. Sin salida previa genera merma; con salida previa solo registra el destino."""
        with self.c.transaction():
            unidad, cuenta = self._unidad_y_cuenta(actor, empresa_id, unidad_id, "dar_de_baja")

            def operacion():
                if unidad["estado"] in ("registrada", "cancelada", "baja"):
                    raise TransicionInvalida("una unidad no preparada se cancela, no se da de baja")
                ya_salio = self.c.execute(
                    "SELECT 1 FROM salidas_inventario WHERE empresa_id = %s AND unidad_id = %s", (empresa_id, unidad_id)
                ).fetchone() is not None
                merma = False
                if not ya_salio:
                    merma = self._registrar_salida(actor, empresa_id, unidad["sucursal_id"], unidad_id, "merma", motivo)
                if cuenta["estado"] == "abierta":
                    self._descontar_precio(empresa_id, cuenta, unidad["linea_id"])
                self.c.execute("UPDATE unidades_consumo SET estado = 'baja', actualizado_en = now() WHERE empresa_id = %s AND id = %s",
                               (empresa_id, unidad_id))
                self._evento(empresa_id, "BajaRegistrada", unidad_id, cuenta["id"], {"unidad_id": unidad_id, "merma": merma})
                self._auditar(actor, empresa_id, unidad["sucursal_id"], "dar_de_baja", "unidad", unidad_id, motivo,
                              datos={"merma": merma, "salida_previa": ya_salio})
                return {"unidad_id": unidad_id, "merma": merma, "salida_previa": ya_salio}

            return self._ejecutar(actor, empresa_id, clave, "dar_de_baja", {"unidad": unidad_id, "motivo": motivo}, operacion)

    # ------------------------------------------------------------------ inventario
    def inventario_inicial(self, actor: Actor, empresa_id: str, sucursal_id: str, cantidades: dict[str, Decimal | str],
                           *, ubicacion_id: str | None = None) -> None:
        actor.exigir("inventario_inicial", empresa_id, sucursal_id)
        with self.c.transaction():
            ubicacion_id = lotes.ubicacion_valida(self.c, empresa_id, sucursal_id, ubicacion_id)
            hoy = lotes.hoy()
            for insumo_id, cantidad in cantidades.items():
                costo = self.c.execute("SELECT costo_referencia_clp FROM insumos WHERE empresa_id = %s AND id = %s",
                                       (empresa_id, insumo_id)).fetchone()
                if costo is None:
                    raise NoEncontrado("recurso no encontrado")
                # El inventario inicial también es un lote (sin vencimiento conocido) para que el FEFO lo vea.
                lote_id, _ = lotes.crear_lote(self.c, empresa_id, sucursal_id, insumo_id, fecha_recepcion=hoy,
                                              lote_proveedor="inventario inicial", costo_unitario=costo[0])
                self.c.execute(
                    "INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, cantidad, causa, costo_unitario_clp, "
                    "lote_id, actor, ubicacion_id) VALUES (%s, %s, %s, %s, 'inventario_inicial', %s, %s, %s, %s)",
                    (empresa_id, sucursal_id, insumo_id, Decimal(str(cantidad)), costo[0], lote_id, actor.usuario_id, ubicacion_id),
                )
            self._auditar(actor, empresa_id, sucursal_id, "inventario_inicial", "sucursal", sucursal_id,
                          datos={k: str(v) for k, v in cantidades.items()})

    def saldo_insumo(self, actor: Actor, empresa_id: str, sucursal_id: str, insumo_id: str) -> Decimal:
        """Stock reconocido en kardex. No incluye compromisos (ver CR-0001)."""
        actor.exigir("ver", empresa_id, sucursal_id)
        return self.c.execute(
            "SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
            (empresa_id, sucursal_id, insumo_id),
        ).fetchone()[0]

    # ------------------------------------------------------------------ consultas para caja y cocina
    def carta(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        """Carta operativa del local: precio, estación de preparación y categoría comercial (para la caja)."""
        actor.exigir("ver", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT p.id, p.nombre, v.version, v.precio_clp, v.estacion, c.disponible, "
            "p.categoria_comercial_id, COALESCE(cat.title, ''), COALESCE(cat.position, 2147483647), COALESCE(p.orden, 0), "
            "COALESCE(cat.menu, 'carta'), COALESCE(p.descripcion, ''), COALESCE(p.nota, ''), COALESCE(p.activo, true) "
            "FROM carta_sucursal c "
            "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
            "JOIN producto_versiones v ON v.empresa_id = c.empresa_id AND v.producto_id = c.producto_id AND v.version = c.version "
            "LEFT JOIN carta_categorias cat ON cat.empresa_id = p.empresa_id AND cat.id = p.categoria_comercial_id "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s "
            "ORDER BY COALESCE(cat.position, 2147483647), COALESCE(p.orden, 0), p.nombre",
            (empresa_id, sucursal_id),
        ).fetchall()
        claves = ("producto_id", "nombre", "version", "precio_clp", "estacion", "disponible",
                  "categoria_id", "categoria", "categoria_orden", "orden",
                  "menu", "descripcion", "nota", "activo")
        variantes: dict[str, list[dict]] = {}
        for pid, vid, nombre, precio in self.c.execute(
            "SELECT v.producto_id, v.id, v.name, v.precio_clp FROM producto_variantes v "
            "JOIN carta_sucursal c ON c.empresa_id = v.empresa_id AND c.producto_id = v.producto_id AND c.sucursal_id = %s "
            "WHERE v.empresa_id = %s AND v.activo ORDER BY v.producto_id, v.orden, v.id", (sucursal_id, empresa_id)).fetchall():
            variantes.setdefault(pid, []).append({"variante_id": vid, "nombre": nombre, "precio_clp": precio})
        extras: dict[str, list[dict]] = {}
        for pid, mid, nombre, precio in self.c.execute(
            "SELECT pm.producto_id, m.id, m.nombre, m.precio_extra_clp FROM producto_modificadores pm "
            "JOIN modificadores m ON m.empresa_id = pm.empresa_id AND m.id = pm.modificador_id "
            "JOIN carta_sucursal c ON c.empresa_id = pm.empresa_id AND c.producto_id = pm.producto_id AND c.sucursal_id = %s "
            "WHERE pm.empresa_id = %s AND m.activo ORDER BY pm.producto_id, m.orden, m.nombre", (sucursal_id, empresa_id)).fetchall():
            extras.setdefault(pid, []).append({"modificador_id": mid, "nombre": nombre, "precio_extra_clp": precio})
        return [{**dict(zip(claves, f)), "variantes": variantes.get(f[0], []), "modificadores": extras.get(f[0], [])} for f in filas]

    def actualizar_ficha_producto(
        self, actor: Actor, empresa_id: str, sucursal_id: str, producto_id: str,
        *, descripcion: str | None = None, nota: str | None = None, clave: str | None = None,
    ) -> dict:
        """Actualiza descripción y/o nota comercial del producto (borrador; se publica con la carta)."""
        actor.exigir("publicar_producto", empresa_id, sucursal_id)

        def operacion():
            fila = self.c.execute(
                "SELECT descripcion, nota FROM productos_venta WHERE empresa_id = %s AND id = %s",
                (empresa_id, producto_id),
            ).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            nueva_desc = fila[0] if descripcion is None else str(descripcion)
            nueva_nota = fila[1] if nota is None else str(nota)
            if nueva_desc == fila[0] and nueva_nota == fila[1]:
                return {
                    "producto_id": producto_id, "descripcion": nueva_desc, "nota": nueva_nota, "cambio": False,
                }
            self.c.execute(
                "UPDATE productos_venta SET descripcion = %s, nota = %s WHERE empresa_id = %s AND id = %s",
                (nueva_desc, nueva_nota, empresa_id, producto_id),
            )
            self._auditar(
                actor, empresa_id, sucursal_id, "actualizar_ficha_producto", "producto", producto_id,
                motivo="ficha comercial", datos={"descripcion": nueva_desc, "nota": nueva_nota},
            )
            return {
                "producto_id": producto_id, "descripcion": nueva_desc, "nota": nueva_nota, "cambio": True,
            }

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "actualizar_ficha_producto",
                {"sucursal": sucursal_id, "producto": producto_id, "descripcion": descripcion, "nota": nota},
                operacion,
            )

    def mesas(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        """Mesas con su cuenta abierta, si tiene. Las cuentas abiertas quedan visibles al cierre (RF-012)."""
        actor.exigir("ver", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT m.id, m.nombre, m.cuenta_id, m.saldo_clp, m.version FROM ("
            "SELECT DISTINCT ON (m.id) m.id, m.nombre, c.id AS cuenta_id, c.total_clp - c.pagado_clp AS saldo_clp, c.version "
            "FROM mesas m "
            "LEFT JOIN cuentas c ON c.empresa_id = m.empresa_id AND c.sucursal_id = m.sucursal_id AND c.mesa_id = m.id "
            "AND c.estado = 'abierta' WHERE m.empresa_id = %s AND m.sucursal_id = %s AND m.activa "
            "ORDER BY m.id, c.abierta_en DESC NULLS LAST"
            f") m ORDER BY {ORDEN_NATURAL_MESAS_SQL}",
            (empresa_id, sucursal_id),
        ).fetchall()
        return [dict(zip(("mesa_id", "nombre", "cuenta_id", "saldo_clp", "version"), f)) for f in filas]

    def cuentas_abiertas(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        actor.exigir("ver", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT id, modalidad, mesa_id, responsable, cliente_id, total_clp, pagado_clp, abierta_en FROM cuentas "
            "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'abierta' ORDER BY abierta_en",
            (empresa_id, sucursal_id),
        ).fetchall()
        return [dict(zip(("cuenta_id", "modalidad", "mesa_id", "responsable", "cliente_id", "total_clp", "pagado_clp", "abierta_en"), f))
                for f in filas]

    def detalle_cuenta(self, actor: Actor, empresa_id: str, cuenta_id: str) -> dict:
        cuenta = self.ver_cuenta(actor, empresa_id, cuenta_id)
        unidades = self.c.execute(
            "SELECT u.id, p.nombre || COALESCE(' · ' || pv.name, '') || COALESCE((SELECT ' + ' || string_agg(lm.nombre, ' + ' ORDER BY lm.nombre) FROM lineas_cuenta_modificadores lm WHERE lm.empresa_id = l.empresa_id AND lm.linea_id = l.id), ''), l.precio_unitario_clp, l.observacion, u.estacion, u.estado, l.id FROM unidades_consumo u "
            "JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "LEFT JOIN producto_variantes pv ON pv.empresa_id = l.empresa_id AND pv.producto_id = l.producto_id AND pv.id = l.variante_id "
            "WHERE u.empresa_id = %s AND u.cuenta_id = %s ORDER BY l.creado_en, u.id",
            (empresa_id, cuenta_id),
        ).fetchall()
        pagos = self.c.execute(
            "SELECT p.id, p.medio, p.monto_clp, p.aplicado_clp, p.cambio_clp, p.estado, p.referencia_externa, "
            "r.id IS NOT NULL, p.confirmado_en, p.creado_en FROM pagos p "
            "LEFT JOIN reversas_pago r ON r.empresa_id = p.empresa_id AND r.pago_id = p.id "
            "WHERE p.empresa_id = %s AND p.cuenta_id = %s ORDER BY p.creado_en",
            (empresa_id, cuenta_id),
        ).fetchall()
        cuenta["unidades"] = [dict(zip(("unidad_id", "producto", "precio_clp", "observacion", "estacion", "estado", "linea_id"), f))
                              for f in unidades]
        # referencia_externa / confirmado_en son aditivos: sirven al comprobante sin romper clientes previos.
        cuenta["pagos"] = []
        for f in pagos:
            pago = dict(zip(
                ("pago_id", "medio", "monto_clp", "aplicado_clp", "cambio_clp", "estado", "referencia_externa",
                 "revertido", "confirmado_en", "creado_en"),
                f,
            ))
            if pago.get("confirmado_en") is not None:
                pago["confirmado_en"] = pago["confirmado_en"].isoformat()
            if pago.get("creado_en") is not None:
                pago["creado_en"] = pago["creado_en"].isoformat()
            cuenta["pagos"].append(pago)
        # Responsable, mesa y apertura para origen/fecha del comprobante (aditivo).
        extra = self.c.execute(
            "SELECT c.responsable, m.nombre, c.abierta_en FROM cuentas c "
            "LEFT JOIN mesas m ON m.empresa_id = c.empresa_id AND m.sucursal_id = c.sucursal_id AND m.id = c.mesa_id "
            "WHERE c.empresa_id = %s AND c.id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()
        if extra:
            cuenta["responsable"] = extra[0]
            if extra[1]:
                cuenta["mesa_nombre"] = extra[1]
            if extra[2] is not None:
                cuenta["abierta_en"] = extra[2].isoformat()
        web = self.c.execute(
            "SELECT pago_confirmado FROM pedidos_web_contacto WHERE empresa_id = %s AND cuenta_id = %s",
            (empresa_id, cuenta_id),
        ).fetchone()
        if web is not None:
            cuenta["pedido_web"] = True
            cuenta["pago_confirmado"] = bool(web[0])
        return cuenta

    def _armar_comandas_estacion(self, filas) -> list[dict]:
        """Agrupa filas SQL de estación en comandas con marcas de tiempo por unidad."""
        comandas: dict[str, dict] = {}
        for (comanda_id, revision, mesa, mesa_nombre, responsable, unidad_id, producto, obs, estado,
             creado, actualizado, listo_en) in filas:
            item = comandas.setdefault(comanda_id, {
                "comanda_id": comanda_id, "revision": revision, "mesa_id": mesa, "mesa": mesa_nombre,
                "responsable": responsable, "enviada_en": creado.isoformat() if hasattr(creado, "isoformat") else creado,
                "unidades": [],
            })
            unidad = {
                "unidad_id": unidad_id, "producto": producto, "observacion": obs, "estado": estado,
                "actualizado_en": actualizado.isoformat() if hasattr(actualizado, "isoformat") else actualizado,
            }
            if listo_en is not None:
                unidad["listo_en"] = listo_en.isoformat() if hasattr(listo_en, "isoformat") else listo_en
            item["unidades"].append(unidad)
        return list(comandas.values())

    def pendientes_estacion(self, actor: Actor, empresa_id: str, sucursal_id: str, estacion: str) -> list[dict]:
        """Pantalla de cocina o barra (KDS): unidades enviadas o preparadas, y cancelaciones recientes como aviso.

        Incluye `actualizado_en` y `listo_en` por unidad para que el front separe Activos (listos ≤ 30 min)
        de Histórico sin inundar el mostrador con tickets de días anteriores.
        """
        actor.exigir("ver", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT co.id, co.revision, c.mesa_id, m.nombre, c.responsable, u.id, "
            "p.nombre || COALESCE(' · ' || pv.name, '') || COALESCE((SELECT ' + ' || string_agg(lm.nombre, ' + ' ORDER BY lm.nombre) "
            "  FROM lineas_cuenta_modificadores lm WHERE lm.empresa_id = l.empresa_id AND lm.linea_id = l.id), ''), "
            "l.observacion, u.estado, co.creado_en, u.actualizado_en, "
            "(SELECT e.creado_en FROM comanda_eventos e WHERE e.empresa_id = u.empresa_id AND e.unidad_id = u.id "
            "  AND e.evento = 'preparada' ORDER BY e.id DESC LIMIT 1) AS listo_en "
            "FROM unidades_consumo u "
            "JOIN cuentas c ON c.empresa_id = u.empresa_id AND c.id = u.cuenta_id "
            "JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "LEFT JOIN producto_variantes pv ON pv.empresa_id = l.empresa_id AND pv.producto_id = l.producto_id AND pv.id = l.variante_id "
            "JOIN LATERAL (SELECT e.comanda_id FROM comanda_eventos e WHERE e.empresa_id = u.empresa_id AND e.unidad_id = u.id "
            "  AND e.evento = 'enviada' ORDER BY e.id DESC LIMIT 1) ult ON true "
            "JOIN comandas co ON co.empresa_id = u.empresa_id AND co.id = ult.comanda_id "
            "LEFT JOIN mesas m ON m.empresa_id = c.empresa_id AND m.sucursal_id = c.sucursal_id AND m.id = c.mesa_id "
            "WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.estacion = %s "
            "AND (u.estado IN ('enviada', 'preparada') OR (u.estado = 'cancelada' AND u.actualizado_en > now() - interval '15 minutes')) "
            "ORDER BY co.creado_en, co.id, u.id",
            (empresa_id, sucursal_id, estacion),
        ).fetchall()
        return self._armar_comandas_estacion(filas)

    def historico_estacion(self, actor: Actor, empresa_id: str, sucursal_id: str, estacion: str,
                           *, dias: int = 14) -> list[dict]:
        """Grilla histórica del KDS: listos antiguos y entregados recientes (ventana acotada)."""
        actor.exigir("ver", empresa_id, sucursal_id)
        ventana = max(1, min(int(dias or 14), 60))
        filas = self.c.execute(
            "SELECT co.id, co.revision, c.mesa_id, m.nombre, c.responsable, u.id, "
            "p.nombre || COALESCE(' · ' || pv.name, '') || COALESCE((SELECT ' + ' || string_agg(lm.nombre, ' + ' ORDER BY lm.nombre) "
            "  FROM lineas_cuenta_modificadores lm WHERE lm.empresa_id = l.empresa_id AND lm.linea_id = l.id), ''), "
            "l.observacion, u.estado, co.creado_en, u.actualizado_en, "
            "(SELECT e.creado_en FROM comanda_eventos e WHERE e.empresa_id = u.empresa_id AND e.unidad_id = u.id "
            "  AND e.evento = 'preparada' ORDER BY e.id DESC LIMIT 1) AS listo_en "
            "FROM unidades_consumo u "
            "JOIN cuentas c ON c.empresa_id = u.empresa_id AND c.id = u.cuenta_id "
            "JOIN lineas_cuenta l ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "LEFT JOIN producto_variantes pv ON pv.empresa_id = l.empresa_id AND pv.producto_id = l.producto_id AND pv.id = l.variante_id "
            "JOIN LATERAL (SELECT e.comanda_id FROM comanda_eventos e WHERE e.empresa_id = u.empresa_id AND e.unidad_id = u.id "
            "  AND e.evento = 'enviada' ORDER BY e.id DESC LIMIT 1) ult ON true "
            "JOIN comandas co ON co.empresa_id = u.empresa_id AND co.id = ult.comanda_id "
            "LEFT JOIN mesas m ON m.empresa_id = c.empresa_id AND m.sucursal_id = c.sucursal_id AND m.id = c.mesa_id "
            "WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.estacion = %s "
            "AND ("
            "  (u.estado = 'preparada' AND u.actualizado_en <= now() - interval '30 minutes') "
            "  OR (u.estado = 'entregada' AND u.actualizado_en > now() - make_interval(days => %s))"
            ") "
            "ORDER BY u.actualizado_en DESC, co.id, u.id",
            (empresa_id, sucursal_id, estacion, ventana),
        ).fetchall()
        return self._armar_comandas_estacion(filas)

    # Roles que pueden limpiar listos rezagados (>24 h) en lote desde Histórico (además de quienes ya confirman entrega).
    ROLES_ENTREGA_REZAGADOS = frozenset({"administracion", "gerencia", "produccion", "caja"})
    TOPE_ENTREGA_REZAGADOS = 100

    def entregar_rezagados_estacion(self, actor: Actor, empresa_id: str, sucursal_id: str, estacion: str,
                                    *, horas: int = 24, tope: int | None = None) -> dict:
        """Marca entregadas las unidades «preparada» con más de `horas` en la estación (tope acumulativo por llamada).

        Conserva auditoría vía confirmar_entrega por unidad. No borra historial.
        """
        aplicables = [
            m for m in actor.membresias
            if m.empresa_id == empresa_id and (m.sucursal_id is None or m.sucursal_id == sucursal_id)
        ]
        if not aplicables:
            raise NoEncontrado("recurso no encontrado")
        if not any(m.rol in self.ROLES_ENTREGA_REZAGADOS for m in aplicables):
            raise Denegado("el rol no permite entregar rezagados")
        umbral = max(1, min(int(horas or 24), 24 * 30))
        limite = max(1, min(int(tope if tope is not None else self.TOPE_ENTREGA_REZAGADOS), self.TOPE_ENTREGA_REZAGADOS))
        ids = [
            r[0] for r in self.c.execute(
                "SELECT u.id FROM unidades_consumo u "
                "WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.estacion = %s "
                "AND u.estado = 'preparada' AND u.actualizado_en <= now() - make_interval(hours => %s) "
                "ORDER BY u.actualizado_en, u.id LIMIT %s",
                (empresa_id, sucursal_id, estacion, umbral, limite),
            ).fetchall()
        ]
        entregadas, errores = [], []
        for unidad_id in ids:
            try:
                self.confirmar_entrega(actor, empresa_id, unidad_id, clave=f"rezagado:{unidad_id}")
                entregadas.append(unidad_id)
            except (TransicionInvalida, Denegado, NoEncontrado) as error:
                errores.append({"unidad_id": unidad_id, "detalle": str(error)})
        return {
            "estacion": estacion,
            "horas": umbral,
            "tope": limite,
            "candidatos": len(ids),
            "entregadas": entregadas,
            "errores": errores,
            "quedan": max(0, len(ids) - len(entregadas)) if errores else (
                self.c.execute(
                    "SELECT count(*) FROM unidades_consumo u "
                    "WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.estacion = %s "
                    "AND u.estado = 'preparada' AND u.actualizado_en <= now() - make_interval(hours => %s)",
                    (empresa_id, sucursal_id, estacion, umbral),
                ).fetchone()[0]
            ),
        }

    def resumen_estaciones(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        """Contadores para la barra superior: por estación, unidades por preparar (enviadas) y listas por entregar (preparadas).
        Siempre trae las tres estaciones, con ceros si no hay nada. No incluye canceladas."""
        actor.exigir("ver", empresa_id, sucursal_id)
        resumen = {e: {"por_preparar": 0, "por_entregar": 0, "pedidos": 0} for e in ("cocina", "barra", "vitrina")}
        filas = self.c.execute(
            "SELECT u.estacion, u.estado, count(*), count(DISTINCT u.cuenta_id) FROM unidades_consumo u "
            "WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.estado IN ('enviada', 'preparada') GROUP BY u.estacion, u.estado",
            (empresa_id, sucursal_id),
        ).fetchall()
        for estacion, estado, n, _ in filas:
            if estacion in resumen:
                resumen[estacion]["por_preparar" if estado == "enviada" else "por_entregar"] += n
        pedidos = self.c.execute(
            "SELECT u.estacion, count(DISTINCT u.cuenta_id) FROM unidades_consumo u "
            "WHERE u.empresa_id = %s AND u.sucursal_id = %s AND u.estado IN ('enviada', 'preparada') GROUP BY u.estacion",
            (empresa_id, sucursal_id),
        ).fetchall()
        for estacion, n in pedidos:
            if estacion in resumen:
                resumen[estacion]["pedidos"] = n
        # Pedidos hechos por internet que siguen abiertos: «en preparación» mientras falte algo por preparar,
        # «listos» cuando todo está para entregar. Sin pago confirmado (#221) no cuentan (no están en cocina).
        resumen["web"] = {"por_preparar": 0, "por_entregar": 0}
        for sin_preparar, preparadas in self.c.execute(
            "SELECT count(*) FILTER (WHERE u.estado NOT IN ('cancelada', 'baja', 'preparada', 'entregada', 'registrada')), "
            "count(*) FILTER (WHERE u.estado = 'preparada') "
            "FROM pedidos_publicos p JOIN cuentas c ON c.empresa_id = p.empresa_id AND c.id = p.cuenta_id AND c.estado = 'abierta' "
            "JOIN unidades_consumo u ON u.empresa_id = p.empresa_id AND u.cuenta_id = p.cuenta_id "
            "LEFT JOIN pedidos_web_contacto w ON w.empresa_id = p.empresa_id AND w.cuenta_id = p.cuenta_id "
            "WHERE p.empresa_id = %s AND p.sucursal_id = %s AND COALESCE(w.pago_confirmado, true) "
            "GROUP BY p.cuenta_id", (empresa_id, sucursal_id),
        ).fetchall():
            if sin_preparar > 0:
                resumen["web"]["por_preparar"] += 1
            elif preparadas > 0:
                resumen["web"]["por_entregar"] += 1
        return resumen

    def ver_cuenta(self, actor: Actor, empresa_id: str, cuenta_id: str) -> dict:
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "ver", bloquear=False)
            pagado_hist = self.c.execute(
                "SELECT COALESCE(sum(p.aplicado_clp), 0) - COALESCE(sum(r.monto_clp), 0) FROM pagos p "
                "LEFT JOIN reversas_pago r ON r.empresa_id = p.empresa_id AND r.pago_id = p.id "
                "WHERE p.empresa_id = %s AND p.cuenta_id = %s AND p.estado = 'confirmado'",
                (empresa_id, cuenta_id),
            ).fetchone()[0]
            total_hist = self.c.execute(
                "SELECT COALESCE(sum(l.precio_unitario_clp), 0) FROM unidades_consumo u JOIN lineas_cuenta l "
                "ON l.empresa_id = u.empresa_id AND l.id = u.linea_id "
                "WHERE u.empresa_id = %s AND u.cuenta_id = %s AND (u.estado NOT IN ('cancelada', 'baja') "
                "OR EXISTS (SELECT 1 FROM salidas_inventario s WHERE s.empresa_id = u.empresa_id AND s.unidad_id = u.id AND s.causa <> 'merma'))",
                (empresa_id, cuenta_id),
            ).fetchone()[0]
            club = None
            catalogo = []
            if cuenta.get("socio_fidelizacion_id"):
                s = self.c.execute(
                    "SELECT id, nombre, nivel, saldo_puntos, codigo_socio, run_normalizado, "
                    "consentimiento_whatsapp FROM fidelizacion_socios "
                    "WHERE empresa_id = %s AND id = %s",
                    (empresa_id, cuenta["socio_fidelizacion_id"]),
                ).fetchone()
                if s:
                    from .fidelizacion_ledger import FidelizacionLedger, PESOS_POR_PUNTO
                    por_vencer = FidelizacionLedger(self.c).puntos_por_vencer_30d(
                        empresa_id, s[0],
                    )
                    saldo = int(s[3] or 0)
                    club = {
                        "socio_id": s[0], "nombre": s[1], "nivel": s[2],
                        "saldo_puntos": saldo, "cliente_id": s[0],
                        "codigo_socio": s[4], "run_normalizado": s[5],
                        "consentimiento_whatsapp": bool(s[6]),
                        "puntos_por_vencer_30d": por_vencer,
                        "equivalente_pesos_clp": saldo * PESOS_POR_PUNTO,
                    }
            from .. import fidelizacion as fid_reglas
            activa = fid_reglas.obtener_activa(self.c, empresa_id)
            if activa:
                catalogo = [
                    r for r in (activa.reglas.get("catalogo") or [])
                    if r.get("activa", True)
                ]
        cuenta.update(
            saldo_clp=cuenta["total_clp"] - cuenta["pagado_clp"],
            pagado_desde_historial=int(pagado_hist),
            total_desde_historial=int(total_hist),
            club=club,
            catalogo_fidelizacion=catalogo,
        )
        return cuenta

    def canjear_fidelizacion_cuenta(
        self, actor: Actor, empresa_id: str, cuenta_id: str, codigo_beneficio: str | None = None, *,
        puntos_pesos: int | None = None, clave: str | None = None,
    ) -> dict:
        """Canjea catálogo Club o descuento en pesos (1 pt = $5, mín. 200)."""
        from .fidelizacion_ledger import FidelizacionLedger, MIN_PUNTOS_CANJE_PESOS, PESOS_POR_PUNTO
        codigo = (codigo_beneficio or "").strip()
        if not codigo and not puntos_pesos:
            raise TransicionInvalida("indica el beneficio a canjear o los puntos en pesos")
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "canjear_en_caja")

            def operacion():
                if cuenta["estado"] != "abierta":
                    raise TransicionInvalida("solo se canjea en una cuenta abierta")
                socio_id = cuenta.get("socio_fidelizacion_id")
                if not socio_id:
                    raise TransicionInvalida("vincula un socio del Club Fadwa antes de canjear")
                from .. import fidelizacion as fid_reglas
                activa = fid_reglas.obtener_activa(self.c, empresa_id)
                if activa is None:
                    raise TransicionInvalida("no hay reglas de Club Fadwa publicadas")
                ledger = FidelizacionLedger(self.c)
                saldo_cuenta = int(cuenta["total_clp"]) - int(cuenta["pagado_clp"])

                if puntos_pesos is not None:
                    if isinstance(puntos_pesos, bool) or not isinstance(puntos_pesos, int):
                        raise TransicionInvalida("los puntos del canje en pesos deben ser entero positivo")
                    pts = int(puntos_pesos)
                    if pts < MIN_PUNTOS_CANJE_PESOS:
                        raise TransicionInvalida(
                            f"el canje en pesos requiere al menos {MIN_PUNTOS_CANJE_PESOS} puntos"
                        )
                    # No quemar puntos por encima del descuento efectivo aplicable al saldo.
                    max_por_saldo = max(0, saldo_cuenta) // PESOS_POR_PUNTO
                    if max_por_saldo < MIN_PUNTOS_CANJE_PESOS:
                        raise TransicionInvalida(
                            "el saldo de la cuenta no alcanza para un canje en pesos"
                        )
                    if pts > max_por_saldo:
                        pts = max_por_saldo
                    codigo_local = f"pesos:{pts}"
                    # Idempotencia: un solo canje en pesos por cuenta.
                    ref_canje = f"{cuenta_id}:pesos"
                    valor = pts * PESOS_POR_PUNTO
                    descuento = valor
                    canje = ledger.canjear_en_cuenta(
                        actor, empresa_id, socio_id, pts, codigo_local, ref_canje,
                    )
                    beneficio = {
                        "codigo": codigo_local, "nombre": f"Descuento ${valor:,}".replace(",", "."),
                        "puntos": pts, "tipo": "pesos",
                    }
                else:
                    beneficio = next(
                        (r for r in (activa.reglas.get("catalogo") or [])
                         if r.get("codigo") == codigo and r.get("activa", True)),
                        None,
                    )
                    if beneficio is None:
                        raise TransicionInvalida("ese beneficio no está en el catálogo publicado")
                    pts = int(beneficio["puntos"])
                    # Catálogo: valor ≈ puntos × pesos_por_punto_canje (base $5), o clp_por_punto legado.
                    pesos_pt = int(
                        activa.reglas.get("pesos_por_punto_canje")
                        or PESOS_POR_PUNTO
                    )
                    valor = pts * pesos_pt
                    descuento = min(valor, max(0, saldo_cuenta))
                    canje = ledger.canjear_en_cuenta(
                        actor, empresa_id, socio_id, pts, codigo, cuenta_id,
                    )
                    beneficio = {
                        "codigo": codigo, "nombre": beneficio.get("nombre"), "puntos": pts, "tipo": "catalogo",
                    }

                if not canje.get("repetido") and descuento > 0:
                    self.c.execute(
                        "UPDATE cuentas SET total_clp = total_clp - %s, "
                        "descuento_fidelizacion_clp = descuento_fidelizacion_clp + %s, "
                        "version = version + 1 WHERE empresa_id = %s AND id = %s",
                        (descuento, descuento, empresa_id, cuenta_id),
                    )
                elif canje.get("repetido"):
                    descuento = int(cuenta.get("descuento_fidelizacion_clp") or 0)
                self._auditar(
                    actor, empresa_id, cuenta["sucursal_id"], "canje_fidelizacion_cuenta", "cuenta", cuenta_id,
                    datos={
                        "codigo": beneficio["codigo"], "puntos": beneficio["puntos"],
                        "descuento_clp": descuento, "repetido": canje.get("repetido"),
                    },
                )
                return {
                    "cuenta_id": cuenta_id,
                    "beneficio": beneficio,
                    "descuento_clp": descuento,
                    "saldo_puntos": canje["saldo_puntos"],
                    "repetido": bool(canje.get("repetido")),
                    **self._saldo(empresa_id, cuenta_id),
                }

            return self._ejecutar(
                actor, empresa_id, clave, "canje_fidelizacion_cuenta",
                {"cuenta": cuenta_id, "codigo": codigo, "puntos_pesos": puntos_pesos}, operacion,
            )
