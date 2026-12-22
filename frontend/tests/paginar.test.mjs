import test from 'node:test'
import assert from 'node:assert/strict'
import { paginar } from '../lib/paginar.js'

const xs = Array.from({ length: 40 }, (_, i) => i)
test('primera página y rango', () => {
  const p = paginar(xs, 1, 15)
  assert.equal(p.items.length, 15); assert.equal(p.paginas, 3); assert.equal(p.desde, 1); assert.equal(p.hasta, 15)
})
test('última página parcial y página fuera de rango se acota', () => {
  const p = paginar(xs, 99, 15)
  assert.equal(p.pagina, 3); assert.equal(p.items.length, 10); assert.equal(p.hasta, 40)
})
test('lista vacía', () => {
  const p = paginar([], 1)
  assert.equal(p.paginas, 1); assert.equal(p.desde, 0); assert.deepEqual(p.items, [])
})
