import test from 'node:test'
import assert from 'node:assert/strict'
import { MODOS, menuPara, ubicacion, migas, hrefDe } from '../lib/menu.js'

const ids = (menu) => menu.flatMap((m) => m.items.map((i) => i.id))

test('la caja ve Operación en vivo y solo Bodega de Gestión; nada de Laboratorio ni de finanzas', () => {
  const m = menuPara(['caja'])
  assert.deepEqual(m.map((x) => x.id), ['operacion', 'gestion'])
  assert.deepEqual(ids(m), ['caja', 'salon', 'bodega'])
})

test('gerencia ve los dos modos y el laboratorio plegado', () => {
  const m = menuPara(['gerencia'])
  assert.deepEqual(m.map((x) => x.id), ['operacion', 'gestion', 'laboratorio'])
  assert.equal(m.find((x) => x.id === 'laboratorio').plegado, true)
})

test('profundidad máxima de 2 niveles: los hijos no tienen hijos', () => {
  for (const m of MODOS) for (const it of m.items) for (const h of it.hijos || []) assert.equal(h.hijos, undefined)
})

test('ningún ítem repite id y todo hijo conserva una ruta existente', () => {
  const todos = MODOS.flatMap((m) => m.items.flatMap((i) => [i, ...(i.hijos || [])]))
  const vistos = new Set()
  for (const x of todos) { assert.ok(!vistos.has(x.id), x.id); vistos.add(x.id) }
  const rutas = new Set(['/caja', '/salon', '/cocina', '/carta', '/bodega', '/gestion', '/efectivo', '/accesos'])
  for (const x of todos.filter((t) => t.ruta)) assert.ok(rutas.has(x.ruta), x.ruta)
})

test('las simulaciones salen del menú de trabajo y quedan solo en el laboratorio, sin nivel intermedio', () => {
  const m = menuPara(['gerencia'])
  const trabajo = m.filter((x) => x.id !== 'laboratorio').flatMap((x) => x.items.flatMap((i) => (i.hijos || [i]).map((h) => h.query || ''))).join(' ')
  for (const sim of ['pestana=contabilidad', 'pestana=tesoreria', 'pestana=financiamiento', 'pestana=credito', 'pestana=descongelacion']) assert.ok(!trabajo.includes(sim), sim)
  const lab = m.find((x) => x.id === 'laboratorio')
  assert.equal(lab.items.length, 5)
  assert.ok(lab.items.every((i) => !i.hijos), 'los 5 módulos cuelgan directo del Laboratorio')
  const q = lab.items.map((i) => i.query).join(' ')
  for (const sim of ['contabilidad', 'tesoreria', 'financiamiento', 'credito', 'descongelacion']) assert.ok(q.includes(sim), sim)
})

test('un ítem con hijos hereda la ruta del primero visible según el rol', () => {
  const finanzas = menuPara(['compras']).find((m) => m.id === 'gestion').items.find((i) => i.id === 'finanzas')
  assert.equal(finanzas.hijos.length, 1)          // compras solo ve Efectivo y cortes
  assert.equal(hrefDe(finanzas), '/efectivo')
})

test('ubicación y migas: /gestion con ?pestana= elige el hijo exacto', () => {
  const m = menuPara(['gerencia'])
  const u = ubicacion(m, '/gestion', '?seccion=clientes&pestana=competencia')
  assert.equal(u.hijo.id, 'int-competencia')
  assert.deepEqual(migas(u), ['Gestión y estrategia', 'Inteligencia comercial', 'Competencia y reputación'])
  assert.equal(ubicacion(m, '/gestion', '?seccion=finanzas&pestana=contabilidad').modo.id, 'laboratorio')
})

test('en operación en vivo no hay migas (pantalla limpia) y /bodega?grupo= se ubica', () => {
  const m = menuPara(['gerencia'])
  assert.deepEqual(migas(ubicacion(m, '/caja', '')), [])
  assert.equal(ubicacion(m, '/bodega', '?grupo=compras').hijo.id, 'bodega-compras')
  assert.equal(ubicacion(m, '/bodega', '').item.id, 'bodega')
})

test('sin rol no hay menú', () => {
  assert.deepEqual(menuPara([]), [])
})

test('los grupos de Bodega del menú existen y cada uno entra a una hoja real', async () => {
  const { GRUPOS_BODEGA, pestanaPorDefectoBodega } = await import('../lib/navegacion.js')
  const bodega = MODOS.find((m) => m.id === 'gestion').items.find((i) => i.id === 'bodega')
  for (const h of bodega.hijos) {
    const q = new URLSearchParams(h.query)
    const id = q.get('grupo')
    const pestana = q.get('pestana')
    assert.ok(GRUPOS_BODEGA.some((g) => g.id === id && g.pestanas.length > 0), h.id)
    assert.equal(pestana, pestanaPorDefectoBodega(id), `${h.id} debe llevar pestana por defecto`)
  }
  assert.equal(ubicacion(menuPara(['gerencia']), '/bodega', '?grupo=compras').hijo.id, 'bodega-compras')
  const lab = MODOS.find((m) => m.id === 'laboratorio').items.find((i) => i.id === 'lab-descongelacion')
  assert.equal(new URLSearchParams(lab.query).get('grupo'), 'laboratorio')
})

test('cada rol solo ve en Bodega los grupos que su pantalla le abre (el enlace no cae en otra vista)', () => {
  const grupos = (roles) => menuPara(roles).flatMap((m) => m.items).find((i) => i.id === 'bodega').hijos.map((h) => new URLSearchParams(h.query).get('grupo'))
  assert.deepEqual(grupos(['caja']), ['stock', 'sanitario'])
  assert.deepEqual(grupos(['bodega']), ['stock', 'compras', 'sanitario'])
  assert.deepEqual(grupos(['compras']), ['stock', 'compras', 'sanitario'])
  assert.deepEqual(grupos(['supervisor']), ['stock', 'sanitario', 'alertas'])
  assert.deepEqual(grupos(['gerencia']), ['stock', 'compras', 'produccion', 'sanitario', 'alertas'])
})

test('Accesos y roles solo aparece para la administración de la plataforma', () => {
  const sis = (opts) => menuPara(['administracion'], opts).flatMap((m) => m.items).find((i) => i.id === 'sistema')?.hijos.map((h) => h.id) || []
  assert.ok(!sis({}).includes('sis-accesos'))
  assert.ok(sis({ adminPlataforma: true }).includes('sis-accesos'))
})

test('Nubox y personal solo se ofrece a quien el servicio se lo abre (finanzas, gerencia, auditoría)', () => {
  const lab = (roles) => (menuPara(roles).find((m) => m.id === 'laboratorio')?.items || []).map((i) => i.id)
  assert.ok(!lab(['administracion']).includes('lab-contabilidad'))
  for (const r of ['finanzas', 'gerencia', 'auditoria']) assert.ok(lab([r]).includes('lab-contabilidad'), r)
})
