// Parámetros de la pantalla de cocina para dejarla fija en un monitor: /cocina?estacion=barra&pantalla=1
export const ESTACIONES = ['cocina', 'barra', 'vitrina']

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
