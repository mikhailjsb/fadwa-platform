import test from 'node:test'
import assert from 'node:assert/strict'
import {
  textoVariacion, textoVsFadwa, textoAlertaPrecio, resumenDescubrimiento, nivelMasAlto,
  textoParidad, textoPosicion, resumenVigilancia, resumenAprobacion, fuentesPorAprobar,
  textoTramo, textoHashtag,
} from '../lib/competencia.js'

test('la variación se lee en palabras y nunca se inventa', () => {
  assert.equal(textoVariacion(-16.7), '−16,7 %')
  assert.equal(textoVariacion(5.2), '+5,2 %')
  assert.equal(textoVariacion(0), 'sin cambios')
  for (const sin of [null, undefined, NaN]) assert.equal(textoVariacion(sin), '—')
})

test('la comparación con Fadwa dice quién cobra más', () => {
  assert.equal(textoVsFadwa(-6.2), 'cobra 6,2 % menos que Fadwa')
  assert.equal(textoVsFadwa(3.1), 'cobra 3,1 % más que Fadwa')
  assert.equal(textoVsFadwa(0), 'mismo precio que Fadwa')
  assert.match(textoVsFadwa(null), /sin producto equivalente/)
})

test('las alertas dicen competidor, producto, valor anterior y nuevo', () => {
  const t = textoAlertaPrecio({ tipo: 'cambio_precio', competidor: 'Café Norte', producto: 'Latte', variante: '250ml', valor_anterior_clp: 3600, valor_nuevo_clp: 3000, variacion_pct: -16.7 })
  assert.match(t, /Café Norte: Latte 250ml pasó de \$3\.600 a \$3\.000 \(−16,7 %\)/)
  assert.match(textoAlertaPrecio({ tipo: 'nueva_promocion', competidor: 'Café Sur', producto: '2 cafés', valor_nuevo_clp: 5000, vigencia: 'hasta domingo' }), /nueva promoción de 2 cafés a \$5\.000 \(hasta domingo\)/)
})

test('el resumen del descubrimiento y el nivel de una fuente', () => {
  assert.match(resumenDescubrimiento({ estado: 'ejecutada', encontrados: 12, competidores_nuevos: 8, duplicados: 4, fuentes_pendientes: 5 }), /12 negocios: 8 nuevos, 4 ya registrados y 5 fuentes pendientes/)
  assert.match(resumenDescubrimiento({ estado: 'diferida' }), /ocupado/)
  assert.equal(nivelMasAlto([]), 'ok')
  assert.equal(nivelMasAlto([{ nivel: 'atencion' }]), 'atencion')
  assert.equal(nivelMasAlto([{ nivel: 'atencion' }, { nivel: 'bloqueo' }]), 'bloqueo')
})

test('paridad y posición de mercado en palabras', () => {
  assert.equal(textoParidad(6.2), '+6,2 %')
  assert.equal(textoParidad(-3), '−3,0 %')
  assert.equal(textoParidad(0), 'alineada')
  assert.equal(textoParidad(null), '—')
  assert.equal(textoPosicion('sobre_mercado'), 'sobre el mercado')
  assert.equal(textoPosicion('bajo_mercado'), 'bajo el mercado')
  assert.equal(textoPosicion('alineado'), 'alineada')
})

test('textoTramo y textoHashtag', () => {
  assert.equal(textoTramo({ dia: 'martes', hora: '10:00', publicaciones: 24, porcentaje: 88.9 }), 'martes 10:00 · 24 publicaciones (88,9 %)')
  assert.equal(textoTramo({ dia: 'sábado', hora: '18:00', publicaciones: 1, porcentaje: 3.7 }), 'sábado 18:00 · 1 publicación (3,7 %)')
  assert.equal(textoHashtag({ hashtag: '#kuchen', conteo: 8, variacion_pct: null }), '#kuchen · 8 veces · nuevo')
  assert.equal(textoHashtag({ hashtag: '#navidad', conteo: 6, variacion_pct: 50 }), '#navidad · 6 veces · +50 %')
})

test('resumenVigilancia cuenta fuentes, competidores nuevos, pendientes y avisos', () => {
  assert.equal(resumenVigilancia(null), '')
  assert.equal(resumenVigilancia({ fuentes_sincronizadas: 1, descubrimiento: [], errores: [], fuentes_pendientes_de_aprobacion: 0 }), '1 fuente revisada.')
  assert.equal(
    resumenVigilancia({ fuentes_sincronizadas: 3, descubrimiento: [{ competidores_nuevos: 2 }, { competidores_nuevos: 1 }], errores: ['x'], fuentes_pendientes_de_aprobacion: 4 }),
    '3 fuentes revisadas · 3 competidores nuevos · 4 por aprobar. 1 aviso (una fuente no respondió)')
})

test('resumenAprobacion y fuentesPorAprobar', () => {
  assert.equal(resumenAprobacion({ aprobadas: 1, rechazadas: [] }), '1 fuente aprobada.')
  assert.equal(resumenAprobacion({ aprobadas: 5, rechazadas: [{}, {}] }), '5 fuentes aprobadas, 2 no se pudo aprobar.')
  const fs = [
    { estado: 'pendiente', registrado_por: 'sistema:vigilancia-mercado' },
    { estado: 'pendiente', registrado_por: 'u-ger' },
    { estado: 'aprobada', registrado_por: 'sistema:vigilancia-mercado' },
  ]
  assert.equal(fuentesPorAprobar(fs).length, 1)
})
