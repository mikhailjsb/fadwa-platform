// Selección de productos en caja antes de agregarlos a la cuenta.
// Funciones puras: el precio que vale es el que congela el servicio; aquí
// solo se muestra una suma de referencia con los precios de la carta.

export function agregar(carrito, producto) {
  const i = carrito.findIndex((x) => x.producto_id === producto.producto_id)
  if (i < 0) return [...carrito, { producto_id: producto.producto_id, nombre: producto.nombre, precio_clp: producto.precio_clp, cantidad: 1 }]
  return carrito.map((x, j) => (j === i ? { ...x, cantidad: x.cantidad + 1 } : x))
}

export function quitar(carrito, productoId) {
  return carrito
    .map((x) => (x.producto_id === productoId ? { ...x, cantidad: x.cantidad - 1 } : x))
    .filter((x) => x.cantidad > 0)
}

export function totalReferencia(carrito) {
  return carrito.reduce((s, x) => s + x.precio_clp * x.cantidad, 0)
}

/** Cuerpo de POST /cafeteria/cuentas/{id}/lineas. */
export function aItems(carrito) {
  return carrito.map((x) => ({ producto_id: x.producto_id, cantidad: x.cantidad }))
}

/** Cantidad de un producto ya elegida en el carrito (0 si no está). */
export function cantidadEnCarrito(carrito, productoId) {
  const linea = carrito.find((x) => x.producto_id === productoId)
  return linea ? linea.cantidad : 0
}

/** Quita tildes para buscar «sand» y encontrar «Sándwich». */
function sinTildes(s) {
  return String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
}

/** Filtra la carta por texto (nombre), categoría comercial y/o estación. */
export function filtrarCarta(carta, { texto = '', estacion = '', categoria = '' } = {}) {
  const q = sinTildes(String(texto || '').trim())
  const est = String(estacion || '').trim()
  const cat = String(categoria || '').trim()
  return (carta || []).filter((p) => {
    if (est && p.estacion !== est) return false
    if (cat) {
      const id = p.categoria_id || `estacion:${p.estacion || 'otros'}`
      if (id !== cat) return false
    }
    if (q && !sinTildes(p.nombre).includes(q)) return false
    return true
  })
}

/** Agrupa la carta por estación, en el orden cocina, barra, vitrina. */
export function porEstacion(carta) {
  const orden = ['cocina', 'barra', 'vitrina']
  const grupos = {}
  for (const p of carta) {
    if (!p.disponible) continue
    ;(grupos[p.estacion] ||= []).push(p)
  }
  return orden.filter((e) => grupos[e]).map((e) => ({ estacion: e, productos: grupos[e] }))
}

const FALLBACK_ESTACION = { cocina: 'Cocina', barra: 'Barra', vitrina: 'Vitrina' }

/** Categorías comerciales de la carta (pills de caja), con fallback a estación si aún no hay categoría. */
export function categoriasCarta(carta) {
  const mapa = new Map()
  for (const p of carta || []) {
    if (!p.disponible) continue
    const id = p.categoria_id || `estacion:${p.estacion || 'otros'}`
    if (mapa.has(id)) {
      mapa.get(id).n += 1
      continue
    }
    const titulo = p.categoria || FALLBACK_ESTACION[p.estacion] || 'Otros'
    mapa.set(id, {
      id,
      titulo,
      orden: p.categoria_id ? (p.categoria_orden ?? 9999) : 10000 + (['cocina', 'barra', 'vitrina'].indexOf(p.estacion) + 1 || 9),
      n: 1,
    })
  }
  return [...mapa.values()].sort((a, b) => a.orden - b.orden || a.titulo.localeCompare(b.titulo, 'es'))
}

/** Productos de una categoría (o todos si `categoria` es vacío), solo disponibles. */
export function productosDeCategoria(carta, categoria = '') {
  return filtrarCarta(carta, { categoria }).filter((p) => p.disponible)
}

/** Unidades del carrito que pertenecen a una categoría comercial (por `categoria_id` de la carta). */
export function cantidadCarritoEnCategoria(carrito, carta, categoriaId) {
  const ids = new Set(
    (carta || [])
      .filter((p) => (p.categoria_id || `estacion:${p.estacion || 'otros'}`) === categoriaId)
      .map((p) => p.producto_id),
  )
  return (carrito || []).reduce((s, x) => (ids.has(x.producto_id) ? s + x.cantidad : s), 0)
}
