// Reglas de la pantalla de carta y QR de mesa (RF-010, RF-050). Sin navegador, para probarlas con node --test.
// El servicio decide permisos y valida igual; esto solo evita enviar lo evidentemente mal escrito.

/** «2.500», «$ 2500» o «2500» → 2500 (entero en pesos). Devuelve null si no es un precio válido. */
export function precioDeTexto(texto) {
  const limpio = String(texto ?? '').replace(/[\s$]/g, '').replace(/\./g, '')
  if (!/^\d{1,9}$/.test(limpio)) return null
  const n = Number(limpio)
  return n > 0 ? n : null
}

/** Frase de por qué un precio escrito no sirve; '' si sirve o está vacío (nada que corregir todavía). */
export function problemaPrecio(texto) {
  if (String(texto ?? '').trim() === '') return ''
  return precioDeTexto(texto) === null ? 'Escribe el precio en pesos, sin decimales y mayor que cero.' : ''
}

/** Qué se publicaría: «2 productos con cambios» / «La carta pública está al día». */
export function resumenPendiente(estado) {
  if (!estado || !estado.revision) return 'Todavía no hay una carta pública publicada.'
  if (!estado.pendientes) return 'La carta pública está al día con la de caja.'
  const n = estado.pendientes
  return `${n} ${n === 1 ? 'producto con cambios' : 'productos con cambios'} sin publicar.`
}

/** Estado legible del canal QR de una mesa. */
export function textoCanalQr(mesa) {
  if (!mesa.emitido) return 'Sin QR emitido'
  if (mesa.bloqueada) return 'Bloqueada por PIN incorrecto'
  return mesa.canal === 'cerrado' ? 'Cerrado' : 'Abierto'
}

/** Resumen legible del informe de «Importar carta publicada». */
export function resumenImportacion(informe) {
  if (!informe || !informe.creados) return ''
  const c = informe.creados
  const u = informe.actualizados || {}
  const nuevos = (c.productos || 0) + (c.variantes || 0) + (c.categorias || 0)
  const cambios = (u.productos || 0) + (u.variantes || 0) + (u.categorias || 0)
  if (!nuevos && !cambios) return `La carta ya estaba al día: ${informe.items_activos} productos sin cambios.`
  return `Carta importada: ${c.productos} productos nuevos, ${u.productos || 0} actualizados, ${c.variantes} variantes y ${c.categorias} categorías. Quedó en borrador: se publica al público con «Publicar».`
}

/** Filtra la carta operativa por menú, categoría y búsqueda de nombre. */
export function filtrarProductosCarta(productos, { menu = 'carta', categoriaId = '', busqueda = '' } = {}) {
  const q = String(busqueda || '').trim().toLowerCase()
  return (productos || []).filter((p) => {
    if ((p.menu || 'carta') !== menu) return false
    if (categoriaId && p.categoria_id !== categoriaId) return false
    if (q && !String(p.nombre || '').toLowerCase().includes(q)) return false
    return true
  })
}

/** Pagina una lista: filas de la página actual + metadatos. */
export function paginarLista(lista, pagina = 1, porPagina = 12) {
  const total = (lista || []).length
  const size = Math.max(1, Number(porPagina) || 12)
  const paginas = Math.max(1, Math.ceil(total / size) || 1)
  const paginaSegura = Math.min(Math.max(1, Number(pagina) || 1), paginas)
  const inicio = (paginaSegura - 1) * size
  return {
    filas: (lista || []).slice(inicio, inicio + size),
    total,
    paginas,
    pagina: paginaSegura,
    porPagina: size,
  }
}

/** Contador visible: total filtrado y cuántos están activos/disponibles. */
export function contadorCarta(productos) {
  const lista = productos || []
  const activos = lista.filter((p) => p.activo !== false && p.disponible !== false).length
  return { total: lista.length, activos }
}

/** Categorías distintas presentes en un listado de productos (para el filtro). */
export function categoriasDeProductos(productos, menu = 'carta') {
  const vistos = new Map()
  for (const p of productos || []) {
    if ((p.menu || 'carta') !== menu) continue
    if (!p.categoria_id || vistos.has(p.categoria_id)) continue
    vistos.set(p.categoria_id, p.categoria || p.categoria_id)
  }
  return [...vistos.entries()].map(([id, title]) => ({ id, title }))
}
