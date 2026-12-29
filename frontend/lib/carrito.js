// Selección de productos en caja antes de agregarlos a la cuenta.
// Funciones puras: el precio que vale es el que congela el servicio; aquí
// solo se muestra una suma de referencia con los precios de la carta.

/** Clave de una línea del carrito: un mismo producto en dos tamaños son dos líneas (cada una con su precio y su receta). */
export function claveLinea(productoId, varianteId = null, extras = []) {
  const ids = [...new Set((extras || []).map((e) => (typeof e === 'string' ? e : e.modificador_id)))].sort()
  const base = varianteId ? `${productoId}|${varianteId}` : productoId
  return ids.length ? `${base}|+${ids.join('+')}` : base
}

function claveDe(x) {
  return x.clave || claveLinea(x.producto_id, x.variante_id)
}

/** Agrega una unidad. Con `variante` ({variante_id, nombre, precio_clp}) la línea es la de ese tamaño, a su precio. */
export function agregar(carrito, producto, variante = null, extras = []) {
  // Los extras (leche de avena, shot extra…) forman parte de la línea: el mismo café con y sin avena son dos líneas, cada una a su precio.
  const elegidos = [...new Map((extras || []).map((e) => [e.modificador_id, e])).values()].sort((a, b) => (a.modificador_id < b.modificador_id ? -1 : 1))
  const clave = claveLinea(producto.producto_id, variante ? variante.variante_id : null, elegidos)
  const i = carrito.findIndex((x) => claveDe(x) === clave)
  if (i < 0) {
    return [...carrito, {
      clave, producto_id: producto.producto_id, variante_id: variante ? variante.variante_id : null,
      modificadores: elegidos.map((e) => e.modificador_id),
      nombre: [variante ? `${producto.nombre} · ${variante.nombre}` : producto.nombre, ...elegidos.map((e) => e.nombre)].join(' + '),
      precio_clp: (variante ? variante.precio_clp : producto.precio_clp) + elegidos.reduce((s, e) => s + e.precio_extra_clp, 0), cantidad: 1,
    }]
  }
  return carrito.map((x, j) => (j === i ? { ...x, cantidad: x.cantidad + 1 } : x))
}

/** Suma una unidad a una línea que ya está en el carrito (el «+» de la lista del pedido). */
export function sumarLinea(carrito, clave) {
  return carrito.map((x) => (claveDe(x) === clave ? { ...x, cantidad: x.cantidad + 1 } : x))
}

/** Quita una unidad de una línea (por su clave; un producto sin tamaños usa su `producto_id`). */
export function quitar(carrito, clave) {
  return carrito
    .map((x) => (claveDe(x) === clave ? { ...x, cantidad: x.cantidad - 1 } : x))
    .filter((x) => x.cantidad > 0)
}

export function totalReferencia(carrito) {
  return carrito.reduce((s, x) => s + x.precio_clp * x.cantidad, 0)
}

/** Cuerpo de POST /cafeteria/cuentas/{id}/lineas. Las líneas con tamaño llevan `variante_id`. */
export function aItems(carrito) {
  return carrito.map((x) => ({
    producto_id: x.producto_id,
    ...(x.variante_id ? { variante_id: x.variante_id } : {}),
    ...(x.modificadores && x.modificadores.length ? { modificadores: x.modificadores } : {}),
    cantidad: x.cantidad,
  }))
}

/** Unidades de un producto en el carrito, sumando todos sus tamaños (0 si no está). */
export function cantidadEnCarrito(carrito, productoId) {
  return carrito.filter((x) => x.producto_id === productoId).reduce((s, x) => s + x.cantidad, 0)
}

/** Unidades de un tamaño concreto de un producto. */
export function cantidadEnCarritoVariante(carrito, productoId, varianteId, extras = []) {
  const linea = carrito.find((x) => claveDe(x) === claveLinea(productoId, varianteId, extras))
  return linea ? linea.cantidad : 0
}

/** Precio «desde» de un producto con tamaños (el menor); null si no tiene. */
export function precioDesde(producto) {
  const v = (producto && producto.variantes) || []
  return v.length ? Math.min(...v.map((x) => x.precio_clp)) : null
}

/** Quita tildes / marca diacrítica y pasa a minúsculas. */
function sinTildes(s) {
  return String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
}

/**
 * Clave de chip de categoría: casefold + sin tildes + espacios colapsados.
 * Fusiona homónimos entre Carta e Interludio (p. ej. «Salado» / «  SALADO »).
 */
export function normalizarTituloCategoria(titulo) {
  return sinTildes(String(titulo || '').trim()).replace(/\s+/g, ' ')
}

const FALLBACK_ESTACION = { cocina: 'Cocina', barra: 'Barra', vitrina: 'Vitrina' }

function tituloCategoriaDe(p) {
  return p.categoria || FALLBACK_ESTACION[p.estacion] || 'Otros'
}

function ordenCategoriaDe(p) {
  return p.categoria_id
    ? (p.categoria_orden ?? 9999)
    : 10000 + (['cocina', 'barra', 'vitrina'].indexOf(p.estacion) + 1 || 9)
}

/**
 * Única fuente de chips y grilla del POS: agrupa productos disponibles por
 * título de categoría normalizado (homónimos Carta/Interludio = un chip).
 * `id` es la clave normalizada; `titulo` y `orden` ganan en la primera aparición;
 * `productos` conserva el orden de la carta.
 */
export function categoriasCarta(carta) {
  const mapa = new Map()
  for (const p of carta || []) {
    if (!p.disponible) continue
    const titulo = tituloCategoriaDe(p)
    const id = normalizarTituloCategoria(titulo)
    let g = mapa.get(id)
    if (!g) {
      g = { id, titulo, orden: ordenCategoriaDe(p), n: 0, productos: [] }
      mapa.set(id, g)
    }
    g.productos.push(p)
    g.n += 1
  }
  return [...mapa.values()].sort((a, b) => a.orden - b.orden || a.titulo.localeCompare(b.titulo, 'es'))
}

/** Filtra la carta por texto (nombre) y/o estación. La categoría va por `categoriasCarta`. */
export function filtrarCarta(carta, { texto = '', estacion = '' } = {}) {
  const q = sinTildes(String(texto || '').trim())
  const est = String(estacion || '').trim()
  return (carta || []).filter((p) => {
    if (est && p.estacion !== est) return false
    if (q && !sinTildes(p.nombre).includes(q)) return false
    return true
  })
}

/** Productos del chip (o todos los disponibles si `categoria` es vacío). Reusa `categoriasCarta`. */
export function productosDeCategoria(carta, categoria = '') {
  const cat = String(categoria || '').trim()
  if (!cat) return (carta || []).filter((p) => p.disponible)
  const g = categoriasCarta(carta).find((c) => c.id === cat)
  return g ? g.productos : []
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

/** Unidades del carrito en un chip (clave normalizada de categoría). */
export function cantidadCarritoEnCategoria(carrito, carta, categoriaId) {
  const ids = new Set(productosDeCategoria(carta, categoriaId).map((p) => p.producto_id))
  return (carrito || []).reduce((s, x) => (ids.has(x.producto_id) ? s + x.cantidad : s), 0)
}
