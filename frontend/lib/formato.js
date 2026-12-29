// Formato de números y moneda de lo que ve el equipo. Sin dependencias del navegador, para poder probarlo con node --test.
// Los separadores, la moneda y los decimales vienen de la configuración de la empresa (`/cafeteria/formato`, en `/yo`); sin ella rige el chileno.

export const FORMATO_CHILE = Object.freeze({
  decimal_pantalla: ',', miles_pantalla: '.', moneda_codigo: 'CLP', moneda_simbolo: '$', moneda_decimales: 0, simbolo_antes: true,
  archivo_separador: ';', archivo_decimal: ',',
})

let formato = FORMATO_CHILE

/** Fija el formato de toda la pantalla (lo llama `useAmbito` al cargar). Un formato incompleto o nulo cae al chileno. */
export function configurarFormato(f) {
  formato = f && typeof f === 'object' ? { ...FORMATO_CHILE, ...f } : FORMATO_CHILE
}
export function formatoActual() { return formato }

function agrupar(entero, miles) {
  if (!miles || entero.length <= 3) return entero
  return entero.replace(/\B(?=(\d{3})+(?!\d))/g, miles)
}

/** 1234567.5 con 2 decimales → «1.234.567,50» (o «1,234,567.50», según la configuración). */
export function numero(valor, decimales = 0, f = formato) {
  const n = Number(valor)
  if (valor === null || valor === undefined || valor === '' || !Number.isFinite(n)) return ''
  const fijo = Math.abs(n).toFixed(decimales)
  const [entero, frac] = fijo.split('.')
  const cuerpo = agrupar(entero, f.miles_pantalla) + (decimales ? f.decimal_pantalla + frac : '')
  return (n < 0 && Number(fijo) !== 0 ? '-' : '') + cuerpo
}

/** 4500 → «$4.500». Un monto desconocido se muestra como tal, nunca como $0. */
export function pesos(monto, f = formato) {
  if (monto === null || monto === undefined || Number.isNaN(Number(monto))) return 'sin dato'
  const n = Number(monto)
  const cuerpo = numero(Math.abs(n), f.moneda_decimales, f)
  const signo = n < 0 && cuerpo.replace(/[^1-9]/g, '') ? '-' : ''
  return signo + (f.simbolo_antes ? f.moneda_simbolo + cuerpo : cuerpo + ' ' + f.moneda_simbolo)
}

/** Como `leerNumero`, pero un campo vacío vale 0 (así lo trataban los formularios antes): lo inválido sigue siendo NaN. */
export function aNumero(texto, f = formato) {
  return texto === null || texto === undefined || String(texto).trim() === '' ? 0 : leerNumero(texto, f)
}

/**
 * Lee un número escrito por una persona: «1.234,56», «1234,56», «$ 1.500», «1,5», «1.5».
 * Un solo punto o una sola coma seguidos de EXACTAMENTE tres dígitos (y un grupo inicial de 1 a 3 dígitos que no sea 0) son miles solo si ese
 * separador es el de miles configurado: «1.500» es 1500 en Chile, pero «1,500» es 1,5. Con ambos separadores, el último es el decimal.
 * Devuelve NaN si no es un número (nunca 0 por error): quien llama decide qué hacer con un campo vacío.
 */
export function leerNumero(texto, f = formato) {
  if (typeof texto === 'number') return Number.isFinite(texto) ? texto : NaN
  let t = String(texto ?? '').replace(/[\s$]|CLP|USD|EUR/gi, '').replace(f.moneda_simbolo || '$', '')
  if (!t) return NaN
  let signo = 1
  if (t.startsWith('-')) { signo = -1; t = t.slice(1) } else if (t.startsWith('+')) t = t.slice(1)
  if (!/^[\d.,]+$/.test(t) || /^[.,]|[.,]$/.test(t)) return NaN
  const puntos = (t.match(/\./g) || []).length
  const comas = (t.match(/,/g) || []).length
  let decimal = null
  if (puntos && comas) {
    decimal = t.lastIndexOf('.') > t.lastIndexOf(',') ? '.' : ','
  } else if (puntos + comas === 1) {
    const sep = puntos ? '.' : ','
    const [izq, der] = t.split(sep)
    const esMiles = der.length === 3 && izq.length >= 1 && izq.length <= 3 && izq !== '0' && f.miles_pantalla === sep
    decimal = esMiles ? null : sep
  } else if (puntos + comas > 1) {
    const sep = puntos ? '.' : ','
    const grupos = t.split(sep)
    if (!grupos.slice(1).every((g) => g.length === 3) || grupos[0].length > 3) return NaN
  }
  let limpio = t
  if (decimal) {
    const otro = decimal === '.' ? ',' : '.'
    if ((t.match(new RegExp('\\' + decimal, 'g')) || []).length > 1) return NaN
    limpio = t.split(otro).join('').replace(decimal, '.')
  } else {
    limpio = t.replace(/[.,]/g, '')
  }
  const n = Number(limpio)
  return Number.isFinite(n) ? signo * n : NaN
}

/** Minutos transcurridos desde una fecha ISO, para el tiempo de espera en cocina. */
export function minutosDesde(iso, ahora = Date.now()) {
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return null
  return Math.max(0, Math.floor((ahora - t) / 60000))
}

const ESTACIONES = { cocina: 'Cocina', barra: 'Barra', vitrina: 'Vitrina' }
export function nombreEstacion(e) {
  return ESTACIONES[e] || e
}

const ESTADOS = {
  registrada: 'Por enviar',
  guardada: 'Guardado sin conexión',
  guardada_envio: 'Se enviará a cocina al volver internet',
  enviada: 'En preparación',
  preparada: 'Lista para entregar',
  entregada: 'Entregada',
  cancelada: 'Cancelada',
  baja: 'Dada de baja',
}
export function nombreEstado(e) {
  return ESTADOS[e] || e
}

/** Fecha (AAAA-MM-DD) de un instante del servicio en hora de Chile: un registro de las 21:00 no aparece como del día siguiente. */
export function fechaChile(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Santiago', year: 'numeric', month: '2-digit', day: '2-digit' }).format(d)
}

// «23-12-2026 16:00» en hora de Chile; vacío si la fecha no es válida.
export function fechaHoraChile(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'America/Santiago', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(d).map((x) => [x.type, x.value]))
  return `${p.day}-${p.month}-${p.year} ${p.hour === '24' ? '00' : p.hour}:${p.minute}`
}

