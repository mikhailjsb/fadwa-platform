import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  lineasComprobante, pagosComprobante, puedeImprimir, resumenFiscalComprobante,
  AVISO_COMPROBANTE, AVISO_CUADRATURA,
} from '../lib/comprobante.js'

const detalle = {
  total_clp: 10300,
  unidades: [
    { producto: 'Espresso', precio_clp: 2200, estado: 'entregada' },
    { producto: 'Espresso', precio_clp: 2200, estado: 'enviada' },
    { producto: 'Pie de limón', precio_clp: 3300, estado: 'cancelada' },
    { producto: 'Jugo', precio_clp: 3500, estado: 'baja' },
    { producto: 'Sándwich', precio_clp: 5900, estado: 'preparada' },
  ],
  pagos: [
    { medio: 'efectivo', monto_clp: 11000, aplicado_clp: 10300, cambio_clp: 700, estado: 'confirmado', revertido: false, referencia_externa: 'EF-1' },
    { medio: 'tarjeta', aplicado_clp: 500, cambio_clp: 0, estado: 'confirmado', revertido: true },
    { medio: 'tarjeta', aplicado_clp: 900, cambio_clp: 0, estado: 'pendiente', revertido: false },
  ],
}

test('agrupa por producto y precio y deja fuera lo cancelado y lo dado de baja', () => {
  assert.deepEqual(lineasComprobante(detalle), [
    { producto: 'Espresso', precio_clp: 2200, cantidad: 2, subtotal_clp: 4400 },
    { producto: 'Sándwich', precio_clp: 5900, cantidad: 1, subtotal_clp: 5900 },
  ])
})

test('solo cuentan los pagos confirmados y no revertidos, con vuelto, monto y referencia', () => {
  assert.deepEqual(pagosComprobante(detalle), [{
    medio: 'Efectivo',
    aplicado_clp: 10300,
    monto_clp: 11000,
    cambio_clp: 700,
    referencia_externa: 'EF-1',
  }])
})

test('no se ofrece sin pagos, estimado o guardado sin conexión', () => {
  assert.equal(puedeImprimir(detalle), true)
  assert.equal(puedeImprimir({ ...detalle, estimado: true }), false)
  assert.equal(puedeImprimir({ ...detalle, local: true }), false)
  assert.equal(puedeImprimir({ unidades: [], pagos: [] }), false)
  assert.equal(puedeImprimir(null), false)
})

test('resumenFiscalComprobante: neto + IVA incluido = total', () => {
  const r = resumenFiscalComprobante(detalle)
  assert.equal(r.total_clp, 10300)
  assert.equal(r.neto_clp + r.iva_clp, 10300)
  assert.ok(AVISO_COMPROBANTE.includes('No válido como boleta'))
  assert.ok(AVISO_CUADRATURA.includes('cuadratura de caja'))
})
