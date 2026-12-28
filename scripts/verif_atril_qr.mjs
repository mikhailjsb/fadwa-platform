#!/usr/bin/env node
/**
 * Verificación visual del estudio Canva del atril QR + PDF A4 landscape (1 página).
 * Artefactos:
 *   /opt/cursor/artifacts/estudio-canva-atril-verif.png
 *   /opt/cursor/artifacts/estudio-canva-pdf-verif.png
 */
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const { chromium } = require(join(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/playwright'))
const QRCode = require(join(dirname(fileURLToPath(import.meta.url)), '../frontend/node_modules/qrcode'))

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const outDir = '/opt/cursor/artifacts'
mkdirSync(outDir, { recursive: true })

const REVERSO = 'https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac'
const FRENTE = 'https://cafeteriafadwa.com/carta.html?m=verifTokenMesa1Demo'

async function svgData(url) {
  const svg = await QRCode.toString(url, { type: 'svg', margin: 2, width: 220, errorCorrectionLevel: 'M', color: { dark: '#000000', light: '#FFFFFF' } })
  return `data:image/svg+xml;base64,${Buffer.from(svg, 'utf8').toString('base64')}`
}

const css = readFileSync(join(root, 'frontend/app/globals.css'), 'utf8')
  .split('\n')
  .filter((l) => !l.includes('@import'))
  .join('\n')

const qrFrente = await svgData(FRENTE)
const qrReverso = await svgData(REVERSO)

const flor = (c = '#c5a255') =>
  `<svg width="13" height="13" viewBox="0 0 24 24"><g fill="${c}">`
  + [0, 45, 90, 135, 180, 225, 270, 315].map((d) =>
    `<ellipse cx="12" cy="5.2" rx="2.1" ry="4.2" transform="rotate(${d} 12 12)"/>`).join('')
  + `<circle cx="12" cy="12" r="2.2"/></g></svg>`

const taza = (c = '#c5a255') =>
  `<svg width="34" height="28" viewBox="0 0 34 28"><g fill="none" stroke="${c}" stroke-width="1.35" stroke-linecap="round">`
  + `<path d="M12 3.2c.9-1.3 1.7-1.4 2.5.1"/><path d="M16.2 2.6c.85-1.2 1.55-1.15 2.35.25"/><path d="M20.4 3.4c.7-1.05 1.35-1 2.05.2"/>`
  + `<path d="M7.5 11.2h13.5c0 6.1-2.7 9.8-6.75 9.8S7.5 17.3 7.5 11.2z" fill="${c}" fill-opacity=".1"/>`
  + `<path d="M21 13.2c2.5.25 4.1 1.55 4.1 3.55S23.5 20.1 21 20.3"/><path d="M9.2 21.6h10.2" opacity=".7"/>`
  + `</g></svg>`

const pinGoogle =
  `<svg width="18" height="22" viewBox="0 0 18 22">`
  + `<path d="M9 0C4.6 0 1 3.5 1 7.8c0 5.2 7 13.4 7.3 13.7a.9.9 0 0 0 1.4 0C10 21.2 17 13 17 7.8 17 3.5 13.4 0 9 0z" fill="#EA4335"/>`
  + `<circle cx="9" cy="7.8" r="3.4" fill="#fff"/>`
  + `<path d="M9 5.2 A2.6 2.6 0 0 1 11.4 7.2 L9 7.8 Z" fill="#4285F4"/>`
  + `<path d="M11.4 7.2 A2.6 2.6 0 0 1 9 10.4 L9 7.8 Z" fill="#34A853"/>`
  + `<path d="M9 10.4 A2.6 2.6 0 0 1 6.6 7.2 L9 7.8 Z" fill="#FBBC05"/>`
  + `<path d="M6.6 7.2 A2.6 2.6 0 0 1 9 5.2 L9 7.8 Z" fill="#EA4335"/>`
  + `</svg>`

const esquinas = (c = '#b89b4d') =>
  ['tl', 'tr', 'bl', 'br'].map((pos) =>
    `<svg class="atril-esquina atril-esquina-${pos}" width="16" height="16" viewBox="0 0 16 16">`
    + `<path d="M1 15 V3.5 A2.5 2.5 0 0 1 3.5 1 H15" fill="none" stroke="${c}" stroke-width="2" stroke-linecap="square"/></svg>`
  ).join('')

const arabescoTile = encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="14" viewBox="0 0 28 14">`
  + `<g fill="none" stroke="#2d7a77" stroke-width="1.1">`
  + `<path d="M7 7 L10 3.5 L14 7 L10 10.5 Z"/><circle cx="10" cy="7" r="1.1" fill="#2d7a77" stroke="none"/>`
  + `<path d="M21 7 L24 3.5 L28 7 L24 10.5 Z"/><circle cx="24" cy="7" r="1.1" fill="#2d7a77" stroke="none"/>`
  + `</g></svg>`,
)
const arabescoRev = encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="14" viewBox="0 0 28 14">`
  + `<g fill="none" stroke="#9ec5c2" stroke-width="1.1">`
  + `<path d="M7 7 L10 3.5 L14 7 L10 10.5 Z"/><circle cx="10" cy="7" r="1.1" fill="#9ec5c2" stroke="none"/>`
  + `<path d="M21 7 L24 3.5 L28 7 L24 10.5 Z"/><circle cx="24" cy="7" r="1.1" fill="#9ec5c2" stroke="none"/>`
  + `</g></svg>`,
)

const arteFondo = 'data:image/svg+xml;base64,' + Buffer.from(
  `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="240" viewBox="0 0 320 240">`
  + `<defs><radialGradient id="g" cx="50%" cy="40%" r="70%"><stop offset="0%" stop-color="#e8efe8"/><stop offset="100%" stop-color="#f7f4ec"/></radialGradient></defs>`
  + `<rect width="320" height="240" fill="url(#g)"/>`
  + `<circle cx="80" cy="60" r="40" fill="#2d7a77" fill-opacity=".08"/><circle cx="240" cy="160" r="50" fill="#c5a255" fill-opacity=".1"/>`
  + `<path d="M130 130 h70 c0 38-16 58-35 58s-35-20-35-58z" fill="none" stroke="#c5a255" stroke-width="2" opacity=".4"/>`
  + `</svg>`,
).toString('base64')

const caraFrente = `
<article class="atril-cara atril-frente" style="background:#f7f4ec;color:#2c2a26" data-testid="atril-cara-frente">
  <div class="atril-fondo-arte" style="background-image:url('${arteFondo}');opacity:.12"></div>
  <div class="atril-arabesco" style="border-color:#2d7a77;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${arabescoTile}&quot;)"></div>
  <div class="atril-ornamento-oro" style="color:#c5a255"><span class="atril-linea-oro" style="background:#c5a255"></span>${flor()}<span class="atril-linea-oro" style="background:#c5a255"></span></div>
  <h2 class="atril-titulo atril-bloque atril-bloque-activo" style="color:#2d7a77;font-size:2.05rem" data-bloque="frente_titulo">¿Qué pido?</h2>
  <p class="atril-subtitulo">Escanea y descubre nuestra <strong>carta</strong> completa desde tu celular.</p>
  <div class="atril-cafe-fila">${flor('#c5a255')}${taza()}${flor('#c5a255')}</div>
  <p class="atril-promo" style="border-color:#c5a255;color:#2c6e6b" data-testid="atril-promo-frente">¡Pregunta por nuestro café turco recién preparado!</p>
  <div class="atril-mesa-pin" style="border-color:#c5a255;background:#fffdf6"><span>Mesa 1</span><span class="atril-sep" style="background:#c5a255"></span><span>PIN <strong>4829</strong></span></div>
  <div class="atril-qr-marco">${esquinas()}<div class="atril-qr-caja"><img class="atril-qr" src="${qrFrente}" width="180" height="180" alt="QR carta"/></div></div>
  <div class="atril-pasos">
    <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">1</span><span class="atril-paso-t">Escanea el código con tu cámara</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">2</span><span class="atril-paso-t">Revisa nuestra carta</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">3</span><span class="atril-paso-t">Ingresa el PIN y pide desde tu mesa</span></div>
  </div>
  <footer class="atril-pie">
    <p class="atril-arabe" dir="rtl" lang="ar" style="color:#2d7a77">${flor()}<span>أهلاً وسهلاً</span>${flor()}</p>
    <p class="atril-bienvenida">Bienvenido a Fadwa</p>
    <p class="atril-url-pie">También en cafeteriafadwa.com/carta.html</p>
    <p class="atril-micro">Cafetería Fadwa · RUT 76.000.009-7 · Local principal · Chillán</p>
  </footer>
  <div class="atril-arabesco" style="border-color:#2d7a77;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${arabescoTile}&quot;)"></div>
</article>`

const caraReverso = `
<article class="atril-cara atril-reverso" style="background:#4c6666;color:#f7f3e8" data-testid="atril-cara-reverso">
  <div class="atril-arabesco" style="border-color:#9ec5c2;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${arabescoRev}&quot;)"></div>
  <h2 class="atril-titulo atril-titulo-claro" style="font-size:2.05rem">¿Te gustó?</h2>
  <div class="atril-estrellas">
    ${[0,1,2,3,4].map(() => '<svg width="18" height="18" viewBox="0 0 24 24"><path fill="#ea9b4c" d="M12 2.4l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.3 6.6 19.2l1-6.1L3.2 8.8l6.1-.9L12 2.4z"/></svg>').join('')}
  </div>
  <p class="atril-subtitulo atril-subtitulo-claro">Déjanos tu reseña en <strong style="color:#ea9b4c">Google Maps</strong>. Así más gente descubre nuestro rinconcito árabe.</p>
  <div class="atril-qr-marco atril-qr-marco-reverso" style="border-color:#c5a255">
    <div class="atril-maps-label">${pinGoogle}<span>Google Maps</span></div>
    <div class="atril-qr-caja"><img class="atril-qr" src="${qrReverso}" width="180" height="180" alt="QR reseñas"/></div>
  </div>
  <div class="atril-pasos atril-pasos-claro">
    <div class="atril-paso"><span class="atril-paso-n" style="background:#ea9b4c;color:#2c2a26;box-shadow:0 0 0 1.5px #c5a255">1</span><span class="atril-paso-t">Escanea el código con tu cámara o acerca el celular</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#ea9b4c;color:#2c2a26;box-shadow:0 0 0 1.5px #c5a255">2</span><span class="atril-paso-t">Elige tus estrellas</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#ea9b4c;color:#2c2a26;box-shadow:0 0 0 1.5px #c5a255">3</span><span class="atril-paso-t">Cuéntanos qué probaste</span></div>
  </div>
  <div class="atril-arabesco" style="border-color:#9ec5c2;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${arabescoRev}&quot;)"></div>
</article>`

const plantillas = [
  ['Original Fadwa', '#f7f4ec', '#2d7a77', '#c5a255', '#4c6666'],
  ['Café Turco', '#f6f1e6', '#1f4e4b', '#b68440', '#263c3a'],
  ['Noche Árabe', '#e8f2f1', '#1b4947', '#d4b56a', '#263c3c'],
  ['Día de la Madre', '#fdf5f6', '#9e3b5c', '#c89d54', '#5c2c3e'],
  ['Navidad', '#faf6ee', '#1e523a', '#c79a3b', '#234234'],
  ['San Valentín', '#fcf3f4', '#a63446', '#c99c52', '#4d222c'],
].map(([nom, a, b, c, d], i) => `
  <button type="button" class="atril-plantilla-card${i === 0 ? ' activa' : ''}">
    <span class="atril-swatches"><span style="background:${a}"></span><span style="background:${b}"></span><span style="background:${c}"></span><span style="background:${d}"></span></span>
    <strong>${nom}</strong>
    <span class="chico">1 clic</span>
  </button>`).join('')

const printHtml = `<!doctype html>
<html lang="es-CL">
<head>
<meta charset="utf-8"/>
<title>Atril QR Fadwa — verificación impresión</title>
<style>
${css}
@page { size: A4 landscape; margin: 10mm; }
html, body { margin:0; padding:0; background:#fff; }
.zona-impresion-qr { display:flex !important; align-items:center; justify-content:center; width:100%; min-height:100vh;
  print-color-adjust:exact; -webkit-print-color-adjust:exact; }
.atril-hoja { transform:none; max-width:none; filter:none; }
.atril-hoja-preview { transform:none; filter:none; }
</style>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet"/>
</head>
<body class="imprime-qr-mesa">
  <div class="zona-impresion-qr" id="print-root">
    <div class="atril-hoja" data-testid="cartel-mesa-qr">
      ${caraFrente.replace(' atril-bloque atril-bloque-activo', '')}
      <div class="atril-guia-corte" aria-hidden="true"></div>
      ${caraReverso}
    </div>
  </div>
</body>
</html>`

const editorHtml = `<!doctype html>
<html lang="es-CL">
<head>
<meta charset="utf-8"/>
<title>Estudio Canva atril QR — verificación</title>
<style>
${css}
:root { --serif: "Cormorant Garamond", Georgia, serif; --sans: Jost, system-ui, sans-serif; --naskh: "Noto Naskh Arabic", serif;
  --cream:#f8f4eb; --paper:#fffdf7; --brown:#362114; --muted:#746557; --teal:#307f80; --teal-light:#e4eeea; --gold:#b69143; --line:#dfd8ca; }
body { margin:0; background:var(--cream); color:var(--brown); font-family:var(--sans),system-ui,sans-serif; }
.pagina { padding: .65rem 1rem; max-width: 1440px; margin: 0 auto; box-sizing:border-box; }
.barra-fake { display:flex; gap:1rem; padding:.55rem 1.1rem; background:var(--paper); border-bottom:1px solid var(--line); }
button { font: inherit; cursor: pointer; }
</style>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Jost:wght@400;500;600&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet"/>
</head>
<body>
  <div class="barra-fake"><strong style="font-family:var(--serif);font-size:1.35rem;color:var(--teal)">Fadwa</strong><span>Carta y QR</span></div>
  <main class="pagina" style="width:1440px;height:900px;overflow:hidden">
    <h1 class="titulo-pantalla" style="font-family:var(--serif);margin:.1rem 0 .35rem;font-size:1.45rem">Carta y QR</h1>
    <div class="atril-editor atril-estudio" data-testid="editor-atril-qr">
      <div class="atril-editor-cab">
        <button type="button" class="atril-editor-toggle">▾ Estudio del atril QR</button>
        <span class="chico">Diseño vivo · se aplica a todas las mesas al guardar</span>
        <span class="atril-toast-ok">Guardado</span>
      </div>
      <div class="atril-estudio-shell" data-testid="atril-editor-canvas">
        <div class="atril-action-bar">
          <div class="atril-action-izq">
            <div class="atril-pills">
              <button class="activo" type="button">Frente y reverso</button>
              <button type="button">Solo frente</button>
              <button type="button">Solo reverso</button>
            </div>
            <div class="atril-pills">
              <button class="activo" type="button">Normal</button>
              <button type="button">Grande</button>
            </div>
          </div>
          <div class="atril-action-der">
            <button type="button">Restaurar</button>
            <button type="button" class="secundario">Guardar</button>
            <button type="button">Descargar PNG</button>
            <button type="button" class="primario atril-btn-imprimir">Imprimir (1 hoja A4)</button>
          </div>
        </div>
        <div class="atril-estudio-cuerpo">
          <aside class="atril-rail">
            <div class="atril-rail-tabs">
              <button class="activo" type="button"><span class="atril-rail-ico">▦</span><span>Plantillas</span></button>
              <button type="button"><span class="atril-rail-ico">T</span><span>Texto</span></button>
              <button type="button"><span class="atril-rail-ico">✦</span><span>Arte e IA</span></button>
              <button type="button"><span class="atril-rail-ico">▣</span><span>QR y Links</span></button>
            </div>
            <div class="atril-rail-panel">
              <p class="atril-hint">Un clic aplica colores, ornamento y mensaje.</p>
              <div class="atril-plantillas-grid">${plantillas}</div>
              <p class="atril-seccion-lbl">Colores de impresión</p>
              <div class="atril-colores" data-testid="pickers-color">
                <label class="atril-color-row"><span>Fondo frente</span><input type="color" value="#f7f4ec"/><input class="atril-hex" value="#f7f4ec" readonly/></label>
                <label class="atril-color-row"><span>Primario frente</span><input type="color" value="#2d7a77"/><input class="atril-hex" value="#2d7a77" readonly/></label>
                <label class="atril-color-row"><span>Ornamento / oro</span><input type="color" value="#c5a255"/><input class="atril-hex" value="#c5a255" readonly/></label>
              </div>
            </div>
          </aside>
          <div class="atril-canvas-stage">
            <div class="atril-hoja atril-hoja-preview" data-testid="cartel-mesa-qr">
              ${caraFrente}
              <div class="atril-guia-corte"></div>
              ${caraReverso}
            </div>
          </div>
        </div>
      </div>
    </div>
  </main>
</body>
</html>`

const printPath = join(outDir, 'estudio-canva-print-verif.html')
const editorPath = join(outDir, 'estudio-canva-editor-verif.html')
writeFileSync(printPath, printHtml)
writeFileSync(editorPath, editorHtml)

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage()
await page.goto('file://' + printPath, { waitUntil: 'networkidle' })
const pdfPath = join(outDir, 'estudio-canva-atril-verif.pdf')
await page.pdf({
  path: pdfPath,
  format: 'A4',
  landscape: true,
  printBackground: true,
  margin: { top: '10mm', right: '10mm', bottom: '10mm', left: '10mm' },
})

const info = spawnSync('pdfinfo', [pdfPath], { encoding: 'utf8' })
const pagesMatch = /Pages:\s+(\d+)/.exec(info.stdout || '')
const pages = pagesMatch ? Number(pagesMatch[1]) : -1
console.log('PDF pages:', pages)
console.log(info.stdout)

const ppm = spawnSync('pdftoppm', ['-png', '-r', '150', '-singlefile', pdfPath, join(outDir, 'estudio-canva-pdf-verif')], { encoding: 'utf8' })
if (ppm.status !== 0) {
  console.error(ppm.stderr)
  process.exit(1)
}

const editor = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await editor.goto('file://' + editorPath, { waitUntil: 'networkidle' })
await editor.screenshot({ path: join(outDir, 'estudio-canva-atril-verif.png'), fullPage: false })

await browser.close()

if (pages !== 1) {
  console.error('Expected exactly 1 PDF page, got', pages)
  process.exit(2)
}
console.log('OK artifacts:', join(outDir, 'estudio-canva-atril-verif.png'), join(outDir, 'estudio-canva-pdf-verif.png'))
