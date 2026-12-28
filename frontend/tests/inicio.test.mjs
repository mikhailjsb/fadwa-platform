import test from 'node:test'
import assert from 'node:assert/strict'
import { resumenMargen, resumenQuiebres, textoIndiceParidad, textoReputacion, textoVentaDia } from '../lib/inicio.js'

test('venta del día frente al promedio de la semana', () => {
  const v = textoVentaDia({ venta_dia_clp: 120000, promedio_semana_clp: 100000 })
  assert.equal(v.tendencia, 'sube')
  assert.match(v.detalle, /\+\$20\.000/)
  assert.equal(textoVentaDia(null).valor, '—')
  assert.equal(textoVentaDia({ venta_dia_clp: 50000, promedio_semana_clp: 80000 }).tendencia, 'baja')
})

test('índice de precios: 100 es alineado', () => {
  assert.match(textoIndiceParidad(null).detalle, /Aún sin precios/)
  assert.match(textoIndiceParidad(100).detalle, /Alineados/)
  assert.match(textoIndiceParidad(108.5).detalle, /más cara .* 8,5 %/)
  assert.match(textoIndiceParidad(95).detalle, /más barata .* 5 %/)
})

test('quiebres, márgenes y reputación', () => {
  assert.deepEqual(resumenQuiebres({ quiebres_stock: [] }), { cuenta: 0, texto: 'Sin quiebres hoy' })
  const q = resumenQuiebres({ quiebres_stock: [{ nombre: 'A' }, { nombre: 'B' }, { nombre: 'C' }, { nombre: 'D' }] })
  assert.equal(q.cuenta, 4); assert.match(q.texto, /A, B, C y 1 más/)
  assert.equal(resumenMargen(null).cuenta, 0)
  assert.match(resumenMargen({ alertas: [{ producto: 'Espresso', caida_pp: 14.5, precio_sugerido_clp: 2780 }] }).texto, /Espresso: −14,5 pts.*\$2\.780/)
  assert.match(textoReputacion(null), /Sin valoraciones/)
  assert.match(textoReputacion({ fadwa_vs_mercado: { puntaje_fadwa: 4.7, puntaje_promedio_competencia: 4.4 } }), /4,7 ★ frente a 4,4 ★.*\+0,3/)
})
