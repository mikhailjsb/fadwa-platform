// Plantilla del atril QR (frente ¿Qué pido? / reverso ¿Te gustó?).
// Pureo para node --test; defaults alineados con el atril acrílico físico de Fadwa.

export const REVERSO_URL_DEFAULT = 'https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac'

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

export function temaAtril(id) {
  return TEMAS[id] || TEMAS.clasico
}

export function fusionarPlantilla(parcial) {
  const base = { ...DEFAULTS_PLANTILLA, frente_pasos: [...DEFAULTS_PLANTILLA.frente_pasos], reverso_pasos: [...DEFAULTS_PLANTILLA.reverso_pasos] }
  if (!parcial || typeof parcial !== 'object') {
    base.reverso_url = urlResenasGoogle(base.reverso_url)
    return base
  }
  const out = { ...base, ...parcial }
  for (const clave of [
    'frente_titulo', 'frente_subtitulo', 'frente_mensaje_especial', 'frente_arabe',
    'frente_bienvenida', 'frente_pie_url', 'reverso_titulo', 'reverso_subtitulo',
    'reverso_etiqueta', 'reverso_mensaje_especial', 'tema',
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
  return out
}
