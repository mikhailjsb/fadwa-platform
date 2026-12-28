import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  BLOQUES_EDITABLES,
  COLORES_DEFAULT,
  DEFAULTS_PLANTILLA,
  IDEAS_PROMO,
  ORNAMENTOS,
  PLANTILLAS_CAMPANA,
  REVERSO_URL_DEFAULT,
  aplicarPlantillaCampana,
  fusionarPlantilla,
  patchBloque,
  temaAtril,
  urlResenasGoogle,
  valorBloque,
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
  assert.equal(DEFAULTS_PLANTILLA.color_frente_fondo, '#f7f4ec')
  assert.equal(DEFAULTS_PLANTILLA.color_frente_primario, '#2d7a77')
  assert.equal(DEFAULTS_PLANTILLA.ornamento, 'taza')
})

test('fusionarPlantilla, colores custom y temas Fadwa', () => {
  const f = fusionarPlantilla({
    tema: 'arena_dorada',
    frente_titulo: '  Hola  ',
    frente_pasos: ['Uno'],
    color_frente_primario: '#9e3b5c',
    color_ornamento: 'malo',
    imagen_frente_url: 'javascript:alert(1)',
  })
  assert.equal(f.tema, 'arena_dorada')
  assert.equal(f.frente_titulo, 'Hola')
  assert.equal(f.frente_pasos[0], 'Uno')
  assert.equal(f.frente_pasos[2], DEFAULTS_PLANTILLA.frente_pasos[2])
  assert.equal(f.color_frente_primario, '#9e3b5c')
  assert.equal(f.color_ornamento, COLORES_DEFAULT.color_ornamento)
  assert.equal(f.imagen_frente_url, '')
  const tema = temaAtril(f)
  assert.equal(tema.teal, '#9e3b5c')
  assert.match(temaAtril('clasico').reversoBg, /#4c6666/i)
})

test('plantillas 1-clic: campaña y eventos de temporada', () => {
  assert.ok(PLANTILLAS_CAMPANA.length >= 6)
  const ids = PLANTILLAS_CAMPANA.map((p) => p.id)
  assert.ok(ids.includes('original'))
  assert.ok(ids.includes('dia_madre'))
  assert.ok(ids.includes('navidad'))
  const madre = aplicarPlantillaCampana('dia_madre')
  assert.equal(madre.color_frente_primario, '#9e3b5c')
  assert.match(madre.frente_mensaje_especial, /Día Mamá/)
  assert.equal(madre.plantilla_id, 'dia_madre')
  assert.ok(IDEAS_PROMO.length >= 4)
  assert.ok(ORNAMENTOS.some((o) => o.id === 'taza'))
})

test('bloques editables: valor y patch', () => {
  assert.ok(BLOQUES_EDITABLES.frente_titulo)
  const base = fusionarPlantilla(null)
  assert.equal(valorBloque(base, 'frente_titulo'), '¿Qué pido?')
  const p = patchBloque(base, 'frente_paso_1', 'Mira la carta')
  assert.equal(p.frente_pasos[1], 'Mira la carta')
  assert.equal(valorBloque(p, 'frente_paso_1'), 'Mira la carta')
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

test('CartelMesaQr y EditorAtrilQr: estudio Canva sin emojis de ornamento', () => {
  const cartel = readFileSync(join(root, 'app/carta/cartel_mesa_qr.js'), 'utf8')
  const editor = readFileSync(join(root, 'app/carta/editor_atril_qr.js'), 'utf8')
  const page = readFileSync(join(root, 'app/carta/page.js'), 'utf8')
  const exportar = readFileSync(join(root, 'lib/exportar_atril_png.js'), 'utf8')
  assert.match(cartel, /¿Qué pido\?/)
  assert.match(cartel, /¿Te gustó\?/)
  assert.match(cartel, /أهلاً وسهلاً/)
  assert.match(cartel, /atril-cara-frente/)
  assert.match(cartel, /atril-cara-reverso/)
  assert.match(cartel, /TazaArabe/)
  assert.match(cartel, /PinGoogle/)
  assert.match(cartel, /EsquinasDoradas/)
  assert.match(cartel, /onEditarBloque/)
  assert.doesNotMatch(cartel, /☕/)
  assert.doesNotMatch(cartel, /📍/)
  assert.match(editor, /EditorAtrilQr/)
  assert.match(editor, /Estudio del atril QR/)
  assert.match(editor, /\/carta\/plantilla-atril/)
  assert.match(editor, /generar-arte/)
  assert.match(editor, /plantilla-\$\{p\.id\}|plantilla-dia_madre/)
  assert.match(editor, /Descargar PNG/)
  assert.match(editor, /pickers-color|color_frente_fondo/)
  assert.match(editor, /rail-\$\{t\.id\}|rail-plantillas/)
  assert.match(exportar, /exportarAtrilPng/)
  assert.match(exportar, /comprimirImagenAtril/)
  assert.match(page, /EditorAtrilQr/)
  assert.doesNotMatch(page, /from '\.\/cartel_mesa_qr\.js'/)
})

test('CSS estudio Canva + impresión atril A4 landscape', () => {
  const css = readFileSync(join(root, 'app/globals.css'), 'utf8')
  assert.match(css, /@page\s+qr-mesa\s*\{\s*size:\s*A4\s+landscape/)
  assert.match(css, /print-color-adjust:\s*exact/)
  assert.match(css, /body\.imprime-qr-mesa\s*>\s*\*:not\(\.zona-impresion-qr\)/)
  assert.doesNotMatch(css, /body\.imprime-qr-mesa\s+\*\s*\{\s*visibility:\s*hidden/)
  assert.match(css, /\.atril-estudio-shell/)
  assert.match(css, /\.atril-plantilla-card/)
  assert.match(css, /\.atril-bloque-activo/)
  assert.match(css, /\.atril-cara/)
  assert.match(css, /body\.imprime-qr-mesa \.atril-bloque/)
  const temas = readFileSync(join(root, 'lib/plantilla_atril.js'), 'utf8')
  assert.match(temas, /#4c6666/)
  assert.match(temas, /#f7f4ec/)
  assert.match(temas, /dia_madre/)
  assert.match(temas, /color_frente_primario/)
})
