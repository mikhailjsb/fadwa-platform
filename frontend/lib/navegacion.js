// Agrupación visual de pestañas en Bodega y Gestión (sin cambiar rutas ni APIs).

/** Grupos operativos de /bodega: cada uno con sub-pestañas (máx. 6). */
export const GRUPOS_BODEGA = [
  {
    id: 'stock',
    nombre: 'Stock y movimientos',
    pestanas: [
      ['existencias', 'Inventario total'],
      ['registro', 'Bodega y traslados'],
      ['contar', 'Contar'],
      ['recibir', 'Recibir mercadería'],
      ['reportes', 'Reportes'],
    ],
  },
  {
    id: 'compras',
    nombre: 'Compras y proveedores',
    pestanas: [
      ['pedir', 'Pedir compra'],
      ['compras', 'Compras y facturas'],
      ['pagar', 'Pagar a proveedores'],
      ['precios', 'Precios'],
      ['recibidos', 'Pedidos recibidos'],
    ],
  },
  {
    id: 'produccion',
    nombre: 'Recetas y producción',
    pestanas: [
      ['recetas', 'Recetas y extras'],
      ['descongelacion', 'Descongelación', { simulacion: true }],
    ],
  },
  {
    id: 'sanitario',
    nombre: 'Control sanitario',
    pestanas: [
      ['temperaturas', 'Temperaturas'],
    ],
  },
  {
    id: 'alertas',
    nombre: 'Alertas y ajustes',
    pestanas: [
      ['aprobar', 'Por aprobar'],
      ['correcciones', 'Correcciones'],
    ],
  },
]

/**
 * Filtra los grupos de bodega según las pestañas que el rol ya ve.
 * `disponibles` es un Map o Set de ids de pestaña, o un array de [id, nombre].
 */
export function gruposBodegaVisibles(disponibles) {
  const ids = disponibles instanceof Set
    ? disponibles
    : new Set(Array.from(disponibles).map((x) => Array.isArray(x) ? x[0] : x))
  return GRUPOS_BODEGA.map((g) => ({
    ...g,
    pestanas: g.pestanas.filter(([id]) => ids.has(id)),
  })).filter((g) => g.pestanas.length > 0)
}

/** Grupo que contiene una pestaña de bodega. */
export function grupoDePestanaBodega(pestana) {
  return GRUPOS_BODEGA.find((g) => g.pestanas.some(([id]) => id === pestana))?.id || 'stock'
}

/** Secciones de /gestion alineadas a los pilares Finanzas / Clientes / Administración. */
export const SECCIONES_GESTION = [
  {
    id: 'finanzas',
    nombre: 'Finanzas',
    pestanas: [
      ['pasarelas', 'Pasarelas de pago'],
      ['financiamiento', 'Financiamiento', { simulacion: true }],
      ['tesoreria', 'Getnet y DTE', { simulacion: true }],
      ['contabilidad', 'Nubox y personal', { simulacion: true }],
    ],
  },
  {
    id: 'clientes',
    nombre: 'Clientes y crecimiento',
    pestanas: [
      ['inteligencia', 'Ventas y márgenes'],
      ['inteligencia_salon', 'Inteligencia de salón'],
      ['fidelizacion', 'Fidelización y Club'],
      ['credito', 'Crédito empresas', { simulacion: true }],
      ['mercado', 'Mercado y eventos'],
      ['competencia', 'Competencia'],
    ],
  },
  {
    id: 'sistema',
    nombre: 'Sistema',
    pestanas: [
      ['operabilidad', 'Integraciones'],
    ],
  },
]

export function pestanaEsSimulacion(meta) {
  return !!(meta && meta.simulacion)
}

/** Filtra secciones/pestañas de gestión según las pestañas permitidas al rol. */
export function seccionesGestionVisibles(disponibles) {
  const ids = disponibles instanceof Set
    ? disponibles
    : new Set(Array.from(disponibles).map((x) => Array.isArray(x) ? x[0] : x))
  return SECCIONES_GESTION.map((s) => ({
    ...s,
    pestanas: s.pestanas.filter(([id]) => ids.has(id)),
  })).filter((s) => s.pestanas.length > 0)
}

export function seccionDePestana(pestana) {
  return SECCIONES_GESTION.find((s) => s.pestanas.some(([id]) => id === pestana))?.id || 'clientes'
}

/** Lee seccion/pestana desde la query de la URL. */
export function leerParamsGestion(search = '') {
  const q = new URLSearchParams(typeof search === 'string' && search.startsWith('?') ? search.slice(1) : search)
  const pestana = q.get('pestana') || ''
  let seccion = q.get('seccion') || ''
  if (!seccion && pestana) seccion = seccionDePestana(pestana)
  if (!seccion) seccion = 'clientes'
  if (!pestana) {
    const defecto = { finanzas: 'contabilidad', clientes: 'inteligencia', sistema: 'operabilidad' }
    return { seccion, pestana: defecto[seccion] || 'inteligencia' }
  }
  return { seccion, pestana }
}

/** Lee grupo/pestana de bodega desde la query. */
export function leerParamsBodega(search = '') {
  const q = new URLSearchParams(typeof search === 'string' && search.startsWith('?') ? search.slice(1) : search)
  const pestana = q.get('pestana') || ''
  const grupo = q.get('grupo') || (pestana ? grupoDePestanaBodega(pestana) : '')
  return { grupo, pestana }
}
