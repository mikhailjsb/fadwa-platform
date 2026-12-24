// Edición de recetas por tamaño y de extras: conversión entre lo que se ve en pantalla (filas) y lo que recibe el servicio.

export const filaVacia = () => ({ insumo_id: '', cantidad: '' })

/** De la receta del servicio ({insumo: "27.000000"}) a filas editables, con la cantidad sin ceros sobrantes. */
export function recetaAFilas(receta) {
  return Object.entries(receta || {}).map(([insumo_id, c]) => ({ insumo_id, cantidad: String(Number(c)) }))
}

/** De las filas a {insumo: cantidad}. Devuelve {receta} o {error} (sin insumo, cantidad no positiva o insumo repetido). */
export function filasAReceta(filas) {
  const receta = {}
  for (const f of filas) {
    if (!f.insumo_id && String(f.cantidad).trim() === '') continue   // fila en blanco: se ignora
    const n = Number(String(f.cantidad).replace(',', '.'))
    if (!f.insumo_id) return { error: 'Cada fila necesita un insumo.' }
    if (!Number.isFinite(n) || n <= 0) return { error: 'La cantidad de cada insumo debe ser mayor que cero.' }
    if (f.insumo_id in receta) return { error: 'Un insumo aparece dos veces; junta las cantidades en una fila.' }
    receta[f.insumo_id] = n
  }
  if (!Object.keys(receta).length) return { error: 'La receta necesita al menos un insumo.' }
  return { receta }
}

/** Filas de un extra ({modo, insumo_id, cantidad, reemplaza_insumo_id}) al cuerpo del servicio; [] si no descuenta nada. */
export function filasExtraALineas(filas) {
  const lineas = []
  for (const f of filas) {
    if (!f.insumo_id && String(f.cantidad).trim() === '') continue
    const n = Number(String(f.cantidad).replace(',', '.'))
    if (!f.insumo_id) return { error: 'Cada fila necesita un insumo.' }
    if (!Number.isFinite(n) || n <= 0) return { error: 'La cantidad debe ser mayor que cero.' }
    if (f.modo === 'reemplaza') {
      if (!f.reemplaza_insumo_id) return { error: 'Un reemplazo necesita decir qué insumo de la receta cambia.' }
      lineas.push({ modo: 'reemplaza', insumo_id: f.insumo_id, cantidad: n, reemplaza_insumo_id: f.reemplaza_insumo_id })
    } else {
      lineas.push({ modo: 'suma', insumo_id: f.insumo_id, cantidad: n })
    }
  }
  return { receta: lineas }
}

export function lineasExtraAFilas(lineas) {
  return (lineas || []).map((l) => ({ modo: l.modo, insumo_id: l.insumo_id, cantidad: String(Number(l.cantidad)), reemplaza_insumo_id: l.reemplaza_insumo_id || '' }))
}
