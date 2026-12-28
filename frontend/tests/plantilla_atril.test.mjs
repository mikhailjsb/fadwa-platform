import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  DEFAULTS_PLANTILLA,
  REVERSO_URL_DEFAULT,
  fusionarPlantilla,
  temaAtril,
  urlResenasGoogle,
} from '../lib/plantilla_atril.js'
import { resolverQrResenasSvg } from '../lib/qr_mesa.js'
import { normalizarRazonSocial } from '../lib/pos_rapido.js'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')

test('defaults atril: títulos y URL física Fadwa', () => {
  assert.equal(DEFAULTS_PLANTILLA.frente_titulo, '¿Qué pido?')
  assert.equal(DEFAULTS_PLANTILLA.reverso_titulo, '¿Te gustó?')
  assert.equal(REVERSO_URL_DEFAULT, 'https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac')
  assert.equal(urlResenasGoogle(), REVERSO_URL_DEFAULT)
  assert.equal(urlResenasGoogle('https://maps.example/x'), 'https://maps.example/x')
})

test('fusionarPlantilla y temas Fadwa', () => {
  const f = fusionarPlantilla({ tema: 'arena_dorada', frente_titulo: '  Hola  ', frente_pasos: ['Uno'] })
  assert.equal(f.tema, 'arena_dorada')
  assert.equal(f.frente_titulo, 'Hola')
  assert.equal(f.frente_pasos[0], 'Uno')
  assert.equal(f.frente_pasos[2], DEFAULTS_PLANTILLA.frente_pasos[2])
  assert.equal(temaAtril('esmeralda_noche').nombre, 'Esmeralda Noche')
  assert.match(temaAtril('clasico').reversoBg, /#4c6666/i)
})

test('QR reseñas Google Maps SVG', async () => {
  const r = await resolverQrResenasSvg(REVERSO_URL_DEFAULT)
  assert.equal(r.enlace, REVERSO_URL_DEFAULT)
  assert.match(r.qr_svg, /^data:image\/svg\+xml;base64,/)
})

test('razón social UTF-8 Cafetería Fadwa (nunca Cafeter?a)', () => {
  assert.equal(normalizarRazonSocial('Cafeter?a Fadwa'), 'Cafetería Fadwa')
  assert.doesNotMatch(normalizarRazonSocial('Cafetería Fadwa'), /Cafeter\?a/)
})

test('CartelMesaQr tiene ambas caras y EditorAtrilQr en /carta', () => {
  const cartel = readFileSync(join(root, 'app/carta/cartel_mesa_qr.js'), 'utf8')
  const editor = readFileSync(join(root, 'app/carta/editor_atril_qr.js'), 'utf8')
  const page = readFileSync(join(root, 'app/carta/page.js'), 'utf8')
  assert.match(cartel, /¿Qué pido\?/)
  assert.match(cartel, /¿Te gustó\?/)
  assert.match(cartel, /أهلاً وسهلاً/)
  assert.match(cartel, /atril-cara-frente/)
  assert.match(cartel, /atril-cara-reverso/)
  assert.match(editor, /EditorAtrilQr/)
  assert.match(editor, /Personalizar atril QR/)
  assert.match(editor, /\/carta\/plantilla-atril/)
  assert.match(page, /EditorAtrilQr/)
  assert.doesNotMatch(page, /from '\.\/cartel_mesa_qr\.js'/)
})

test('CSS impresión atril: A4 landscape, color exact, portal body', () => {
  const css = readFileSync(join(root, 'app/globals.css'), 'utf8')
  assert.match(css, /@page\s+qr-mesa\s*\{\s*size:\s*A4\s+landscape/)
  assert.match(css, /print-color-adjust:\s*exact/)
  assert.match(css, /body\.imprime-qr-mesa\s*>\s*\*:not\(\.zona-impresion-qr\)/)
  assert.doesNotMatch(css, /body\.imprime-qr-mesa\s+\*\s*\{\s*visibility:\s*hidden/)
  assert.match(css, /\.atril-editor-grid/)
  assert.match(css, /\.atril-cara/)
  const temas = readFileSync(join(root, 'lib/plantilla_atril.js'), 'utf8')
  assert.match(temas, /#4c6666/)
  assert.match(temas, /#f7f4ec/)
})
