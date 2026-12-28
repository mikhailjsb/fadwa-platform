import test from 'node:test'
import assert from 'node:assert/strict'
import { textoCaida, textoInsumo, textoSugerencia } from '../lib/alerta_margen.js'

test('textos de la alerta de margen', () => {
  assert.equal(textoCaida({ margen_antes_pct: 66.5, margen_ahora_pct: 52, caida_pp: 14.5 }), 'Margen 66,5 % → 52 % (−14,5 pts)')
  assert.equal(textoInsumo({ nombre: 'Café', variacion_pct: 60 }), 'Café (+60 %)')
  assert.equal(textoInsumo({ nombre: 'Leche', variacion_pct: null }), 'Leche')
  assert.match(textoSugerencia({ precio_sugerido_clp: null }), /Sin precio sugerido/)
  assert.match(textoSugerencia({ precio_sugerido_clp: 2900, mediana_mercado_clp: null }), /sin referencia de competencia/)
  assert.match(textoSugerencia({ precio_sugerido_clp: 2900, mediana_mercado_clp: 3000, sugerido_dentro_de_mercado: true }), /dentro de mercado/)
  assert.match(textoSugerencia({ precio_sugerido_clp: 3500, mediana_mercado_clp: 3000, sugerido_dentro_de_mercado: false }), /sobre el mercado/)
})
