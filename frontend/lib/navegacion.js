// Agrupación visual de pestañas en Bodega y Gestión (sin cambiar rutas ni APIs).

/** Grupos operativos de /bodega: cada uno con sub-pestañas (máx. 6). */
export const GRUPOS_BODEGA = [
  {
    id: 'stock',
    nombre: 'Lo que hay',
    pestanas: [
      ['existencias', 'Qué tengo'],
      ['contar', 'Contar stock'],
      ['recibir', 'Recibir compra'],
      ['registro', 'Pasar a cocina'],
      ['reportes', 'Historial y mermas'],
    ],
  },
  {
    id: 'compras',
    nombre: 'Compras',
    pestanas: [
      ['abastecimiento', 'Abastecimiento'],
      ['pedir', 'Pedir'],
      ['compras', 'Órdenes y facturas'],
      ['recibidos', 'Pedidos recibidos'],
      ['pagar', 'Pagar'],
      ['precios', 'Precios'],
    ],
  },
  {
    id: 'produccion',
    nombre: 'Recetas y producción',
    pestanas: [
      ['insumos', 'Insumos'],
      ['recetas', 'Recetas y extras'],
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
    // Hoy opera en simulación: vive en el Laboratorio del menú, no entre las hojas de trabajo.
    id: 'laboratorio',
    nombre: 'Laboratorio',
    pestanas: [
      ['descongelacion', 'Descongelación', { simulacion: true }],
    ],
  },
  {
    id: 'alertas',
    nombre: 'Por revisar',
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

/** Una línea de ayuda por vista: para qué sirve y cuándo se usa. Se muestra bajo las pestañas. */
export const AYUDA_BODEGA = {
  existencias: 'Todo lo que hay ahora, en la bodega y en la cocina. Aquí solo se mira; para mover o contar usa las otras pestañas.',
  registro: 'Cuando sacas algo de la bodega para la cocina, anótalo aquí. El inventario total no cambia: solo cambia dónde está.',
  contar: 'Cuenta lo que hay físicamente y anótalo. Si no coincide con el sistema, queda la diferencia para revisar.',
  recibir: 'Cuando llega mercadería de un proveedor: qué llegó, cuánto y a qué precio. Aquí es donde el inventario sube.',
  reportes: 'Movimientos, mermas, bajas y diferencias de conteo. Para revisar qué pasó, no para registrar el día a día.',
  insumos: 'Lo que compras y guardas (café, leche, vasos). Agrégalos aquí antes de recibir una compra o armar una receta.',
  recetas: 'Cuánto de cada insumo lleva cada producto y cada tamaño, y qué descuentan los extras. Es lo que la caja descuenta al vender.',
  temperaturas: 'Registro de temperaturas de refrigeración y congelación.',
  abastecimiento: 'Lista de compra sugerida por quiebres y cobertura: checklist por parada, WhatsApp, PDF y ingreso a bodega.',
  pedir: 'Pide a compras lo que falta. Compras lo ve y arma la orden.',
  compras: 'Órdenes de compra a proveedores y sus facturas, en el orden del trabajo: ordenar, esperar la mercadería, registrar la factura. Lo que se usa poco está plegado abajo.',
  pagar: 'Pagos a proveedores contra sus facturas.',
  precios: 'Cuánto cuesta cada insumo según las compras; sirve para calcular el costo de las recetas.',
  recibidos: 'Pedidos que ya llegaron y están por cerrar.',
  aprobar: 'Cosas que esperan una decisión de administración: cuarentenas, diferencias y órdenes.',
  correcciones: 'Correcciones de cantidades o importes ya registrados, con su motivo.',
  descongelacion: 'Marca un lote como congelado, descongela por porciones y cierra cada porción como usada o descartada.',
}

/** Grupo que contiene una pestaña de bodega. */
export function grupoDePestanaBodega(pestana) {
  return GRUPOS_BODEGA.find((g) => g.pestanas.some(([id]) => id === pestana))?.id || 'stock'
}

/** Primera hoja de un grupo de bodega (orden de trabajo izquierda → derecha). */
export function pestanaPorDefectoBodega(grupo) {
  const g = GRUPOS_BODEGA.find((x) => x.id === grupo)
  return g?.pestanas[0]?.[0] || ''
}

/** Secciones de /gestion alineadas a los pilares Finanzas / Clientes / Administración. */
export const SECCIONES_GESTION = [
  {
    id: 'finanzas',
    nombre: 'Finanzas',
    pestanas: [
      ['cierre', 'Cierre de caja y propinas'],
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
      ['inicio', 'Resumen del día'],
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
      ['formato', 'Formato y moneda'],
      ['seguridad', 'Seguridad'],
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
    const defecto = { finanzas: 'contabilidad', clientes: 'inicio', sistema: 'operabilidad' }
    return { seccion, pestana: defecto[seccion] || 'inicio' }
  }
  return { seccion, pestana }
}

/** Lee grupo/pestana de bodega desde la query. Si viene solo ?grupo=, usa la primera hoja del grupo. */
export function leerParamsBodega(search = '') {
  const q = new URLSearchParams(typeof search === 'string' && search.startsWith('?') ? search.slice(1) : search)
  let pestana = q.get('pestana') || ''
  const grupo = q.get('grupo') || (pestana ? grupoDePestanaBodega(pestana) : '')
  if (grupo && !pestana) pestana = pestanaPorDefectoBodega(grupo)
  return { grupo, pestana }
}
