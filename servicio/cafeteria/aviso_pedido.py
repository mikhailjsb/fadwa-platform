"""Aviso al cliente cuando el pedido web queda listo (#221).

Sin proveedor SMS/WhatsApp automático: registra en cola con estado `pendiente`/`manual`
y deja el enlace wa.me listo para el personal de caja/cocina.
"""
from __future__ import annotations

from .operacion import _id
from .telefono_cl import telefono_para_wa


def mensaje_listo(codigo: str | None, nombre: str | None = None) -> str:
    ref = codigo or "tu pedido"
    saludo = f"Hola{(' ' + nombre) if nombre else ''}".rstrip()
    return (
        f"{saludo}, tu pedido N° {ref} en Cafetería Fadwa ya está listo para retirar. "
        "Te esperamos en el mostrador."
    )


def registrar_aviso_listo(conexion, empresa_id: str, cuenta_id: str) -> dict | None:
    """Si la cuenta es un pedido web con teléfono y todas las unidades vivas están preparadas/entregadas,
    inserta un aviso (idempotente por cuenta mientras haya uno pendiente/manual reciente)."""
    contacto = conexion.execute(
        "SELECT telefono_e164, pago_confirmado FROM pedidos_web_contacto "
        "WHERE empresa_id = %s AND cuenta_id = %s",
        (empresa_id, cuenta_id),
    ).fetchone()
    if contacto is None or not contacto[1]:
        return None
    telefono = contacto[0]
    estados = [e for (e,) in conexion.execute(
        "SELECT estado FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s",
        (empresa_id, cuenta_id),
    ).fetchall()]
    vivos = [e for e in estados if e not in ("cancelada", "baja")]
    if not vivos or not all(e in ("preparada", "entregada") for e in vivos):
        return None
    if not any(e == "preparada" for e in vivos) and all(e == "entregada" for e in vivos):
        # Ya entregado completo: no spamear aviso de «listo».
        return None
    previo = conexion.execute(
        "SELECT id, estado, telefono_e164, mensaje, codigo_retiro, creado_en, enviado_en FROM avisos_pedido_cliente "
        "WHERE empresa_id = %s AND cuenta_id = %s ORDER BY creado_en DESC LIMIT 1",
        (empresa_id, cuenta_id),
    ).fetchone()
    if previo and previo[1] in ("pendiente", "manual", "enviado"):
        return _fila_aviso(previo)
    codigo = conexion.execute(
        "SELECT codigo_retiro FROM pedidos_publicos WHERE empresa_id = %s AND cuenta_id = %s",
        (empresa_id, cuenta_id),
    ).fetchone()
    codigo_txt = codigo[0] if codigo else None
    nombre_fila = conexion.execute(
        "SELECT responsable FROM cuentas WHERE empresa_id = %s AND id = %s",
        (empresa_id, cuenta_id),
    ).fetchone()
    nombre = (nombre_fila[0] or "").replace("Pedido web ", "").split(" · ")[0].strip() if nombre_fila else ""
    mensaje = mensaje_listo(codigo_txt, nombre or None)
    aviso_id = _id("AVL")
    conexion.execute(
        "INSERT INTO avisos_pedido_cliente "
        "(empresa_id, id, cuenta_id, canal, telefono_e164, estado, mensaje, codigo_retiro) "
        "VALUES (%s, %s, %s, 'whatsapp_manual', %s, 'pendiente', %s, %s)",
        (empresa_id, aviso_id, cuenta_id, telefono, mensaje, codigo_txt),
    )
    conexion.execute(
        "INSERT INTO outbox_eventos (empresa_id, tipo, agregado_id, correlacion, carga) "
        "VALUES (%s, 'PedidoListoAviso', %s, %s, %s)",
        (empresa_id, aviso_id, cuenta_id,
         __import__("json").dumps({"cuenta_id": cuenta_id, "telefono": telefono, "canal": "whatsapp_manual"},
                                  ensure_ascii=False)),
    )
    return {
        "id": aviso_id,
        "estado": "pendiente",
        "telefono_e164": telefono,
        "mensaje": mensaje,
        "codigo_retiro": codigo_txt,
        "wa_me": enlace_wa(telefono, mensaje),
        "creado_en": None,
        "enviado_en": None,
    }


def marcar_aviso_manual(conexion, empresa_id: str, aviso_id: str) -> dict:
    fila = conexion.execute(
        "UPDATE avisos_pedido_cliente SET estado = 'manual', enviado_en = clock_timestamp() "
        "WHERE empresa_id = %s AND id = %s RETURNING id, estado, telefono_e164, mensaje, codigo_retiro, creado_en, enviado_en",
        (empresa_id, aviso_id),
    ).fetchone()
    if fila is None:
        return {}
    return _fila_aviso(fila)


def reenviar_aviso(conexion, empresa_id: str, cuenta_id: str) -> dict | None:
    """Crea un nuevo aviso pendiente (reenvío) o devuelve el enlace del vigente."""
    contacto = conexion.execute(
        "SELECT telefono_e164 FROM pedidos_web_contacto WHERE empresa_id = %s AND cuenta_id = %s",
        (empresa_id, cuenta_id),
    ).fetchone()
    if contacto is None:
        return None
    codigo = conexion.execute(
        "SELECT codigo_retiro FROM pedidos_publicos WHERE empresa_id = %s AND cuenta_id = %s",
        (empresa_id, cuenta_id),
    ).fetchone()
    codigo_txt = codigo[0] if codigo else None
    mensaje = mensaje_listo(codigo_txt)
    aviso_id = _id("AVL")
    conexion.execute(
        "INSERT INTO avisos_pedido_cliente "
        "(empresa_id, id, cuenta_id, canal, telefono_e164, estado, mensaje, codigo_retiro) "
        "VALUES (%s, %s, %s, 'whatsapp_manual', %s, 'pendiente', %s, %s)",
        (empresa_id, aviso_id, cuenta_id, contacto[0], mensaje, codigo_txt),
    )
    return {
        "id": aviso_id,
        "estado": "pendiente",
        "telefono_e164": contacto[0],
        "mensaje": mensaje,
        "codigo_retiro": codigo_txt,
        "wa_me": enlace_wa(contacto[0], mensaje),
    }


def aviso_de_cuenta(conexion, empresa_id: str, cuenta_id: str) -> dict | None:
    fila = conexion.execute(
        "SELECT id, estado, telefono_e164, mensaje, codigo_retiro, creado_en, enviado_en "
        "FROM avisos_pedido_cliente WHERE empresa_id = %s AND cuenta_id = %s "
        "ORDER BY creado_en DESC LIMIT 1",
        (empresa_id, cuenta_id),
    ).fetchone()
    return _fila_aviso(fila) if fila else None


def enlace_wa(telefono_e164: str, mensaje: str) -> str:
    from urllib.parse import quote
    return f"https://wa.me/{telefono_para_wa(telefono_e164)}?text={quote(mensaje)}"


def _fila_aviso(fila) -> dict:
    aviso_id, estado, telefono, mensaje, codigo, creado, enviado = fila
    return {
        "id": aviso_id,
        "estado": estado,
        "telefono_e164": telefono,
        "mensaje": mensaje,
        "codigo_retiro": codigo,
        "wa_me": enlace_wa(telefono, mensaje),
        "creado_en": creado.isoformat() if creado else None,
        "enviado_en": enviado.isoformat() if enviado else None,
    }
