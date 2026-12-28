// Plantilla del atril QR (frente ¿Qué pido? / reverso ¿Te gustó?).
// Pureo para node --test; defaults alineados con el atril acrílico físico de Fadwa.

export const REVERSO_URL_DEFAULT = 'https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac'

export const COLORES_DEFAULT = Object.freeze({
  color_frente_fondo: '#f7f4ec',
  color_frente_primario: '#2d7a77',
  color_ornamento: '#c5a255',
  color_reverso_fondo: '#4c6666',
  color_reverso_acento: '#ea9b4c',
})

export const ORNAMENTOS = Object.freeze([
  { id: 'taza', nombre: 'Taza árabe' },
  { id: 'farol', nombre: 'Farol oriental' },
  { id: 'estrella', nombre: 'Estrella geométrica' },
  { id: 'rama', nombre: 'Rama de café' },
  { id: 'logo', nombre: 'Logo Fadwa' },
])

export const IDEAS_PROMO = Object.freeze([
  '☕ Café turco del día',
  '🥐 Dulces árabes recién hechos',
  '📶 Wi-Fi + Carta digital',
  '⭐ Tu reseña nos ayuda',
])

/** Temas base (compat) + overrides de color por campo. */
export const TEMAS = {
  clasico: {
    id: 'clasico',
    nombre: 'Fadwa Clásico',
    frenteBg: '#f7f4ec',
    reversoBg: '#4c6666',
    teal: '#2d7a77',
    tealSoft: '#3b8b87',
    tealDeep: '#2c6e6b',
    gold: '#c5a255',
    goldBracket: '#b89b4d',
    cream: '#f7f3e8',
    charcoal: '#2c2a26',
    star: '#ea9b4c',
    arabescoFrente: '#3b8b87',
    arabescoReverso: '#9ec5c2',
  },
  esmeralda_noche: {
    id: 'esmeralda_noche',
    nombre: 'Esmeralda Noche',
    frenteBg: '#eef6f4',
    reversoBg: '#1f4a48',
    teal: '#1f6b68',
    tealSoft: '#2a8581',
    tealDeep: '#174f4d',
    gold: '#d4b56a',
    goldBracket: '#c4a45a',
    cream: '#f3f7f5',
    charcoal: '#1e2a28',
    star: '#e8a45a',
    arabescoFrente: '#2a8581',
    arabescoReverso: '#8fc4bf',
  },
  arena_dorada: {
    id: 'arena_dorada',
    nombre: 'Arena Dorada',
    frenteBg: '#f8f1e4',
    reversoBg: '#5a5246',
    teal: '#3d6f6c',
    tealSoft: '#4a8480',
    tealDeep: '#335a58',
    gold: '#c9a255',
    goldBracket: '#b89245',
    cream: '#faf4e8',
    charcoal: '#2f2a22',
    star: '#e29a48',
    arabescoFrente: '#4a8480',
    arabescoReverso: '#d4c4a0',
  },
}

/** Plantillas 1-clic: campaña + eventos de temporada. */
export const PLANTILLAS_CAMPANA = Object.freeze([
  {
    id: 'original',
    nombre: 'Original Fadwa',
    descripcion: 'Crema + verde petróleo, diseño físico exacto',
    swatches: ['#f7f4ec', '#2d7a77', '#c5a255', '#4c6666'],
    patch: {
      tema: 'clasico',
      ...COLORES_DEFAULT,
      frente_mensaje_especial: '',
      reverso_mensaje_especial: '',
      ornamento: 'taza',
    },
  },
  {
    id: 'cafe_turco',
    nombre: 'Tarde de Café Turco',
    descripcion: 'Crema cálido + dorado + cinta promo',
    swatches: ['#f6f1e6', '#1f4e4b', '#b68440', '#263c3a'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#f6f1e6',
      color_frente_primario: '#1f4e4b',
      color_ornamento: '#b68440',
      color_reverso_fondo: '#263c3a',
      color_reverso_acento: '#d4a05a',
      frente_mensaje_especial: '¡Pregunta por nuestro café turco recién preparado!',
      ornamento: 'taza',
    },
  },
  {
    id: 'noche_arabe',
    nombre: 'Noche Árabe',
    descripcion: 'Esmeralda profundo + detalles oro',
    swatches: ['#e8f2f1', '#1b4947', '#d4b56a', '#263c3c'],
    patch: {
      tema: 'esmeralda_noche',
      color_frente_fondo: '#e8f2f1',
      color_frente_primario: '#1b4947',
      color_ornamento: '#d4b56a',
      color_reverso_fondo: '#263c3c',
      color_reverso_acento: '#e8a45a',
      frente_mensaje_especial: '',
      ornamento: 'farol',
    },
  },
  {
    id: 'arena_especias',
    nombre: 'Arena y Especias',
    descripcion: 'Arena + terracota + dorados',
    swatches: ['#f4ead8', '#3d6f6c', '#a85a3a', '#5a5246'],
    patch: {
      tema: 'arena_dorada',
      color_frente_fondo: '#f4ead8',
      color_frente_primario: '#3d6f6c',
      color_ornamento: '#c9a255',
      color_reverso_fondo: '#5a5246',
      color_reverso_acento: '#a85a3a',
      frente_mensaje_especial: '',
      ornamento: 'estrella',
    },
  },
  {
    id: 'dulces_resena',
    nombre: 'Dulces & Reseña 5★',
    descripcion: 'Marfil limpio + promo de reseña',
    swatches: ['#faf8f2', '#2d7a77', '#c5a255', '#4c6666'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#faf8f2',
      color_frente_primario: '#2d7a77',
      color_ornamento: '#c5a255',
      color_reverso_fondo: '#4c6666',
      color_reverso_acento: '#ea9b4c',
      frente_mensaje_especial: 'Déjanos tu reseña y cuéntanos tu dulce favorito',
      reverso_mensaje_especial: 'Tu reseña nos ayuda a crecer',
      ornamento: 'rama',
    },
  },
  {
    id: 'dia_madre',
    nombre: 'Día de la Madre',
    descripcion: 'Rosa marfil + burdeos + dorado',
    swatches: ['#fdf5f6', '#9e3b5c', '#c89d54', '#5c2c3e'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#fdf5f6',
      color_frente_primario: '#9e3b5c',
      color_ornamento: '#c89d54',
      color_reverso_fondo: '#5c2c3e',
      color_reverso_acento: '#e8a0b0',
      frente_mensaje_especial: 'Feliz Día Mamá · Disfruta un dulce árabe especial hoy',
      ornamento: 'rama',
    },
  },
  {
    id: 'dia_padre',
    nombre: 'Día del Padre',
    descripcion: 'Crema + esmeralda + bronce',
    swatches: ['#f6f1e6', '#1f4e4b', '#b68440', '#263c3a'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#f6f1e6',
      color_frente_primario: '#1f4e4b',
      color_ornamento: '#b68440',
      color_reverso_fondo: '#263c3a',
      color_reverso_acento: '#d4a05a',
      frente_mensaje_especial: '¡Café turco para celebrar a papá!',
      ornamento: 'taza',
    },
  },
  {
    id: 'san_valentin',
    nombre: 'San Valentín',
    descripcion: 'Marfil rosado + carmín + oro',
    swatches: ['#fcf3f4', '#a63446', '#c99c52', '#4d222c'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#fcf3f4',
      color_frente_primario: '#a63446',
      color_ornamento: '#c99c52',
      color_reverso_fondo: '#4d222c',
      color_reverso_acento: '#e8909a',
      frente_mensaje_especial: 'Comparte un dulce árabe con quien más quieres',
      ornamento: 'estrella',
    },
  },
  {
    id: 'navidad',
    nombre: 'Navidad / Fiestas',
    descripcion: 'Crema cálido + verde pino + dorado',
    swatches: ['#faf6ee', '#1e523a', '#c79a3b', '#234234'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#faf6ee',
      color_frente_primario: '#1e523a',
      color_ornamento: '#c79a3b',
      color_reverso_fondo: '#234234',
      color_reverso_acento: '#d4a85a',
      frente_mensaje_especial: 'Felices fiestas · Café y dulces árabes para celebrar',
      ornamento: 'farol',
    },
  },
  {
    id: 'primavera_patrias',
    nombre: 'Primavera / Fiestas Patrias',
    descripcion: 'Marfil + azul/esmeralda + terracota',
    swatches: ['#f8f5ec', '#245b78', '#b85a3a', '#2e4a59'],
    patch: {
      tema: 'clasico',
      color_frente_fondo: '#f8f5ec',
      color_frente_primario: '#245b78',
      color_ornamento: '#c9a255',
      color_reverso_fondo: '#2e4a59',
      color_reverso_acento: '#b85a3a',
      frente_mensaje_especial: 'Celebra con nosotros · Café turco y dulces de la casa',
      ornamento: 'estrella',
    },
  },
])

export const ESTILOS_IA = Object.freeze([
  { id: 'acuarela', nombre: 'Acuarela cálida' },
  { id: 'filigrana', nombre: 'Filigrana dorada' },
  { id: 'botanico', nombre: 'Botánico árabe' },
  { id: 'minimalista', nombre: 'Minimalista crema' },
])

export const BLOQUES_EDITABLES = Object.freeze({
  frente_titulo: { cara: 'frente', etiqueta: 'Título frente', max: 80 },
  frente_subtitulo: { cara: 'frente', etiqueta: 'Subtítulo frente', max: 240 },
  frente_mensaje_especial: { cara: 'frente', etiqueta: 'Cinta promo', max: 160 },
  frente_paso_0: { cara: 'frente', etiqueta: 'Paso 1 frente', max: 120, paso: 0 },
  frente_paso_1: { cara: 'frente', etiqueta: 'Paso 2 frente', max: 120, paso: 1 },
  frente_paso_2: { cara: 'frente', etiqueta: 'Paso 3 frente', max: 120, paso: 2 },
  frente_arabe: { cara: 'frente', etiqueta: 'Saludo árabe', max: 80 },
  frente_bienvenida: { cara: 'frente', etiqueta: 'Bienvenida', max: 80 },
  frente_pie_url: { cara: 'frente', etiqueta: 'Pie URL', max: 160 },
  reverso_titulo: { cara: 'reverso', etiqueta: 'Título reverso', max: 80 },
  reverso_subtitulo: { cara: 'reverso', etiqueta: 'Subtítulo reverso', max: 240 },
  reverso_paso_0: { cara: 'reverso', etiqueta: 'Paso 1 reverso', max: 120, paso: 0 },
  reverso_paso_1: { cara: 'reverso', etiqueta: 'Paso 2 reverso', max: 120, paso: 1 },
  reverso_paso_2: { cara: 'reverso', etiqueta: 'Paso 3 reverso', max: 120, paso: 2 },
  reverso_mensaje_especial: { cara: 'reverso', etiqueta: 'Mensaje pie reverso', max: 160 },
})

const HEX = /^#([0-9a-fA-F]{6})$/
const MIME_OK = /^(data:image\/(png|jpeg|jpg|webp|svg\+xml);base64,)/i
const MAX_IMAGEN_CHARS = 480_000 // ~350 KB data URL

/** Orden de paneles por cara (impresión Letter landscape, voltear por borde corto). */
export const TRIPTICO_ORDEN_EXTERIOR = Object.freeze([5, 6, 1]) // Solapa | Contraportada | Portada
export const TRIPTICO_ORDEN_INTERIOR = Object.freeze([2, 3, 4]) // Destacados | Combos | ¿Qué pido?
export const TRIPTICO_GEOMETRIA = Object.freeze({
  hoja_ancho_mm: 279.4,
  hoja_alto_mm: 215.9,
  panel_ancho_mm: 93.13,
  margen_seguro_mm: 8,
  pliegues: ['33.333%', '66.666%'],
})

export const DIRECCION_FADWA = 'Arturo Prat 430, Loc 14 · Chillán'
export const INSTAGRAM_FADWA = '@fadwacafecultura'
export const PIE_LEGAL_FADWA = 'Cafetería Fadwa · RUT 76.000.009-7'

export const DEFAULTS_TRIPTICO = Object.freeze({
  portada_titulo: 'Especial Día de la Madre',
  portada_subtitulo: 'Cafetería Fadwa · Eventos',
  portada_fecha: 'Domingo · 11:00–17:00',
  portada_arabe: 'أهلاً وسهلاً',
  solapa_titulo: 'Historia & Cultura Fadwa',
  solapa_texto: 'Un rinconcito árabe en Chillán: café turco, dulces de la casa y hospitalidad de verdad.',
  solapa_promo: 'Invitación especial: pregunta por el menú del día y el combo familiar.',
  solapa_wifi: 'Wi-Fi FadwaCafe · clave en caja',
  solapa_nota: 'Nota del anfitrión: siéntete como en casa.',
  contraportada_titulo: '¿Te gustó?',
  contraportada_direccion: DIRECCION_FADWA,
  contraportada_horario: 'Lun–Sáb 9:00–20:00 · Dom 10:00–18:00',
  contraportada_instagram: INSTAGRAM_FADWA,
  contraportada_pie: PIE_LEGAL_FADWA,
  menu_titulo: 'Destacados del día',
  menu_items: [
    { nombre: 'Café turco', precio: '$3.500' },
    { nombre: 'Dulces árabes', precio: '$2.800' },
    { nombre: 'Empanada árabe', precio: '$2.200' },
    { nombre: 'Té con menta', precio: '$2.500' },
    { nombre: 'Baklava de la casa', precio: '$3.200' },
  ],
  combos_titulo: 'Combos para compartir',
  combos: [
    { titulo: 'Combo Fadwa', descripcion: 'Café turco + dulce árabe', precio: '$5.500' },
    { titulo: 'Mesa árabe', descripcion: '2 empanadas + té con menta', precio: '$6.900' },
    { titulo: 'Dulce encuentro', descripcion: 'Selección de postres para 2', precio: '$7.500' },
  ],
  combos_nota: 'Pregunta por la promoción del evento — cupos limitados.',
  pedido_titulo: '¿Qué pido?',
  pedido_pasos: [
    'Escanea el código con tu cámara',
    'Revisa nuestra carta',
    'Haz tu pedido con calma',
  ],
  pedido_bienvenida: 'Bienvenido a Fadwa',
})

export const BLOQUES_TRIPTICO = Object.freeze({
  portada_titulo: { panel: 1, etiqueta: 'Título portada', max: 80 },
  portada_subtitulo: { panel: 1, etiqueta: 'Subtítulo portada', max: 120 },
  portada_fecha: { panel: 1, etiqueta: 'Fecha / horario evento', max: 80 },
  portada_arabe: { panel: 1, etiqueta: 'Saludo árabe', max: 80 },
  solapa_titulo: { panel: 5, etiqueta: 'Título solapa', max: 80 },
  solapa_texto: { panel: 5, etiqueta: 'Historia / cultura', max: 320 },
  solapa_promo: { panel: 5, etiqueta: 'Promo / invitación', max: 200 },
  solapa_wifi: { panel: 5, etiqueta: 'Wi-Fi', max: 120 },
  solapa_nota: { panel: 5, etiqueta: 'Nota de anfitrión', max: 160 },
  contraportada_titulo: { panel: 6, etiqueta: 'Título contraportada', max: 80 },
  contraportada_direccion: { panel: 6, etiqueta: 'Dirección', max: 120 },
  contraportada_horario: { panel: 6, etiqueta: 'Horario', max: 120 },
  contraportada_instagram: { panel: 6, etiqueta: 'Instagram', max: 60 },
  contraportada_pie: { panel: 6, etiqueta: 'Pie legal', max: 120 },
  menu_titulo: { panel: 2, etiqueta: 'Título menú', max: 80 },
  combos_titulo: { panel: 3, etiqueta: 'Título combos', max: 80 },
  combos_nota: { panel: 3, etiqueta: 'Nota especial combos', max: 200 },
  pedido_titulo: { panel: 4, etiqueta: 'Título pedido QR', max: 80 },
  pedido_paso_0: { panel: 4, etiqueta: 'Paso 1 pedido', max: 120, paso: 0 },
  pedido_paso_1: { panel: 4, etiqueta: 'Paso 2 pedido', max: 120, paso: 1 },
  pedido_paso_2: { panel: 4, etiqueta: 'Paso 3 pedido', max: 120, paso: 2 },
  pedido_bienvenida: { panel: 4, etiqueta: 'Bienvenida', max: 80 },
})

export const DEFAULTS_PLANTILLA = Object.freeze({
  tema: 'clasico',
  mostrar_rut: true,
  mostrar_sucursal: true,
  incluir_reverso: true,
  frente_titulo: '¿Qué pido?',
  frente_subtitulo: 'Escanea y descubre nuestra carta completa desde tu celular.',
  frente_mensaje_especial: '',
  frente_pasos: [
    'Escanea el código con tu cámara',
    'Revisa nuestra carta',
    'Ingresa el PIN y pide desde tu mesa',
  ],
  frente_arabe: 'أهلاً وسهلاً',
  frente_mostrar_arabe: true,
  frente_bienvenida: 'Bienvenido a Fadwa',
  frente_pie_url: 'También en cafeteriafadwa.com/carta.html',
  reverso_titulo: '¿Te gustó?',
  reverso_subtitulo: 'Déjanos tu reseña en Google Maps. Así más gente descubre nuestro rinconcito árabe.',
  reverso_url: REVERSO_URL_DEFAULT,
  reverso_etiqueta: 'Google Maps',
  reverso_pasos: [
    'Escanea el código con tu cámara o acerca el celular',
    'Elige tus estrellas',
    'Cuéntanos qué probaste',
  ],
  reverso_mensaje_especial: '',
  ...COLORES_DEFAULT,
  imagen_frente_url: '',
  imagen_frente_modo: 'fondo', // fondo | sello
  imagen_frente_opacidad: 0.12,
  imagen_reverso_url: '',
  imagen_reverso_opacidad: 0.12,
  ornamento: 'taza',
  tamano_qr: 'normal', // normal | grande
  escala_titulo: 'grande', // pequeno | normal | grande
  plantilla_id: 'original',
  estudio_modo: 'atril', // atril | triptico
  /** a4_doble | carta_doble | a6_frente — PNG y @media print. */
  formato_papel: 'a4_doble',
  triptico: { ...DEFAULTS_TRIPTICO },
})

/** URL de reseñas: override → env → default físico Fadwa. */
export function urlResenasGoogle(override) {
  const env = (typeof process !== 'undefined' && process.env && process.env.NEXT_PUBLIC_GOOGLE_REVIEWS_URL) || ''
  for (const candidata of [override, env, REVERSO_URL_DEFAULT]) {
    const t = String(candidata || '').trim()
    if (/^https?:\/\//i.test(t)) return t
  }
  return REVERSO_URL_DEFAULT
}

function saneaHex(valor, fallback) {
  const t = String(valor || '').trim()
  return HEX.test(t) ? t.toLowerCase() : fallback
}

function saneaImagen(valor) {
  const t = String(valor || '').trim()
  if (!t) return ''
  if (!MIME_OK.test(t)) return ''
  if (/<script|javascript:/i.test(t)) return ''
  if (t.length > MAX_IMAGEN_CHARS) return ''
  return t
}

function saneaOpacidad(valor, fallback = 0.12) {
  const n = Number(valor)
  if (!Number.isFinite(n)) return fallback
  return Math.min(0.35, Math.max(0.05, n))
}

/** Resuelve paleta efectiva: tema base + overrides de color custom. */
export function temaAtril(idOPlantilla) {
  const esObj = idOPlantilla && typeof idOPlantilla === 'object'
  const id = esObj ? idOPlantilla.tema : idOPlantilla
  const base = { ...(TEMAS[id] || TEMAS.clasico) }
  if (!esObj) return base
  const p = idOPlantilla
  const frenteBg = saneaHex(p.color_frente_fondo, base.frenteBg)
  const primario = saneaHex(p.color_frente_primario, base.teal)
  const oro = saneaHex(p.color_ornamento, base.gold)
  const reversoBg = saneaHex(p.color_reverso_fondo, base.reversoBg)
  const acento = saneaHex(p.color_reverso_acento, base.star)
  return {
    ...base,
    frenteBg,
    reversoBg,
    teal: primario,
    tealSoft: primario,
    tealDeep: primario,
    gold: oro,
    goldBracket: oro,
    star: acento,
    arabescoFrente: primario,
    arabescoReverso: aclarar(reversoBg, 0.35),
    cream: '#f7f3e8',
  }
}

function aclarar(hex, cantidad) {
  const m = HEX.exec(hex)
  if (!m) return '#9ec5c2'
  const n = parseInt(m[1], 16)
  const r = Math.min(255, Math.round(((n >> 16) & 255) + (255 - ((n >> 16) & 255)) * cantidad))
  const g = Math.min(255, Math.round(((n >> 8) & 255) + (255 - ((n >> 8) & 255)) * cantidad))
  const b = Math.min(255, Math.round((n & 255) + (255 - (n & 255)) * cantidad))
  return `#${((r << 16) | (g << 8) | b).toString(16).padStart(6, '0')}`
}

export function aplicarPlantillaCampana(id) {
  const p = PLANTILLAS_CAMPANA.find((x) => x.id === id)
  if (!p) return {}
  return { ...p.patch, plantilla_id: p.id }
}

function clonarTriptico(src) {
  const t = src && typeof src === 'object' ? src : {}
  return {
    ...DEFAULTS_TRIPTICO,
    ...t,
    menu_items: Array.isArray(t.menu_items)
      ? t.menu_items.slice(0, 8).map((it) => ({
        nombre: String(it?.nombre ?? '').trim().slice(0, 80) || 'Ítem',
        precio: String(it?.precio ?? '').trim().slice(0, 24),
      }))
      : DEFAULTS_TRIPTICO.menu_items.map((it) => ({ ...it })),
    combos: Array.isArray(t.combos)
      ? t.combos.slice(0, 5).map((c) => ({
        titulo: String(c?.titulo ?? '').trim().slice(0, 80) || 'Combo',
        descripcion: String(c?.descripcion ?? '').trim().slice(0, 160),
        precio: String(c?.precio ?? '').trim().slice(0, 24),
      }))
      : DEFAULTS_TRIPTICO.combos.map((c) => ({ ...c })),
    pedido_pasos: Array.isArray(t.pedido_pasos)
      ? [0, 1, 2].map((i) => String(t.pedido_pasos[i] ?? DEFAULTS_TRIPTICO.pedido_pasos[i] ?? '').trim()
        || DEFAULTS_TRIPTICO.pedido_pasos[i])
      : [...DEFAULTS_TRIPTICO.pedido_pasos],
  }
}

export function fusionarTriptico(parcial) {
  const base = clonarTriptico(DEFAULTS_TRIPTICO)
  if (!parcial || typeof parcial !== 'object') return base
  const out = clonarTriptico({ ...base, ...parcial })
  for (const clave of Object.keys(DEFAULTS_TRIPTICO)) {
    if (clave === 'menu_items' || clave === 'combos' || clave === 'pedido_pasos') continue
    if (clave in parcial) out[clave] = String(parcial[clave] ?? '').trim().slice(0, 320)
  }
  if (Array.isArray(parcial.menu_items)) {
    out.menu_items = parcial.menu_items.slice(0, 8).map((it, i) => ({
      nombre: String(it?.nombre ?? '').trim().slice(0, 80)
        || DEFAULTS_TRIPTICO.menu_items[i]?.nombre
        || `Ítem ${i + 1}`,
      precio: String(it?.precio ?? '').trim().slice(0, 24),
    }))
    if (out.menu_items.length < 1) out.menu_items = DEFAULTS_TRIPTICO.menu_items.map((it) => ({ ...it }))
  }
  if (Array.isArray(parcial.combos)) {
    out.combos = parcial.combos.slice(0, 5).map((c, i) => ({
      titulo: String(c?.titulo ?? '').trim().slice(0, 80)
        || DEFAULTS_TRIPTICO.combos[i]?.titulo
        || `Combo ${i + 1}`,
      descripcion: String(c?.descripcion ?? '').trim().slice(0, 160),
      precio: String(c?.precio ?? '').trim().slice(0, 24),
    }))
    if (out.combos.length < 1) out.combos = DEFAULTS_TRIPTICO.combos.map((c) => ({ ...c }))
  }
  return out
}

export function valorBloque(plantilla, bloqueId) {
  const metaTri = BLOQUES_TRIPTICO[bloqueId]
  if (metaTri) {
    const t = plantilla.triptico || DEFAULTS_TRIPTICO
    if (bloqueId.startsWith('pedido_paso_')) return (t.pedido_pasos || [])[metaTri.paso] || ''
    return t[bloqueId] || ''
  }
  const meta = BLOQUES_EDITABLES[bloqueId]
  if (!meta) return ''
  if (bloqueId.startsWith('frente_paso_')) return (plantilla.frente_pasos || [])[meta.paso] || ''
  if (bloqueId.startsWith('reverso_paso_')) return (plantilla.reverso_pasos || [])[meta.paso] || ''
  return plantilla[bloqueId] || ''
}

export function patchBloque(plantilla, bloqueId, valor) {
  const metaTri = BLOQUES_TRIPTICO[bloqueId]
  if (metaTri) {
    const t = fusionarTriptico(plantilla.triptico)
    const texto = String(valor ?? '').slice(0, metaTri.max)
    if (bloqueId.startsWith('pedido_paso_')) {
      const pasos = [...(t.pedido_pasos || [])]
      pasos[metaTri.paso] = texto
      return { ...plantilla, triptico: { ...t, pedido_pasos: pasos } }
    }
    return { ...plantilla, triptico: { ...t, [bloqueId]: texto } }
  }
  const meta = BLOQUES_EDITABLES[bloqueId]
  if (!meta) return plantilla
  const txt = String(valor ?? '').slice(0, meta.max)
  if (bloqueId.startsWith('frente_paso_')) {
    const pasos = [...(plantilla.frente_pasos || [])]
    pasos[meta.paso] = txt
    return { ...plantilla, frente_pasos: pasos }
  }
  if (bloqueId.startsWith('reverso_paso_')) {
    const pasos = [...(plantilla.reverso_pasos || [])]
    pasos[meta.paso] = txt
    return { ...plantilla, reverso_pasos: pasos }
  }
  return { ...plantilla, [bloqueId]: txt }
}

/** Patch de ítem del menú del tríptico (nombre/precio) o add/remove. */
export function patchMenuTriptico(plantilla, accion, idx, campo, valor) {
  const t = fusionarTriptico(plantilla.triptico)
  const items = [...(t.menu_items || [])]
  if (accion === 'add') {
    if (items.length >= 8) return plantilla
    items.push({ nombre: 'Nuevo ítem', precio: '' })
  } else if (accion === 'remove') {
    if (items.length <= 1) return plantilla
    items.splice(Math.max(0, idx), 1)
  } else if (accion === 'set') {
    if (!items[idx]) return plantilla
    const next = { ...items[idx] }
    if (campo === 'nombre') next.nombre = String(valor ?? '').slice(0, 80)
    if (campo === 'precio') next.precio = String(valor ?? '').slice(0, 24)
    items[idx] = next
  } else {
    return plantilla
  }
  return { ...plantilla, triptico: { ...t, menu_items: items } }
}

export function patchComboTriptico(plantilla, accion, idx, campo, valor) {
  const t = fusionarTriptico(plantilla.triptico)
  const combos = [...(t.combos || [])]
  if (accion === 'add') {
    if (combos.length >= 5) return plantilla
    combos.push({ titulo: 'Nuevo combo', descripcion: '', precio: '' })
  } else if (accion === 'remove') {
    if (combos.length <= 1) return plantilla
    combos.splice(Math.max(0, idx), 1)
  } else if (accion === 'set') {
    if (!combos[idx]) return plantilla
    const next = { ...combos[idx] }
    if (campo === 'titulo') next.titulo = String(valor ?? '').slice(0, 80)
    if (campo === 'descripcion') next.descripcion = String(valor ?? '').slice(0, 160)
    if (campo === 'precio') next.precio = String(valor ?? '').slice(0, 24)
    combos[idx] = next
  } else {
    return plantilla
  }
  return { ...plantilla, triptico: { ...t, combos } }
}

export function fusionarPlantilla(parcial) {
  const base = {
    ...DEFAULTS_PLANTILLA,
    frente_pasos: [...DEFAULTS_PLANTILLA.frente_pasos],
    reverso_pasos: [...DEFAULTS_PLANTILLA.reverso_pasos],
    triptico: fusionarTriptico(DEFAULTS_TRIPTICO),
  }
  if (!parcial || typeof parcial !== 'object') {
    base.reverso_url = urlResenasGoogle(base.reverso_url)
    return base
  }
  const out = { ...base, ...parcial }
  for (const clave of [
    'frente_titulo', 'frente_subtitulo', 'frente_mensaje_especial', 'frente_arabe',
    'frente_bienvenida', 'frente_pie_url', 'reverso_titulo', 'reverso_subtitulo',
    'reverso_etiqueta', 'reverso_mensaje_especial', 'tema', 'plantilla_id',
    'ornamento', 'tamano_qr', 'escala_titulo', 'imagen_frente_modo', 'estudio_modo',
    'formato_papel',
  ]) {
    if (clave in parcial) out[clave] = String(parcial[clave] ?? '').trim()
  }
  out.frente_pasos = Array.isArray(parcial.frente_pasos)
    ? [0, 1, 2].map((i) => String(parcial.frente_pasos[i] ?? base.frente_pasos[i] ?? '').trim() || base.frente_pasos[i])
    : [...base.frente_pasos]
  out.reverso_pasos = Array.isArray(parcial.reverso_pasos)
    ? [0, 1, 2].map((i) => String(parcial.reverso_pasos[i] ?? base.reverso_pasos[i] ?? '').trim() || base.reverso_pasos[i])
    : [...base.reverso_pasos]
  if (!TEMAS[out.tema]) out.tema = 'clasico'
  out.reverso_url = urlResenasGoogle(out.reverso_url)
  for (const k of ['mostrar_rut', 'mostrar_sucursal', 'incluir_reverso', 'frente_mostrar_arabe']) {
    out[k] = !!out[k]
  }
  for (const k of Object.keys(COLORES_DEFAULT)) {
    out[k] = saneaHex(out[k], COLORES_DEFAULT[k])
  }
  out.imagen_frente_url = saneaImagen(out.imagen_frente_url)
  out.imagen_reverso_url = saneaImagen(out.imagen_reverso_url)
  out.imagen_frente_modo = out.imagen_frente_modo === 'sello' ? 'sello' : 'fondo'
  out.imagen_frente_opacidad = saneaOpacidad(out.imagen_frente_opacidad, 0.12)
  out.imagen_reverso_opacidad = saneaOpacidad(out.imagen_reverso_opacidad, 0.12)
  if (!ORNAMENTOS.some((o) => o.id === out.ornamento)) out.ornamento = 'taza'
  out.tamano_qr = out.tamano_qr === 'grande' ? 'grande' : 'normal'
  if (!['pequeno', 'normal', 'grande'].includes(out.escala_titulo)) out.escala_titulo = 'grande'
  out.estudio_modo = out.estudio_modo === 'triptico' ? 'triptico' : 'atril'
  if (!['a4_doble', 'carta_doble', 'a6_frente'].includes(out.formato_papel)) {
    out.formato_papel = 'a4_doble'
  }
  out.triptico = fusionarTriptico(parcial.triptico)
  return out
}
