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
 *
 * Para idempotencia ante reintentos, preferí `crearPoolReferencias()` y reutilizar
 * la misma referencia hasta confirmar el pago.
 */
export function resolverReferencia(medio, voucherOpcional = '', id = null) {
  const v = String(voucherOpcional || '').trim()
  if (v) return v
  return referenciaCobro(medio, id)
}

/**
 * Pool de referencias estables por medio: genera una sola vez y reutiliza en reintentos
 * hasta que el pago se confirma (o se cambia ticket/monto y se rota).
 */
export function crearPoolReferencias(generarId = nuevaIdReferencia) {
  const refs = Object.create(null)
  return {
    /** Devuelve voucher tipado o la referencia automática estable del medio. */
    obtener(medio, voucherOpcional = '') {
      const v = String(voucherOpcional || '').trim()
      if (v) return v
      const clave = String(medio || 'efectivo')
      if (!refs[clave]) refs[clave] = referenciaCobro(clave, generarId())
      return refs[clave]
    },
    /** Invalida la referencia de un medio (p. ej. tras cobro confirmado). */
    rotar(medio) {
      delete refs[String(medio || 'efectivo')]
    },
    /** Limpia todas (nuevo ticket). */
    rotarTodas() {
      for (const k of Object.keys(refs)) delete refs[k]
    },
    /** Solo para tests: peeks sin crear. */
    _peek(medio) {
      return refs[String(medio || 'efectivo')] || null
    },
  }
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
export function tituloTicket({ pestana, mesaNombre, pedidoCodigo, responsable, paraLlevar } = {}) {
  if (mesaNombre) return `Mesa ${mesaNombre}`
  if (pedidoCodigo) return `Pedido web #${pedidoCodigo}`
  if (pestana === 'mesas' && responsable) return responsable
  if (responsable && responsable !== 'Mostrador' && !String(responsable).startsWith('Mostrador')) return responsable
  if (paraLlevar === false) return 'Venta rápida · En local'
  if (paraLlevar === true) return 'Venta rápida · Para llevar'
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

/** True si la cuenta ya no admite más cobros (liquidada o saldo 0). */
export function cuentaSaldada(detalle) {
  if (!detalle) return false
  if (detalle.estado && detalle.estado !== 'abierta') return true
  if (detalle.saldo_clp === 0) return true
  return false
}

/** True si el monto cobrado deja saldo pendiente (pago parcial). */
export function esPagoParcial(monto, saldo) {
  if (saldo === null || saldo === undefined) return false
  const m = Number(monto)
  const s = Number(saldo)
  if (!Number.isFinite(m) || !Number.isFinite(s)) return false
  return m > 0 && m < s
}

/**
 * Decisión de UI tras un cobro guardado sin conexión / encolado:
 * el pago parcial no resetea el ticket; el cobro total sí.
 */
export function decisionTicketTrasCobroOffline({ monto, saldoAntes, vuelto = 0 } = {}) {
  const parcial = esPagoParcial(monto, saldoAntes)
  if (parcial) {
    const resto = Math.max(0, Number(saldoAntes) - Number(monto))
    return { resetear: false, parcial: true, saldoRestante: resto, vuelto: 0 }
  }
  return { resetear: true, parcial: false, saldoRestante: 0, vuelto: Number(vuelto) || 0 }
}

/**
 * Desglose de IVA incluido (19 % Chile): neto = round(total/1.19), IVA = total − neto.
 * Solo presentación del comprobante; el servicio no cambia.
 */
export function desgloseIva(totalClp) {
  const total = Math.max(0, Math.round(Number(totalClp) || 0))
  const neto = Math.round(total / 1.19)
  return { total_clp: total, neto_clp: neto, iva_clp: total - neto }
}

/**
 * Repara mojibake / encoding roto frecuente en staging (p. ej. `Cafeter?a`, `Chill?n`,
 * `CafeterÃ­a`) sin tocar acentos ya correctos ni otros nombres.
 */
export function repararTextoEmpresa(texto) {
  let t = String(texto || '')
  if (!t) return t
  const pares = [
    [/Cafeter\?a/gi, 'Cafetería'],
    [/Chill\?n/gi, 'Chillán'],
    [/CafeterÃ­a/g, 'Cafetería'],
    [/ChillÃ¡n/g, 'Chillán'],
    [/cafÃ©/gi, 'café'],
    [/CafÃ©/g, 'Café'],
    [/Ã­/g, 'í'],
    [/Ã¡/g, 'á'],
    [/Ã©/g, 'é'],
    [/Ã³/g, 'ó'],
    [/Ãº/g, 'ú'],
    [/Ã±/g, 'ñ'],
  ]
  for (const [re, rep] of pares) t = t.replace(re, rep)
  return t
}

/**
 * Omite razón social de relleno («Empresa pendiente…»); fallback a Cafetería Fadwa.
 * Alineado con `normalizar_razon_social` del motor PDF.
 * Sanea `Cafeter?a` / mojibake heredado de EMPRESA_NOMBRE o BD.
 */
export function normalizarRazonSocial(razon) {
  const r = repararTextoEmpresa(String(razon || '').trim())
  if (!r || r.toLowerCase().startsWith('empresa pendiente')) return 'Cafetería Fadwa'
  return r
}

/**
 * RUT chileno legible: `76.000.009-7`.
 * Devuelve '' si es relleno de migración (`pendiente-…`, `sintetico-…`) o no cumple
 * formato chileno (7–8 dígitos + DV 0-9/K), para omitir la línea en el membrete.
 */
export function formatearRut(rut) {
  const original = String(rut || '').trim()
  if (!original) return ''
  const lower = original.toLowerCase()
  if (lower.startsWith('pendiente-') || lower.startsWith('sintetico-') || lower.startsWith('sintético-')) return ''
  const raw = original.toUpperCase().replace(/[^0-9K]/g, '')
  if (!/^[0-9]{7,8}[0-9K]$/.test(raw)) return ''
  const cuerpo = raw.slice(0, -1)
  const dv = raw.slice(-1)
  const conPuntos = cuerpo.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${conPuntos}-${dv}`
}

/**
 * Fecha/hora de documento en Chile: `24/12/2026 · 10:06 CLT`.
 * Si `cuando` es inválido o falta, usa la hora actual (solo como fallback).
 */
export function fechaHoraDocumento(cuando) {
  let d
  if (cuando === undefined || cuando === null || cuando === '') {
    d = new Date()
  } else {
    d = cuando instanceof Date ? cuando : new Date(cuando)
  }
  if (Number.isNaN(d.getTime())) d = new Date()
  const partes = Object.fromEntries(
    new Intl.DateTimeFormat('en-GB', {
      timeZone: 'America/Santiago',
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hour12: false,
    }).formatToParts(d).map((x) => [x.type, x.value]),
  )
  const hora = partes.hour === '24' ? '00' : partes.hour
  return `${partes.day}/${partes.month}/${partes.year} · ${hora}:${partes.minute} CLT`
}

/**
 * Timestamp real del cobro/venta para el comprobante: último pago confirmado,
 * luego abierta_en / cobrado_en / emitido_en del detalle; si nada, undefined
 * (fechaHoraDocumento usará el instante actual solo como fallback).
 */
export function timestampComprobante(detalle) {
  if (!detalle) return undefined
  const pagos = (detalle.pagos || []).filter((p) => !p.revertido && p.estado === 'confirmado')
  for (let i = pagos.length - 1; i >= 0; i -= 1) {
    const t = pagos[i].confirmado_en || pagos[i].creado_en || pagos[i].registrado_en
    if (t) return t
  }
  return detalle.cobrado_en || detalle.liquidada_en || detalle.abierta_en || detalle.emitido_en || undefined
}

/** Origen legible para el membrete del comprobante. */
export function origenDocumento({ mesaNombre, pedidoCodigo, paraLlevar, responsable } = {}) {
  if (mesaNombre) return `Mesa ${mesaNombre}`
  if (pedidoCodigo) return `Pedido web #${pedidoCodigo}`
  if (paraLlevar === false) return 'En local'
  if (paraLlevar === true) return 'Para llevar'
  if (responsable) return responsable
  return 'Mostrador'
}
