import { test } from 'node:test'
import assert from 'node:assert/strict'
import { enlaceMesaQr, origenLandingBase, resolverQrSvg, svgQrDataUrl } from '../lib/qr_mesa.js'
import { repararTextoEmpresa, normalizarRazonSocial } from '../lib/pos_rapido.js'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')

test('origenLandingBase limpia barra final y toma el primero de la lista', () => {
  assert.equal(origenLandingBase('https://web.ejemplo/'), 'https://web.ejemplo')
  assert.equal(origenLandingBase(' https://a.example , https://b.example '), 'https://a.example')
  assert.equal(origenLandingBase(''), '')
})

test('enlaceMesaQr prefiere enlace del API y arma URL con token', () => {
  assert.equal(
    enlaceMesaQr('tok', { enlace: 'https://web.ejemplo/carta.html?m=tok' }),
    'https://web.ejemplo/carta.html?m=tok',
  )
  assert.equal(
    enlaceMesaQr('abcXYZ', { origenLanding: 'https://web-staging.example' }),
    'https://web-staging.example/carta.html?m=abcXYZ',
  )
  assert.equal(enlaceMesaQr('abc', {}), '')
})

test('svgQrDataUrl genera data-URL SVG escaneable', async () => {
  const url = 'https://web-staging.example/carta.html?m=jYZR22BHr59QCwxw1rYENY2'
  const data = await svgQrDataUrl(url, { width: 220, margin: 2, errorCorrectionLevel: 'M' })
  assert.match(data, /^data:image\/svg\+xml;base64,/)
  const svg = Buffer.from(data.split(',')[1], 'base64').toString('utf8')
  assert.match(svg, /<svg[\s\S]*<\/svg>/)
  assert.match(svg, /path|rect/i)
})

test('resolverQrSvg prioriza SVG cliente cuando hay URL', async () => {
  const r = await resolverQrSvg({
    token: 'mesaToken1',
    origenLanding: 'https://web.ejemplo',
    qrSvgApi: 'data:image/svg+xml;base64,AAA',
  })
  assert.equal(r.enlace, 'https://web.ejemplo/carta.html?m=mesaToken1')
  assert.match(r.qr_svg, /^data:image\/svg\+xml;base64,/)
  assert.notEqual(r.qr_svg, 'data:image/svg+xml;base64,AAA')
})

test('repararTextoEmpresa y razón social Cafeter?a Fadwa', () => {
  assert.equal(repararTextoEmpresa('Cafeter?a Fadwa · Chill?n'), 'Cafetería Fadwa · Chillán')
  assert.equal(normalizarRazonSocial('Cafeter?a Fadwa'), 'Cafetería Fadwa')
})

test('CSS de impresión QR: portal body, sin visibility:hidden masivo', () => {
  const css = readFileSync(join(root, 'app/globals.css'), 'utf8')
  assert.match(css, /body\.imprime-qr-mesa\s*>\s*\*:not\(\.zona-impresion-qr\)/)
  assert.doesNotMatch(css, /body\.imprime-qr-mesa\s+\*\s*\{\s*visibility:\s*hidden/)
  assert.match(css, /@page\s+qr-mesa\s*\{\s*size:\s*A4\s+landscape/)
  assert.match(css, /\.atril-cara|\.atril-hoja/)
})

test('carta usa EditorAtrilQr y genera QR cliente', () => {
  const page = readFileSync(join(root, 'app/carta/page.js'), 'utf8')
  assert.match(page, /EditorAtrilQr/)
  assert.match(page, /siempreAbierto/)
  assert.match(page, /resolverQrSvg/)
  assert.doesNotMatch(page, /Código:\s*\{qr\.token\}/)
})
