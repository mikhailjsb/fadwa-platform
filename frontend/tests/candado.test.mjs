import test from 'node:test'
import assert from 'node:assert/strict'
import { crearCandado } from '../lib/candado.js'

test('dos disparos seguidos antes de que termine el primero producen UNA sola llamada', async () => {
  const candado = crearCandado()
  let llamadas = 0
  let terminar
  const lenta = () => { llamadas += 1; return new Promise((r) => { terminar = () => r('ok') }) }
  const a = candado.correr(lenta)
  const b = candado.correr(lenta)   // doble toque / F8 + clic antes del re-render
  assert.equal(llamadas, 1)
  terminar()
  assert.equal(await a, 'ok')
  assert.equal(await b, undefined, 'la segunda llamada se ignora (no devuelve el resultado del cobro)')
  assert.equal(llamadas, 1)
})

test('al terminar, el candado se libera y se puede cobrar de nuevo', async () => {
  const candado = crearCandado()
  let n = 0
  await candado.correr(async () => { n += 1 })
  await candado.correr(async () => { n += 1 })
  assert.equal(n, 2)
  assert.equal(candado.tomado, false)
})

test('si el cobro falla, el candado también se libera (se puede reintentar con la misma referencia)', async () => {
  const candado = crearCandado()
  await assert.rejects(() => candado.correr(async () => { throw new Error('sin conexión') }), /sin conexión/)
  assert.equal(candado.tomado, false)
  assert.equal(await candado.correr(async () => 'reintento'), 'reintento')
})

test('el candado se toma de forma síncrona: una segunda llamada en el mismo instante ya lo encuentra tomado', () => {
  const candado = crearCandado()
  candado.correr(() => new Promise(() => {}))
  assert.equal(candado.tomado, true)
})

test('el cobro rápido usa el candado en el botón y en F8/F9', async () => {
  const { readFileSync } = await import('node:fs')
  const fuente = readFileSync(new URL('../app/caja/ticket_pos.js', import.meta.url), 'utf8')
  assert.match(fuente, /crearCandado/)
  assert.equal((fuente.match(/candado\.current\.correr/g) || []).length, 3, 'F8, F9 y cobrarMedio pasan por el mismo candado')
})
