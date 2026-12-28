#!/usr/bin/env node
/**
 * T-86: exporta PNG reales vía Canvas 2D (sin foreignObject).
 * Artefactos:
 *   /opt/cursor/artifacts/atril-png-frente-fixed.png
 *   /opt/cursor/artifacts/atril-png-doble-fixed.png
 *   /opt/cursor/artifacts/triptico-png-fixed.png
 */
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'
import { build } from '../frontend/node_modules/esbuild/lib/main.js'

const require = createRequire(import.meta.url)
const { chromium } = require(join(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/playwright'))
const QRCode = require(join(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/qrcode'))

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const outDir = '/opt/cursor/artifacts'
mkdirSync(outDir, { recursive: true })

async function svgData(url) {
  const svg = await QRCode.toString(url, {
    type: 'svg', margin: 2, width: 280, errorCorrectionLevel: 'M',
    color: { dark: '#000000', light: '#FFFFFF' },
  })
  return `data:image/svg+xml;base64,${Buffer.from(svg, 'utf8').toString('base64')}`
}

const qrFrente = await svgData('https://cafeteriafadwa.com/carta.html?m=demo')
const qrReverso = await svgData('https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac')

// Bundle canvas exporter for the browser
const bundlePath = join(outDir, 'render_impresion_bundle.js')
await build({
  entryPoints: [join(root, 'frontend/lib/render_impresion_canvas.js')],
  bundle: true,
  format: 'iife',
  globalName: 'ImpresionPng',
  outfile: bundlePath,
  platform: 'browser',
  target: ['chrome120'],
})
const bundle = readFileSync(bundlePath, 'utf8')

const html = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"/><title>PNG canvas T-86</title></head>
<body>
<script>${bundle}</script>
<script type="module">
const {
  exportarImpresionPng,
  DEFAULTS_PLANTILLA,
} = (() => {
  // IIFE exposes ImpresionPng
  return window.ImpresionPng
})()

const plantilla = {
  ...Object.fromEntries(Object.entries(ImpresionPng).length ? [] : []),
}

async function blobToB64(blob) {
  const buf = new Uint8Array(await blob.arrayBuffer())
  let binary = ''
  const chunk = 0x8000
  for (let i = 0; i < buf.length; i += chunk) {
    binary += String.fromCharCode(...buf.subarray(i, i + chunk))
  }
  return btoa(binary)
}

window.__run = async () => {
  const api = window.ImpresionPng
  const base = {
    plantilla: undefined, // fusionar defaults inside
    mesa: 'Mesa 1',
    pin: '4829',
    pieMarca: 'Cafetería Fadwa · RUT 76.000.009-7',
    qrFrente: ${JSON.stringify(qrFrente)},
    qrReverso: ${JSON.stringify(qrReverso)},
    qrCarta: ${JSON.stringify(qrFrente)},
    qrResenas: ${JSON.stringify(qrReverso)},
    returnBlob: true,
  }

  const frente = await api.exportarImpresionPng({
    ...base, tipo: 'atril', formatoPapel: 'a6_frente',
    nombre: 'atril-png-frente-fixed.png',
  })
  const doble = await api.exportarImpresionPng({
    ...base, tipo: 'atril', formatoPapel: 'a4_doble',
    nombre: 'atril-png-doble-fixed.png',
  })
  const triptico = await api.exportarImpresionPng({
    ...base, tipo: 'triptico', modoVista: 'ambas',
    nombre: 'triptico-png-fixed.png',
  })

  return {
    frente: { meta: { width: frente.width, height: frente.height, size: frente.blob.size, formato: frente.formato }, b64: await blobToB64(frente.blob) },
    doble: { meta: { width: doble.width, height: doble.height, size: doble.blob.size, formato: doble.formato }, b64: await blobToB64(doble.blob) },
    triptico: { meta: { width: triptico.width, height: triptico.height, size: triptico.blob.size, formato: triptico.formato }, b64: await blobToB64(triptico.blob) },
  }
}
window.__ready = true
</script>
</body></html>`

writeFileSync(join(outDir, 'atril-png-canvas-verif.html'), html)

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
page.on('pageerror', (e) => console.error('PAGEERROR', e.message))
await page.setContent(html, { waitUntil: 'load' })
await page.waitForFunction(() => window.__ready === true, null, { timeout: 15000 })
const out = await page.evaluate(async () => window.__run())

function save(name, b64, expectW, expectH) {
  const path = join(outDir, name)
  const buf = Buffer.from(b64, 'base64')
  if (buf[0] !== 0x89 || buf[1] !== 0x50) throw new Error(`${name} no es PNG`)
  writeFileSync(path, buf)
  return path
}

const checks = [
  ['atril-png-frente-fixed.png', out.frente, 1240, 1754],
  ['atril-png-doble-fixed.png', out.doble, 2480, 1754],
  ['triptico-png-fixed.png', out.triptico, 2550, 3940],
]

const paths = {}
for (const [name, data, w, h] of checks) {
  if (data.meta.width !== w || data.meta.height !== h) {
    console.error('FAIL dims', name, data.meta, 'expected', w, h)
    process.exit(1)
  }
  if (data.meta.size < 20_000) {
    console.error('FAIL too small', name, data.meta)
    process.exit(1)
  }
  paths[name] = save(name, data.b64, w, h)
}

async function varianceOf(b64) {
  return page.evaluate(async (b64inner) => {
    const img = new Image()
    img.src = 'data:image/png;base64,' + b64inner
    await new Promise((res, rej) => { img.onload = res; img.onerror = rej })
    const c = document.createElement('canvas')
    c.width = img.width; c.height = img.height
    const ctx = c.getContext('2d')
    ctx.drawImage(img, 0, 0)
    const { data } = ctx.getImageData(0, 0, Math.min(c.width, 800), Math.min(c.height, 600))
    let sum = 0; let sum2 = 0; let n = 0
    for (let i = 0; i < data.length; i += 16 * 4) {
      const v = data[i] + data[i + 1] + data[i + 2]
      sum += v; sum2 += v * v; n += 1
    }
    const mean = sum / n
    return { mean, variance: sum2 / n - mean * mean }
  }, b64)
}

for (const [name, data] of [['frente', out.frente], ['doble', out.doble], ['triptico', out.triptico]]) {
  const v = await varianceOf(data.b64)
  if (v.variance < 400) {
    console.error('FAIL flat', name, v)
    process.exit(1)
  }
  data.meta.variance = v.variance
}

await browser.close()
console.log(JSON.stringify({ ok: true, paths, frente: out.frente.meta, doble: out.doble.meta, triptico: out.triptico.meta }, null, 2))
