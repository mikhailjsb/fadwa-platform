// Parámetros de la pantalla de cocina para dejarla fija en un monitor: /cocina?estacion=barra&pantalla=1
export const ESTACIONES = ['cocina', 'barra', 'vitrina']

/** Estación y modo de pantalla completa desde la URL. Un valor desconocido se ignora: nunca deja la pantalla en blanco. */
export function leerParametros(search = '') {
  const q = new URLSearchParams(search)
  const e = (q.get('estacion') || '').toLowerCase()
  return { estacion: ESTACIONES.includes(e) ? e : null, pantalla: ['1', 'si', 'true'].includes((q.get('pantalla') || '').toLowerCase()) }
}

const ESTADOS_PENDIENTES = new Set(['enviada', 'preparada'])

/**
 * Ítems/unidades que aún requieren acción en la estación (Listo o Entregado).
 * Las cancelaciones recientes son avisos y no cuentan como pendientes de trabajo.
 */
export function contarPendientes(comandas = []) {
  let n = 0
  for (const c of comandas) {
    for (const u of c.unidades || []) {
      if (ESTADOS_PENDIENTES.has(u.estado)) n += 1
    }
  }
  return n
}

/** Contadores en cero para las tres estaciones (estado inicial o sin datos). */
export function contadoresVacios() {
  return { cocina: 0, barra: 0, vitrina: 0 }
}

/** Etiqueta accesible del badge: «3 ítems pendientes» / «Sin pendientes». */
export function etiquetaContador(nombre, n) {
  if (n <= 0) return `${nombre}: sin pendientes`
  return `${nombre}: ${n} ${n === 1 ? 'ítem pendiente' : 'ítems pendientes'}`
}
