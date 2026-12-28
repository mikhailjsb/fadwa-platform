// Pantalla de inicio y menú por rol: 5 pilares operativos con enlaces a las rutas existentes.
// El servicio decide igual qué puede hacer cada uno; esto solo ordena el menú.

const PANTALLAS = [
  { ruta: '/caja', nombre: 'Caja', roles: ['caja', 'administracion', 'gerencia'] },
  { ruta: '/salon', nombre: 'Salón', roles: ['caja', 'administracion', 'gerencia'] },
  { ruta: '/cocina', nombre: 'Cocina', roles: ['produccion', 'administracion', 'gerencia'] },
  { ruta: '/bodega', nombre: 'Bodega', roles: ['bodega', 'caja', 'produccion', 'administracion', 'gerencia', 'finanzas', 'compras', 'supervisor'] },
  { ruta: '/efectivo', nombre: 'Efectivo', roles: ['compras', 'administracion', 'finanzas', 'gerencia', 'auditoria'] },
  { ruta: '/carta', nombre: 'Carta y QR', roles: ['administracion', 'gerencia'] },
  { ruta: '/gestion', nombre: 'Gestión', roles: ['administracion', 'finanzas', 'gerencia', 'auditoria'] },
  { ruta: '/accesos', nombre: 'Accesos', roles: ['administracion'] },
]

/** Roles que pueden abrir vistas de /gestion (mismas que la pantalla Gestión). */
const ROLES_GESTION = ['administracion', 'finanzas', 'gerencia', 'auditoria']

/**
 * Cinco pilares operativos. Cada ítem conserva una URL existente; en /gestion se usa
 * ?seccion=… / ?pestana=… para aterrizar en el grupo correcto.
 */
const PILARES = [
  {
    id: 'operacion',
    nombre: 'Operación',
    items: [
      { id: 'caja', ruta: '/caja', nombre: 'Punto de venta', roles: ['caja', 'administracion', 'gerencia'] },
      { id: 'salon', ruta: '/salon', nombre: 'Salón', roles: ['caja', 'administracion', 'gerencia'] },
      { id: 'cocina', ruta: '/cocina', nombre: 'Cocina', roles: ['produccion', 'administracion', 'gerencia'] },
    ],
  },
  {
    id: 'catalogo',
    nombre: 'Catálogo e inventario',
    items: [
      { id: 'carta', ruta: '/carta', nombre: 'Carta y QR', roles: ['administracion', 'gerencia'] },
      { id: 'bodega', ruta: '/bodega', nombre: 'Bodega', roles: ['bodega', 'caja', 'produccion', 'administracion', 'gerencia', 'finanzas', 'compras', 'supervisor'] },
    ],
  },
  {
    id: 'finanzas',
    nombre: 'Finanzas',
    items: [
      { id: 'efectivo', ruta: '/efectivo', nombre: 'Efectivo y cortes', roles: ['compras', 'administracion', 'finanzas', 'gerencia', 'auditoria'] },
      { id: 'contabilidad', ruta: '/gestion', nombre: 'Contabilidad y personal', query: 'seccion=finanzas&pestana=contabilidad', roles: ROLES_GESTION, simulacion: true },
      { id: 'tesoreria', ruta: '/gestion', nombre: 'Tesorería externa', query: 'seccion=finanzas&pestana=tesoreria', roles: ROLES_GESTION, simulacion: true },
      { id: 'financiamiento', ruta: '/gestion', nombre: 'Financiamiento', query: 'seccion=finanzas&pestana=financiamiento', roles: ['finanzas', 'gerencia'], simulacion: true },
    ],
  },
  {
    id: 'clientes',
    nombre: 'Clientes y crecimiento',
    items: [
      { id: 'fidelizacion', ruta: '/gestion', nombre: 'Fidelización y Club', query: 'seccion=clientes&pestana=fidelizacion', roles: ROLES_GESTION },
      { id: 'credito', ruta: '/gestion', nombre: 'Crédito empresas', query: 'seccion=clientes&pestana=credito', roles: ROLES_GESTION, simulacion: true },
      { id: 'inteligencia', ruta: '/gestion', nombre: 'Inteligencia interna', query: 'seccion=clientes&pestana=inteligencia', roles: ROLES_GESTION },
      { id: 'mercado', ruta: '/gestion', nombre: 'Mercado y eventos', query: 'seccion=clientes&pestana=mercado', roles: ROLES_GESTION },
      { id: 'competencia', ruta: '/gestion', nombre: 'Competencia', query: 'seccion=clientes&pestana=competencia', roles: ROLES_GESTION },
    ],
  },
  {
    id: 'administracion',
    nombre: 'Administración',
    items: [
      { id: 'accesos', ruta: '/accesos', nombre: 'Accesos y roles', roles: ['administracion'] },
      { id: 'operabilidad', ruta: '/gestion', nombre: 'Operabilidad e integraciones', query: 'seccion=sistema&pestana=operabilidad', roles: ROLES_GESTION },
      { id: 'seguridad', ruta: '/gestion', nombre: 'Seguridad del canal público', query: 'seccion=sistema&pestana=seguridad', roles: ['administracion', 'gerencia', 'auditoria'] },
    ],
  },
]

export function pantallaInicial(roles = []) {
  if (roles.includes('caja')) return '/caja'
  if (roles.includes('produccion')) return '/cocina'
  if (['bodega', 'finanzas', 'compras', 'supervisor'].some((r) => roles.includes(r))) return '/bodega'
  return '/caja'
}

/** Pantallas planas a las que el rol ya podía entrar (sin ampliar ni restringir acceso). */
export function pantallasPara(roles = []) {
  return PANTALLAS.filter((p) => p.roles.some((r) => roles.includes(r)))
}

function itemVisible(item, roles) {
  return item.roles.some((r) => roles.includes(r))
}

/** Href de un ítem de pilar (ruta + query opcional). */
export function hrefDeItem(item) {
  if (!item.query) return item.ruta
  return `${item.ruta}?${item.query}`
}

/**
 * Pilares visibles para el rol, con ítems filtrados.
 * No crea pantallas nuevas: solo agrupa las rutas ya permitidas.
 */
export function pilaresPara(roles = []) {
  return PILARES.map((pilar) => ({
    ...pilar,
    items: pilar.items.filter((item) => itemVisible(item, roles)),
  })).filter((pilar) => pilar.items.length > 0)
}

/** Sección de /gestion asociada a una pestaña interna. */
export function seccionDePestanaGestion(pestana) {
  if (['pasarelas', 'financiamiento', 'tesoreria', 'contabilidad'].includes(pestana)) return 'finanzas'
  if (['operabilidad', 'seguridad'].includes(pestana)) return 'sistema'
  return 'clientes'
}

/**
 * ¿El pilar está activo en la ruta actual?
 * En /gestion distingue por ?seccion= o, si falta, por ?pestana=.
 */
export function pilarActivo(pilar, pathname, search = '') {
  const path = pathname || ''
  const params = typeof search === 'string' ? new URLSearchParams(search.startsWith('?') ? search.slice(1) : search) : new URLSearchParams()
  const seccionUrl = params.get('seccion')
  const pestanaUrl = params.get('pestana')

  return pilar.items.some((item) => {
    const enRuta = path === item.ruta || path.startsWith(`${item.ruta}/`)
    if (!enRuta) return false
    if (item.ruta !== '/gestion') return true
    const seccionItem = item.query ? new URLSearchParams(item.query).get('seccion') : null
    if (seccionUrl) return seccionUrl === seccionItem
    if (pestanaUrl) return seccionDePestanaGestion(pestanaUrl) === seccionItem
    // /gestion sin params: el aterrizaje por defecto es inteligencia (clientes).
    return seccionItem === 'clientes'
  })
}

/** Costos, márgenes y utilidades: solo administración, finanzas y gerencia (como en el servicio). */
const ROLES_COSTOS = ['administracion', 'finanzas', 'gerencia']

export function puedeVerCostos(roles = []) {
  return ROLES_COSTOS.some((r) => roles.includes(r))
}

export { PANTALLAS, PILARES, ROLES_GESTION, ROLES_COSTOS }
