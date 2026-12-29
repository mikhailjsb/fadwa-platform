import { aNumero } from './formato.js'
// Alta de insumos desde la pantalla: un insumo es lo que se compra y se guarda (café, leche, vasos). Su unidad base no se cambia después.

export const UNIDADES_INSUMO = [
  ['g', 'Gramos (g): café, harina, azúcar'],
  ['ml', 'Mililitros (ml): leche, jarabes, agua'],
  ['u', 'Unidades (u): vasos, huevos, tapas'],
  ['porcion', 'Porciones: lo que se vende ya porcionado'],
]

const SINONIMOS = {
  g: 'g', gr: 'g', gramo: 'g', gramos: 'g', kg: null, kilo: null, kilos: null,
  ml: 'ml', mililitro: 'ml', mililitros: 'ml', cc: 'ml', l: null, lt: null, litro: null, litros: null,
  u: 'u', un: 'u', und: 'u', unidad: 'u', unidades: 'u',
  porcion: 'porcion', porciones: 'porcion', 'porción': 'porcion',
}

/** Un insumo suelto: nombre, unidad base y costo de referencia por unidad base (opcional). Devuelve {insumo} o {error}. */
export function validarInsumo({ nombre, unidad, costo }) {
  const n = String(nombre || '').trim()
  if (!n) return { error: 'Escribe el nombre del insumo.' }
  if (n.length > 120) return { error: 'El nombre es demasiado largo (máximo 120 letras).' }
  if (!UNIDADES_INSUMO.some(([u]) => u === unidad)) return { error: 'Elige en qué unidad se cuenta (gramos, mililitros, unidades o porciones).' }
  const insumo = { nombre: n, unidad }
  const c = String(costo ?? '').trim()
  if (c !== '') {
    const v = aNumero(c)
    if (!Number.isFinite(v) || v < 0) return { error: `El costo de «${n}» debe ser un número de cero o más.` }
    insumo.costo_referencia_clp = v
  }
  return { insumo }
}

/**
 * Varios insumos pegados desde una planilla: una línea por insumo, «nombre; unidad; costo por unidad (opcional)».
 * Acepta ; , o tabulación. kg y litros se rechazan con una explicación: la unidad es siempre la pequeña (g, ml).
 */
export function parsearInsumos(texto) {
  const insumos = []
  const errores = []
  String(texto || '').split(/\r?\n/).forEach((linea, i) => {
    if (!linea.trim()) return
    const partes = linea.split(/[;\t]|,(?!\d)/).map((x) => x.trim())
    const [nombre, u = '', costo = ''] = partes
    const clave = u.toLowerCase()
    if (clave in SINONIMOS && SINONIMOS[clave] === null) {
      errores.push(`Línea ${i + 1} («${nombre}»): usa gramos (g) o mililitros (ml), no kilos ni litros; al comprar se indica cuánto trae cada paquete.`)
      return
    }
    const r = validarInsumo({ nombre, unidad: SINONIMOS[clave] || clave, costo })
    if (r.error) errores.push(`Línea ${i + 1}: ${r.error}`)
    else insumos.push(r.insumo)
  })
  return { insumos, errores }
}
