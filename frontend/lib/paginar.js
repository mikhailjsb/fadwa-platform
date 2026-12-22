// Paginación del lado del cliente para listas largas: evita el scroll interminable.
export const POR_PAGINA = 15

/** Devuelve la página pedida (acotada al rango válido) y los datos para los botones. */
export function paginar(items, pagina = 1, porPagina = POR_PAGINA) {
  const total = items.length
  const paginas = Math.max(1, Math.ceil(total / porPagina))
  const actual = Math.min(Math.max(1, Math.trunc(Number(pagina)) || 1), paginas)
  const desde = (actual - 1) * porPagina
  return { items: items.slice(desde, desde + porPagina), pagina: actual, paginas, total, desde: total ? desde + 1 : 0, hasta: Math.min(total, desde + porPagina) }
}
