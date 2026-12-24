import { test } from 'node:test'
import assert from 'node:assert/strict'
import { lineaVacia, resumenEntrada, tieneDetalles } from '../lib/bodega.js'

test('la recepción muestra cuánto entra de verdad y a qué costo por unidad base', () => {
  const l = { ...lineaVacia(), recibida: '2', factor: '1000', costo_unitario_clp: '24000' }
  const r = resumenEntrada(l, 'g')
  assert.equal(r.entra, '2.000 g')
  assert.equal(r.costoPorUnidad, '$24 por g')
  assert.equal(r.apartadas, false)
})

test('lo rechazado o apartado no entra, y sin factor cuenta de uno en uno', () => {
  const r = resumenEntrada({ ...lineaVacia(), recibida: '10', rechazada: '2', cuarentena: '1' }, 'u')
  assert.equal(r.entra, '7 u')
  assert.equal(r.apartadas, true)
  assert.equal(r.costoPorUnidad, null)
  assert.equal(resumenEntrada({ ...lineaVacia(), recibida: '' }, 'g'), null)
  assert.equal(resumenEntrada({ ...lineaVacia(), recibida: '2', factor: '0' }, 'g'), null)
})

test('«Más detalles» avisa cuando tiene datos', () => {
  assert.equal(tieneDetalles(lineaVacia()), false)
  assert.equal(tieneDetalles({ ...lineaVacia(), motivo: 'caja rota' }), true)
})
