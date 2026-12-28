#!/usr/bin/env node
/**
 * Verificación visual del atril QR doble cara + editor canvas.
 * Genera PDF A4 landscape (1 página) y capturas en /opt/cursor/artifacts/.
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

const caraFrente = `
<article class="atril-cara atril-frente" style="background:#f7f4ec;color:#2c2a26" data-testid="atril-cara-frente">
  <div class="atril-arabesco" style="border-color:#3b8b87;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${encodeURIComponent('<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"28\" height=\"14\" viewBox=\"0 0 28 14\"><g fill=\"none\" stroke=\"#3b8b87\" stroke-width=\"1.1\"><path d=\"M7 7 L10 3.5 L14 7 L10 10.5 Z\"/><circle cx=\"10\" cy=\"7\" r=\"1.1\" fill=\"#3b8b87\" stroke=\"none\"/><path d=\"M21 7 L24 3.5 L28 7 L24 10.5 Z\"/><circle cx=\"24\" cy=\"7\" r=\"1.1\" fill=\"#3b8b87\" stroke=\"none\"/></g></svg>')}&quot;)"></div>
  <div class="atril-ornamento-oro" style="color:#c5a255"><span class="atril-linea-oro" style="background:#c5a255"></span><span style="font-size:13px">✿</span><span class="atril-linea-oro" style="background:#c5a255"></span></div>
  <h2 class="atril-titulo" style="color:#2d7a77">¿Qué pido?</h2>
  <p class="atril-subtitulo">Escanea y descubre nuestra <strong>carta</strong> completa desde tu celular.</p>
  <div class="atril-cafe-fila" style="color:#c5a255">✿ ☕ ✿</div>
  <div class="atril-mesa-pin" style="border-color:#c5a255;background:#fffdf6"><span>Mesa 1</span><span class="atril-sep" style="background:#c5a255"></span><span>PIN <strong>4829</strong></span></div>
  <div class="atril-qr-marco"><div class="atril-qr-caja"><img class="atril-qr" src="${qrFrente}" width="180" height="180" alt="QR carta"/></div></div>
  <div class="atril-pasos">
    <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">1</span><span class="atril-paso-t">Escanea el código con tu cámara</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">2</span><span class="atril-paso-t">Revisa nuestra carta</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#2d7a77;color:#fff;box-shadow:0 0 0 1.5px #c5a255">3</span><span class="atril-paso-t">Ingresa el PIN y pide desde tu mesa</span></div>
  </div>
  <footer class="atril-pie">
    <p class="atril-arabe" dir="rtl" lang="ar" style="color:#2d7a77">✿ أهلاً وسهلاً ✿</p>
    <p class="atril-bienvenida">Bienvenido a Fadwa</p>
    <p class="atril-url-pie">También en cafeteriafadwa.com/carta.html</p>
    <p class="atril-micro">Cafetería Fadwa · RUT 76.000.009-7 · Local principal · Chillán</p>
  </footer>
  <div class="atril-arabesco" style="border-color:#3b8b87;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${encodeURIComponent('<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"28\" height=\"14\" viewBox=\"0 0 28 14\"><g fill=\"none\" stroke=\"#3b8b87\" stroke-width=\"1.1\"><path d=\"M7 7 L10 3.5 L14 7 L10 10.5 Z\"/><circle cx=\"10\" cy=\"7\" r=\"1.1\" fill=\"#3b8b87\" stroke=\"none\"/><path d=\"M21 7 L24 3.5 L28 7 L24 10.5 Z\"/><circle cx=\"24\" cy=\"7\" r=\"1.1\" fill=\"#3b8b87\" stroke=\"none\"/></g></svg>')}&quot;)"></div>
</article>`

const caraReverso = `
<article class="atril-cara atril-reverso" style="background:#4c6666;color:#f7f3e8" data-testid="atril-cara-reverso">
  <div class="atril-arabesco" style="border-color:#9ec5c2;--atril-arabesco-gold:#c5a255"></div>
  <h2 class="atril-titulo atril-titulo-claro">¿Te gustó?</h2>
  <div class="atril-estrellas" style="color:#ea9b4c;font-size:18px">★★★★★</div>
  <p class="atril-subtitulo atril-subtitulo-claro">Déjanos tu reseña en <strong style="color:#ea9b4c">Google Maps</strong>. Así más gente descubre nuestro rinconcito árabe.</p>
  <div class="atril-qr-marco atril-qr-marco-reverso" style="border-color:#c5a255">
    <div class="atril-maps-label"><span style="color:#EA4335">📍</span><span>Google Maps</span></div>
    <div class="atril-qr-caja"><img class="atril-qr" src="${qrReverso}" width="180" height="180" alt="QR reseñas"/></div>
  </div>
  <div class="atril-pasos atril-pasos-claro">
    <div class="atril-paso"><span class="atril-paso-n" style="background:#ea9b4c;color:#2c2a26;box-shadow:0 0 0 1.5px #c5a255">1</span><span class="atril-paso-t">Escanea el código con tu cámara o acerca el celular</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#ea9b4c;color:#2c2a26;box-shadow:0 0 0 1.5px #c5a255">2</span><span class="atril-paso-t">Elige tus estrellas</span></div>
    <div class="atril-paso"><span class="atril-paso-n" style="background:#ea9b4c;color:#2c2a26;box-shadow:0 0 0 1.5px #c5a255">3</span><span class="atril-paso-t">Cuéntanos qué probaste</span></div>
  </div>
  <div class="atril-arabesco" style="border-color:#9ec5c2;--atril-arabesco-gold:#c5a255"></div>
</article>`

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
.atril-hoja { transform:none; max-width:none; }
.atril-hoja-preview { transform:none; }
</style>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet"/>
</head>
<body class="imprime-qr-mesa">
  <div class="zona-impresion-qr" id="print-root">
    <div class="atril-hoja" data-testid="cartel-mesa-qr">
      ${caraFrente}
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
<title>Editor atril QR — verificación canvas</title>
<style>
${css}
:root { --serif: "Cormorant Garamond", Georgia, serif; --sans: Jost, system-ui, sans-serif; --naskh: "Noto Naskh Arabic", serif;
  --cream:#f8f4eb; --paper:#fffdf7; --brown:#362114; --muted:#746557; --teal:#307f80; --teal-light:#e4eeea; --gold:#b69143; --line:#dfd8ca; }
body { margin:0; background:var(--cream); color:var(--brown); font-family:var(--sans),system-ui,sans-serif; }
.pagina { padding: 1rem 1.25rem; max-width: 1440px; margin: 0 auto; }
.barra-fake { display:flex; gap:1rem; padding:.75rem 1.25rem; background:var(--paper); border-bottom:1px solid var(--line); }
.panel { background:var(--paper); border:1px solid var(--line); border-radius:12px; padding:1rem; }
.atril-hoja-preview { transform: scale(0.62); }
</style>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Jost:wght@400;500;600&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap" rel="stylesheet"/>
</head>
<body>
  <div class="barra-fake"><strong style="font-family:var(--serif);font-size:1.4rem;color:var(--teal)">Fadwa</strong><span>Carta y QR</span></div>
  <main class="pagina" style="width:1440px;height:900px;overflow:hidden;box-sizing:border-box">
    <h1 class="titulo-pantalla" style="font-family:var(--serif);margin:.2rem 0 .6rem">Carta y QR</h1>
    <section class="panel">
      <h2 style="font-family:var(--serif);margin:0 0 .4rem">QR de mesas</h2>
      <p class="chico" style="color:var(--muted);margin:0 0 .6rem">Cada mesa tiene un QR firmado y un PIN de 4 dígitos.</p>
      <div class="atril-editor" data-testid="editor-atril-qr">
        <div class="atril-editor-cab">
          <button type="button" class="atril-editor-toggle">▾ Personalizar atril QR</button>
          <span class="chico">Diseño vivo · se aplica a todas las mesas al guardar</span>
        </div>
        <div class="atril-editor-grid" data-testid="atril-editor-canvas">
          <div class="atril-editor-controles">
            <div class="atril-editor-tabs">
              <button class="primario" type="button">Frente</button>
              <button type="button">Reverso</button>
              <button type="button">Estilo</button>
            </div>
            <div class="atril-editor-campos">
              <label>Título<input value="¿Qué pido?" readonly/></label>
              <label>Subtítulo<textarea rows="2" readonly>Escanea y descubre nuestra carta completa desde tu celular.</textarea></label>
              <label>Mensaje especial / promo (opcional)<input value="¡Pregunta por nuestro café turco del día!" readonly/></label>
              <label>Paso 1<input value="Escanea el código con tu cámara" readonly/></label>
              <label>Paso 2<input value="Revisa nuestra carta" readonly/></label>
              <label>Paso 3<input value="Ingresa el PIN y pide desde tu mesa" readonly/></label>
              <label class="atril-check"><input type="checkbox" checked readonly/> Mostrar saludo árabe</label>
              <label>Saludo árabe<input dir="rtl" lang="ar" value="أهلاً وسهلاً" readonly/></label>
              <label>Bienvenida<input value="Bienvenido a Fadwa" readonly/></label>
              <label>Texto pie URL<input value="También en cafeteriafadwa.com/carta.html" readonly/></label>
              <p class="chico" style="margin:.35rem 0 0;color:var(--muted)">Acciones en pestaña Estilo: Guardar · Restaurar · Imprimir</p>
            </div>
          </div>
          <div class="atril-editor-canvas-col">
            <div class="atril-vista-switch">
              <button class="primario" type="button">Frente y reverso (atril)</button>
              <button type="button">Solo frente</button>
              <button type="button">Solo reverso</button>
            </div>
            <div class="atril-canvas-scroll">
              <div class="atril-hoja atril-hoja-preview" data-testid="cartel-mesa-qr">
                ${caraFrente.replace(
                  '<div class="atril-mesa-pin"',
                  '<p class="atril-promo" style="border-color:#c5a255;color:#2c6e6b">¡Pregunta por nuestro café turco del día!</p><div class="atril-mesa-pin"',
                )}
                <div class="atril-guia-corte"></div>
                ${caraReverso}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  </main>
</body>
</html>`

const printPath = join(outDir, 'atril-print-verif.html')
const editorPath = join(outDir, 'atril-editor-verif.html')
writeFileSync(printPath, printHtml)
writeFileSync(editorPath, editorHtml)

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage()
await page.goto('file://' + printPath, { waitUntil: 'networkidle' })
const pdfPath = join(outDir, 'atril-qr-doble-cara-verif.pdf')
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

const ppm = spawnSync('pdftoppm', ['-png', '-r', '150', '-singlefile', pdfPath, join(outDir, 'atril-qr-doble-cara-verif')], { encoding: 'utf8' })
if (ppm.status !== 0) {
  console.error(ppm.stderr)
  process.exit(1)
}

const editor = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await editor.goto('file://' + editorPath, { waitUntil: 'networkidle' })
await editor.screenshot({ path: join(outDir, 'atril-qr-editor-canvas-verif.png'), fullPage: false })

await browser.close()

if (pages !== 1) {
  console.error('Expected exactly 1 PDF page, got', pages)
  process.exit(2)
}
console.log('OK artifacts:', join(outDir, 'atril-qr-doble-cara-verif.png'), join(outDir, 'atril-qr-editor-canvas-verif.png'))
