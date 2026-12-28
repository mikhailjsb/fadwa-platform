// Parámetros y lógica de la pantalla de cocina (KDS): activos vs histórico.
// Sin dependencias del navegador, para poder probarlo con node --test.

import { minutosDesde } from './formato.js'
import { paginar } from './paginar.js'

export const ESTACIONES = ['cocina', 'barra', 'vitrina']

/** Un ticket «listo» sigue en Activos solo durante esta ventana (minutos). */
export const LISTO_ACTIVO_MIN = 30

/** Listos sin entregar más viejos que esto (horas) son rezagados limpiables en lote. */
export const REZAGADO_HORAS = 24

export const ACTIVOS_POR_PAGINA = 8
export const HISTORICO_POR_PAGINA = 12

export const FILTROS_HISTORICO = [
  { id: 'todos', etiqueta: 'Todos' },
  { id: 'listos', etiqueta: 'Listos sin entregar' },
  { id: 'rezagados', etiqueta: 'Rezagados (>24h)' },
  { id: 'entregados', etiqueta: 'Entregados' },
]

/** Estación y modo de pantalla completa desde la URL. Un valor desconocido se ignora: nunca deja la pantalla en blanco. */
export function leerParametros(search = '') {
  const q = new URLSearchParams(search)
  const e = (q.get('estacion') || '').toLowerCase()
  const si = (k) => ['1', 'si', 'true'].includes((q.get(k) || '').toLowerCase())
  return { estacion: ESTACIONES.includes(e) ? e : null, pantalla: si('pantalla'), autoimprimir: si('autoimprimir') }
}

/** Una comanda impresa se identifica por su número y su revisión: un cambio del pedido vuelve a imprimirse. */
export function claveComanda(c) {
  return `${c.comanda_id}:${c.revision || 1}`
}

/** Comandas que aún no se imprimieron (en el orden en que llegaron). */
export function porImprimir(comandas = [], vistas = new Set()) {
  return comandas.filter((c) => !vistas.has(claveComanda(c)))
}

/**
 * Antigüedad legible: nunca «10402 min».
 * < 60 min → «14 min»; < 24 h → «3 h 20 m»; ≥ 24 h → «7 días».
 */
export function formatoAntiguedad(minutos) {
  if (minutos === null || minutos === undefined || Number.isNaN(Number(minutos))) return ''
  const m = Math.max(0, Math.floor(Number(minutos)))
  if (m < 60) return `${m} min`
  if (m < 24 * 60) {
    const h = Math.floor(m / 60)
    const resto = m % 60
    return resto ? `${h} h ${resto} m` : `${h} h`
  }
  const dias = Math.floor(m / (24 * 60))
  return `${dias} ${dias === 1 ? 'día' : 'días'}`
}

/** Nivel visual del badge de antigüedad: normal | ambar | rojo. */
export function nivelAntiguedad(minutos) {
  if (minutos === null || minutos === undefined || Number.isNaN(Number(minutos))) return 'normal'
  const m = Math.max(0, Math.floor(Number(minutos)))
  if (m >= 24 * 60) return 'rojo'
  if (m >= LISTO_ACTIVO_MIN) return 'ambar'
  return 'normal'
}

/** Instantánea de referencia de una unidad (listo_en → actualizado_en → enviada_en de la comanda). */
export function instanteUnidad(unidad, comanda) {
  return unidad?.listo_en || unidad?.actualizado_en || comanda?.enviada_en || null
}

/** ¿La comanda debe quedar en el KDS activo? En preparación siempre; lista solo si tiene ≤ 30 min. */
export function esComandaActiva(comanda, ahora = Date.now()) {
  const unidades = (comanda?.unidades || []).filter((u) => u.estado !== 'cancelada' && u.estado !== 'baja')
  if (!unidades.length) return false
  if (unidades.some((u) => u.estado === 'enviada')) return true
  const listas = unidades.filter((u) => u.estado === 'preparada')
  if (!listas.length) return false
  return listas.some((u) => {
    const min = minutosDesde(instanteUnidad(u, comanda), ahora)
    return min !== null && min <= LISTO_ACTIVO_MIN
  })
}

/**
 * Separa lo que el KDS activo debe mostrar de los listos antiguos que van a Histórico.
 * `entregadas` (si vienen del endpoint de histórico) se suman al histórico.
 */
export function clasificarComandas(comandas = [], ahora = Date.now()) {
  const activos = []
  const listosAntiguos = []
  for (const c of comandas || []) {
    if (esComandaActiva(c, ahora)) activos.push(c)
    else if ((c.unidades || []).some((u) => u.estado === 'preparada')) listosAntiguos.push(c)
  }
  return { activos, listosAntiguos, historicoBase: listosAntiguos }
}

/** Fila compacta para la grilla de Histórico a partir de una comanda. */
export function filaHistorico(comanda, ahora = Date.now()) {
  const unidades = comanda?.unidades || []
  const activas = unidades.filter((u) => u.estado !== 'cancelada' && u.estado !== 'baja')
  const preparadas = activas.filter((u) => u.estado === 'preparada')
  const entregadas = activas.filter((u) => u.estado === 'entregada')
  let estado = 'entregada'
  if (preparadas.length) estado = 'preparada'
  else if (activas.some((u) => u.estado === 'enviada')) estado = 'enviada'
  const ref = preparadas[0] || entregadas[0] || activas[0] || null
  const iso = instanteUnidad(ref, comanda) || comanda?.enviada_en
  const minutos = minutosDesde(iso, ahora)
  const mesa = comanda?.mesa_id ? (comanda.mesa || `Mesa ${comanda.mesa_id}`) : (comanda?.responsable || 'Para llevar')
  const items = activas.map((u) => u.producto).filter(Boolean)
  const unidadEntregar = preparadas.map((u) => u.unidad_id)
  return {
    comanda_id: comanda.comanda_id,
    revision: comanda.revision || 1,
    mesa,
    items,
    itemsTexto: items.join(', '),
    estado,
    iso,
    minutos,
    antiguedad: formatoAntiguedad(minutos),
    nivel: nivelAntiguedad(minutos),
    rezagado: estado === 'preparada' && minutos !== null && minutos >= REZAGADO_HORAS * 60,
    unidad_ids: unidadEntregar,
    comanda,
  }
}

/** Une listos antiguos del KDS con filas del endpoint de histórico (sin duplicar comanda_id). */
export function unirHistorico(listosAntiguos = [], historicoApi = [], ahora = Date.now()) {
  const vistos = new Set()
  const filas = []
  for (const c of [...(listosAntiguos || []), ...(historicoApi || [])]) {
    const id = c.comanda_id
    if (!id || vistos.has(id)) continue
    vistos.add(id)
    filas.push(filaHistorico(c, ahora))
  }
  filas.sort((a, b) => (b.minutos ?? 0) - (a.minutos ?? 0))
  return filas
}

/** Filtros + búsqueda de la grilla histórica. */
export function filtrarHistorico(filas = [], { filtro = 'todos', busqueda = '' } = {}) {
  const q = (busqueda || '').trim().toLowerCase()
  return (filas || []).filter((f) => {
    if (filtro === 'listos' && f.estado !== 'preparada') return false
    if (filtro === 'rezagados' && !f.rezagado) return false
    if (filtro === 'entregados' && f.estado !== 'entregada') return false
    if (!q) return true
    const hay = `${f.comanda_id} ${f.mesa} ${f.itemsTexto}`.toLowerCase()
    return hay.includes(q)
  })
}

/** Página de activos (máx. 8) o histórico (12). */
export function paginaActivos(activos, pagina = 1) {
  return paginar(activos || [], pagina, ACTIVOS_POR_PAGINA)
}

export function paginaHistorico(filas, pagina = 1) {
  return paginar(filas || [], pagina, HISTORICO_POR_PAGINA)
}

/** Texto del aviso ámbar: «16 listos antiguos en Histórico →». */
export function textoListosAntiguos(n) {
  const m = Math.max(0, Number(n) || 0)
  if (!m) return ''
  return `${m} ${m === 1 ? 'listo antiguo' : 'listos antiguos'} en Histórico →`
}
