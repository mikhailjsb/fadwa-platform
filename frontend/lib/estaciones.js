// Contadores de pendientes por estación para la barra superior (cocina, barra, vitrina).
import { ESTACIONES } from './cocina.js'

/** Del resumen del servicio a lo que se dibuja: siempre las tres estaciones, en orden, aunque el servicio no mande alguna. */
export function contadores(resumen) {
  return ESTACIONES.map((e) => {
    const r = (resumen && resumen[e]) || {}
    const porPreparar = Number(r.por_preparar) || 0
    const porEntregar = Number(r.por_entregar) || 0
    return { estacion: e, porPreparar, porEntregar, total: porPreparar + porEntregar }
  })
}

/** Texto accesible: «Cocina: 3 por preparar y 1 lista para entregar». */
export function descripcionContador(c, nombre) {
  const partes = [`${c.porPreparar} por preparar`]
  if (c.porEntregar > 0) partes.push(`${c.porEntregar} ${c.porEntregar === 1 ? 'lista' : 'listas'} para entregar`)
  return `${nombre}: ${partes.join(' y ')}`
}
