#!/usr/bin/env node
/**
 * Verificación visual del Tríptico de eventos (Carta) + PDF Letter landscape (2 páginas).
 * Artefactos:
 *   /opt/cursor/artifacts/triptico-carta-p1-exterior.png
 *   /opt/cursor/artifacts/triptico-carta-p2-interior.png
 *   /opt/cursor/artifacts/triptico-estudio-verif.png
 *   /opt/cursor/artifacts/triptico-carta.pdf
 */
import { mkdirSync, writeFileSync, readFileSync, copyFileSync, existsSync } from 'node:fs'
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
const CARTA = 'https://cafeteriafadwa.com/carta.html'

async function svgData(url) {
  const svg = await QRCode.toString(url, {
    type: 'svg', margin: 2, width: 180, errorCorrectionLevel: 'M',
    color: { dark: '#000000', light: '#FFFFFF' },
  })
  return `data:image/svg+xml;base64,${Buffer.from(svg, 'utf8').toString('base64')}`
}

const css = readFileSync(join(root, 'frontend/app/globals.css'), 'utf8')
  .split('\n')
  .filter((l) => !l.includes('@import'))
  .join('\n')

const qrCarta = await svgData(CARTA)
const qrMaps = await svgData(REVERSO)

const logoPath = join(root, 'frontend/public/logo-fadwa.png')
const logoData = existsSync(logoPath)
  ? `data:image/png;base64,${readFileSync(logoPath).toString('base64')}`
  : ''

const flor = (c = '#c5a255') =>
  `<svg width="11" height="11" viewBox="0 0 24 24"><g fill="${c}">`
  + [0, 45, 90, 135, 180, 225, 270, 315].map((d) =>
    `<ellipse cx="12" cy="5.2" rx="2.1" ry="4.2" transform="rotate(${d} 12 12)"/>`).join('')
  + `<circle cx="12" cy="12" r="2.2"/></g></svg>`

const taza = (c = '#c5a255') =>
  `<svg width="34" height="28" viewBox="0 0 34 28"><g fill="none" stroke="${c}" stroke-width="1.35" stroke-linecap="round">`
  + `<path d="M12 3.2c.9-1.3 1.7-1.4 2.5.1"/><path d="M16.2 2.6c.85-1.2 1.55-1.15 2.35.25"/><path d="M20.4 3.4c.7-1.05 1.35-1 2.05.2"/>`
  + `<path d="M7.5 11.2h13.5c0 6.1-2.7 9.8-6.75 9.8S7.5 17.3 7.5 11.2z" fill="${c}" fill-opacity=".1"/>`
  + `<path d="M21 13.2c2.5.25 4.1 1.55 4.1 3.55S23.5 20.1 21 20.3"/><path d="M9.2 21.6h10.2" opacity=".7"/>`
  + `</g></svg>`

const estrellas = (c = '#ea9b4c') =>
  `<div class="atril-estrellas">` + [0, 1, 2, 3, 4].map(() =>
    `<svg width="18" height="18" viewBox="0 0 24 24"><path fill="${c}" d="M12 2.4l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.3 6.6 19.2l1-6.1L3.2 8.8l6.1-.9L12 2.4z"/></svg>`
  ).join('') + `</div>`

const arabescoTile = encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="14" viewBox="0 0 28 14">`
  + `<g fill="none" stroke="#2d7a77" stroke-width="1.1">`
  + `<path d="M7 7 L10 3.5 L14 7 L10 10.5 Z"/><circle cx="10" cy="7" r="1.1" fill="#2d7a77" stroke="none"/>`
  + `<path d="M21 7 L24 3.5 L28 7 L24 10.5 Z"/><circle cx="24" cy="7" r="1.1" fill="#2d7a77" stroke="none"/>`
  + `</g></svg>`,
)

const arabesco = () =>
  `<div class="atril-arabesco" style="border-color:#2d7a77;--atril-arabesco-gold:#c5a255;background-image:url(&quot;data:image/svg+xml,${arabescoTile}&quot;)"></div>`

function panel(n, etiqueta, inner, extraClass = '') {
  return `<section class="triptico-panel ${extraClass}" data-panel="${n}" data-testid="triptico-panel-${n}" style="background:#f7f4ec;color:#2c2a26">`
    + `<div class="triptico-panel-safe">`
    + `<span class="triptico-panel-etiqueta no-imprimir">${etiqueta}</span>`
    + inner
    + `</div></section>`
}

const p5 = panel(5, 'Solapa interior', `
  ${arabesco()}
  <h3 class="triptico-h3" style="color:#2d7a77">Historia &amp; Cultura Fadwa</h3>
  <p class="triptico-body">Un rinconcito árabe en Chillán: café turco, dulces de la casa y hospitalidad de verdad.</p>
  <p class="triptico-promo" style="border-color:#c5a255;color:#2c6e6b">Invitación especial: pregunta por el menú del día y el combo familiar.</p>
  <p class="triptico-meta">Wi-Fi FadwaCafe · clave en caja</p>
  <p class="triptico-nota">Nota del anfitrión: siéntete como en casa.</p>
  ${arabesco()}
`, 'triptico-solapa')

const p6 = panel(6, 'Contraportada', `
  ${arabesco()}
  <h3 class="triptico-h3" style="color:#2d7a77">¿Te gustó?</h3>
  ${estrellas()}
  <div class="triptico-qr-caja"><img class="triptico-qr" src="${qrMaps}" width="140" height="140" alt="QR Maps"/></div>
  <p class="triptico-meta">Arturo Prat 430, Loc 14 · Chillán</p>
  <p class="triptico-meta">Lun–Sáb 9:00–20:00 · Dom 10:00–18:00</p>
  <p class="triptico-ig" style="color:#2d7a77">@fadwacafecultura</p>
  <p class="triptico-pie">Cafetería Fadwa · RUT 76.000.009-7</p>
  ${arabesco()}
`, 'triptico-contraportada')

const p1 = panel(1, 'Portada', `
  ${arabesco()}
  ${logoData ? `<img class="triptico-logo" src="${logoData}" alt="Fadwa" width="120" height="48"/>` : '<strong style="font-family:Georgia,serif;font-size:1.4rem;color:#2d7a77">Fadwa</strong>'}
  <div class="atril-cafe-fila">${flor()}${taza()}${flor()}</div>
  <h2 class="triptico-titulo-serif" style="color:#2d7a77">Especial Día de la Madre</h2>
  <p class="triptico-sub">Cafetería Fadwa · Eventos</p>
  <p class="triptico-fecha" style="border-color:#c5a255;color:#2c6e6b">Domingo · 11:00–17:00</p>
  <p class="triptico-arabe" dir="rtl" lang="ar" style="color:#2d7a77">${flor()} أهلاً وسهلاً ${flor()}</p>
  ${arabesco()}
`, 'triptico-portada')

const p2 = panel(2, 'Menú del evento', `
  ${arabesco()}
  <h3 class="triptico-h3" style="color:#2d7a77">Destacados del día</h3>
  <ul class="triptico-lista">
    <li class="triptico-lista-item"><span class="triptico-item-nombre">Café turco</span><span class="triptico-dots"></span><span class="triptico-item-precio">$3.500</span></li>
    <li class="triptico-lista-item"><span class="triptico-item-nombre">Dulces árabes</span><span class="triptico-dots"></span><span class="triptico-item-precio">$2.800</span></li>
    <li class="triptico-lista-item"><span class="triptico-item-nombre">Empanada árabe</span><span class="triptico-dots"></span><span class="triptico-item-precio">$2.200</span></li>
    <li class="triptico-lista-item"><span class="triptico-item-nombre">Té con menta</span><span class="triptico-dots"></span><span class="triptico-item-precio">$2.500</span></li>
    <li class="triptico-lista-item"><span class="triptico-item-nombre">Baklava de la casa</span><span class="triptico-dots"></span><span class="triptico-item-precio">$3.200</span></li>
  </ul>
  ${arabesco()}
`, 'triptico-menu')

const p3 = panel(3, 'Experiencias y combos', `
  ${arabesco()}
  <h3 class="triptico-h3" style="color:#2d7a77">Combos para compartir</h3>
  <div class="triptico-combos-lista">
    <article class="triptico-combo" style="border-color:#c5a255"><div class="triptico-combo-cab"><span class="triptico-combo-titulo" style="color:#2d7a77">Combo Fadwa</span><span class="triptico-combo-precio">$5.500</span></div><span class="triptico-combo-desc">Café turco + dulce árabe</span></article>
    <article class="triptico-combo" style="border-color:#c5a255"><div class="triptico-combo-cab"><span class="triptico-combo-titulo" style="color:#2d7a77">Mesa árabe</span><span class="triptico-combo-precio">$6.900</span></div><span class="triptico-combo-desc">2 empanadas + té con menta</span></article>
    <article class="triptico-combo" style="border-color:#c5a255"><div class="triptico-combo-cab"><span class="triptico-combo-titulo" style="color:#2d7a77">Dulce encuentro</span><span class="triptico-combo-precio">$7.500</span></div><span class="triptico-combo-desc">Selección de postres para 2</span></article>
  </div>
  <p class="triptico-nota">Pregunta por la promoción del evento — cupos limitados.</p>
  ${arabesco()}
`, 'triptico-combos')

const p4 = panel(4, '¿Qué pido? · Pedido QR', `
  ${arabesco()}
  <div class="triptico-taza-fila">${flor()}${taza()}${flor()}</div>
  <h3 class="triptico-h3" style="color:#2d7a77">¿Qué pido?</h3>
  <div class="triptico-qr-caja"><img class="triptico-qr" src="${qrCarta}" width="140" height="140" alt="QR carta"/></div>
  <ol class="triptico-pasos">
    <li class="triptico-paso"><span class="triptico-paso-n" style="background:#2d7a77;box-shadow:0 0 0 1.5px #c5a255">1</span><span class="triptico-paso-t">Escanea el código con tu cámara</span></li>
    <li class="triptico-paso"><span class="triptico-paso-n" style="background:#2d7a77;box-shadow:0 0 0 1.5px #c5a255">2</span><span class="triptico-paso-t">Revisa nuestra carta</span></li>
    <li class="triptico-paso"><span class="triptico-paso-n" style="background:#2d7a77;box-shadow:0 0 0 1.5px #c5a255">3</span><span class="triptico-paso-t">Haz tu pedido con calma</span></li>
  </ol>
  <p class="triptico-bienvenida">Bienvenido a Fadwa</p>
  ${arabesco()}
`, 'triptico-pedido')

const exterior = `<div class="triptico-hoja triptico-hoja-break" data-cara="exterior" data-orden="5-6-1" data-testid="triptico-cara-exterior">
  <div class="triptico-guias" aria-hidden="true"><span class="triptico-guia" style="left:33.333%"></span><span class="triptico-guia" style="left:66.666%"></span></div>
  ${p5}${p6}${p1}
</div>`

const interior = `<div class="triptico-hoja" data-cara="interior" data-orden="2-3-4" data-testid="triptico-cara-interior">
  <div class="triptico-guias" aria-hidden="true"><span class="triptico-guia" style="left:33.333%"></span><span class="triptico-guia" style="left:66.666%"></span></div>
  ${p2}${p3}${p4}
</div>`

const printHtml = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"/><title>Tríptico Fadwa</title>
<style>${css}
html, body { margin: 0; padding: 0; background: #fff; }
body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.zona-impresion-triptico { display: block !important; }
.no-imprimir, .triptico-panel-etiqueta { display: none !important; }
</style></head>
<body class="imprime-triptico-carta">
  <div class="zona-impresion-triptico" data-testid="zona-impresion-triptico">
    <div class="triptico-cuaderno" data-testid="cartel-triptico">
      ${exterior}
      ${interior}
    </div>
  </div>
</body></html>`

const estudioHtml = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"/><title>Estudio Tríptico</title>
<style>${css}
body { margin: 0; background: #f4efe6; font-family: system-ui, sans-serif; }
.fake-estudio { width: 1440px; height: 900px; box-sizing: border-box; padding: 16px 20px; overflow: hidden; }
.fake-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.fake-shell { border: 1px solid #d8d0c0; border-radius: 14px; background: #fffdf8; padding: 10px; height: 820px; box-sizing: border-box; overflow: hidden; }
.fake-bar { display: flex; justify-content: space-between; gap: 8px; padding-bottom: 8px; border-bottom: 1px solid #e9dfcd; margin-bottom: 8px; flex-wrap: wrap; }
.fake-body { display: grid; grid-template-columns: 300px 1fr; gap: 10px; height: 740px; overflow: hidden; }
.fake-rail { border: 1px solid #e9dfcd; border-radius: 12px; padding: 8px; background: #faf7f0; overflow: hidden; }
.fake-canvas { overflow: hidden; display: flex; justify-content: center; align-items: flex-start;
  background: radial-gradient(circle at 18% 12%, rgba(48,127,128,.07), transparent 42%), linear-gradient(180deg, #e9e4d9, #e2dbcd);
  border-radius: 12px; border: 1px solid #d8d0c0; padding: 12px; }
.triptico-cuaderno-preview { transform: scale(0.38); transform-origin: top center; margin-bottom: -130mm; }
</style></head>
<body>
<div class="fake-estudio" data-testid="triptico-estudio-verif">
  <div class="fake-top"><strong>Estudio de impresión · Cafetería Fadwa</strong><span class="chico">Diseño vivo</span></div>
  <div class="fake-shell atril-estudio-shell">
    <div class="fake-bar atril-action-bar">
      <div class="atril-action-izq">
        <div class="atril-pills atril-modo-estudio">
          <button type="button">Atril de mesa (A4)</button>
          <button type="button" class="activo">Tríptico de eventos (Carta)</button>
        </div>
        <div class="atril-pills">
          <button type="button">Cara exterior (Portada)</button>
          <button type="button">Cara interior (Menú)</button>
          <button type="button" class="activo">Ambas caras</button>
        </div>
        <span class="triptico-print-badge">Hoja Carta horizontal · 2 caras · Voltear por borde corto</span>
      </div>
      <div class="atril-action-der">
        <button type="button">Restaurar</button>
        <button type="button" class="secundario">Guardar</button>
        <button type="button">Descargar PNG</button>
        <button type="button" class="primario atril-btn-imprimir">Imprimir (2 hojas Carta)</button>
      </div>
    </div>
    <div class="fake-body">
      <aside class="fake-rail">
        <div class="atril-rail-tabs">
          <button class="activo" type="button"><span class="atril-rail-ico">▦</span><span>Plantillas</span></button>
          <button type="button"><span class="atril-rail-ico">T</span><span>Texto</span></button>
          <button type="button"><span class="atril-rail-ico">✦</span><span>Arte e IA</span></button>
          <button type="button"><span class="atril-rail-ico">▣</span><span>QR y Links</span></button>
        </div>
        <p class="atril-hint" style="margin-top:10px">Plantillas de campaña y temporada · colores de impresión</p>
        <div class="atril-swatches" style="margin-top:8px"><span style="background:#fdf5f6;width:18px;height:18px;border-radius:4px;display:inline-block"></span><span style="background:#9e3b5c;width:18px;height:18px;border-radius:4px;display:inline-block"></span><span style="background:#c89d54;width:18px;height:18px;border-radius:4px;display:inline-block"></span></div>
        <p style="font-size:.78rem;margin-top:10px"><strong>Día de la Madre</strong></p>
      </aside>
      <div class="fake-canvas atril-canvas-stage atril-canvas-triptico">
        <div class="triptico-cuaderno triptico-cuaderno-preview" data-testid="cartel-triptico">
          ${exterior}
          ${interior}
        </div>
      </div>
    </div>
  </div>
</div>
</body></html>`

writeFileSync(join(outDir, 'triptico-print.html'), printHtml)
writeFileSync(join(outDir, 'triptico-estudio.html'), estudioHtml)

const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })

await page.setContent(estudioHtml, { waitUntil: 'load' })
await page.screenshot({ path: join(outDir, 'triptico-estudio-verif.png'), fullPage: false })

const printPage = await browser.newPage()
await printPage.setContent(printHtml, { waitUntil: 'load' })
const pdfPath = join(outDir, 'triptico-carta.pdf')
await printPage.pdf({
  path: pdfPath,
  format: 'Letter',
  landscape: true,
  printBackground: true,
  margin: { top: '0', right: '0', bottom: '0', left: '0' },
  preferCSSPageSize: true,
})

await browser.close()

const pdfInfo = spawnSync('pdfinfo', [pdfPath], { encoding: 'utf8' })
const pagesMatch = /Pages:\s+(\d+)/.exec(pdfInfo.stdout || '')
const pages = pagesMatch ? Number(pagesMatch[1]) : -1
console.log('pdfinfo:', pdfInfo.stdout)
if (pages !== 2) {
  console.error(`ERROR: se esperaban 2 páginas, hay ${pages}`)
  process.exit(1)
}

const ppm = spawnSync('pdftoppm', ['-png', '-r', '150', pdfPath, join(outDir, 'triptico-carta-page')], { encoding: 'utf8' })
if (ppm.status !== 0) {
  console.error(ppm.stderr || ppm.stdout)
  process.exit(1)
}
copyFileSync(join(outDir, 'triptico-carta-page-1.png'), join(outDir, 'triptico-carta-p1-exterior.png'))
copyFileSync(join(outDir, 'triptico-carta-page-2.png'), join(outDir, 'triptico-carta-p2-interior.png'))

console.log(JSON.stringify({
  ok: true,
  pages,
  artifacts: [
    join(outDir, 'triptico-carta-p1-exterior.png'),
    join(outDir, 'triptico-carta-p2-interior.png'),
    join(outDir, 'triptico-estudio-verif.png'),
    pdfPath,
  ],
}, null, 2))
