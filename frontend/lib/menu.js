// Menú único del shell (sidebar): 2 modos × ítems × hijos. Máximo 2 niveles de profundidad.
// Conserva las rutas y los ?query actuales (QR impresos y favoritos siguen funcionando); solo ordena y filtra por rol.

const R_GESTION = ['administracion', 'finanzas', 'gerencia', 'auditoria']
const R_ADMIN = ['administracion', 'gerencia']
const R_DINERO = ['compras', 'administracion', 'finanzas', 'gerencia', 'auditoria']
const R_BODEGA = ['bodega', 'caja', 'produccion', 'administracion', 'gerencia', 'finanzas', 'compras', 'supervisor']
// Quién ve cada grupo de Bodega: lo mismo que decide la pantalla (hojas disponibles por rol), para no ofrecer un enlace que cae en otra vista.
// Contabilidad (Nubox) y personal: el servicio solo se la abre a finanzas, gerencia y auditoría (administración recibía 403).
const R_CONTABILIDAD = ['finanzas', 'gerencia', 'auditoria']
const R_COMPRAS = ['bodega', 'produccion', 'administracion', 'gerencia', 'finanzas', 'compras']
const R_RECETAS = ['gerencia']
const R_REVISAR = ['administracion', 'gerencia', 'finanzas', 'supervisor']

export const MODOS = [
  {
    id: 'operacion',
    nombre: 'Operación en vivo',
    items: [
      { id: 'caja', nombre: 'Caja', ruta: '/caja', icono: '◉', roles: ['caja', 'administracion', 'gerencia'] },
      { id: 'salon', nombre: 'Salón', ruta: '/salon', icono: '▦', roles: ['caja', 'administracion', 'gerencia'] },
      { id: 'cocina', nombre: 'Cocina y barra', ruta: '/cocina', icono: '♨', roles: ['produccion', 'administracion', 'gerencia'] },
    ],
  },
  {
    id: 'gestion',
    nombre: 'Gestión y estrategia',
    items: [
      { id: 'carta', nombre: 'Carta y menús', ruta: '/carta', icono: '☰', roles: R_ADMIN },
      {
        id: 'bodega', nombre: 'Bodega y compras', ruta: '/bodega', icono: '▤', roles: R_BODEGA,
        hijos: [
          { id: 'bodega-stock', nombre: 'Existencias y conteo', ruta: '/bodega', query: 'grupo=stock&pestana=existencias', roles: R_BODEGA },
          { id: 'bodega-compras', nombre: 'Compras y pagos', ruta: '/bodega', query: 'grupo=compras&pestana=abastecimiento', roles: R_COMPRAS },
          { id: 'bodega-produccion', nombre: 'Recetas e insumos', ruta: '/bodega', query: 'grupo=produccion&pestana=insumos', roles: R_RECETAS },
          { id: 'bodega-sanitario', nombre: 'Control sanitario', ruta: '/bodega', query: 'grupo=sanitario&pestana=temperaturas', roles: R_BODEGA },
          { id: 'bodega-alertas', nombre: 'Por revisar', ruta: '/bodega', query: 'grupo=alertas&pestana=aprobar', roles: R_REVISAR },
        ],
      },
      {
        id: 'inteligencia', nombre: 'Inteligencia comercial', ruta: '/gestion', icono: '◈', roles: R_GESTION,
        hijos: [
          { id: 'int-inicio', nombre: 'Resumen del día', ruta: '/gestion', query: 'seccion=clientes&pestana=inicio', roles: R_GESTION },
          { id: 'int-ventas', nombre: 'Ventas y márgenes', ruta: '/gestion', query: 'seccion=clientes&pestana=inteligencia', roles: R_GESTION },
          { id: 'int-salon', nombre: 'Inteligencia de salón', ruta: '/gestion', query: 'seccion=clientes&pestana=inteligencia_salon', roles: R_GESTION },
          { id: 'int-clientes', nombre: 'Clientes y Club', ruta: '/gestion', query: 'seccion=clientes&pestana=fidelizacion', roles: R_GESTION },
          { id: 'int-competencia', nombre: 'Competencia y reputación', ruta: '/gestion', query: 'seccion=clientes&pestana=competencia', roles: R_GESTION },
          { id: 'int-mercado', nombre: 'Mercado y eventos', ruta: '/gestion', query: 'seccion=clientes&pestana=mercado', roles: R_GESTION },
        ],
      },
      {
        id: 'finanzas', nombre: 'Finanzas', ruta: '/efectivo', icono: '$', roles: R_DINERO,
        hijos: [
          { id: 'fin-efectivo', nombre: 'Efectivo y cortes', ruta: '/efectivo', roles: R_DINERO },
          { id: 'fin-cierre', nombre: 'Cierre de caja y propinas', ruta: '/gestion', query: 'seccion=finanzas&pestana=cierre', roles: R_GESTION },
          { id: 'fin-pasarelas', nombre: 'Pasarelas de pago', ruta: '/gestion', query: 'seccion=finanzas&pestana=pasarelas', roles: R_GESTION },
        ],
      },
      {
        id: 'sistema', nombre: 'Seguridad y sistema', ruta: '/gestion', icono: '⚙', roles: R_GESTION,
        hijos: [
          { id: 'sis-accesos', nombre: 'Accesos y roles', ruta: '/accesos', roles: ['administracion'], soloAdminPlataforma: true },
          { id: 'sis-seguridad', nombre: 'Seguridad del canal público', ruta: '/gestion', query: 'seccion=sistema&pestana=seguridad', roles: ['administracion', 'gerencia', 'auditoria'] },
          { id: 'sis-integraciones', nombre: 'Integraciones', ruta: '/gestion', query: 'seccion=sistema&pestana=operabilidad', roles: R_GESTION },
          { id: 'sis-formato', nombre: 'Formato y moneda', ruta: '/gestion', query: 'seccion=sistema&pestana=formato', roles: R_GESTION },
        ],
      },
    ],
  },
  {
    // Módulos que hoy operan en simulación: no son parte del trabajo diario; van aparte y plegados.
    id: 'laboratorio',
    nombre: 'Laboratorio · en simulación',
    plegado: true,
    items: [
      { id: 'lab-contabilidad', nombre: 'Nubox y personal', ruta: '/gestion', query: 'seccion=finanzas&pestana=contabilidad', icono: '⚗', roles: R_CONTABILIDAD },
      { id: 'lab-tesoreria', nombre: 'Getnet y DTE', ruta: '/gestion', query: 'seccion=finanzas&pestana=tesoreria', icono: '⚗', roles: R_GESTION },
      { id: 'lab-financiamiento', nombre: 'Financiamiento', ruta: '/gestion', query: 'seccion=finanzas&pestana=financiamiento', icono: '⚗', roles: ['finanzas', 'gerencia'] },
      { id: 'lab-credito', nombre: 'Crédito empresas', ruta: '/gestion', query: 'seccion=clientes&pestana=credito', icono: '⚗', roles: R_GESTION },
      { id: 'lab-descongelacion', nombre: 'Descongelación', ruta: '/bodega', query: 'grupo=laboratorio&pestana=descongelacion', icono: '⚗', roles: R_GESTION },
    ],
  },
]

const permitido = (x, roles, adminPlataforma) => x.roles.some((r) => roles.includes(r)) && (!x.soloAdminPlataforma || adminPlataforma)

/** Menú filtrado por rol; sin ítems o hijos vacíos no se muestran. Un ítem con hijos hereda la ruta del primero visible. */
export function menuPara(roles = [], { adminPlataforma = false } = {}) {
  return MODOS.map((m) => ({
    ...m,
    items: m.items.flatMap((it) => {
      if (!permitido(it, roles, adminPlataforma)) return []
      if (!it.hijos) return [it]
      const hijos = it.hijos.filter((h) => permitido(h, roles, adminPlataforma))
      if (!hijos.length) return []
      return [{ ...it, hijos, ruta: hijos[0].ruta, query: hijos[0].query }]
    }),
  })).filter((m) => m.items.length > 0)
}

export function hrefDe(x) {
  return x.query ? `${x.ruta}?${x.query}` : x.ruta
}

function coincide(x, pathname, params) {
  if (!x.ruta || (pathname !== x.ruta && !pathname.startsWith(`${x.ruta}/`))) return false
  if (!x.query) return true
  const q = new URLSearchParams(x.query)
  // pestana/hoja/tab pueden omitirse en la URL: el ítem aporta el valor por defecto al hacer clic.
  for (const [k, v] of q) {
    if (!params.has(k)) {
      if (k === 'pestana' && (params.has('grupo') || params.has('seccion'))) continue
      if ((k === 'hoja' || k === 'tab') && params.size === 0) continue
      return false
    }
    if (params.get(k) !== v) return false
  }
  return true
}

/** Dónde está el usuario: {modo, item, hijo}. Elige el hijo más específico (más claves de query coincidentes). */
export function ubicacion(menu, pathname = '', search = '') {
  const params = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search)
  let mejor = null
  for (const m of menu) {
    for (const it of m.items) {
      const candidatos = it.hijos || [it]
      for (const c of candidatos) {
        if (!coincide(c, pathname, params)) continue
        const puntos = c.query ? new URLSearchParams(c.query).size : 0
        if (!mejor || puntos > mejor.puntos) mejor = { modo: m, item: it, hijo: it.hijos ? c : null, puntos }
      }
    }
  }
  if (!mejor) {                    // p. ej. /gestion sin query: el ítem que usa esa ruta
    for (const m of menu) {
      const it = m.items.find((i) => (i.hijos || [i]).some((c) => c.ruta === pathname))
      if (it) return { modo: m, item: it, hijo: it.hijos ? it.hijos.find((c) => c.ruta === pathname) || null : null }
    }
    return { modo: null, item: null, hijo: null }
  }
  return { modo: mejor.modo, item: mejor.item, hijo: mejor.hijo }
}

/** Migas de pan: en operación en vivo no se muestran (pantalla limpia). */
export function migas(ubic) {
  if (!ubic.modo || ubic.modo.id === 'operacion') return []
  return [ubic.modo.nombre, ubic.item?.nombre, ubic.hijo?.nombre].filter(Boolean)
}
