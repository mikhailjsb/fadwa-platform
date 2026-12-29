import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  gruposBodegaVisibles,
  grupoDePestanaBodega,
  seccionesGestionVisibles,
  leerParamsGestion,
  leerParamsBodega,
  pestanaEsSimulacion,
  GRUPOS_BODEGA,
  SECCIONES_GESTION,
} from '../lib/navegacion.js'

test('bodega se organiza en como máximo 5 grupos operativos más el laboratorio (simulaciones)', () => {
  assert.ok(GRUPOS_BODEGA.filter((g) => g.id !== 'laboratorio').length <= 5)
  assert.deepEqual(GRUPOS_BODEGA.find((g) => g.id === 'laboratorio').pestanas.map(([id]) => id), ['descongelacion'])
  for (const g of GRUPOS_BODEGA) assert.ok(g.pestanas.length <= 6)
})

test('grupos de bodega filtran pestañas del rol sin perder ids', () => {
  const admin = [
    'existencias', 'registro', 'recibir', 'contar', 'temperaturas', 'descongelacion', 'recetas', 'insumos',
    'reportes', 'abastecimiento', 'pedir', 'compras', 'pagar', 'aprobar', 'precios', 'correcciones',
  ]
  const grupos = gruposBodegaVisibles(admin)
  assert.equal(grupos.length, 6)
  const ids = grupos.flatMap((g) => g.pestanas.map(([id]) => id))
  assert.deepEqual(ids.sort(), [...admin].sort())
  assert.equal(grupoDePestanaBodega('precios'), 'compras')
  assert.equal(grupoDePestanaBodega('correcciones'), 'alertas')
})

test('caja en bodega no ve compras ni alertas', () => {
  const caja = ['existencias', 'registro', 'recibir', 'contar', 'temperaturas', 'reportes']
  const grupos = gruposBodegaVisibles(caja)
  assert.deepEqual(grupos.map((g) => g.id), ['stock', 'sanitario'])
})

test('gestión separa productivos y simulación por sección', () => {
  assert.ok(SECCIONES_GESTION.length <= 5)
  const todas = [
    'inteligencia', 'inteligencia_salon', 'fidelizacion', 'financiamiento', 'mercado', 'competencia',
    'pasarelas', 'tesoreria', 'credito', 'contabilidad', 'operabilidad', 'seguridad',
  ]
  const secciones = seccionesGestionVisibles(todas)
  assert.deepEqual(secciones.map((s) => s.id), ['finanzas', 'clientes', 'sistema'])
  const sims = secciones.flatMap((s) => s.pestanas.filter(([, , m]) => pestanaEsSimulacion(m)).map(([id]) => id))
  assert.deepEqual(sims.sort(), ['contabilidad', 'credito', 'financiamiento', 'tesoreria'].sort())
  const finanzas = secciones.find((s) => s.id === 'finanzas')
  assert.ok(finanzas.pestanas.some(([id]) => id === 'pasarelas'))
  assert.equal(pestanaEsSimulacion(finanzas.pestanas.find(([id]) => id === 'pasarelas')[2]), false)
  const clientes = secciones.find((s) => s.id === 'clientes')
  assert.equal(clientes.pestanas.find(([id]) => id === 'fidelizacion')[1], 'Fidelización y Club')
})

test('leerParamsGestion y bodega interpretan query de pilares', () => {
  assert.deepEqual(leerParamsGestion('?seccion=finanzas&pestana=tesoreria'), {
    seccion: 'finanzas',
    pestana: 'tesoreria',
  })
  assert.deepEqual(leerParamsGestion('?seccion=sistema'), {
    seccion: 'sistema',
    pestana: 'operabilidad',
  })
  assert.deepEqual(leerParamsGestion(''), {
    seccion: 'clientes',
    pestana: 'inicio',
  })
  assert.deepEqual(leerParamsBodega('?pestana=pagar'), {
    grupo: 'compras',
    pestana: 'pagar',
  })
  // ?grupo= sin pestana entra a la primera hoja del grupo (no a «Qué tengo»).
  assert.deepEqual(leerParamsBodega('?grupo=compras'), { grupo: 'compras', pestana: 'abastecimiento' })
  assert.deepEqual(leerParamsBodega('?grupo=produccion'), { grupo: 'produccion', pestana: 'insumos' })
  assert.deepEqual(leerParamsBodega('?grupo=sanitario'), { grupo: 'sanitario', pestana: 'temperaturas' })
  assert.deepEqual(leerParamsBodega('?grupo=alertas'), { grupo: 'alertas', pestana: 'aprobar' })
  assert.deepEqual(leerParamsBodega('?grupo=stock'), { grupo: 'stock', pestana: 'existencias' })
})

test('cada vista de bodega tiene su línea de ayuda y los nombres son llanos', async () => {
  const { AYUDA_BODEGA } = await import('../lib/navegacion.js')
  for (const g of GRUPOS_BODEGA) for (const [id] of g.pestanas) assert.ok(AYUDA_BODEGA[id] && AYUDA_BODEGA[id].length > 20, `falta ayuda para ${id}`)
  const nombres = GRUPOS_BODEGA.flatMap((g) => g.pestanas.map(([, n]) => n))
  assert.ok(nombres.includes('Recibir compra') && nombres.includes('Pasar a cocina') && nombres.includes('Qué tengo'))
})

test('las hojas de bodega siguen el orden de trabajo y la descongelación no mezcla con las recetas', () => {
  const ids = (g) => GRUPOS_BODEGA.find((x) => x.id === g).pestanas.map(([id]) => id)
  assert.deepEqual(ids('stock'), ['existencias', 'contar', 'recibir', 'registro', 'reportes'])
  assert.deepEqual(ids('compras'), ['abastecimiento', 'pedir', 'compras', 'recibidos', 'pagar', 'precios'])
  assert.deepEqual(ids('produccion'), ['insumos', 'recetas'])
})
