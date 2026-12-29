import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { SECCIONES_GESTION } from '../lib/navegacion.js'
import { seccionDePestanaGestion, pilaresPara } from '../lib/roles.js'

const raiz = path.dirname(fileURLToPath(import.meta.url))

test('Seguridad es pestaña de Sistema junto a Integraciones (sin menú lateral nuevo)', () => {
  const sistema = SECCIONES_GESTION.find((s) => s.id === 'sistema')
  assert.ok(sistema)
  const ids = sistema.pestanas.map(([id]) => id)
  assert.deepEqual(ids, ['operabilidad', 'formato', 'seguridad'])
  assert.equal(sistema.pestanas.find(([id]) => id === 'seguridad')[1], 'Seguridad')
  assert.equal(seccionDePestanaGestion('seguridad'), 'sistema')
})

test('el pilar Administración enlaza Seguridad solo a roles con permiso', () => {
  const admin = pilaresPara(['administracion'])
  const adm = admin.find((p) => p.id === 'administracion')
  assert.ok(adm.items.some((i) => i.id === 'seguridad'))

  const caja = pilaresPara(['caja'])
  const sin = caja.find((p) => p.id === 'administracion')
  assert.ok(!sin || !sin.items.some((i) => i.id === 'seguridad'))
})

test('el panel Seguridad usa textos en español chileno y sin códigos internos', () => {
  const src = readFileSync(path.join(raiz, '../app/gestion/seguridad.js'), 'utf8')
  assert.match(src, /Seguridad del canal público/)
  assert.match(src, /Sin anomalías críticas en la última hora/)
  assert.match(src, /Intentos bloqueados \(24h\)/)
  assert.match(src, /Fallos de PIN \(24h\)/)
  assert.match(src, /IPs en bloqueo activo/)
  assert.match(src, /Tráfico fuera de Ñuble\/CL/)
  assert.match(src, /Feed de eventos de seguridad/)
  assert.match(src, /Bloquear IP/)
  assert.match(src, /Desbloquear/)
  assert.match(src, /Estado de capas de protección/)
  assert.match(src, /Defensa autónoma activa/)
  assert.match(src, /Auto-bloqueo IP/)
  assert.match(src, /Geo bloqueado/)
  assert.match(src, /Circuit breaker mesa/)
  assert.match(src, /Saturación sucursal/)
  assert.match(src, /Auto-ban progresivo/)
  assert.match(src, /Países permitidos/)
  assert.match(src, /Tope QR impagos\/sucursal/)
  assert.match(src, /seg-paginacion/)
  assert.match(src, /seg-defensa-autonoma/)
  assert.doesNotMatch(src, /\bRF-\d+/)
  assert.doesNotMatch(src, /\bADR-\d+/)
  assert.doesNotMatch(src, /\bT-\d+/)
  assert.doesNotMatch(src, /infinite|IntersectionObserver/)
})

test('page.js monta PanelSeguridad en la pestaña seguridad', () => {
  const src = readFileSync(path.join(raiz, '../app/gestion/page.js'), 'utf8')
  assert.match(src, /PanelSeguridad/)
  assert.match(src, /pestana === 'seguridad'/)
  assert.match(src, /\['seguridad', 'Seguridad'\]/)
})
