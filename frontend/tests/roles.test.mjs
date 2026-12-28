import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  pantallaInicial,
  pantallasPara,
  pilaresPara,
  pilarActivo,
  hrefDeItem,
  seccionDePestanaGestion,
} from '../lib/roles.js'

test('producción entra a cocina; caja y otros a caja; bodega a bodega', () => {
  assert.equal(pantallaInicial(['produccion']), '/cocina')
  assert.equal(pantallaInicial(['caja', 'produccion']), '/caja')
  assert.equal(pantallaInicial(['gerencia']), '/caja')
  assert.equal(pantallaInicial(['bodega']), '/bodega')
  assert.equal(pantallaInicial(['compras']), '/bodega') // encargado de compras
  assert.equal(pantallaInicial(['supervisor']), '/bodega') // corrige lo recibido y las facturas (RF-071)
  assert.equal(pantallaInicial(), '/caja')
})

test('el menú plano sigue exponiendo solo las pantallas del rol (sin ganar ni perder acceso)', () => {
  assert.deepEqual(pantallasPara(['bodega']).map((p) => p.ruta), ['/bodega'])
  assert.deepEqual(pantallasPara(['caja']).map((p) => p.ruta), ['/caja', '/salon', '/bodega'])
  assert.deepEqual(pantallasPara(['administracion']).map((p) => p.ruta), ['/caja', '/salon', '/cocina', '/bodega', '/efectivo', '/carta', '/gestion', '/accesos'])
  assert.deepEqual(pantallasPara(['gerencia']).map((p) => p.ruta), ['/caja', '/salon', '/cocina', '/bodega', '/efectivo', '/carta', '/gestion'])
  assert.deepEqual(pantallasPara(['finanzas']).map((p) => p.ruta), ['/bodega', '/efectivo', '/gestion'])
  assert.deepEqual(pantallasPara(['auditoria']).map((p) => p.ruta), ['/efectivo', '/gestion'])
  assert.deepEqual(pantallasPara(['compras']).map((p) => p.ruta), ['/bodega', '/efectivo']) // encargado de compras
  assert.deepEqual(pantallasPara(['produccion']).map((p) => p.ruta), ['/cocina', '/bodega']) // cocina pide compras
  assert.deepEqual(pantallasPara([]), [])
})

test('el menú superior muestra como máximo 5 pilares', () => {
  const admin = pilaresPara(['administracion'])
  assert.ok(admin.length <= 5)
  assert.deepEqual(admin.map((p) => p.id), ['operacion', 'catalogo', 'finanzas', 'clientes', 'administracion'])
  for (const pilar of admin) assert.ok(pilar.items.length <= 6, `${pilar.id} tiene demasiados ítems`)
})

test('cada pilar solo muestra destinos que el rol ya podía usar', () => {
  const caja = pilaresPara(['caja'])
  assert.deepEqual(caja.map((p) => p.id), ['operacion', 'catalogo'])
  assert.deepEqual(caja.find((p) => p.id === 'operacion').items.map((i) => i.ruta), ['/caja', '/salon'])
  assert.deepEqual(caja.find((p) => p.id === 'catalogo').items.map((i) => i.ruta), ['/bodega'])

  const auditoria = pilaresPara(['auditoria'])
  const rutas = auditoria.flatMap((p) => p.items.map((i) => i.ruta))
  assert.ok(rutas.includes('/efectivo'))
  assert.ok(rutas.includes('/gestion'))
  assert.ok(!rutas.includes('/caja'))
  assert.ok(!rutas.includes('/accesos'))

  const compras = pilaresPara(['compras'])
  assert.deepEqual(compras.map((p) => p.id), ['catalogo', 'finanzas'])
  assert.ok(compras.find((p) => p.id === 'finanzas').items.some((i) => i.ruta === '/efectivo'))
})

test('/efectivo queda dentro del pilar Finanzas, no como ítem suelto del menú', () => {
  const gerencia = pilaresPara(['gerencia'])
  assert.ok(!gerencia.some((p) => p.items.length === 1 && p.items[0].ruta === '/efectivo' && p.id === 'efectivo'))
  const finanzas = gerencia.find((p) => p.id === 'finanzas')
  assert.ok(finanzas)
  assert.ok(finanzas.items.some((i) => i.ruta === '/efectivo'))
})

test('href y sección activa de /gestion respetan query de pilares', () => {
  const item = { ruta: '/gestion', query: 'seccion=finanzas&pestana=tesoreria' }
  assert.equal(hrefDeItem(item), '/gestion?seccion=finanzas&pestana=tesoreria')
  assert.equal(seccionDePestanaGestion('tesoreria'), 'finanzas')
  assert.equal(seccionDePestanaGestion('fidelizacion'), 'clientes')
  assert.equal(seccionDePestanaGestion('operabilidad'), 'sistema')
  assert.equal(seccionDePestanaGestion('seguridad'), 'sistema')

  const pilares = pilaresPara(['administracion'])
  const finanzas = pilares.find((p) => p.id === 'finanzas')
  const clientes = pilares.find((p) => p.id === 'clientes')
  assert.equal(pilarActivo(finanzas, '/gestion', '?seccion=finanzas&pestana=tesoreria'), true)
  assert.equal(pilarActivo(clientes, '/gestion', '?seccion=finanzas&pestana=tesoreria'), false)
  assert.equal(pilarActivo(clientes, '/gestion', ''), true)
  assert.equal(pilarActivo(finanzas, '/efectivo', ''), true)
})
