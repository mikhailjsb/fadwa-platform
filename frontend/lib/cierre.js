// Cierre de caja estructurado: lo que se escribe en pantalla -> lo que recibe el servicio, y el texto del documento impreso.
// El servicio calcula y valida; aquí solo se prepara y se muestra (specs/cierre-caja-getnet-fundacion-propinas.md).

export const NIVEL = { ok: 'Correcto', aviso: 'Revisar', error: 'No cuadra' }

/** «12.345», «12345» o «$ 12.345» -> 12345; vacío -> null; cualquier otra cosa -> NaN. Solo pesos enteros. */
export function textoAMonto(texto) {
  const limpio = String(texto ?? '').replace(/[\s$.]/g, '')
  if (limpio === '') return null
  return /^\d{1,10}$/.test(limpio) ? Number(limpio) : NaN
}

export function textoACantidad(texto) {
  const limpio = String(texto ?? '').trim()
  if (limpio === '') return null
  return /^\d{1,7}$/.test(limpio) ? Number(limpio) : NaN
}

/** Valores del formulario a partir de lo ya anotado: {concepto_id: {monto, cantidad}} como texto. */
export function formularioDesdeEstado(estado) {
  const valores = {}
  for (const c of estado.conceptos || []) {
    const p = (estado.partidas || {})[c.concepto_id]
    valores[c.concepto_id] = { monto: p ? String(p.monto_clp) : '', cantidad: p && p.cantidad !== null && p.cantidad !== undefined ? String(p.cantidad) : '' }
  }
  return valores
}

/**
 * Qué enviar: solo lo que cambió respecto de lo anotado. Devuelve {partidas, corrige, problemas}.
 * `corrige` es verdadero si algún monto ya estaba anotado (entonces el servicio exige el motivo).
 */
export function partidasCambiadas(valores, estado) {
  const partidas = []
  const problemas = []
  let corrige = false
  for (const c of estado.conceptos || []) {
    const v = valores[c.concepto_id]
    if (!v) continue
    const monto = textoAMonto(v.monto)
    const cantidad = c.con_cantidad ? textoACantidad(v.cantidad) : null
    if (Number.isNaN(monto)) { problemas.push(`«${c.nombre}»: el monto va en pesos, solo números.`); continue }
    if (Number.isNaN(cantidad)) { problemas.push(`«${c.nombre}»: la cantidad de operaciones va solo con números.`); continue }
    const previo = (estado.partidas || {})[c.concepto_id]
    if (monto === null && cantidad === null) {
      if (previo) problemas.push(`«${c.nombre}» ya estaba anotado: no se puede dejar vacío (si no hubo, escribe 0).`)
      continue
    }
    const montoFinal = monto === null ? 0 : monto
    if (previo && previo.monto_clp === montoFinal && (previo.cantidad ?? null) === cantidad) continue
    if (previo) corrige = true
    partidas.push({ concepto_id: c.concepto_id, monto_clp: montoFinal, ...(c.con_cantidad && cantidad !== null ? { cantidad } : {}) })
  }
  return { partidas, corrige, problemas }
}

/** Pone en el formulario lo que leyó el voucher (sin guardar nada): devuelve los valores y cuáles ítems vinieron de la lectura. */
export function aplicarSugerencias(valores, partidas) {
  const nuevos = { ...valores }
  const ids = []
  for (const p of partidas || []) {
    const previo = valores[p.concepto_id] || { monto: '', cantidad: '' }
    nuevos[p.concepto_id] = { monto: String(p.monto_clp), cantidad: p.cantidad !== undefined && p.cantidad !== null ? String(p.cantidad) : previo.cantidad }
    ids.push(p.concepto_id)
  }
  return { valores: nuevos, ids }
}

/** Papel -> tamaño de página y ancho del contenido al imprimir. */
export function medidasPapel(papel) {
  if (papel === 'termico58') return { pagina: '58mm auto', margen: '0', ancho: '48mm', letra: '9pt' }
  if (papel === 'a4') return { pagina: 'A4', margen: '12mm', ancho: '186mm', letra: '11pt' }
  return { pagina: '80mm auto', margen: '0', ancho: '72mm', letra: '10pt' }
}

/**
 * Líneas del documento impreso, según la plantilla (qué secciones lleva y cómo se llama cada campo).
 * Cada línea: {t: 'titulo'|'fila'|'texto'|'sep'|'firma', a, b}.
 */
export function lineasCierre(estado, plantilla, pesosFn) {
  const p = pesosFn
  const sec = (plantilla && plantilla.secciones) || {}
  const et = (clave, defecto) => ((plantilla && plantilla.etiquetas) || {})[clave] || defecto
  const L = []
  const titulo = (t) => L.push({ t: 'titulo', a: t })
  const fila = (a, b) => L.push({ t: 'fila', a, b })
  const dato = (a, v) => { if (v !== null && v !== undefined) fila(a, p(v)) }
  for (const x of (plantilla && plantilla.encabezado) || []) L.push({ t: 'texto', a: x, centro: true })
  L.push({ t: 'texto', a: et('titulo', 'CIERRE DE CAJA'), centro: true, fuerte: true })
  fila(et('fecha', 'Fecha del turno'), estado.turno.fecha_negocio)
  fila(et('abierto_por', 'Abierto por'), estado.turno.abierto_por)
  const e = estado.efectivo
  if (sec.efectivo !== false) {
    L.push({ t: 'sep' }); titulo(et('efectivo', 'EFECTIVO'))
    dato(et('efectivo.fondo', 'Fondo con que se abrió'), e.fondo_inicial_clp)
    dato(et('efectivo.ventas', 'Ventas en efectivo'), e.ventas_efectivo_clp)
    dato(et('efectivo.esperado', 'Efectivo esperado'), e.esperado_clp)
    dato(et('efectivo.contado', 'Efectivo contado'), e.contado_clp)
    dato(et('efectivo.diferencia', 'Diferencia'), e.diferencia_clp)
    dato(et('efectivo.retiro', 'Retiro / depósito'), e.retiro_al_cierre_clp)
    dato(et('efectivo.queda', 'Queda para mañana'), e.queda_para_manana_clp)
  }
  if (sec.tarjeta !== false) {
    L.push({ t: 'sep' }); titulo(et('tarjeta', 'TARJETA (GETNET)'))
    dato(et('tarjeta.sistema', 'Según el sistema'), estado.tarjeta.sistema_clp)
    for (const c of estado.tarjeta.voucher.componentes) if (c.monto_clp !== null) fila(et(`tarjeta.${c.concepto_id}`, c.nombre) + (c.cantidad ? ` (${c.cantidad})` : ''), p(c.monto_clp))
    dato(et('tarjeta.total', 'Total del voucher'), estado.tarjeta.voucher.total_declarado_clp)
    dato(et('tarjeta.anulaciones', 'Anulaciones'), estado.tarjeta.voucher.anulaciones_clp)
  }
  if (sec.transferencia !== false) {
    L.push({ t: 'sep' }); titulo(et('transferencia', 'TRANSFERENCIAS'))
    dato(et('transferencia.sistema', 'Según el sistema'), estado.transferencia.sistema_clp)
    dato(et('transferencia.declarado', 'Verificadas'), estado.transferencia.declarado_clp)
  }
  if (sec.terceros !== false && estado.terceros.some((x) => x.monto_clp !== null)) {
    L.push({ t: 'sep' }); titulo(et('terceros', 'DE TERCEROS (NO ES VENTA DE FADWA)'))
    for (const x of estado.terceros) dato(x.nombre, x.monto_clp)
  }
  if (sec.propinas !== false) {
    L.push({ t: 'sep' }); titulo(et('propinas', 'PROPINAS'))
    dato(et('propinas.tarjeta', 'Con tarjeta'), estado.propinas.tarjeta_clp)
    dato(et('propinas.efectivo', 'En efectivo'), estado.propinas.efectivo_clp)
    fila(et('propinas.total', 'Total'), p(estado.propinas.total_clp))
  }
  L.push({ t: 'sep' }); titulo(et('resumen', 'RESUMEN'))
  fila(et('resumen.venta', 'Venta según caja'), p(estado.planilla.venta_segun_caja_clp))
  if (sec.personas !== false && estado.personas.length) L.push({ t: 'texto', a: `${et('personas', 'Turno')}: ${estado.personas.map((x) => x.nombre).join(', ')}` })
  if (sec.validaciones !== false) {
    const avisos = estado.validaciones.filter((v) => v.nivel !== 'ok')
    if (avisos.length) { L.push({ t: 'sep' }); titulo(et('validaciones', 'A REVISAR')); for (const v of avisos) L.push({ t: 'texto', a: `• ${v.texto}` }) }
  }
  if (sec.firmas !== false) { L.push({ t: 'sep' }); L.push({ t: 'firma', a: et('firma.cajera', 'Cajera') }); L.push({ t: 'firma', a: et('firma.supervisor', 'Supervisor') }) }
  for (const x of (plantilla && plantilla.pie) || []) L.push({ t: 'texto', a: x, centro: true })
  return L
}
