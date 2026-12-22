// Plano del salón: geometría y reglas puras (medidas en centímetros). El servicio valida igual; esto evita enviar mesas fuera del local y da la vista.

export const PASO_CM = 10

export const FORMAS = [['cuadrada', 'Cuadrada'], ['redonda', 'Redonda'], ['rectangular', 'Rectangular']]

/** Redondea a la grilla para que las mesas queden alineadas aunque se arrastren con el dedo. */
export function ajustar(valor, paso = PASO_CM) {
  return Math.round(valor / paso) * paso
}

/** Deja la mesa completa dentro del local. Si no cabe, queda pegada a la esquina superior izquierda. */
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

/** Alto reservado (cm) en la franja superior de una zona para su etiqueta: las mesas no pueden pisarla. */
export const ALTO_ETIQUETA_ZONA = 48

/** Ambientes/zonas: admiten mesas; solo su franja de etiqueta es «dura». */
export const TIPOS_ZONA = new Set(['zona_espera', 'zona'])

/** Puertas y zonas no bloquean el paso de mesas (salvo la etiqueta de zona). */
export function esZona(tipo) {
  return TIPOS_ZONA.has(tipo)
}

/** Colores suaves Fadwa (menta/aqua, crema, dorado, terracota) para distinguir ambientes. */
export const COLORES_AMBIENTE = [
  { id: 'menta', nombre: 'Menta', fill: 'rgba(72, 168, 160, 0.14)', stroke: '#3d9a92' },
  { id: 'salvia', nombre: 'Salvia', fill: 'rgba(48, 127, 128, 0.10)', stroke: '#307f80' },
  { id: 'arena', nombre: 'Arena', fill: 'rgba(182, 145, 67, 0.12)', stroke: '#b69143' },
  { id: 'crema', nombre: 'Crema', fill: 'rgba(248, 244, 235, 0.92)', stroke: '#cfc5b2' },
  { id: 'lino', nombre: 'Lino', fill: 'rgba(116, 101, 87, 0.08)', stroke: '#746557' },
  { id: 'teal_claro', nombre: 'Teal claro', fill: 'rgba(228, 238, 234, 0.95)', stroke: '#4a9a9b' },
  { id: 'terracota_suave', nombre: 'Terracota suave', fill: 'rgba(150, 62, 50, 0.07)', stroke: '#a67c6d' },
]

export function colorAmbiente(id) {
  return COLORES_AMBIENTE.find((c) => c.id === id) || COLORES_AMBIENTE[0]
}

/** Plantillas rápidas de ambiente (local real + ampliación futura patio/terraza). */
export const PLANTILLAS_ZONA = [
  { nombre: 'Entrada / Esquina', color: 'menta', ancho: 200, alto: 200 },
  { nombre: 'Área de espera', color: 'teal_claro', ancho: 294, alto: 279 },
  { nombre: 'Interior', color: 'crema', ancho: 300, alto: 400 },
  { nombre: 'Zona cultural / taller', color: 'terracota_suave', ancho: 220, alto: 280 },
  { nombre: 'Patio', color: 'salvia', ancho: 280, alto: 320 },
  { nombre: 'Terraza', color: 'arena', ancho: 260, alto: 280 },
]

/** Objetos del local (mobiliario real de Fadwa + piezas genéricas del plano). */
export const TIPOS_OBJETO = [
  ['meson', 'Mesón'], ['barra', 'Barra'], ['vitrina', 'Vitrina'], ['vitrina_curva', 'Vitrina curva'],
  ['caja', 'Caja'], ['cafetera', 'Cafetera espresso'], ['cafe_turco', 'Estación café turco'],
  ['vajillero', 'Vajillero'], ['refrigerador', 'Refrigerador'], ['lavafondo', 'Lavafondos'],
  ['horno', 'Horno'], ['estante', 'Estante'], ['atril', 'Atril'], ['bano', 'Baño'],
  ['puerta', 'Puerta'], ['planta', 'Planta'], ['jardinera', 'Jardinera'], ['toldo', 'Toldo'],
  ['pared', 'Pared'], ['otro', 'Otro'],
]

export const MEDIDA_OBJETO = {
  meson: [90, 220], barra: [80, 250], vitrina: [90, 180], vitrina_curva: [100, 160], caja: [60, 100],
  cafetera: [50, 100], cafe_turco: [70, 70], vajillero: [80, 160], refrigerador: [90, 100],
  lavafondo: [60, 50], horno: [55, 85], estante: [45, 140], atril: [50, 50], bano: [150, 100],
  puerta: [90, 20], planta: [40, 40], jardinera: [120, 50], toldo: [200, 40], pared: [20, 200], otro: [80, 80],
}

/** Rectángulo duro de la etiqueta de una zona (esquina superior, con margen). */
export function bandaEtiquetaZona(e) {
  return { x: e.x, y: e.y, ancho: e.ancho, alto: Math.min(ALTO_ETIQUETA_ZONA, e.alto), tipo: 'etiqueta_zona' }
}

/** Ids de mesas que se pisan entre sí, pisan mobiliario fijo o pisan la etiqueta de una zona (las zonas en sí sí admiten mesas). */
export function mesasEnChoque(mesas, elementos = []) {
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const duros = elementos.filter((e) => !esZona(e.tipo) && e.tipo !== 'puerta')
  const etiquetas = elementos.filter((e) => esZona(e.tipo)).map(bandaEtiquetaZona)
  const malas = new Set()
  puestas.forEach((m, i) => {
    puestas.slice(i + 1).forEach((o) => { if (chocan(m, o)) { malas.add(m.mesa_id); malas.add(o.mesa_id) } })
    duros.forEach((e) => { if (chocan(m, e)) malas.add(m.mesa_id) })
    etiquetas.forEach((e) => { if (chocan(m, e)) malas.add(m.mesa_id) })
  })
  return malas
}

/** Lugar libre para una zona u objeto nuevo (sin chocar con objetos duros; las zonas pueden superponerse levemente). */
export function lugarLibreElemento(elementos, plano, ancho, alto, { comoZona = false } = {}) {
  const probe = { x: 0, y: 0, ancho, alto, rotacion: 0, tipo: comoZona ? 'zona' : 'otro' }
  const otros = comoZona ? elementos.filter((e) => !esZona(e.tipo) && e.tipo !== 'puerta') : elementos.filter((e) => !esZona(e.tipo) && e.tipo !== 'puerta')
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

/** Nombres «Mesa 1…n» por orden de lectura (de arriba abajo y de izquierda a derecha, por filas de ~60 cm). Solo cambia el nombre. */
export function numerarMesas(mesas) {
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined && !(m.fusion_de && m.fusion_de.length))
  const orden = [...puestas].sort((a, b) => Math.round(a.pos_y / 60) - Math.round(b.pos_y / 60) || a.pos_x - b.pos_x || a.mesa_id.localeCompare(b.mesa_id))
  const nuevo = new Map(orden.map((m, i) => [m.mesa_id, `Mesa ${i + 1}`]))
  return mesas.map((m) => (nuevo.has(m.mesa_id) ? { ...m, nombre: nuevo.get(m.mesa_id) } : m))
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

export function estadoMesa(m) {
  if (m.activa === false) return 'guardada'
  return m.cuenta_id ? 'ocupada' : 'libre'
}

export function mensajeSalon(estado, datos) {
  if (estado === 403) return 'Tu rol puede ver el plano pero no cambiarlo.'
  if (estado === 409) return typeof datos?.detail === 'string' ? datos.detail : 'Hay una cuenta abierta en esa mesa.'
  if (estado === 422) {
    const d = datos?.detail
    if (typeof d === 'string') return d
    if (Array.isArray(d) && d.length) {
      const textos = d.map((e) => {
        if (typeof e === 'string') return e
        const loc = Array.isArray(e.loc) ? e.loc.join('.') : ''
        return [e.type, e.msg, e.message, loc].filter(Boolean).join(' ')
      }).filter(Boolean)
      const junto = textos.join(' ')
      if (/color|tipo|literal_error|enum|input should be/i.test(junto)) {
        return 'Hay un ambiente u objeto con un tipo o color que esta versión no reconoce. Recarga la página e inténtalo de nuevo.'
      }
      const humano = d.map((e) => (typeof e === 'string' ? e : (e.msg || e.message || ''))).filter(Boolean)
      if (humano.length) return humano[0]
    }
    return 'Revisa los datos del plano o de las mesas.'
  }
  if (estado === 404) return 'Ese dato ya no existe. Recarga el plano.'
  return 'No se pudo guardar. Intenta de nuevo.'
}

/** Tras cambiar el mobiliario, recoloca solo las mesas que quedan en choque. */
export function reubicarMesasEnChoque(mesas, elementos, plano) {
  let actual = mesas.map((m) => ({ ...m }))
  for (let n = 0; n < 40; n++) {
    const malas = mesasEnChoque(actual, elementos)
    if (!malas.size) break
    const id = [...malas][0]
    const m = actual.find((x) => x.mesa_id === id)
    if (!m || m.pos_x === null || m.pos_x === undefined) break
    const otras = actual.filter((x) => x.mesa_id !== id)
    const p = lugarLibre(otras, elementos, plano, m.ancho_cm || 80, m.alto_cm || 80)
    actual = actual.map((x) => (x.mesa_id === id ? { ...x, pos_x: p.pos_x, pos_y: p.pos_y } : x))
  }
  return actual
}

// Plantilla base Oficina N°14 (Edificio Los Roques, esquina Arturo Prat con Caupolicán).
// Cotas del plano 1:50 + local real: mesón menta con espresso/caja/café turco en columna,
// vitrina curva al costado (sin pisar el mesón), vajillero atrás, cultural en franja de ventanal.
export const PLANTILLA_OFICINA_14 = {
  ancho_cm: 450,
  alto_cm: 980,
  elementos: [
    // Ambientes con orígenes distintos para que cada etiqueta se lea.
    { tipo: 'zona', nombre: 'Entrada / Esquina', x: 10, y: 0, ancho: 200, alto: 150, color: 'menta', rotacion: 0 },
    { tipo: 'zona_espera', nombre: 'Área de espera', x: 220, y: 20, ancho: 220, alto: 260, color: 'teal_claro', rotacion: 0 },
    { tipo: 'zona', nombre: 'Zona cultural / taller', x: 10, y: 160, ancho: 90, alto: 400, color: 'terracota_suave', rotacion: 0 },
    { tipo: 'zona', nombre: 'Interior', x: 110, y: 160, ancho: 200, alto: 420, color: 'crema', rotacion: 0 },
    { tipo: 'zona', nombre: 'Zona frío', x: 100, y: 400, ancho: 170, alto: 360, color: 'salvia', rotacion: 0 },
    { tipo: 'zona', nombre: 'Zona caliente', x: 340, y: 280, ancho: 100, alto: 500, color: 'arena', rotacion: 0 },
    // Accesos
    { tipo: 'puerta', nombre: 'Acceso esquina', x: 40, y: 0, ancho: 140, alto: 20, rotacion: 0 },
    { tipo: 'puerta', nombre: 'Acceso estacionamiento', x: 10, y: 900, ancho: 20, alto: 70, rotacion: 0 },
    // Mesón menta + estaciones en columna (dentro del mesón, sin solaparse entre sí)
    { tipo: 'meson', nombre: 'Mesón', x: 220, y: 390, ancho: 100, alto: 290, rotacion: 0 },
    { tipo: 'cafetera', nombre: 'Espresso', x: 230, y: 405, ancho: 80, alto: 70, rotacion: 0 },
    { tipo: 'caja', nombre: 'Caja', x: 230, y: 490, ancho: 80, alto: 70, rotacion: 0 },
    { tipo: 'cafe_turco', nombre: 'Café turco', x: 230, y: 575, ancho: 80, alto: 70, rotacion: 0 },
    // Vitrina curva al costado del mesón (sin pisarlo); vajillero entre mesón y línea caliente
    { tipo: 'vitrina_curva', nombre: 'Vitrina curva', x: 110, y: 410, ancho: 100, alto: 150, rotacion: 0 },
    { tipo: 'vajillero', nombre: 'Vajillero', x: 325, y: 400, ancho: 45, alto: 150, rotacion: 0 },
    { tipo: 'vitrina', nombre: 'Vitrina', x: 110, y: 580, ancho: 90, alto: 110, rotacion: 0 },
    // Línea caliente / muro derecho
    { tipo: 'estante', nombre: 'Estante', x: 395, y: 50, ancho: 45, alto: 140, rotacion: 0 },
    { tipo: 'horno', nombre: 'Horno eléctrico', x: 385, y: 210, ancho: 55, alto: 85, rotacion: 0 },
    { tipo: 'meson', nombre: 'Mesón de trabajo', x: 375, y: 420, ancho: 65, alto: 200, rotacion: 0 },
    { tipo: 'lavafondo', nombre: 'Lavafondos', x: 380, y: 640, ancho: 60, alto: 50, rotacion: 0 },
    { tipo: 'refrigerador', nombre: 'Refrigerador', x: 110, y: 720, ancho: 90, alto: 100, rotacion: 0 },
    // Cultural: atriles en la franja del ventanal (fuera del Interior de mesas)
    { tipo: 'atril', nombre: 'Atril', x: 25, y: 220, ancho: 50, alto: 50, rotacion: 0 },
    { tipo: 'atril', nombre: 'Atril', x: 25, y: 300, ancho: 50, alto: 50, rotacion: 0 },
    { tipo: 'planta', nombre: 'Planta', x: 30, y: 380, ancho: 40, alto: 40, rotacion: 0 },
    // Fondo
    { tipo: 'estante', nombre: 'Estante tipo L', x: 250, y: 860, ancho: 120, alto: 50, rotacion: 0 },
    { tipo: 'bano', nombre: 'Baño del personal', x: 290, y: 870, ancho: 150, alto: 100, rotacion: 0 },
  ],
}

export const NOMBRE_TIPO = Object.fromEntries([
  ...TIPOS_OBJETO,
  ['zona', 'Ambiente'], ['zona_espera', 'Área de espera'],
])
