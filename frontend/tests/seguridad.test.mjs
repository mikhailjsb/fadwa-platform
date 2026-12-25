import assert from 'node:assert/strict'
import test from 'node:test'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

// next.config.mjs exporta el objeto de configuración; comprobamos Permissions-Policy
// sin arrancar Next (el retiro por cámara QR en /caja necesita camera=(self)).
test('Permissions-Policy del front permite cámara propia y deniega el resto', async () => {
  const archivo = pathToFileURL(path.resolve('next.config.mjs')).href
  const conf = (await import(archivo)).default
  const rutas = await conf.headers()
  const globales = rutas.find((r) => r.source === '/(.*)')
  assert.ok(globales, 'debe haber cabeceras globales')
  const pp = globales.headers.find((h) => h.key === 'Permissions-Policy')
  assert.equal(pp.value, 'camera=(self), microphone=(), geolocation=(), payment=(), usb=()')
})

test('Referrer-Policy permite origen en peticiones cross-origin (tiles OSM/Esri)', async () => {
  const archivo = pathToFileURL(path.resolve('next.config.mjs')).href
  const conf = (await import(archivo)).default
  const rutas = await conf.headers()
  const globales = rutas.find((r) => r.source === '/(.*)')
  const rp = globales.headers.find((h) => h.key === 'Referrer-Policy')
  assert.equal(rp.value, 'strict-origin-when-cross-origin')
})

test('CSP img-src permite OSM y Esri y excluye CARTO', async () => {
  const prev = process.env.NODE_ENV
  process.env.NODE_ENV = 'production'
  try {
    const archivo = pathToFileURL(path.resolve('next.config.mjs')).href
    // Reimport fresco: next.config lee NODE_ENV al cargar el módulo.
    const conf = (await import(`${archivo}?csp=${Date.now()}`)).default
    const rutas = await conf.headers()
    const globales = rutas.find((r) => r.source === '/(.*)')
    const csp = globales.headers.find((h) => h.key === 'Content-Security-Policy')
    assert.ok(csp, 'CSP debe existir en producción')
    assert.match(csp.value, /img-src[^;]*https:\/\/tile\.openstreetmap\.org/)
    assert.match(csp.value, /img-src[^;]*https:\/\/\*\.tile\.openstreetmap\.org/)
    assert.match(csp.value, /img-src[^;]*https:\/\/server\.arcgisonline\.com/)
    assert.doesNotMatch(csp.value, /cartocdn/)
    assert.doesNotMatch(csp.value, /basemaps\.carto/)
  } finally {
    process.env.NODE_ENV = prev
  }
})

test('el front no emite X-Powered-By (poweredByHeader desactivado)', async () => {
  const archivo = pathToFileURL(path.resolve('next.config.mjs')).href
  const conf = (await import(archivo)).default
  assert.equal(conf.poweredByHeader, false)
})
