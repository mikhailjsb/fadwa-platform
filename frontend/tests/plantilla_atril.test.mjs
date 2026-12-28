import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  BLOQUES_EDITABLES,
  BLOQUES_TRIPTICO,
  COLORES_DEFAULT,
  DEFAULTS_PLANTILLA,
  DEFAULTS_TRIPTICO,
  DIRECCION_FADWA,
  IDEAS_PROMO,
  INSTAGRAM_FADWA,
  ORNAMENTOS,
  PIE_LEGAL_FADWA,
  PLANTILLAS_CAMPANA,
  REVERSO_URL_DEFAULT,
  TRIPTICO_GEOMETRIA,
  TRIPTICO_ORDEN_EXTERIOR,
  TRIPTICO_ORDEN_INTERIOR,
  aplicarPlantillaCampana,
  fusionarPlantilla,
  fusionarTriptico,
  patchBloque,
  patchComboTriptico,
  patchMenuTriptico,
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
  assert.match(editor, /siempreAbierto/)
  assert.match(editor, /Estudio de impresión|Estudio del atril QR/)
  assert.match(editor, /\/carta\/plantilla-atril/)
  assert.match(editor, /generar-arte/)
  assert.match(editor, /plantilla-\$\{p\.id\}|plantilla-dia_madre/)
  assert.match(editor, /Descargar PNG/)
  assert.match(editor, /pickers-color|color_frente_fondo/)
  assert.match(editor, /rail-\$\{t\.id\}|rail-plantillas/)
  assert.match(exportar, /exportarAtrilPng|exportarImpresionPng|render_impresion_canvas/)
  assert.match(exportar, /comprimirImagenAtril/)
  assert.match(exportar, /FORMATOS_PAPEL_ATRIL|resolverFormatoPapel/)
  const render = readFileSync(join(root, 'lib/render_impresion_canvas.js'), 'utf8')
  assert.match(render, /exportarImpresionPng/)
  assert.match(render, /Canvas|getContext\('2d'\)/)
  assert.doesNotMatch(render, /createElementNS|SVGForeignObjectElement|<foreignObject/)
  assert.doesNotMatch(render, /window\.getComputedStyle|inlineEstilosComputados/)
  assert.match(render, /2480/)
  assert.match(render, /a6_frente|a4_doble/)
  assert.match(render, /triptico|TRIPTICO/)
  assert.match(render, /drawArabesco|fitFontSize/)
  assert.match(editor, /exportarImpresionPng/)
  assert.match(editor, /formato-papel|papel-a4_doble|FORMATOS_PAPEL_ATRIL/)
  assert.match(cartel, /atril-papel-|data-papel|resolverFormatoPapel/)
  assert.match(cartel, /atril-bloque-editor|editor-inline-/)
  assert.match(cartel, /live:\s*true|commit:\s*false,\s*live/)
  assert.match(page, /EditorAtrilQr/)
  assert.doesNotMatch(page, /from '\.\/cartel_mesa_qr\.js'/)
})

test('CSS estudio Canva + impresión atril A4 landscape', () => {
  const css = readFileSync(join(root, 'app/globals.css'), 'utf8')
  assert.match(css, /@page\s+qr-mesa\s*\{\s*size:\s*A4\s+landscape/)
  assert.match(css, /@page\s+qr-mesa-a6/)
  assert.match(css, /@page\s+qr-mesa-carta/)
  assert.match(css, /print-color-adjust:\s*exact/)
  assert.match(css, /body\.imprime-qr-mesa\s*>\s*\*:not\(\.zona-impresion-qr\)/)
  assert.doesNotMatch(css, /body\.imprime-qr-mesa\s+\*\s*\{\s*visibility:\s*hidden/)
  assert.match(css, /\.atril-estudio-shell/)
  assert.match(css, /\.atril-plantilla-card/)
  assert.match(css, /\.atril-bloque-activo/)
  assert.match(css, /\.atril-cara/)
  assert.match(css, /\.atril-titulo[\s\S]*white-space:\s*nowrap/)
  assert.match(css, /\.atril-arabe[\s\S]*white-space:\s*nowrap/)
  assert.match(css, /\.atril-papel-a4-doble|\.atril-papel-a6-frente/)
  assert.match(css, /body\.imprime-qr-mesa \.atril-bloque/)
  const temas = readFileSync(join(root, 'lib/plantilla_atril.js'), 'utf8')
  assert.match(temas, /#4c6666/)
  assert.match(temas, /#f7f4ec/)
  assert.match(temas, /dia_madre/)
  assert.match(temas, /color_frente_primario/)
  assert.match(temas, /formato_papel/)
})

test('tríptico Letter: geometría, orden 6 paneles y defaults Fadwa', () => {
  assert.deepEqual([...TRIPTICO_ORDEN_EXTERIOR], [5, 6, 1])
  assert.deepEqual([...TRIPTICO_ORDEN_INTERIOR], [2, 3, 4])
  assert.equal(TRIPTICO_GEOMETRIA.hoja_ancho_mm, 279.4)
  assert.equal(TRIPTICO_GEOMETRIA.hoja_alto_mm, 215.9)
  assert.equal(TRIPTICO_GEOMETRIA.panel_ancho_mm, 93.13)
  assert.equal(TRIPTICO_GEOMETRIA.margen_seguro_mm, 8)
  assert.deepEqual([...TRIPTICO_GEOMETRIA.pliegues], ['33.333%', '66.666%'])
  assert.equal(DEFAULTS_TRIPTICO.contraportada_direccion, DIRECCION_FADWA)
  assert.equal(DEFAULTS_TRIPTICO.contraportada_instagram, INSTAGRAM_FADWA)
  assert.equal(DEFAULTS_TRIPTICO.contraportada_pie, PIE_LEGAL_FADWA)
  assert.equal(DEFAULTS_TRIPTICO.contraportada_titulo, '¿Te gustó?')
  assert.equal(DEFAULTS_TRIPTICO.pedido_titulo, '¿Qué pido?')
  assert.ok(DEFAULTS_TRIPTICO.menu_items.length >= 4)
  assert.equal(DEFAULTS_TRIPTICO.combos.length, 3)
  assert.ok(BLOQUES_TRIPTICO.portada_titulo)
  assert.ok(BLOQUES_TRIPTICO.solapa_nota)
})

test('tríptico: fusión, edición inline y menú/combos add-remove', () => {
  const base = fusionarPlantilla({ estudio_modo: 'triptico' })
  assert.equal(base.estudio_modo, 'triptico')
  assert.equal(base.triptico.portada_arabe, 'أهلاً وسهلاً')
  assert.equal(valorBloque(base, 'portada_titulo'), 'Especial Día de la Madre')
  const editado = patchBloque(base, 'menu_titulo', 'Destacados de hoy')
  assert.equal(editado.triptico.menu_titulo, 'Destacados de hoy')
  assert.equal(valorBloque(editado, 'menu_titulo'), 'Destacados de hoy')
  const conItem = patchMenuTriptico(editado, 'add')
  assert.equal(conItem.triptico.menu_items.length, editado.triptico.menu_items.length + 1)
  const renombrado = patchMenuTriptico(conItem, 'set', 0, 'nombre', 'Café turco premium')
  assert.equal(renombrado.triptico.menu_items[0].nombre, 'Café turco premium')
  const sinUno = patchMenuTriptico(renombrado, 'remove', renombrado.triptico.menu_items.length - 1)
  assert.equal(sinUno.triptico.menu_items.length, renombrado.triptico.menu_items.length - 1)
  const combo = patchComboTriptico(sinUno, 'set', 1, 'precio', '$7.200')
  assert.equal(combo.triptico.combos[1].precio, '$7.200')
  const t = fusionarTriptico({ menu_items: [{ nombre: 'Solo', precio: '$1' }] })
  assert.equal(t.menu_items.length, 1)
  assert.equal(t.menu_items[0].nombre, 'Solo')
})

test('tríptico: editor + CSS Letter print (2 páginas, sin ghost)', () => {
  const editor = readFileSync(join(root, 'app/carta/editor_atril_qr.js'), 'utf8')
  const cartel = readFileSync(join(root, 'app/carta/cartel_triptico.js'), 'utf8')
  const css = readFileSync(join(root, 'app/globals.css'), 'utf8')
  assert.match(editor, /Tríptico de eventos \(Carta\)/)
  assert.match(editor, /Atril de mesa \(A4\)/)
  assert.match(editor, /Estudio de impresión/)
  assert.match(editor, /modo-\$\{id\}|modo-triptico/)
  assert.match(editor, /imprime-triptico-carta/)
  assert.match(editor, /Imprimir \(2 hojas Carta\)/)
  assert.match(editor, /Cara exterior \(Portada\)/)
  assert.match(editor, /Cara interior \(Menú\)/)
  assert.match(editor, /Ambas caras/)
  assert.match(cartel, /TRIPTICO_ORDEN_EXTERIOR/)
  assert.match(cartel, /TRIPTICO_ORDEN_INTERIOR/)
  assert.match(cartel, /data-orden/)
  assert.match(cartel, /triptico-panel-5|data-panel=\{5\}|n=\{5\}/)
  assert.match(cartel, /Arturo Prat|contraportada_direccion/)
  assert.match(cartel, /logo-fadwa\.png/)
  assert.match(cartel, /¿Qué pido\?/)
  assert.match(css, /@page\s+triptico-carta\s*\{\s*size:\s*letter\s+landscape/)
  assert.match(css, /body\.imprime-triptico-carta/)
  assert.match(css, /page-break-after:\s*always/)
  assert.match(css, /93\.13/)
  assert.match(css, /279\.4mm/)
  assert.match(css, /215\.9mm/)
  assert.match(css, /padding:\s*8mm/)
  assert.match(css, /33\.333%/)
  assert.match(css, /66\.666%/)
  assert.doesNotMatch(css, /body\.imprime-triptico-carta\s+\*\s*\{\s*visibility:\s*hidden/)
})
