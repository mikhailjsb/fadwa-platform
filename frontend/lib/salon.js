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

/** Ids de mesas que se pisan entre sí o pisan mobiliario fijo (no la zona de espera, que es un área). */
export function mesasEnChoque(mesas, elementos = []) {
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const duros = elementos.filter((e) => e.tipo !== 'zona_espera' && e.tipo !== 'puerta')
  const malas = new Set()
  puestas.forEach((m, i) => {
    puestas.slice(i + 1).forEach((o) => { if (chocan(m, o)) { malas.add(m.mesa_id); malas.add(o.mesa_id) } })
    duros.forEach((e) => { if (chocan(m, e)) malas.add(m.mesa_id) })
  })
  return malas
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

export function estadoMesa(m) {
  if (m.activa === false) return 'guardada'
  return m.cuenta_id ? 'ocupada' : 'libre'
}

export function mensajeSalon(estado, datos) {
  if (estado === 403) return 'Tu rol puede ver el plano pero no cambiarlo.'
  if (estado === 409) return typeof datos?.detail === 'string' ? datos.detail : 'Hay una cuenta abierta en esa mesa.'
  if (estado === 422) return typeof datos?.detail === 'string' ? datos.detail : 'Revisa los datos: alguna mesa queda fuera del local.'
  if (estado === 404) return 'Ese dato ya no existe. Recarga el plano.'
  return 'No se pudo guardar. Intenta de nuevo.'
}

// Mobiliario fijo de la Oficina N°14 (Edificio Los Roques) según los planos de la cafetería. Las MEDIDAS de cada equipo son las rotuladas en el plano;
// las POSICIONES son aproximadas (el plano no está a una escala digitalizada) y se corrigen arrastrando en «Editar plano».
export const PLANTILLA_OFICINA_14 = {
  ancho_cm: 450,
  alto_cm: 900,
  elementos: [
    { tipo: 'zona_espera', nombre: 'Área de espera', x: 150, y: 90, ancho: 294, alto: 279 },
    { tipo: 'estante', nombre: 'Estante', x: 395, y: 390, ancho: 45, alto: 140 },
    { tipo: 'horno', nombre: 'Horno eléctrico', x: 330, y: 470, ancho: 55, alto: 85 },
    { tipo: 'cafetera', nombre: 'Cafetera', x: 330, y: 565, ancho: 50, alto: 100 },
    { tipo: 'meson', nombre: 'Mesón', x: 330, y: 480, ancho: 70, alto: 260 },
    { tipo: 'lavafondo', nombre: 'Lavafondos', x: 340, y: 750, ancho: 60, alto: 50 },
    { tipo: 'vitrina', nombre: 'Vitrina', x: 120, y: 470, ancho: 90, alto: 180 },
    { tipo: 'caja', nombre: 'Caja', x: 120, y: 660, ancho: 60, alto: 100 },
    { tipo: 'refrigerador', nombre: 'Refrigerador', x: 20, y: 700, ancho: 90, alto: 100 },
    { tipo: 'bano', nombre: 'Baño del personal', x: 230, y: 790, ancho: 150, alto: 100 },
  ],
}

export const NOMBRE_TIPO = { meson: 'Mesón', vitrina: 'Vitrina', caja: 'Caja', refrigerador: 'Refrigerador', lavafondo: 'Lavafondos', horno: 'Horno', cafetera: 'Cafetera', estante: 'Estante', bano: 'Baño', zona_espera: 'Espera', puerta: 'Puerta', otro: 'Otro' }
