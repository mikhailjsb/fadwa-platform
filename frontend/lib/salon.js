// Plano del salón: geometría y reglas puras (medidas en centímetros). El servicio valida igual; esto evita enviar mesas fuera del local y da la vista.

export const PASO_CM = 10

export const FORMAS = [['cuadrada', 'Cuadrada'], ['redonda', 'Redonda'], ['rectangular', 'Rectangular']]

/** Extrae el entero de `Mesa N` / primer dígito del nombre, o del id `M(\d+)`. */
export function claveNumeroMesa(mesa) {
  const nombre = String(mesa?.nombre ?? '')
  const id = String(mesa?.mesa_id ?? mesa?.id ?? '')
  const delNombre = nombre.match(/(\d+)/)
  if (delNombre) return Number(delNombre[1])
  const delId = id.match(/^M(\d+)$/i)
  if (delId) return Number(delId[1])
  return null
}

/**
 * Orden numérico natural: Mesa 1, 2, …, 9, 10, 22…
 * Nombres sin número (personalizados) al final, alfabético.
 */
export function compararMesasNatural(a, b) {
  const na = claveNumeroMesa(a)
  const nb = claveNumeroMesa(b)
  if (na != null && nb != null && na !== nb) return na - nb
  if (na != null && nb == null) return -1
  if (na == null && nb != null) return 1
  const porNombre = String(a?.nombre ?? '').localeCompare(String(b?.nombre ?? ''), 'es', {
    numeric: true,
    sensitivity: 'base',
  })
  if (porNombre) return porNombre
  return String(a?.mesa_id ?? a?.id ?? '').localeCompare(String(b?.mesa_id ?? b?.id ?? ''), 'es', {
    numeric: true,
    sensitivity: 'base',
  })
}

/** Redondea a la grilla para que las mesas queden alineadas aunque se arrastren con el dedo. */
export function ajustar(valor, paso = PASO_CM) {
  return Math.round(valor / paso) * paso
}

/** Deja la pieza completa dentro del local. Si no cabe, queda pegada a la esquina superior izquierda. */
export function limitar(x, y, ancho, alto, plano) {
  const maxX = Math.max(plano.ancho_cm - ancho, 0)
  const maxY = Math.max(plano.alto_cm - alto, 0)
  return { x: Math.min(Math.max(x, 0), maxX), y: Math.min(Math.max(y, 0), maxY) }
}

/** Nueva posición tras arrastrar `dxCm`,`dyCm`, alineada a la grilla y dentro del local. */
export function mover(mesa, dxCm, dyCm, plano, paso = PASO_CM) {
  const x = ajustar((mesa.pos_x ?? 0) + dxCm, paso)
  const y = ajustar((mesa.pos_y ?? 0) + dyCm, paso)
  const l = limitar(x, y, mesa.ancho_cm, mesa.alto_cm, plano)
  return { pos_x: l.x, pos_y: l.y }
}

/** Cuadro que ocupa la pieza ya girada (para detectar choques con lo que está al lado). */
export function cuadro(p) {
  const a = p.ancho_cm ?? p.ancho
  const h = p.alto_cm ?? p.alto
  const x = p.pos_x ?? p.x
  const y = p.pos_y ?? p.y
  const g = (((p.rotacion || 0) % 180) + 180) % 180
  if (g === 90) return { x: x + a / 2 - h / 2, y: y + h / 2 - a / 2, w: h, h: a }
  return { x, y, w: a, h }
}

export function chocan(a, b) {
  const p = cuadro(a)
  const q = cuadro(b)
  return p.x < q.x + q.w && q.x < p.x + p.w && p.y < q.y + q.h && q.y < p.y + p.h
}

/** Alto visual de la etiqueta de zona (cm). Va montada fuera del borde superior; no genera choque. */
export const ALTO_ETIQUETA_ZONA = 36

/** Ambientes/zonas: admiten mesas y nunca generan choque. */
export const TIPOS_ZONA = new Set(['zona_espera', 'zona'])

/** Decoración de piso (alfombras/kilim): capa inferior, no bloquea mesas. */
export const TIPOS_PISO = new Set(['alfombra', 'alfombra_kilim'])

/** Luminarias y adornos que no bloquean circulación ni mesas. */
export const TIPOS_DECORATIVOS = new Set(['farol_arabe'])

/** Tipos que nunca chocan con mesas (zonas, piso, puertas, ventanales, faroles). */
export const TIPOS_SIN_CHOQUE = new Set([
  ...TIPOS_ZONA, ...TIPOS_PISO, ...TIPOS_DECORATIVOS,
  'puerta', 'puerta_acceso', 'ventanal',
])

export function esZona(tipo) {
  return TIPOS_ZONA.has(tipo)
}

export function esPiso(tipo) {
  return TIPOS_PISO.has(tipo)
}

/** True si el elemento no debe marcar mesas en rojo. */
export function sinChoqueConMesas(tipo) {
  return TIPOS_SIN_CHOQUE.has(tipo)
}

/** Colores suaves Fadwa (menta/aqua, crema, dorado, terracota) para ambientes y objetos. */
export const COLORES_AMBIENTE = [
  { id: 'menta', nombre: 'Menta', fill: 'rgba(72, 168, 160, 0.22)', stroke: '#3d9a92' },
  { id: 'salvia', nombre: 'Salvia', fill: 'rgba(48, 127, 128, 0.16)', stroke: '#307f80' },
  { id: 'arena', nombre: 'Arena', fill: 'rgba(182, 145, 67, 0.18)', stroke: '#b69143' },
  { id: 'crema', nombre: 'Crema', fill: 'rgba(248, 244, 235, 0.95)', stroke: '#cfc5b2' },
  { id: 'lino', nombre: 'Lino', fill: 'rgba(116, 101, 87, 0.12)', stroke: '#746557' },
  { id: 'teal_claro', nombre: 'Teal claro', fill: 'rgba(228, 238, 234, 0.95)', stroke: '#4a9a9b' },
  { id: 'terracota_suave', nombre: 'Terracota suave', fill: 'rgba(150, 62, 50, 0.10)', stroke: '#a67c6d' },
]

export function colorAmbiente(id) {
  return COLORES_AMBIENTE.find((c) => c.id === id) || COLORES_AMBIENTE[0]
}

/** Plantillas rápidas de ambiente (local real + patio/terraza). */
export const PLANTILLAS_ZONA = [
  { nombre: 'Rincón cultural y espera', color: 'terracota_suave', ancho: 290, alto: 280 },
  { nombre: 'Salón · Área de atención', color: 'crema', ancho: 290, alto: 700 },
  { nombre: 'Barra Fadwa', color: 'menta', ancho: 200, alto: 300 },
  { nombre: 'Barista y cocina', color: 'arena', ancho: 114, alto: 420 },
  { nombre: 'Trastienda y personal', color: 'salvia', ancho: 300, alto: 260 },
  { nombre: 'Entrada / Esquina', color: 'menta', ancho: 200, alto: 200 },
  { nombre: 'Área de espera', color: 'teal_claro', ancho: 294, alto: 279 },
  { nombre: 'Interior', color: 'crema', ancho: 300, alto: 400 },
  { nombre: 'Zona cultural / taller', color: 'terracota_suave', ancho: 220, alto: 280 },
  { nombre: 'Patio', color: 'salvia', ancho: 280, alto: 320 },
  { nombre: 'Terraza', color: 'arena', ancho: 260, alto: 280 },
]

/** Objetos del local (operación + tradición/cultura + arquitectura). Tipos antiguos se conservan por compatibilidad con planos guardados. */
export const TIPOS_OBJETO = [
  // Operación
  ['meson', 'Mesón'], ['meson_l', 'Mesón tipo L'], ['meson_barra', 'Mesón / barra'], ['barra', 'Barra'],
  ['vitrina', 'Vitrina'], ['vitrina_curva', 'Vitrina curva'], ['vitrina_dulces', 'Vitrina dulces árabes'],
  ['caja', 'Caja'], ['cafetera', 'Cafetera espresso'], ['cafe_turco', 'Estación café turco'],
  ['estacion_cafe_turco', 'Estación café turco'], ['samovar_te', 'Estación té / samovar'],
  ['vajillero', 'Vajillero'], ['vajillero_cultural', 'Vajillero cultural'],
  ['refrigerador', 'Refrigerador'], ['lavafondo', 'Lavafondos'], ['horno', 'Horno'],
  ['estante', 'Estante'], ['estante_l', 'Estante tipo L'], ['atril', 'Atril'], ['carro_cafe', 'Carro de café'],
  ['bano', 'Baño'], ['bano_personal', 'Baño personal'],
  // Tradición y cultura
  ['alfombra', 'Alfombra / kilim'], ['alfombra_kilim', 'Alfombra kilim'],
  ['banca_kilim', 'Banca con cojines kilim'], ['mesa_baja_arabe', 'Mesa baja árabe'],
  ['rincon_cultural', 'Rincón cultural / taller'], ['farol_arabe', 'Farol / lámpara árabe'],
  ['olivo_terracota', 'Olivo en terracota'], ['sofa', 'Sofá / banqueta'], ['sillon', 'Sillón'],
  // Arquitectura
  ['puerta', 'Puerta'], ['puerta_acceso', 'Puerta de acceso'], ['ventanal', 'Ventanal'],
  ['pared', 'Pared'], ['muro', 'Muro'], ['planta', 'Planta'], ['jardinera', 'Jardinera'],
  ['toldo', 'Toldo'], ['quitasol', 'Quitasol'], ['otro', 'Otro'],
]

export const MEDIDA_OBJETO = {
  meson: [70, 260], meson_l: [106, 280], meson_barra: [80, 250], barra: [80, 250],
  vitrina: [90, 180], vitrina_curva: [100, 160], vitrina_dulces: [90, 180], caja: [60, 100],
  cafetera: [50, 100], cafe_turco: [70, 70], estacion_cafe_turco: [70, 70], samovar_te: [60, 60],
  vajillero: [45, 140], vajillero_cultural: [45, 140], refrigerador: [90, 100],
  lavafondo: [60, 50], horno: [55, 85], estante: [45, 140], estante_l: [150, 60],
  atril: [50, 50], carro_cafe: [60, 80], bano: [150, 100], bano_personal: [150, 100],
  alfombra: [160, 120], alfombra_kilim: [200, 160], banca_kilim: [160, 55],
  mesa_baja_arabe: [80, 80], rincon_cultural: [70, 70], farol_arabe: [35, 35],
  olivo_terracota: [45, 45], sofa: [160, 70], sillon: [70, 70],
  puerta: [90, 20], puerta_acceso: [140, 20], ventanal: [18, 400], pared: [20, 200], muro: [20, 200],
  planta: [40, 40], jardinera: [120, 50], toldo: [200, 40], quitasol: [90, 90], otro: [80, 80],
}

/** Catálogo de «Agregar» organizado por categoría (galería del editor). */
export const CATALOGO = [
  {
    id: 'mesas',
    nombre: 'Mesas',
    items: [
      { clase: 'mesa', forma: 'cuadrada', asientos: 2, ancho_cm: 80, alto_cm: 80, nombre: 'Mesa cuadrada (2)' },
      { clase: 'mesa', forma: 'cuadrada', asientos: 4, ancho_cm: 90, alto_cm: 90, nombre: 'Mesa cuadrada (4)' },
      { clase: 'mesa', forma: 'redonda', asientos: 2, ancho_cm: 80, alto_cm: 80, nombre: 'Mesa redonda (2)' },
      { clase: 'mesa', forma: 'redonda', asientos: 4, ancho_cm: 100, alto_cm: 100, nombre: 'Mesa redonda (4)' },
      { clase: 'mesa', forma: 'rectangular', asientos: 6, ancho_cm: 140, alto_cm: 80, nombre: 'Mesa rectangular (6)' },
    ],
  },
  {
    id: 'espacios',
    nombre: 'Espacios / zonas',
    items: PLANTILLAS_ZONA.map((z) => ({ clase: 'zona', ...z })),
  },
  {
    id: 'tradicion',
    nombre: 'Tradición y cultura',
    items: [
      'estacion_cafe_turco', 'samovar_te', 'vitrina_dulces', 'vajillero_cultural',
      'alfombra_kilim', 'banca_kilim', 'mesa_baja_arabe', 'rincon_cultural',
      'farol_arabe', 'olivo_terracota',
    ].map((tipo) => ({ clase: 'objeto', tipo, nombre: Object.fromEntries(TIPOS_OBJETO)[tipo] })),
  },
  {
    id: 'operacion',
    nombre: 'Operación',
    items: [
      'meson_l', 'meson_barra', 'meson', 'caja', 'cafetera', 'horno', 'refrigerador',
      'lavafondo', 'estante_l', 'estante', 'bano_personal', 'carro_cafe',
    ].map((tipo) => ({ clase: 'objeto', tipo, nombre: Object.fromEntries(TIPOS_OBJETO)[tipo] })),
  },
  {
    id: 'arquitectura',
    nombre: 'Arquitectura',
    items: [
      'puerta_acceso', 'ventanal', 'muro', 'toldo', 'quitasol', 'jardinera', 'planta',
    ].map((tipo) => ({ clase: 'objeto', tipo, nombre: Object.fromEntries(TIPOS_OBJETO)[tipo] })),
  },
]

/**
 * Tipografía legible de una etiqueta de objeto: escala con el ancho, permite 1–2 líneas
 * o abreviatura corta; el nombre completo va siempre en tooltip.
 */
export function etiquetaLegible(nombre, ancho, alto) {
  const texto = String(nombre || '').trim() || '—'
  const lado = Math.min(Math.max(ancho, 1), Math.max(alto, 1))
  const estrecho = ancho < 58 || (ancho < 72 && alto > ancho * 1.4)
  const altoUtil = Math.max(alto - (estrecho ? 8 : 28), 16)
  let fs = Math.min(Math.max(Math.min(ancho, altoUtil) / (estrecho ? 4.2 : 5.5), 9), 17)
  const charsPorLinea = Math.max(Math.floor(ancho / (fs * 0.55)), 3)
  const palabras = texto.split(/\s+/)
  let lineas = []
  if (estrecho && texto.length > charsPorLinea) {
    // Pieza angosta: una sola línea abreviada (sin cortar a mitad de palabra si cabe un acento).
    const corta = texto.length <= charsPorLinea ? texto
      : (palabras[0].length <= charsPorLinea ? palabras[0] : `${texto.slice(0, Math.max(charsPorLinea - 1, 2))}…`)
    lineas = [corta]
    fs = Math.min(fs, Math.max(ancho / (corta.length * 0.58), 8))
  } else {
    let actual = ''
    for (const p of palabras) {
      const candidato = actual ? `${actual} ${p}` : p
      if (candidato.length <= charsPorLinea || !actual) actual = candidato
      else { lineas.push(actual); actual = p }
      if (lineas.length >= 2) break
    }
    if (lineas.length < 2 && actual) lineas.push(actual)
    if (lineas.length > 2) lineas = [lineas[0], `${lineas[1].slice(0, Math.max(charsPorLinea - 1, 2))}…`]
  }
  const rotar = estrecho && alto > ancho * 1.25
  return { texto, lineas, fs: Math.round(fs * 10) / 10, rotar, estrecho }
}

/** Ids de mesas que se pisan entre sí o pisan mobiliario duro (zonas, alfombras, puertas y ventanales no cuentan). */
export function mesasEnChoque(mesas, elementos = []) {
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const duros = elementos.filter((e) => !sinChoqueConMesas(e.tipo))
  const malas = new Set()
  puestas.forEach((m, i) => {
    puestas.slice(i + 1).forEach((o) => { if (chocan(m, o)) { malas.add(m.mesa_id); malas.add(o.mesa_id) } })
    duros.forEach((e) => { if (chocan(m, e)) malas.add(m.mesa_id) })
  })
  return malas
}

/** Lugar libre para una zona u objeto nuevo (sin chocar con objetos duros; las zonas/piso pueden superponerse). */
export function lugarLibreElemento(elementos, plano, ancho, alto, { comoZona = false } = {}) {
  const probe = { x: 0, y: 0, ancho, alto, rotacion: 0, tipo: comoZona ? 'zona' : 'otro' }
  const otros = elementos.filter((e) => !sinChoqueConMesas(e.tipo))
  for (let y = 0; y + alto <= plano.alto_cm; y += 20) {
    for (let x = 0; x + ancho <= plano.ancho_cm; x += 20) {
      const c = { ...probe, x, y }
      if (!otros.some((e) => chocan(c, e))) return { x, y }
    }
  }
  const l = limitar(ajustar((plano.ancho_cm - ancho) / 2), ajustar((plano.alto_cm - alto) / 2), ancho, alto, plano)
  return { x: l.x, y: l.y }
}

/** Primer lugar libre (recorriendo la grilla) para una mesa nueva; si no hay, el centro. */
export function lugarLibre(mesas, elementos, plano, ancho = 80, alto = 80) {
  const probe = { ancho_cm: ancho, alto_cm: alto, rotacion: 0 }
  for (let y = 0; y + alto <= plano.alto_cm; y += 20) {
    for (let x = 0; x + ancho <= plano.ancho_cm; x += 20) {
      const c = { ...probe, pos_x: x, pos_y: y }
      if (!mesasEnChoque([...mesas, { ...c, mesa_id: '__nueva__', activa: true }], elementos).has('__nueva__')) return { pos_x: x, pos_y: y }
    }
  }
  const l = limitar(ajustar((plano.ancho_cm - ancho) / 2), ajustar((plano.alto_cm - alto) / 2), ancho, alto, plano)
  return { pos_x: l.x, pos_y: l.y }
}

/** Qué cambió respecto de lo guardado: solo eso se envía (y solo si hay algo). */
export function cambios(original, actual) {
  const campos = ['nombre', 'pos_x', 'pos_y', 'ancho_cm', 'alto_cm', 'forma', 'rotacion', 'asientos', 'activa']
  const base = new Map(original.map((m) => [m.mesa_id, m]))
  return actual.filter((m) => { const o = base.get(m.mesa_id); return o && campos.some((c) => o[c] !== m[c]) })
    .map((m) => {
      const c = { mesa_id: m.mesa_id, nombre: m.nombre, ancho_cm: m.ancho_cm, alto_cm: m.alto_cm, forma: m.forma, rotacion: m.rotacion, asientos: m.asientos, activa: m.activa }
      if (m.pos_x === null || m.pos_x === undefined) c.quitar_posicion = true
      else { c.pos_x = m.pos_x; c.pos_y = m.pos_y }
      return c
    })
}

/** Rectángulo que cubriría a las mesas elegidas (lo que ocupará la mesa unida) y si cabe en una mesa (máximo 4 m por lado). */
export function cuadroUnion(mesas) {
  if (!mesas.length) return null
  const c = mesas.map(cuadro)
  const x = Math.min(...c.map((q) => q.x))
  const y = Math.min(...c.map((q) => q.y))
  const ancho = Math.max(...c.map((q) => q.x + q.w)) - x
  const alto = Math.max(...c.map((q) => q.y + q.h)) - y
  return { x, y, ancho, alto, cabe: ancho <= 400 && alto <= 400 }
}

export function claveNombreMesa(nombre) {
  return String(nombre || '').trim().replace(/\s+/g, ' ').toLowerCase()
}

/** Una fila por mesa_id. Si el servicio devolviera la misma mesa dos veces, se queda la primera. */
export function mesasUnicas(mesas) {
  const vistos = new Set()
  const salida = []
  for (const m of mesas || []) {
    const id = m?.mesa_id
    if (!id || vistos.has(id)) continue
    vistos.add(id)
    salida.push(m)
  }
  return salida
}

export function etiquetaMesa(m) {
  if (!m) return ''
  return m.activa === false ? `${m.nombre} · guardada` : m.nombre
}

/** Mesas activas sin posición y mesas guardadas, cada una en su lista. No oculta mesas reales. */
export function partesMesasSalon(mesas) {
  const sinUbicar = []
  const guardadas = []
  for (const m of mesasUnicas(mesas)) {
    if (m.fusionada_en) continue
    if (m.activa === false && m.fusion_de && m.fusion_de.length) continue
    if (m.activa === false) guardadas.push(m)
    else if (m.pos_x === null || m.pos_x === undefined) sinUbicar.push(m)
  }
  sinUbicar.sort(compararMesasNatural)
  guardadas.sort(compararMesasNatural)
  return { sinUbicar, guardadas }
}

function nombreLibre(usados, preferido) {
  const base = String(preferido || '').trim().replace(/\s+/g, ' ').slice(0, 40) || 'Mesa'
  if (!usados.has(claveNombreMesa(base))) return base
  for (let i = 1; i <= 120; i++) {
    const candidato = `Mesa ${i}`
    if (!usados.has(claveNombreMesa(candidato))) return candidato
  }
  let k = 2
  while (true) {
    const candidato = `${base} · ${k}`.slice(0, 40)
    if (!usados.has(claveNombreMesa(candidato))) return candidato
    k += 1
  }
}

/** Nombres «Mesa 1…n» por orden de lectura. Las mesas fuera del plano conservan su nombre si no choca; si choca, reciben el siguiente libre. */
export function numerarMesas(mesas) {
  const unicas = mesasUnicas(mesas)
  const puestas = unicas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined && !(m.fusion_de && m.fusion_de.length))
  const orden = [...puestas].sort((a, b) => Math.round(a.pos_y / 60) - Math.round(b.pos_y / 60) || a.pos_x - b.pos_x || a.mesa_id.localeCompare(b.mesa_id))
  const nuevo = new Map(orden.map((m, i) => [m.mesa_id, `Mesa ${i + 1}`]))
  const usados = new Set([...nuevo.values()].map(claveNombreMesa))
  return unicas.map((m) => {
    if (nuevo.has(m.mesa_id)) return { ...m, nombre: nuevo.get(m.mesa_id) }
    const clave = claveNombreMesa(m.nombre)
    if (clave && !usados.has(clave)) {
      usados.add(clave)
      return m
    }
    const nombre = nombreLibre(usados, m.nombre)
    usados.add(claveNombreMesa(nombre))
    return { ...m, nombre }
  })
}

/** Posiciones para `cantidad` mesas nuevas, una tras otra en lugares libres. */
export function lugaresLibres(cantidad, mesas, elementos, plano, ancho = 80, alto = 80) {
  const puestas = [...mesas]
  const salida = []
  for (let i = 0; i < cantidad; i++) {
    const p = lugarLibre(puestas, elementos, plano, ancho, alto)
    salida.push(p)
    puestas.push({ mesa_id: `__n${i}`, activa: true, ancho_cm: ancho, alto_cm: alto, rotacion: 0, ...p })
  }
  return salida
}

/** Estado grueso (compat caja/plano antiguo): libre | ocupada | guardada. */
export function estadoMesa(m) {
  if (m.activa === false) return 'guardada'
  if (m.estado_operativo === 'por_limpiar' || m.por_limpiar) return 'por_limpiar'
  return m.cuenta_id ? 'ocupada' : 'libre'
}

const ETIQUETAS_OPERATIVO = {
  libre: 'Libre',
  esperando_atencion: 'Esperando atención',
  en_preparacion: 'En preparación',
  lista_retiro: 'Lista para retiro',
  servida: 'Servida',
  cuenta_pedida: 'Cuenta pedida',
  por_limpiar: 'Por limpiar',
  ocupada: 'Ocupada',
  guardada: 'Guardada',
}

/** Estados finos visibles en el plano de operación. */
export const ESTADOS_FINOS_PLANO = [
  'libre', 'esperando_atencion', 'en_preparacion', 'lista_retiro', 'servida', 'cuenta_pedida', 'por_limpiar',
]

/** Estados que el selector manual puede fijar con cuenta abierta. */
export const ESTADOS_MANUALES_CUENTA = [
  'esperando_atencion', 'en_preparacion', 'lista_retiro', 'servida', 'cuenta_pedida',
]

export const MODOS_PLANO = [
  ['operacion', 'Operación'],
  ['calor_rotacion', 'Calor por rotación'],
  ['calor_revpash', 'Calor por RevPASH'],
  ['calor_permanencia', 'Calor por permanencia'],
]

/** Estado fino del salón (#223). Si no viene del API, se deriva. */
export function estadoOperativo(m) {
  if (m.activa === false) return 'guardada'
  if (m.estado_operativo) return m.estado_operativo
  if (m.por_limpiar && !m.cuenta_id) return 'por_limpiar'
  return m.cuenta_id ? 'ocupada' : 'libre'
}

export function etiquetaOperativo(estado) {
  return ETIQUETAS_OPERATIVO[estado] || estado || 'Libre'
}

/**
 * Siguiente paso del ciclo en 1 clic.
 * libre: abrir cuenta solo en caja. cuenta_pedida: liquidar solo en caja.
 */
export function siguientePasoCiclo(estado) {
  if (estado === 'esperando_atencion') {
    return { tipo: 'estado', estado: 'en_preparacion', etiqueta: 'Pasar a preparación' }
  }
  if (estado === 'en_preparacion') {
    return { tipo: 'estado', estado: 'lista_retiro', etiqueta: 'Marcar lista para retiro' }
  }
  if (estado === 'lista_retiro') {
    return { tipo: 'estado', estado: 'servida', etiqueta: 'Marcar servida' }
  }
  if (estado === 'servida') {
    return { tipo: 'cuenta_pedida', etiqueta: 'Pedir la cuenta' }
  }
  if (estado === 'cuenta_pedida') {
    return { tipo: 'caja', etiqueta: 'Cobrar en caja' }
  }
  if (estado === 'por_limpiar') {
    return { tipo: 'estado', estado: 'libre', etiqueta: 'Marcar limpia' }
  }
  if (estado === 'libre') {
    return { tipo: 'abrir_caja', etiqueta: 'Abrir en caja' }
  }
  return null
}

/** Mesas libres y ubicadas, distintas de la de origen (destino de un traslado). */
export function mesasLibresDestino(mesas, origenId) {
  return (mesas || []).filter((m) => (
    m.mesa_id !== origenId
    && m.activa !== false
    && m.pos_x !== null && m.pos_x !== undefined
    && !m.cuenta_id
    && estadoOperativo(m) === 'libre'
  )).sort(compararMesasNatural)
}

/** Mesas con cuenta abierta (candidatas a unir cuentas). */
export function mesasConCuenta(mesas) {
  return (mesas || []).filter((m) => m.cuenta_id && m.activa !== false).sort(compararMesasNatural)
}

/** True si la mesa está a cargo de ese garzón (vacío = todas). */
export function mesaDelGarzon(mesa, garzonId) {
  if (!garzonId) return true
  if (garzonId === '_sin_asignar') return !mesa.atendido_por
  return mesa.atendido_por === garzonId
}

/** Resumen de carga: mesas abiertas, comensales y alertas SLA o permanencia. */
export function resumenCargaGarzon(mesas, garzonId) {
  const del = (mesas || []).filter((m) => m.activa !== false && mesaDelGarzon(m, garzonId))
  const abiertas = del.filter((m) => m.cuenta_id)
  const comensales = abiertas.reduce((t, m) => t + (Number(m.comensales) || 0), 0)
  const alertas = del.filter((m) => (
    m.alerta_sla
    || m.alerta_permanencia === 'ambar'
    || m.alerta_permanencia === 'alerta'
  )).length
  return { mesas_abiertas: abiertas.length, comensales, alertas }
}

/**
 * Intensidad 0–5 para modos calor.
 * Proxies en vivo si no hay histórico por mesa:
 * - permanencia: minutos_abierta (o permanencia_media_min del ranking)
 * - rotación: visitas del ranking; si no hay, 1 si la mesa está ocupada
 * - RevPASH: revpash_clp / venta_hora_mesa_clp del ranking; si no, saldo_clp / max(horas abiertas, 0,25)
 */
export function valorCalorMesa(mesa, modo, rankingPorId = {}) {
  const rank = rankingPorId[mesa.mesa_id] || {}
  if (modo === 'calor_permanencia') {
    if (rank.permanencia_media_min != null) return Number(rank.permanencia_media_min) || 0
    return Number(mesa.minutos_abierta) || 0
  }
  if (modo === 'calor_rotacion') {
    if (rank.visitas != null) return Number(rank.visitas) || 0
    if (mesa.rotacion_visitas != null) return Number(mesa.rotacion_visitas) || 0
    return mesa.cuenta_id ? 1 : 0
  }
  if (modo === 'calor_revpash') {
    if (rank.revpash_clp != null) return Number(rank.revpash_clp) || 0
    if (rank.venta_hora_mesa_clp != null) return Number(rank.venta_hora_mesa_clp) || 0
    if (rank.venta_clp != null && rank.permanencia_media_min) {
      const horas = (Number(rank.permanencia_media_min) / 60) * Math.max(Number(rank.visitas) || 1, 1)
      if (horas > 0) return Number(rank.venta_clp) / horas
    }
    if (mesa.revpash_clp != null) return Number(mesa.revpash_clp) || 0
    const saldo = Number(mesa.saldo_clp) || 0
    const mins = Number(mesa.minutos_abierta)
    if (!mesa.cuenta_id || !Number.isFinite(mins) || mins <= 0) return saldo > 0 ? saldo : 0
    return saldo / Math.max(mins / 60, 0.25)
  }
  return 0
}

export function nivelCalorMesa(valor, maximo) {
  if (!maximo || !valor) return 0
  const r = valor / maximo
  if (r >= 0.85) return 5
  if (r >= 0.65) return 4
  if (r >= 0.45) return 3
  if (r >= 0.25) return 2
  return 1
}

/** Unifica la ficha rápida del socio (endpoint de salón o ficha de cliente). */
export function fichaSocioRapida(datos) {
  if (!datos) return null
  const club = datos.club || {}
  const favoritosBrutos = datos.favoritos || club.favoritos || datos.productos_favoritos || []
  const favoritos = (Array.isArray(favoritosBrutos) ? favoritosBrutos : [])
    .map((f) => (typeof f === 'string' ? f : (f.nombre || f.titulo || f.producto || '')))
    .filter(Boolean)
  return {
    socio_id: datos.socio_id || club.socio_id || datos.cliente_id || null,
    nombre: datos.nombre || club.nombre || null,
    nivel: club.nivel || datos.nivel || null,
    saldo_puntos: club.saldo_puntos ?? datos.saldo_puntos ?? null,
    puntos_por_vencer_30d: club.puntos_por_vencer_30d ?? datos.puntos_por_vencer_30d ?? null,
    visitas: datos.visitas_totales ?? datos.visitas ?? club.visitas ?? club.visitas_totales ?? club.visitas_mes ?? datos.visitas_mes ?? null,
    gasto_historico_clp: datos.gasto_historico_clp ?? club.gasto_historico_clp ?? datos.gasto_clp ?? null,
    favoritos,
    preferencias: datos.preferencias || datos.notas_preferencias || club.preferencias || null,
  }
}

export function textoAlertaSla(alerta) {
  if (alerta === 'espera_pedido') return 'Espera de pedido'
  if (alerta === 'cocina') return 'Demora en cocina'
  return ''
}

/** Clase CSS de alerta de permanencia: normal | ambar | alerta. */
export function clasePermanencia(m) {
  return m.alerta_permanencia || 'normal'
}

/** Texto compacto de minutos para el plano («12 min»). */
export function textoMinutos(minutos) {
  if (minutos === null || minutos === undefined || Number.isNaN(Number(minutos))) return null
  const n = Math.max(0, Math.floor(Number(minutos)))
  return `${n} min`
}

/** Insignia Club / Nuevo para el plano (null si no aplica). */
export function insigniaFidelizacion(m) {
  const f = m.fidelizacion
  if (!f || !f.tipo) return null
  return f.tipo === 'club' ? 'Club' : 'Nuevo'
}

function textoDetalle(datos) {
  const d = datos?.detail
  if (typeof d === 'string' && d.trim()) return d
  if (d && typeof d === 'object' && typeof d.detalle === 'string' && d.detalle.trim()) return d.detalle
  return null
}

export function mensajeSalon(estado, datos) {
  const detalle = textoDetalle(datos)
  if (estado === 403) return 'Tu rol puede ver el plano pero no cambiarlo.'
  if (estado === 409) return detalle || 'Hay una cuenta abierta en esa mesa.'
  if (estado === 422) return detalle || 'Revisa los datos: alguna mesa queda fuera del local.'
  if (estado === 404) return 'Ese dato ya no existe. Recarga el plano.'
  return 'No se pudo guardar. Intenta de nuevo.'
}

/** Quita un elemento del plano por índice. Puro: no muta el arreglo original. */
export function quitarElemento(elementos, indice) {
  if (indice === null || indice === undefined || indice < 0 || indice >= elementos.length) return [...elementos]
  return elementos.filter((_, k) => k !== indice)
}

/** Cuerpo que se envía al guardar el plano (para tests del ciclo agregar → borrar → persistir). */
export function payloadPlano(medidas, elementos) {
  return { ancho_cm: medidas.ancho_cm, alto_cm: medidas.alto_cm, elementos: elementos.map((e) => ({ ...e })) }
}

/** Redimensiona una pieza desde la esquina inferior derecha (no mueve el origen), con snapping a 10 cm. */
export function redimensionar(pieza, dwCm, dhCm, plano, { min = 30, max = 2000, esMesa = false } = {}) {
  const minA = esMesa ? 30 : Math.min(min, 10)
  const maxA = esMesa ? 400 : max
  const ancho0 = pieza.ancho_cm ?? pieza.ancho
  const alto0 = pieza.alto_cm ?? pieza.alto
  const x0 = pieza.pos_x ?? pieza.x ?? 0
  const y0 = pieza.pos_y ?? pieza.y ?? 0
  const maxW = Math.max(plano.ancho_cm - x0, minA)
  const maxH = Math.max(plano.alto_cm - y0, minA)
  const ancho = Math.min(Math.max(ajustar(ancho0 + dwCm), minA), maxA, maxW)
  const alto = Math.min(Math.max(ajustar(alto0 + dhCm), minA), maxA, maxH)
  if (esMesa) return { ancho_cm: ancho, alto_cm: alto }
  return { ancho, alto }
}

/**
 * Orden completo del local real: Oficina N°14, Edificio Los Roques
 * (esquina Arturo Prat con Caupolicán, Chillán). Proporción 6,20 × ~11,40 m
 * según planta-detalle-oficina-14 y ambientación de @fadwacafecultura.
 * Pasillo de circulación ≥ 0,90 m entre ambos accesos y la barra.
 */
export const PLANTILLA_OFICINA_14 = {
  id: 'oficina_14',
  nombre: 'Ordenar plano real Fadwa (Oficina 14)',
  ancho_cm: 620,
  alto_cm: 1140,
  /** Huecos preferidos para mesas del salón (conservan id/nombre al ordenar). */
  slots_mesas: [
    // Dos columnas con pasillo ≥ 0,90 m hacia la barra (barra en x≈310).
    { pos_x: 30, pos_y: 90 }, { pos_x: 140, pos_y: 90 },
    { pos_x: 30, pos_y: 260 }, { pos_x: 140, pos_y: 260 },
    { pos_x: 30, pos_y: 430 }, { pos_x: 140, pos_y: 430 },
    { pos_x: 30, pos_y: 600 }, { pos_x: 140, pos_y: 600 },
    { pos_x: 85, pos_y: 175 }, { pos_x: 85, pos_y: 345 },
    { pos_x: 85, pos_y: 515 }, { pos_x: 85, pos_y: 685 },
  ],
  elementos: [
    // 1. Rincón cultural y espera (superior derecha, ~2,9 × 2,8 m)
    { tipo: 'zona_espera', nombre: 'Rincón cultural y espera', x: 320, y: 50, ancho: 290, alto: 280, color: 'terracota_suave', rotacion: 0 },
    // 2. Salón · Área de atención (franja izquierda junto a ventanales, ~2,9 × 7,0 m)
    { tipo: 'zona', nombre: 'Salón · Área de atención', x: 10, y: 50, ancho: 290, alto: 700, color: 'crema', rotacion: 0 },
    // 3. Barra Fadwa (bloque central-derecho mirando al salón)
    { tipo: 'zona', nombre: 'Barra Fadwa', x: 310, y: 350, ancho: 200, alto: 300, color: 'menta', rotacion: 0 },
    // 4. Barista y cocina (pasillo ~1,14 m contra el muro derecho)
    { tipo: 'zona', nombre: 'Barista y cocina', x: 506, y: 350, ancho: 114, alto: 420, color: 'arena', rotacion: 0 },
    // 5. Trastienda y personal (inferior derecha, ~2,6 m de fondo)
    { tipo: 'zona', nombre: 'Trastienda y personal', x: 310, y: 870, ancho: 300, alto: 260, color: 'salvia', rotacion: 0 },

    // Accesos reales y ventanales del frente de atención
    { tipo: 'puerta_acceso', nombre: 'Acceso desde el interior', x: 40, y: 0, ancho: 140, alto: 20, rotacion: 0, color: 'lino' },
    { tipo: 'puerta_acceso', nombre: 'Acceso desde estacionamiento', x: 10, y: 1070, ancho: 20, alto: 60, rotacion: 0, color: 'lino' },
    { tipo: 'ventanal', nombre: 'Ventanal atención', x: 0, y: 80, ancho: 18, alto: 520, rotacion: 0, color: 'teal_claro' },
    { tipo: 'ventanal', nombre: 'Ventanal frente', x: 180, y: 0, ancho: 200, alto: 18, rotacion: 0, color: 'teal_claro' },

    // Rincón cultural: kilim bajo mesa baja + banca tatreez + sillones + olivo + atril
    { tipo: 'alfombra_kilim', nombre: 'Alfombra kilim', x: 340, y: 80, ancho: 200, alto: 160, rotacion: 0, color: 'terracota_suave' },
    { tipo: 'mesa_baja_arabe', nombre: 'Mesa baja árabe', x: 390, y: 120, ancho: 80, alto: 80, rotacion: 0, color: 'arena' },
    { tipo: 'banca_kilim', nombre: 'Banca con cojines kilim', x: 340, y: 255, ancho: 160, alto: 55, rotacion: 0, color: 'terracota_suave' },
    { tipo: 'sillon', nombre: 'Sillón', x: 520, y: 90, ancho: 70, alto: 70, rotacion: 0, color: 'arena' },
    { tipo: 'sillon', nombre: 'Sillón', x: 520, y: 180, ancho: 70, alto: 70, rotacion: 0, color: 'arena' },
    { tipo: 'olivo_terracota', nombre: 'Olivo en terracota', x: 560, y: 270, ancho: 45, alto: 45, rotacion: 0, color: 'menta' },
    { tipo: 'rincon_cultural', nombre: 'Rincón cultural / taller', x: 340, y: 70, ancho: 70, alto: 70, rotacion: 0, color: 'crema' },
    { tipo: 'farol_arabe', nombre: 'Farol árabe', x: 480, y: 70, ancho: 35, alto: 35, rotacion: 0, color: 'arena' },

    // Salón: olivos y faroles cálidos (las mesas las ubica «Ordenar salón Fadwa»)
    { tipo: 'olivo_terracota', nombre: 'Olivo en terracota', x: 25, y: 200, ancho: 45, alto: 45, rotacion: 0, color: 'menta' },
    { tipo: 'olivo_terracota', nombre: 'Olivo en terracota', x: 25, y: 480, ancho: 45, alto: 45, rotacion: 0, color: 'menta' },
    { tipo: 'farol_arabe', nombre: 'Farol árabe', x: 250, y: 150, ancho: 35, alto: 35, rotacion: 0, color: 'arena' },
    { tipo: 'farol_arabe', nombre: 'Farol árabe', x: 250, y: 400, ancho: 35, alto: 35, rotacion: 0, color: 'arena' },
    { tipo: 'farol_arabe', nombre: 'Farol árabe', x: 250, y: 650, ancho: 35, alto: 35, rotacion: 0, color: 'arena' },

    // Barra Fadwa: mesón L menta + vitrina dulces + caja
    { tipo: 'meson_l', nombre: 'Mesón tipo L', x: 310, y: 360, ancho: 106, alto: 280, rotacion: 0, color: 'menta' },
    { tipo: 'vitrina_dulces', nombre: 'Vitrina dulces árabes', x: 420, y: 370, ancho: 90, alto: 180, rotacion: 0, color: 'teal_claro' },
    { tipo: 'caja', nombre: 'Caja', x: 430, y: 560, ancho: 60, alto: 100, rotacion: 0, color: 'arena' },

    // Barista y cocina (detrás de la barra)
    { tipo: 'vajillero_cultural', nombre: 'Vajillero cultural', x: 565, y: 360, ancho: 45, alto: 140, rotacion: 0, color: 'arena' },
    { tipo: 'meson', nombre: 'Mesón', x: 510, y: 500, ancho: 70, alto: 260, rotacion: 0, color: 'salvia' },
    { tipo: 'horno', nombre: 'Horno eléctrico', x: 555, y: 520, ancho: 55, alto: 85, rotacion: 0, color: 'lino' },
    { tipo: 'cafetera', nombre: 'Cafetera espresso', x: 555, y: 620, ancho: 50, alto: 100, rotacion: 0, color: 'lino' },
    { tipo: 'estacion_cafe_turco', nombre: 'Estación café turco', x: 512, y: 640, ancho: 50, alto: 70, rotacion: 0, color: 'terracota_suave' },
    { tipo: 'lavafondo', nombre: 'Lavafondos', x: 520, y: 780, ancho: 60, alto: 50, rotacion: 0, color: 'teal_claro' },
    { tipo: 'samovar_te', nombre: 'Estación té / samovar', x: 512, y: 720, ancho: 55, alto: 55, rotacion: 0, color: 'arena' },

    // Trastienda y personal
    { tipo: 'refrigerador', nombre: 'Refrigerador', x: 320, y: 900, ancho: 90, alto: 100, rotacion: 0, color: 'salvia' },
    { tipo: 'estante_l', nombre: 'Estante tipo L', x: 430, y: 900, ancho: 150, alto: 60, rotacion: 0, color: 'lino' },
    { tipo: 'bano_personal', nombre: 'Baño personal', x: 450, y: 980, ancho: 150, alto: 100, rotacion: 0, color: 'crema' },
  ],
}

/**
 * Proyección de ampliación Oficinas 13 + 14 con patio/terraza
 * (propuesta-de-plano: 13,22 × 7,69 m).
 */
export const PLANTILLA_EXPANSION = {
  id: 'expansion_13_14',
  nombre: 'Proyección expansión (Of. 13 + 14 / Patio)',
  ancho_cm: 1322,
  alto_cm: 769,
  slots_mesas: [
    { pos_x: 40, pos_y: 80 }, { pos_x: 160, pos_y: 80 }, { pos_x: 280, pos_y: 80 },
    { pos_x: 40, pos_y: 250 }, { pos_x: 160, pos_y: 250 }, { pos_x: 280, pos_y: 250 },
    { pos_x: 40, pos_y: 420 }, { pos_x: 160, pos_y: 420 }, { pos_x: 280, pos_y: 420 },
    { pos_x: 700, pos_y: 120 }, { pos_x: 820, pos_y: 120 }, { pos_x: 940, pos_y: 120 },
    { pos_x: 700, pos_y: 300 }, { pos_x: 820, pos_y: 300 }, { pos_x: 940, pos_y: 300 },
  ],
  elementos: [
    { tipo: 'zona', nombre: 'Salón · Oficina 14', x: 10, y: 40, ancho: 400, alto: 500, color: 'crema', rotacion: 0 },
    // Rincón cultural arriba de la Of. 13; el salón de la 13 queda debajo, sin superponerse.
    { tipo: 'zona', nombre: 'Rincón cultural y espera', x: 420, y: 40, ancho: 200, alto: 200, color: 'terracota_suave', rotacion: 0 },
    { tipo: 'zona', nombre: 'Salón · Oficina 13', x: 420, y: 250, ancho: 380, alto: 290, color: 'teal_claro', rotacion: 0 },
    { tipo: 'zona', nombre: 'Barra Fadwa', x: 820, y: 40, ancho: 220, alto: 360, color: 'menta', rotacion: 0 },
    { tipo: 'zona', nombre: 'Barista y cocina', x: 1040, y: 40, ancho: 140, alto: 400, color: 'arena', rotacion: 0 },
    { tipo: 'zona', nombre: 'Patio / terraza', x: 10, y: 560, ancho: 900, alto: 190, color: 'salvia', rotacion: 0 },
    { tipo: 'zona', nombre: 'Trastienda y personal', x: 1040, y: 460, ancho: 260, alto: 280, color: 'lino', rotacion: 0 },

    { tipo: 'puerta_acceso', nombre: 'Acceso desde el interior', x: 60, y: 0, ancho: 140, alto: 20, rotacion: 0, color: 'lino' },
    { tipo: 'puerta_acceso', nombre: 'Acceso patio', x: 200, y: 540, ancho: 120, alto: 20, rotacion: 0, color: 'lino' },
    { tipo: 'ventanal', nombre: 'Ventanal atención', x: 0, y: 60, ancho: 18, alto: 400, rotacion: 0, color: 'teal_claro' },

    { tipo: 'alfombra_kilim', nombre: 'Alfombra kilim', x: 440, y: 60, ancho: 160, alto: 120, rotacion: 0, color: 'terracota_suave' },
    { tipo: 'mesa_baja_arabe', nombre: 'Mesa baja árabe', x: 480, y: 90, ancho: 80, alto: 80, rotacion: 0, color: 'arena' },
    { tipo: 'banca_kilim', nombre: 'Banca con cojines kilim', x: 440, y: 180, ancho: 160, alto: 55, rotacion: 0, color: 'terracota_suave' },
    { tipo: 'rincon_cultural', nombre: 'Rincón cultural / taller', x: 550, y: 60, ancho: 70, alto: 70, rotacion: 0, color: 'crema' },
    { tipo: 'olivo_terracota', nombre: 'Olivo en terracota', x: 30, y: 200, ancho: 45, alto: 45, rotacion: 0, color: 'menta' },

    { tipo: 'meson_l', nombre: 'Mesón tipo L', x: 830, y: 60, ancho: 106, alto: 280, rotacion: 0, color: 'menta' },
    { tipo: 'vitrina_dulces', nombre: 'Vitrina dulces árabes', x: 940, y: 70, ancho: 90, alto: 180, rotacion: 0, color: 'teal_claro' },
    { tipo: 'caja', nombre: 'Caja', x: 950, y: 260, ancho: 60, alto: 100, rotacion: 0, color: 'arena' },
    { tipo: 'vajillero_cultural', nombre: 'Vajillero cultural', x: 1120, y: 50, ancho: 45, alto: 140, rotacion: 0, color: 'arena' },
    { tipo: 'cafetera', nombre: 'Cafetera espresso', x: 1110, y: 210, ancho: 50, alto: 100, rotacion: 0, color: 'lino' },
    { tipo: 'estacion_cafe_turco', nombre: 'Estación café turco', x: 1050, y: 220, ancho: 55, alto: 70, rotacion: 0, color: 'terracota_suave' },
    { tipo: 'horno', nombre: 'Horno eléctrico', x: 1110, y: 330, ancho: 55, alto: 85, rotacion: 0, color: 'lino' },
    { tipo: 'meson', nombre: 'Mesón', x: 1050, y: 50, ancho: 70, alto: 150, rotacion: 0, color: 'salvia' },
    { tipo: 'lavafondo', nombre: 'Lavafondos', x: 1100, y: 420, ancho: 60, alto: 50, rotacion: 0, color: 'teal_claro' },
    { tipo: 'refrigerador', nombre: 'Refrigerador', x: 1050, y: 490, ancho: 90, alto: 100, rotacion: 0, color: 'salvia' },
    { tipo: 'estante_l', nombre: 'Estante tipo L', x: 1150, y: 490, ancho: 140, alto: 60, rotacion: 0, color: 'lino' },
    { tipo: 'bano_personal', nombre: 'Baño personal', x: 1140, y: 580, ancho: 150, alto: 100, rotacion: 0, color: 'crema' },

    // Patio: toldos y quitasoles
    { tipo: 'toldo', nombre: 'Toldo', x: 40, y: 580, ancho: 280, alto: 40, rotacion: 0, color: 'arena' },
    { tipo: 'toldo', nombre: 'Toldo', x: 360, y: 580, ancho: 280, alto: 40, rotacion: 0, color: 'arena' },
    { tipo: 'quitasol', nombre: 'Quitasol', x: 80, y: 640, ancho: 90, alto: 90, rotacion: 0, color: 'arena' },
    { tipo: 'quitasol', nombre: 'Quitasol', x: 220, y: 640, ancho: 90, alto: 90, rotacion: 0, color: 'arena' },
    { tipo: 'quitasol', nombre: 'Quitasol', x: 400, y: 640, ancho: 90, alto: 90, rotacion: 0, color: 'arena' },
    { tipo: 'quitasol', nombre: 'Quitasol', x: 540, y: 640, ancho: 90, alto: 90, rotacion: 0, color: 'arena' },
    { tipo: 'jardinera', nombre: 'Jardinera', x: 680, y: 650, ancho: 180, alto: 50, rotacion: 0, color: 'menta' },
    { tipo: 'olivo_terracota', nombre: 'Olivo en terracota', x: 650, y: 640, ancho: 45, alto: 45, rotacion: 0, color: 'menta' },
  ],
}

export const PLANTILLAS_PLANO = [PLANTILLA_OFICINA_14, PLANTILLA_EXPANSION]

/**
 * Ordena zonas, mobiliario cultural/operación y las mesas reales de la sucursal
 * en huecos válidos sin colisiones, conservando mesa_id y nombre.
 */
export function ordenarSalonFadwa(mesas, plantilla = PLANTILLA_OFICINA_14) {
  const elementos = plantilla.elementos.map((e) => ({ ...e }))
  const medidas = { ancho_cm: plantilla.ancho_cm, alto_cm: plantilla.alto_cm }
  const plano = medidas
  const slots = [...(plantilla.slots_mesas || [])]
  const ordenables = mesas
    .filter((m) => m.activa !== false && !m.fusionada_en)
    .sort(compararMesasNatural)

  const ubicadas = []
  const porId = new Map()
  for (const m of ordenables) {
    const ancho = m.ancho_cm || 80
    const alto = m.alto_cm || 80
    let pos = null
    while (slots.length) {
      const candidato = slots.shift()
      const probe = { ...m, activa: true, pos_x: candidato.pos_x, pos_y: candidato.pos_y, ancho_cm: ancho, alto_cm: alto, rotacion: m.rotacion || 0 }
      if (!mesasEnChoque([...ubicadas, probe], elementos).has(m.mesa_id)
        && candidato.pos_x + ancho <= plano.ancho_cm + 1
        && candidato.pos_y + alto <= plano.alto_cm + 1) {
        pos = candidato
        break
      }
    }
    if (!pos) pos = lugarLibre(ubicadas, elementos, plano, ancho, alto)
    const puesta = { ...m, activa: true, pos_x: pos.pos_x, pos_y: pos.pos_y }
    ubicadas.push(puesta)
    porId.set(m.mesa_id, puesta)
  }

  const nuevas = mesas.map((m) => (porId.has(m.mesa_id) ? porId.get(m.mesa_id) : m))
  return { medidas, elementos, mesas: nuevas }
}

export const NOMBRE_TIPO = Object.fromEntries([
  ...TIPOS_OBJETO,
  ['zona', 'Ambiente'], ['zona_espera', 'Área de espera'],
])

/** Texto para confirmar la eliminación de una o varias mesas. Es definitivo, por eso se dice claro qué pasa y qué no. */
export function textoConfirmarEliminar(mesas = []) {
  const nombres = mesas.map((m) => `«${m.nombre}»`)
  const quien = nombres.length === 1 ? nombres[0] : `${nombres.length} mesas (${nombres.slice(0, 5).join(', ')}${nombres.length > 5 ? '…' : ''})`
  return `¿Eliminar ${quien}? Es definitivo y no se puede deshacer. Si tiene una cuenta abierta o historial no se eliminará nada; en ese caso quítala del plano y déjala inactiva.`
}


/** Pone `nueva` en la lista de mesas: si ya estaba (una pendiente que «Agregar» sumó al plano) la reemplaza; si no, la agrega. Nunca duplica. */
export function conMesa(lista, nueva) {
  const base = lista || []
  return base.some((m) => m.mesa_id === nueva.mesa_id)
    ? base.map((m) => (m.mesa_id === nueva.mesa_id ? { ...m, ...nueva } : m))
    : [...base, nueva]
}

/** Texto de lo que hizo «Agregar»: sumó mesas que estaban pendientes o creó nuevas. */
export function textoAgregado(mesas, sufijo = '') {
  const lista = Array.isArray(mesas) ? mesas : [mesas]
  const nombres = (l) => l.map((m) => `«${m.nombre}»`).join(', ')
  const sumadas = lista.filter((m) => m.origen === 'pendiente')
  const nuevas = lista.filter((m) => m.origen !== 'pendiente')
  const partes = []
  if (sumadas.length) partes.push(`Sumé al salón ${nombres(sumadas)} (ya existía${sumadas.length > 1 ? 'n' : ''})`)
  if (nuevas.length) partes.push(`${sumadas.length ? 'y creé' : 'Creé'} ${nombres(nuevas)} (no quedaban pendientes)`)
  return `${partes.join(' ')}.${sufijo ? ' ' + sufijo : ''}`
}
