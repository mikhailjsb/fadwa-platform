import test from 'node:test'
import assert from 'node:assert/strict'
import {
  textoPuntaje, textoVariacionPuntaje, textoFiabilidad, textoVsMercado,
  textoVecesHabitual, textoCompartidos, lineasTemasComentarios,
} from '../lib/valoracion.js'
import { resolverSubCompetencia } from '../lib/competencia.js'

test('puntaje y variación en español', () => {
  assert.equal(textoPuntaje({ puntaje: 4.5, total_resenas: 130 }), '4,5 ★ (130 reseñas)')
  assert.equal(textoPuntaje(null), '—')
  assert.equal(textoVariacionPuntaje(0.1), '+0,1')
  assert.equal(textoVariacionPuntaje(-0.3), '−0,3')
  assert.equal(textoVariacionPuntaje(null), 'sin historia')
  assert.match(textoFiabilidad({ poco_fiable: true }), /poco fiable/)
})

test('Fadwa contra el mercado', () => {
  assert.match(textoVsMercado({ puntaje_fadwa: 4.7, puntaje_promedio_competencia: 4.4, competidores_comparados: 5 }), /por encima en 0,3/)
  assert.match(textoVsMercado(null), /Falta/)
})

test('rendimiento y temas de comentarios', () => {
  assert.equal(textoVecesHabitual({ veces_lo_habitual: 27 }), '27 veces lo habitual')
  assert.equal(textoCompartidos({ compartidos_por_100_vistas: 3.3 }), '3,3 compartidos por cada 100 vistas')
  assert.equal(textoCompartidos({ compartidos_por_100_vistas: null }), 'compartidos sin dato')
  const l = lineasTemasComentarios({ total: 2, sentimiento: { positivo: 1, neutro: 0, negativo: 1 }, temas: [{ etiqueta: 'Espera', conteo: 1 }] })
  assert.equal(l[1], 'Espera: 1')
  assert.match(lineasTemasComentarios(null)[0], /Aún no hay/)
})

test('la pestaña Reputación se resuelve', () => {
  assert.equal(resolverSubCompetencia('reputacion'), 'reputacion')
})
