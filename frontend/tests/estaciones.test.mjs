import test from 'node:test'
import assert from 'node:assert/strict'
import { contadores, descripcionContador } from '../lib/estaciones.js'

test('siempre entrega las tres estaciones en orden, con ceros si faltan', () => {
  assert.deepEqual(contadores(null).map((c) => [c.estacion, c.total]), [['cocina', 0], ['barra', 0], ['vitrina', 0]])
  const c = contadores({ cocina: { por_preparar: 3, por_entregar: 1 }, barra: { por_preparar: '2' } })
  assert.deepEqual(c.map((x) => x.total), [4, 2, 0])
  assert.equal(c[0].porEntregar, 1)
})

test('ignora valores que no son números', () => {
  assert.equal(contadores({ cocina: { por_preparar: 'x', por_entregar: undefined } })[0].total, 0)
})

test('la descripción dice qué hay pendiente', () => {
  assert.equal(descripcionContador({ porPreparar: 3, porEntregar: 1 }, 'Cocina'), 'Cocina: 3 por preparar y 1 lista para entregar')
  assert.equal(descripcionContador({ porPreparar: 0, porEntregar: 2 }, 'Barra'), 'Barra: 0 por preparar y 2 listas para entregar')
})

import { contadorWeb } from '../lib/estaciones.js'
test('el contador de pedidos por internet suma en preparación y listos, y tolera datos que faltan', () => {
  assert.deepEqual(contadorWeb({ web: { por_preparar: 2, por_entregar: 1 } }), { porPreparar: 2, porEntregar: 1, total: 3 })
  assert.equal(contadorWeb(null).total, 0)
  assert.equal(contadorWeb({ web: { por_preparar: 'x' } }).total, 0)
})
