import test from 'node:test'
import assert from 'node:assert/strict'
import { etiquetaDiferencia, MEDIOS_CORTE } from '../lib/corte.js'
import { puedeVerCostos } from '../lib/roles.js'

test('etiqueta de diferencia de arqueo', () => {
  assert.equal(etiquetaDiferencia(null), 'Sin arqueo aún')
  assert.equal(etiquetaDiferencia(0), 'Cuadra')
  assert.match(etiquetaDiferencia(500), /Sobrante/)
  assert.match(etiquetaDiferencia(-200), /Faltante/)
})

test('medios del corte incluyen efectivo y fiado', () => {
  const ids = MEDIOS_CORTE.map(([k]) => k)
  assert.ok(ids.includes('efectivo'))
  assert.ok(ids.includes('fiado'))
  assert.ok(ids.includes('transferencia'))
})

test('cajero no ve costos; administración sí', () => {
  assert.equal(puedeVerCostos(['caja']), false)
  assert.equal(puedeVerCostos(['produccion', 'bodega']), false)
  assert.equal(puedeVerCostos(['administracion']), true)
  assert.equal(puedeVerCostos(['finanzas']), true)
  assert.equal(puedeVerCostos(['gerencia', 'caja']), true)
})
