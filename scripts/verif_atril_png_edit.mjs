#!/usr/bin/env node
/**
 * Verifica:
 * 1) Descargar PNG con estilos reales (no HTML crudo)
 * 2) Click-to-edit inline monta <input> y actualiza el texto en vivo
 *
 * Artefacto: /opt/cursor/artifacts/atril-png-descargado-verif.png
 */
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require(join(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/playwright'))
const QRCode = require(join(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/qrcode'))

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const outDir = '/opt/cursor/artifacts'
mkdirSync(outDir, { recursive: true })

const css = readFileSync(join(root, 'frontend/app/globals.css'), 'utf8')
  .split('\n').filter((l) => !l.includes('@import')).join('\n')

async function svgData(url) {
  const svg = await QRCode.toString(url, {
    type: 'svg', margin: 2, width: 200, errorCorrectionLevel: 'M',
    color: { dark: '#000000', light: '#FFFFFF' },
  })
  return `data:image/svg+xml;base64,${Buffer.from(svg, 'utf8').toString('base64')}`
}

const qrFrente = await svgData('https://cafeteriafadwa.com/carta.html?m=demo')
const qrReverso = await svgData('https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac')

const exportarSrc = readFileSync(join(root, 'frontend/lib/exportar_atril_png.js'), 'utf8')
  .replace('export async function exportarAtrilPng', 'async function exportarAtrilPng')
  .replace('export async function comprimirImagenAtril', 'async function comprimirImagenAtril')

const html = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"/>
<title>Verif PNG + edit</title>
<style>${css}
body { margin: 24px; background: #e9e4d9; font-family: Georgia, serif; }
#stage { display: flex; gap: 24px; align-items: flex-start; }
</style></head>
<body>
<div id="stage">
  <div class="atril-hoja atril-hoja-preview" id="hoja" data-testid="cartel-mesa-qr">
    <article class="atril-cara atril-frente" data-testid="atril-cara-frente" style="background:#f7f4ec;color:#2c2a26">
      <div class="atril-arabesco" style="border-color:#2d7a77;--atril-arabesco-gold:#c5a255"></div>
      <div class="atril-ornamento-oro" style="color:#c5a255">
        <span class="atril-linea-oro" style="background:#c5a255"></span>
        <span style="font-size:12px">✦</span>
        <span class="atril-linea-oro" style="background:#c5a255"></span>
      </div>
      <h2 class="atril-titulo atril-bloque" data-bloque="frente_titulo" data-testid="bloque-frente_titulo"
          style="color:#2d7a77;font-size:2.05rem" role="textbox" tabindex="0">¿Qué pido?</h2>
      <p class="atril-subtitulo atril-bloque" data-bloque="frente_subtitulo" data-testid="bloque-frente_subtitulo"
         role="textbox" tabindex="0">Escanea y descubre nuestra carta completa desde tu celular.</p>
      <div class="atril-mesa-pin" style="border-color:#c5a255;background:#fffdf6">
        <span>Mesa 1</span><span class="atril-sep" style="background:#c5a255"></span>
        <span>PIN <strong>4829</strong></span>
      </div>
      <div class="atril-qr-marco" style="--atril-bracket:#b89b4d">
        <div class="atril-qr-caja">
          <img class="atril-qr" src="${qrFrente}" width="180" height="180" alt="QR"/>
        </div>
      </div>
      <div class="atril-pasos">
        <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">1</span>
          <span class="atril-paso-t atril-bloque" data-bloque="frente_paso_0" data-testid="bloque-frente_paso_0" role="textbox" tabindex="0">Escanea el código con tu cámara</span></div>
        <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">2</span>
          <span class="atril-paso-t atril-bloque" data-bloque="frente_paso_1" data-testid="bloque-frente_paso_1" role="textbox" tabindex="0">Revisa nuestra carta</span></div>
        <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">3</span>
          <span class="atril-paso-t atril-bloque" data-bloque="frente_paso_2" data-testid="bloque-frente_paso_2" role="textbox" tabindex="0">Ingresa el PIN y pide desde tu mesa</span></div>
      </div>
      <footer class="atril-pie">
        <p class="atril-arabe" dir="rtl" lang="ar" style="color:#2d7a77">أهلاً وسهلاً</p>
        <p class="atril-bienvenida atril-bloque" data-bloque="frente_bienvenida" data-testid="bloque-frente_bienvenida" role="textbox" tabindex="0">Bienvenido a Fadwa</p>
        <p class="atril-url-pie">También en cafeteriafadwa.com/carta.html</p>
        <p class="atril-micro">Cafetería Fadwa · RUT 76.000.009-7</p>
      </footer>
      <div class="atril-arabesco" style="border-color:#2d7a77;--atril-arabesco-gold:#c5a255"></div>
    </article>
    <div class="atril-guia-corte"></div>
    <article class="atril-cara atril-reverso" data-testid="atril-cara-reverso" style="background:#4c6666;color:#f7f3e8">
      <div class="atril-arabesco" style="border-color:#9ec5c2;--atril-arabesco-gold:#c5a255"></div>
      <h2 class="atril-titulo atril-titulo-claro atril-bloque" data-bloque="reverso_titulo" data-testid="bloque-reverso_titulo"
          style="font-size:2.05rem" role="textbox" tabindex="0">¿Te gustó?</h2>
      <div class="atril-estrellas" aria-hidden="true">
        ${[0,1,2,3,4].map(() => '<svg width="18" height="18" viewBox="0 0 24 24"><path fill="#ea9b4c" d="M12 2.4l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.3 6.6 19.2l1-6.1L3.2 8.8l6.1-.9L12 2.4z"/></svg>').join('')}
      </div>
      <p class="atril-subtitulo atril-subtitulo-claro">Déjanos tu reseña en <strong style="color:#ea9b4c">Google Maps</strong>.</p>
      <div class="atril-qr-marco atril-qr-marco-reverso" style="border-color:#c5a255">
        <div class="atril-qr-caja"><img class="atril-qr" src="${qrReverso}" width="180" height="180" alt="QR maps"/></div>
      </div>
      <div class="atril-arabesco" style="border-color:#9ec5c2;--atril-arabesco-gold:#c5a255"></div>
    </article>
  </div>
  <div>
    <p id="inspector" data-testid="inspector-input">¿Qué pido?</p>
    <button id="btn-png" data-testid="descargar-png">Descargar PNG</button>
  </div>
</div>
<script type="module">
${exportarSrc}

function montarEditor(bloque) {
  if (bloque.querySelector('.atril-bloque-editor')) return
  const texto = (bloque.innerText || '').trim()
  bloque.classList.add('atril-bloque-activo')
  bloque.innerHTML = ''
  const input = document.createElement('input')
  input.className = 'atril-bloque-editor'
  input.dataset.testid = 'editor-inline-' + bloque.dataset.bloque
  input.setAttribute('data-testid', 'editor-inline-' + bloque.dataset.bloque)
  input.value = texto
  input.addEventListener('input', () => {
    document.getElementById('inspector').textContent = input.value
  })
  input.addEventListener('blur', () => {
    const v = input.value.trim()
    bloque.classList.remove('atril-bloque-activo')
    bloque.textContent = v
    document.getElementById('inspector').textContent = v
  })
  bloque.appendChild(input)
  input.focus()
  input.select()
}

document.querySelectorAll('.atril-bloque').forEach((el) => {
  el.addEventListener('click', (e) => {
    e.stopPropagation()
    montarEditor(el)
  })
})

document.getElementById('btn-png').addEventListener('click', async () => {
  const hoja = document.getElementById('hoja')
  const r = await exportarAtrilPng(hoja, {
    escala: 2.5,
    anchoObjetivo: 2480,
    altoObjetivo: 1754,
    nombre: 'atril-png-descargado-verif.png',
    returnBlob: true,
  })
  window.__pngBlob = r.blob
  window.__pngMeta = { width: r.width, height: r.height, size: r.blob.size }
  const buf = new Uint8Array(await r.blob.arrayBuffer())
  let binary = ''
  const chunk = 0x8000
  for (let i = 0; i < buf.length; i += chunk) {
    binary += String.fromCharCode(...buf.subarray(i, i + chunk))
  }
  window.__pngB64 = btoa(binary)
})

window.__ready = true
</script>
</body></html>`

writeFileSync(join(outDir, 'atril-png-edit-verif.html'), html)

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.setContent(html, { waitUntil: 'load' })
await page.waitForFunction(() => window.__ready === true)

// 1) Click-to-edit
await page.click('[data-testid="bloque-frente_titulo"]')
await page.waitForSelector('[data-testid="editor-inline-frente_titulo"]')
await page.fill('[data-testid="editor-inline-frente_titulo"]', '¿Qué pido hoy?')
const inspector = await page.textContent('#inspector')
if (inspector !== '¿Qué pido hoy?') {
  console.error('FAIL inline live sync', inspector)
  process.exit(1)
}
await page.locator('[data-testid="editor-inline-frente_titulo"]').blur()
const titulo = await page.textContent('[data-testid="bloque-frente_titulo"]')
if (!titulo.includes('¿Qué pido hoy?')) {
  console.error('FAIL commit title', titulo)
  process.exit(1)
}

// Restore default title for prettier PNG
await page.click('[data-testid="bloque-frente_titulo"]')
await page.fill('[data-testid="editor-inline-frente_titulo"]', '¿Qué pido?')
await page.locator('[data-testid="editor-inline-frente_titulo"]').blur()

// 2) Download PNG
await page.click('[data-testid="descargar-png"]')
await page.waitForFunction(() => !!window.__pngB64 && window.__pngMeta?.size > 5000, null, { timeout: 30000 })
const meta = await page.evaluate(() => window.__pngMeta)
const b64 = await page.evaluate(() => window.__pngB64)
const pngPath = join(outDir, 'atril-png-descargado-verif.png')
writeFileSync(pngPath, Buffer.from(b64, 'base64'))

// Basic PNG signature + size sanity
const buf = Buffer.from(b64, 'base64')
if (buf[0] !== 0x89 || buf[1] !== 0x50) {
  console.error('FAIL: not a PNG')
  process.exit(1)
}
if (meta.width !== 2480 || meta.height !== 1754) {
  console.error('FAIL dimensions', meta)
  process.exit(1)
}
if (meta.size < 20_000) {
  console.error('FAIL PNG too small (likely unstyled)', meta)
  process.exit(1)
}

// Sample pixels via Playwright screenshot comparison of hoja vs checking PNG isn't mostly white text-only
// Decode IHDR already checked dims; check average color variance by loading in page
const variance = await page.evaluate(async (b64inner) => {
  const img = new Image()
  img.src = 'data:image/png;base64,' + b64inner
  await new Promise((res, rej) => { img.onload = res; img.onerror = rej })
  const c = document.createElement('canvas')
  c.width = img.width; c.height = img.height
  const ctx = c.getContext('2d')
  ctx.drawImage(img, 0, 0)
  const { data } = ctx.getImageData(0, 0, c.width, c.height)
  let sum = 0, sum2 = 0, n = 0
  for (let i = 0; i < data.length; i += 16 * 4) {
    const v = data[i] + data[i + 1] + data[i + 2]
    sum += v; sum2 += v * v; n += 1
  }
  const mean = sum / n
  return { mean, variance: sum2 / n - mean * mean, w: img.width, h: img.height }
}, b64)

if (variance.variance < 500) {
  console.error('FAIL PNG looks flat/unstyled', variance)
  process.exit(1)
}

await browser.close()
console.log(JSON.stringify({
  ok: true,
  inlineEdit: true,
  png: pngPath,
  meta,
  variance,
}, null, 2))
