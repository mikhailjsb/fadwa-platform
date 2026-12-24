import { test } from 'node:test'
import assert from 'node:assert/strict'
import { parsearInsumos, validarInsumo } from '../lib/insumos.js'

test('un insumo necesita nombre y unidad base; el costo es opcional', () => {
  assert.deepEqual(validarInsumo({ nombre: ' Café ', unidad: 'g', costo: '24' }), { insumo: { nombre: 'Café', unidad: 'g', costo_referencia_clp: 24 } })
  assert.deepEqual(validarInsumo({ nombre: 'Vaso', unidad: 'u', costo: '' }), { insumo: { nombre: 'Vaso', unidad: 'u' } })
  assert.ok(validarInsumo({ nombre: '', unidad: 'g' }).error)
  assert.ok(validarInsumo({ nombre: 'x', unidad: 'kg' }).error)
  assert.ok(validarInsumo({ nombre: 'x', unidad: 'g', costo: '-1' }).error)
})

test('pegar varios insumos: separa lo válido, explica lo que no, y rechaza kilos y litros', () => {
  const r = parsearInsumos('Café; g; 24\nLeche;ml;1,2\nVasos chicos\tu\n\nHarina; kg\nAzúcar; gramos\nSal; xx')
  assert.deepEqual(r.insumos.map((i) => [i.nombre, i.unidad, i.costo_referencia_clp ?? null]), [['Café', 'g', 24], ['Leche', 'ml', 1.2], ['Vasos chicos', 'u', null], ['Azúcar', 'g', null]])
  assert.equal(r.errores.length, 2)
  assert.match(r.errores[0], /Línea 5.*gramos.*no kilos/)
  assert.match(r.errores[1], /Línea 7/)
})
