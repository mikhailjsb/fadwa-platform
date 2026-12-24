// Utilidades puras del flujo rápido de caja (POS mostrador).
// El servicio valida igual; aquí solo se preparan referencias y el estado del ticket.

const PREFIJOS = { efectivo: 'EF', tarjeta: 'TJ', transferencia: 'TR' }

/** Prefijo de referencia externa según el medio de cobro. */
export function prefijoReferencia(medio) {
  return PREFIJOS[medio] || 'EF'
}

/** Genera una referencia única (`TJ-<id>` / `TR-<id>` / `EF-<id>`). */
export function referenciaCobro(medio, id = null) {
  const pref = prefijoReferencia(medio)
  const uid = id || nuevaIdReferencia()
  return `${pref}-${uid}`
}

function nuevaIdReferencia() {
  if (typeof globalThis !== 'undefined' && globalThis.crypto && typeof globalThis.crypto.randomUUID === 'function') {
    return globalThis.crypto.randomUUID()
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
}

/**
 * Resuelve la referencia a enviar al cobro.
 * Si el cajero escribió un voucher, se usa tal cual; si no, se autogenera
 * (tarjeta/transferencia ya no bloquean la venta por falta de comprobante).
 */
export function resolverReferencia(medio, voucherOpcional = '', id = null) {
  const v = String(voucherOpcional || '').trim()
  if (v) return v
  return referenciaCobro(medio, id)
}

/** True si el producto exige elegir tamaño y/o extras antes de sumarlo al ticket. */
export function requiereSelector(producto) {
  if (!producto) return false
  const variantes = producto.variantes || []
  const extras = producto.modificadores || []
  return variantes.length > 0 || extras.length > 0
}

/**
 * Resumen del ticket rápido: ítems del carrito, líneas por enviar a cocina y totales de referencia.
 * No calcula saldos del servicio; solo lo que la UI necesita para botones y la barra móvil.
 */
export function resumenTicketRapido({ carrito = [], unidades = [], local = false } = {}) {
  const estadoPendiente = local ? 'guardada' : 'registrada'
  const pendientesCocina = (unidades || []).filter((u) => u.estado === estadoPendiente).length
  const itemsCarrito = (carrito || []).reduce((s, x) => s + (Number(x.cantidad) || 0), 0)
  const unidadesActivas = (unidades || []).filter((u) => !['cancelada', 'baja'].includes(u.estado))
  const itemsCuenta = unidadesActivas.reduce((s, u) => s + (Number(u.cantidad) || 1), 0)
  const totalReferenciaCarrito = (carrito || []).reduce((s, x) => s + (Number(x.precio_clp) || 0) * (Number(x.cantidad) || 0), 0)
  return {
    itemsCarrito,
    pendientesCocina,
    itemsCuenta,
    totalItems: itemsCarrito + itemsCuenta,
    totalReferenciaCarrito,
    tienePendientes: itemsCarrito > 0 || pendientesCocina > 0,
    vacio: itemsCarrito === 0 && itemsCuenta === 0,
  }
}

/** Etiqueta legible de la cabecera del ticket (sin jerga interna). */
export function tituloTicket({ pestana, mesaNombre, pedidoCodigo, responsable } = {}) {
  if (mesaNombre) return `Mesa ${mesaNombre}`
  if (pedidoCodigo) return `Pedido web #${pedidoCodigo}`
  if (pestana === 'mesas' && responsable) return responsable
  if (responsable && responsable !== 'Mostrador') return responsable
  return 'Venta rápida · Mostrador'
}

/** Estado legible de un pedido web para la bandeja. */
export function estadoPedidoWebLegible(pedido) {
  if (!pedido) return ''
  if (pedido.pago_confirmado === false) return 'Pago pendiente'
  if (pedido.estado === 'listo') return 'Pagado · listo para entregar'
  if (pedido.estado === 'en_preparacion') return 'Pagado · en preparación'
  if (pedido.estado === 'entregado') return 'Entregado'
  if (pedido.pago_confirmado === true) return 'Pagado · listo para cocina'
  return 'Pendiente'
}
