// Comprobante interno de una cuenta (no tributario). NO es boleta ni factura.
// Solo ordena lo que el servicio ya respondió; no calcula montos de cobro nuevos.
// El desglose neto/IVA es presentación (IVA incluido 19 %).

import { desgloseIva } from './pos_rapido.js'

const MEDIOS = { efectivo: 'Efectivo', tarjeta: 'Tarjeta', transferencia: 'Transferencia', credito: 'Crédito empresarial' }
export const AVISO_COMPROBANTE = 'Comprobante interno de consumo · No válido como boleta ni factura electrónica.'
export const AVISO_CUADRATURA = 'Comprobante interno de cuadratura de caja. No constituye boleta, factura ni documento tributario.'
export const PIE_COMPROBANTE = 'Gracias por tu visita · Cafetería Fadwa'

/** Líneas agrupadas por producto y precio, sin lo cancelado o dado de baja. */
export function lineasComprobante(detalle) {
  const grupos = new Map()
  for (const u of detalle.unidades || []) {
    if (['cancelada', 'baja'].includes(u.estado)) continue
    const k = `${u.producto}|${u.precio_clp}`
    const g = grupos.get(k) || { producto: u.producto, precio_clp: u.precio_clp, cantidad: 0 }
    g.cantidad += u.cantidad || 1
    grupos.set(k, g)
  }
  return [...grupos.values()].map((g) => ({ ...g, subtotal_clp: g.cantidad * g.precio_clp }))
}

/** Pagos que valen: confirmados y no revertidos. Incluye monto recibido y referencia si viene del servicio. */
export function pagosComprobante(detalle) {
  return (detalle.pagos || []).filter((p) => !p.revertido && p.estado === 'confirmado')
    .map((p) => ({
      medio: MEDIOS[p.medio] || p.medio,
      aplicado_clp: p.aplicado_clp,
      monto_clp: p.monto_clp != null ? p.monto_clp : p.aplicado_clp,
      cambio_clp: p.cambio_clp || 0,
      referencia_externa: p.referencia_externa || null,
    }))
}

/** Solo se ofrece cuando hay algo cobrado y los montos son definitivos (no estimados, no guardados sin conexión). */
export function puedeImprimir(detalle) {
  return !!detalle && !detalle.local && !detalle.estimado && pagosComprobante(detalle).length > 0
}

/** Resumen neto / IVA / total para el pie del comprobante (presentación). */
export function resumenFiscalComprobante(detalle) {
  const total = detalle?.total_clp
  if (total === null || total === undefined) {
    const desdeLineas = lineasComprobante(detalle).reduce((s, l) => s + l.subtotal_clp, 0)
    return desgloseIva(desdeLineas)
  }
  return desgloseIva(total)
}
