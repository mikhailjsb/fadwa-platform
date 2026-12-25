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

test('Referrer-Policy permite origen en peticiones cross-origin (tiles OSM/Carto)', async () => {
  const archivo = pathToFileURL(path.resolve('next.config.mjs')).href
  const conf = (await import(archivo)).default
  const rutas = await conf.headers()
  const globales = rutas.find((r) => r.source === '/(.*)')
  const rp = globales.headers.find((h) => h.key === 'Referrer-Policy')
  assert.equal(rp.value, 'strict-origin-when-cross-origin')
})

test('el front no emite X-Powered-By (poweredByHeader desactivado)', async () => {
  const archivo = pathToFileURL(path.resolve('next.config.mjs')).href
  const conf = (await import(archivo)).default
  assert.equal(conf.poweredByHeader, false)
})
