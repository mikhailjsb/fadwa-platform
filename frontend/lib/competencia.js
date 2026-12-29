// Textos y reglas de las vistas de competencia (estado de fuentes, comparativa, alertas, informe, descubrimiento).
import { pesos, fechaChile, fechaHoraChile } from './formato.js'

/** «+5,2 %» / «−16,7 %» / «sin cambios» / «—» (sin dato anterior). Nunca inventa una variación. */
export function textoVariacion(pct) {
  if (pct === null || pct === undefined || Number.isNaN(Number(pct))) return '—'
  const n = Number(pct)
  if (n === 0) return 'sin cambios'
  return `${n > 0 ? '+' : '−'}${Math.abs(n).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`
}

/** Frase de la comparación con la carta propia: «cobra 6,2 % menos que Fadwa». */
export function textoVsFadwa(pct) {
  if (pct === null || pct === undefined) return 'sin producto equivalente en la carta'
  const n = Number(pct)
  if (n === 0) return 'mismo precio que Fadwa'
  return `cobra ${Math.abs(n).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} % ${n > 0 ? 'más' : 'menos'} que Fadwa`
}

export function textoAlertaPrecio(a) {
  if (a.tipo === 'nueva_promocion') return `${a.competidor}: nueva promoción de ${a.producto} a ${pesos(a.valor_nuevo_clp)}${a.vigencia ? ` (${a.vigencia})` : ''}`
  return `${a.competidor}: ${a.producto}${a.variante ? ` ${a.variante}` : ''} pasó de ${pesos(a.valor_anterior_clp)} a ${pesos(a.valor_nuevo_clp)} (${textoVariacion(a.variacion_pct)})`
}

/** Resumen del descubrimiento en palabras, incluido cuando el servicio abierto pidió esperar. */
export function resumenDescubrimiento(r) {
  if (!r) return ''
  if (r.estado === 'diferida') return 'El servicio de mapas está ocupado. Intenta de nuevo en unos minutos.'
  return `Encontré ${r.encontrados} negocios: ${r.competidores_nuevos} nuevos, ${r.duplicados} ya registrados y ${r.fuentes_pendientes} fuentes pendientes de aprobación.`
}

export function nivelMasAlto(alertas = []) {
  if (alertas.some((a) => a.nivel === 'bloqueo')) return 'bloqueo'
  return alertas.length ? 'atencion' : 'ok'
}

export const ETIQUETA_NIVEL = { ok: 'Al día', atencion: 'Atención', bloqueo: 'Bloqueada' }
export const ETIQUETA_METODO = { api_oficial: 'API oficial', manual: 'Carga manual', web_publica: 'Web pública', osintgram_experimental: 'Redes (experimental)' }
export const ETIQUETA_ESTADO_FUENTE = { pendiente: 'Pendiente', aprobada: 'Aprobada', suspendida: 'Suspendida', revocada: 'Revocada' }
export const ETIQUETA_ESTADO_CORRIDA = { en_curso: 'En curso', ok: 'Correcta', parcial: 'Parcial', fallida: 'Fallida' }
export const ETIQUETA_ESTADO_EMPAREJE = { sugerido: 'Sugerido', confirmado: 'Confirmado', rechazado: 'Rechazado' }
export const ETIQUETA_SEVERIDAD = { info: 'Informativa', atencion: 'Atención', oportunidad: 'Oportunidad', riesgo: 'Riesgo' }
export const ETIQUETA_TIPO_PRECIO = { regular: 'Precio regular', promocional: 'Promoción', combo: 'Combo' }

export function textoDisparadaPor(quien) {
  if (!quien) return '—'
  if (quien === 'sistema:vigilancia-mercado') return 'Automática'
  return 'Manual'
}

export function textoEstadoCorrida(estado) {
  return ETIQUETA_ESTADO_CORRIDA[estado] || estado || '—'
}

export function textoEstadoFuente(estado) {
  return ETIQUETA_ESTADO_FUENTE[estado] || estado || '—'
}

export function textoEstadoEmpareje(estado) {
  return ETIQUETA_ESTADO_EMPAREJE[estado] || estado || '—'
}

export function textoSeveridad(sev) {
  return ETIQUETA_SEVERIDAD[sev] || sev || '—'
}

export function textoTipoPrecio(tipo) {
  return ETIQUETA_TIPO_PRECIO[tipo] || tipo || '—'
}

export function textoMetodo(metodo) {
  return ETIQUETA_METODO[metodo] || metodo || '—'
}

/** Clave de idempotencia para el alta de una fuente web pública. */
export function claveAltaFuenteWeb() {
  return `web-${crypto.randomUUID()}`
}

/** Fadwa vs mediana de mercado: «+6,2 %» = Fadwa más cara. */
export function textoParidad(pct) {
  if (pct === null || pct === undefined || Number.isNaN(Number(pct))) return '—'
  const n = Number(pct)
  if (n === 0) return 'alineada'
  return `${n > 0 ? '+' : '−'}${Math.abs(n).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`
}

export function textoPosicionRadar(pos) {
  if (pos === 'sobre_mercado') return 'sobre el mercado'
  if (pos === 'bajo_mercado') return 'bajo el mercado'
  if (pos === 'alineado') return 'alineada'
  return pos || '—'
}

export function textoTramo(t) {
  return `${t.dia} ${t.hora} · ${t.publicaciones} ${t.publicaciones === 1 ? 'publicación' : 'publicaciones'} (${String(t.porcentaje).replace('.', ',')} %)`
}

export function textoHashtag(h) {
  const v = h.variacion_pct == null ? 'nuevo' : `${h.variacion_pct > 0 ? '+' : ''}${String(h.variacion_pct).replace('.', ',')} %`
  return `${h.hashtag} · ${h.conteo} ${h.conteo === 1 ? 'vez' : 'veces'} · ${v}`
}

export function resumenVigilancia(r) {
  if (!r) return ''
  const desc = (r.descubrimiento || []).reduce((n, d) => n + (d.competidores_nuevos || 0), 0)
  const partes = [`${r.fuentes_sincronizadas} ${r.fuentes_sincronizadas === 1 ? 'fuente revisada' : 'fuentes revisadas'}`]
  if (desc) partes.push(`${desc} ${desc === 1 ? 'competidor nuevo' : 'competidores nuevos'}`)
  if (r.fuentes_pendientes_de_aprobacion) partes.push(`${r.fuentes_pendientes_de_aprobacion} por aprobar`)
  const errores = (r.errores || []).length
  return partes.join(' · ') + (errores ? `. ${errores} ${errores === 1 ? 'aviso' : 'avisos'} (una fuente no respondió)` : '.')
}

export function resumenAprobacion(r) {
  if (!r) return ''
  const mal = (r.rechazadas || []).length
  return `${r.aprobadas} ${r.aprobadas === 1 ? 'fuente aprobada' : 'fuentes aprobadas'}` + (mal ? `, ${mal} no se pudo aprobar` : '') + '.'
}

export function fuentesPorAprobar(fuentes = []) {
  return fuentes.filter((f) => f.estado === 'pendiente' && f.registrado_por === 'sistema:vigilancia-mercado')
}

// Líneas de estado de la vigilancia para la tarjeta de /gestion (ver #259).
export function lineasEstadoVigilancia(e) {
  if (!e) return []
  if (!e.habilitada) return ['La vigilancia automática está apagada en este ambiente.']
  const r = e.recolecciones_24h || {}
  const f = e.fuentes || {}
  const l = [
    `Revisa a las ${(e.horarios || []).join(' y ')} (hora de Chile)${e.proxima_franja ? `; próxima: ${fechaHoraChile(e.proxima_franja)}` : ''}.`,
    e.ultima_recoleccion ? `Última lectura de una fuente: ${fechaHoraChile(e.ultima_recoleccion)}.` : 'Aún no ha leído ninguna fuente.',
    `Fuentes: ${f.aprobadas || 0} aprobadas, ${f.pendientes || 0} por aprobar${f.suspendidas ? `, ${f.suspendidas} suspendidas` : ''}.`,
    `Últimas 24 h: ${r.ejecutada || 0} lecturas correctas${r.diferida ? `, ${r.diferida} diferidas` : ''}${r.fallida ? `, ${r.fallida} fallidas` : ''}${r.suspendida ? `, ${r.suspendida} suspendidas` : ''}.`,
  ]
  if (e.senales && e.senales.total) l.push(`Precios guardados: ${e.senales.total}${e.senales.en_revision ? ` (${e.senales.en_revision} esperan revisión)` : ''}.`)
  if (e.ultimo_error) l.push(`Último aviso (${fechaHoraChile(e.ultimo_error.en)}): ${e.ultimo_error.detalle}`)
  return l
}

export function lineasEstadoBarrido(b) {
  if (!b) return []
  if (!b.habilitado) return ['El barrido diario de vencimientos está apagado en este ambiente.']
  const l = [`Corre cada día a las ${b.hora} (hora de Chile); próxima: ${fechaHoraChile(b.proxima)}.`]
  l.push(b.ultimo_vencimiento ? `Último vencimiento descontado: ${fechaHoraChile(b.ultimo_vencimiento)}; en 24 h: ${b.puntos_vencidos_24h} puntos.` : 'Aún no ha vencido ningún punto.')
  if (b.puntos_vencidos_sin_descontar > 0) l.push(`${b.puntos_vencidos_sin_descontar} puntos vencidos esperan el próximo barrido (las pantallas ya no los cuentan).`)
  return l
}

export const ETIQUETA_SOLIDEZ = { solida: 'Sólida', baja: 'Baja (2 competidores)', insuficiente: 'Insuficiente (1 competidor)' }
export const ETIQUETA_NOTA = { A: 'A · confiable', B: 'B · aceptable', C: 'C · pocos datos', sin_datos: 'Sin datos', sin_aprobar: 'Sin aprobar' }
export const ETIQUETA_MOTIVO = {
  sin_sitio_web: 'sin sitio web propio',
  solo_red_social_o_delivery: 'solo red social o delivery (sus términos no permiten leerlos)',
  fuente_pendiente_de_aprobacion: 'fuente por aprobar',
  fuente_sin_precios_legibles: 'carta no legible (imagen o JavaScript)',
  fuente_suspendida_o_revocada: 'fuente suspendida o revocada',
}

// «Capuccino grande»: Fadwa $4.500 · 20 % sobre la mediana ($3.750).
export function textoPosicion(f) {
  if (!f || f.fadwa_precio_clp == null) return 'Fadwa no tiene este producto equivalente en su carta'
  const d = f.diferencia_vs_mediana_pct
  const abs = String(Math.abs(d)).replace('.', ',')
  if (f.posicion === 'en_rango') return `En rango (${d > 0 ? '+' : ''}${String(d).replace('.', ',')} % de la mediana)`
  return `${abs} % ${f.posicion === 'sobre' ? 'sobre' : 'bajo'} la mediana`
}

export function textoCobertura(c) {
  if (!c || !c.competidores_conocidos) return 'Aún no hay competidores registrados.'
  const motivos = Object.entries(c.sin_precios_por_motivo || {}).filter(([, n]) => n > 0).map(([k, n]) => `${n} ${ETIQUETA_MOTIVO[k] || k}`)
  return `Se ven los precios de ${c.con_precios} de ${c.competidores_conocidos} negocios conocidos (${String(c.cobertura_pct).replace('.', ',')} %).` + (motivos.length ? ` Los demás: ${motivos.join('; ')}.` : '')
}

export function textoConclusion(filas = []) {
  const solidas = filas.filter((f) => f.comparable && f.solidez === 'solida').length
  const bajas = filas.filter((f) => f.comparable && f.solidez === 'baja').length
  if (solidas) return `${solidas} ${solidas === 1 ? 'producto tiene' : 'productos tienen'} evidencia sólida (3 o más competidores).`
  if (bajas) return `Aún no hay evidencia sólida: ${bajas} ${bajas === 1 ? 'producto llega' : 'productos llegan'} a 2 competidores y se necesitan 3 o más para afirmar una posición.`
  return 'Aún no hay productos comparables con 2 o más competidores: los hallazgos serían hipótesis.'
}

// Vista previa de una fuente (#258): qué leería el colector, para decidir antes de aprobar. Nunca guarda nada.
export function lineasVistaPrevia(p) {
  if (!p) return []
  if (!p.leida) return [`No se pudo leer: ${p.motivo}.`]
  const l = [p.mensaje]
  if (p.nombre_comercial) l.unshift(`Negocio: ${p.nombre_comercial}.`)
  l.push(`${p.lineas_con_precio} líneas con precio; ${p.de_cafeteria} de cafetería; ${p.comparables} con tamaño (comparables).`)
  return l
}

export function textoEjemploPrecio(e) {
  return `${e.producto}${e.variante ? ` ${e.variante}` : ''}${e.tipo_precio && e.tipo_precio !== 'regular' ? ` (${e.tipo_precio})` : ''} · $${Number(e.precio_clp).toLocaleString('es-CL')}`
}

// Ficha de contacto comercial del competidor. Solo datos del negocio; lo personal no se guarda.
export function lineasContacto(c) {
  if (!c) return []
  const l = []
  if (c.direccion) l.push(`Dirección: ${c.direccion}`)
  if (c.horarios) l.push(`Horario: ${c.horarios}`)
  if (c.telefono) l.push(`Teléfono: ${c.telefono}`)
  if (c.email_comercial) l.push(`Correo comercial: ${c.email_comercial}`)
  if (c.sitio_web) l.push(`Sitio: ${c.sitio_web}`)
  if (c.descartados_por_parecer_personales) l.push(`${c.descartados_por_parecer_personales} ${c.descartados_por_parecer_personales === 1 ? 'dato se descartó' : 'datos se descartaron'} por parecer personal${c.descartados_por_parecer_personales === 1 ? '' : 'es'} (revisar si corresponde).`)
  return l
}

export const ETIQUETA_TIPO_DECISION = {
  ajuste_precio: 'Ajuste de precio',
  combo_hora_valle: 'Combo en hora valle',
  reactivacion_club: 'Reactivación Club Fadwa',
  ingenieria_menu: 'Ingeniería de menú',
  contraoferta_promo: 'Contraoferta a promoción',
}

export const ETIQUETA_ESTADO_DECISION = {
  propuesta: 'Propuesta',
  aprobada: 'Aprobada',
  en_ejecucion: 'En ejecución',
  medida: 'Medida',
  descartada: 'Descartada',
}

export function textoTipoDecision(tipo) {
  return ETIQUETA_TIPO_DECISION[tipo] || tipo || '—'
}

export function textoEstadoDecision(estado) {
  return ETIQUETA_ESTADO_DECISION[estado] || estado || '—'
}

/** Margen neto mensual estimado (sin IVA, escenario conservador) o aviso honesto si faltan ventas POS. */
export function textoImpactoDecision(d) {
  if (!d) return '—'
  if (d.impacto_mensual_estimado_clp == null && d.base_calculo === 'pos_real' && !d.requiere_datos_pos) {
    return 'Sin un monto único estimable: el resumen explica de qué depende'
  }
  if (d.impacto_mensual_estimado_clp == null || d.base_calculo === 'estimado_sin_pos' || d.requiere_datos_pos) {
    return 'Sin ventas POS aún para estimar monto'
  }
  return `${pesos(d.impacto_mensual_estimado_clp)} / mes de margen neto`
}

export function textoCoberturaPanel(c) {
  if (!c || !c.total_competidores_activos) return 'Aún no hay panel de Chillán cargado.'
  return `${c.competidores_con_precios_vigentes} de ${c.total_competidores_activos} con precios capturados (${String(c.cobertura_pct).replace('.', ',')} %).`
}

export function resumenSiembraPanel(r) {
  if (!r) return ''
  return `Panel Chillán: ${r.creados} nuevas, ${r.ya_existian} ya estaban (${r.total_panel} en total).`
}

export function resumenCaptura(r) {
  if (!r) return ''
  if (r.guardado === false) {
    return `Vista previa: ${r.items_con_precio || 0} con precio de ${r.items_extraidos || 0} leídos. Confirma para guardar.`
  }
  return `Captura: ${r.precios_guardados || 0} precios guardados` + (r.items_con_precio != null ? ` de ${r.items_con_precio} con precio.` : '.')
}

export function evidenciaDecisionLineas(d) {
  if (!d || !d.evidencia) return []
  const e = d.evidencia
  const l = []
  const comp = e.competencia || {}
  if (comp.mediana_mercado_clp != null) l.push(`Mercado (mediana): ${pesos(comp.mediana_mercado_clp)} · ${comp.muestra || 0} competidores`)
  if (comp.competidor && comp.precio_promo_clp != null) l.push(`${comp.competidor}: promo ${comp.producto || ''} a ${pesos(comp.precio_promo_clp)}`)
  const cm = e.costo_margen || {}
  if (cm.costo_receta_clp != null) l.push(`Costo receta: ${pesos(cm.costo_receta_clp)}` + (cm.margen_actual_pct != null ? ` · margen ${String(cm.margen_actual_pct).replace('.', ',')} %` : ''))
  if (cm.precio_sugerido_clp != null) l.push(`Precio sugerido: ${pesos(cm.precio_sugerido_clp)}`)
  if (cm.precio_respuesta_clp != null) l.push(`Precio respuesta: ${pesos(cm.precio_respuesta_clp)}`)
  if (Array.isArray(cm.productos) && cm.productos.length) l.push(`Combo: ${cm.productos.map((p) => p.nombre).filter(Boolean).join(', ')}`)
  const salon = e.salon || {}
  if (salon.franja_hora != null) {
    const dias = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
    l.push(`Hora valle: ${dias[salon.franja_dia] || 'día'} ${String(salon.franja_hora).padStart(2, '0')}:00`)
  }
  const club = e.club || {}
  if (club.socios_objetivo_count) l.push(`${club.socios_objetivo_count} socios recuperables (respetando opt-out)`)
  return l
}

// —— Ciencia de datos / semáforo / OSINT ————————————————————————————————

export const ETIQUETA_SEMAFORO = {
  rojo: 'Rojo · bajo mercado',
  amarillo: 'Amarillo · en línea',
  verde: 'Verde · favorable',
  sin_dato: 'Sin cruce',
}

export const ETIQUETA_OSINT_TIPO = {
  post: 'Post',
  comentario: 'Comentario',
  resena: 'Reseña',
  promocion: 'Promoción',
  cambio_precio: 'Cambio de precio',
  lanzamiento_carta: 'Lanzamiento de carta',
  horario_evento: 'Horario / evento',
}

export const ETIQUETA_OSINT_SEV = {
  alta: 'Alerta alta',
  seguimiento: 'Seguimiento',
  oportunidad: 'Oportunidad',
}

export const ETIQUETA_SENTIMIENTO = {
  positivo: 'Positivo',
  neutro: 'Neutro',
  negativo: 'Negativo',
}

/** Deep-links antiguos → sub-pestaña vigente (5 pestañas). */
export const ALIAS_SUB_COMPETENCIA = {
  resumen: 'resumen',
  paridad: 'matriz',
  oportunidades: 'matriz',
  promociones: 'osint',
  surtido: 'fuentes',
  emparejar: 'fuentes',
  decisiones: 'fuentes',
  fuentes: 'fuentes',
  matriz: 'matriz',
  mapa: 'mapa',
  geo: 'mapa',
  osint: 'osint',
  reputacion: 'reputacion',
}

export function resolverSubCompetencia(id) {
  return ALIAS_SUB_COMPETENCIA[id] || 'resumen'
}

export function textoSemaforo(s) {
  return ETIQUETA_SEMAFORO[s] || s || '—'
}

export function textoOsintTipo(t) {
  return ETIQUETA_OSINT_TIPO[t] || t || '—'
}

export function textoOsintSev(s) {
  return ETIQUETA_OSINT_SEV[s] || s || '—'
}

export function textoSentimiento(s) {
  return ETIQUETA_SENTIMIENTO[s] || s || '—'
}

export function textoIndicePrecio(indice) {
  if (indice == null || Number.isNaN(Number(indice))) return '—'
  const n = Number(indice)
  const delta = n - 100
  const abs = Math.abs(delta).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
  if (delta === 0) return `${String(n).replace('.', ',')} · alineado al mercado`
  return `${String(n).replace('.', ',')} · ${abs} % ${delta < 0 ? 'bajo' : 'sobre'} el mercado`
}

export function textoImpactoMatriz(fila) {
  if (!fila) return '—'
  if (fila.impacto_base === 'sin_ventas' || fila.impacto_mensual_clp == null) {
    return 'Sin ventas POS en 30 días'
  }
  const n = fila.impacto_mensual_clp
  if (n > 0) return `${pesos(n)} / mes dejados en la mesa`
  if (n < 0) return `${pesos(Math.abs(n))} / mes de ventaja vs mediana`
  return `${pesos(0)} / mes`
}

export function filtrarFilasMatriz(filas = [], { categoria, semaforo, busqueda, tramo, competidorId, cruce } = {}) {
  const q = (busqueda || '').trim().toLowerCase()
  return filas.filter((f) => {
    if (categoria && f.categoria !== categoria) return false
    if (semaforo && f.semaforo !== semaforo) return false
    if (q && !(f.producto || '').toLowerCase().includes(q)) return false
    if (competidorId) {
      const col = (f.competidores || []).find((c) => c.competidor_id === competidorId)
      if (!col || col.precio_clp == null) return false
    }
    if (tramo && f.brecha_pct != null) {
      const b = f.brecha_pct
      if (tramo === 'lt_m15' && !(b < -15)) return false
      if (tramo === 'm15_m5' && !(b >= -15 && b < -5)) return false
      if (tramo === 'm5_p5' && !(b >= -5 && b < 5)) return false
      if (tramo === 'p5_p15' && !(b >= 5 && b < 15)) return false
      if (tramo === 'gt_p15' && !(b >= 15)) return false
    }
    if (cruce === 'con' && f.mediana_mercado_clp == null) return false
    if (cruce === 'sin' && f.mediana_mercado_clp != null) return false
    return true
  })
}

function absONulo(n) {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return null
  return Math.abs(Number(n))
}

/** Mayor impacto mensual primero; sin dato al final. Empate: mayor |brecha %|. */
export function ordenarFilasMatriz(filas = []) {
  return [...(filas || [])].sort((a, b) => {
    const ia = absONulo(a?.impacto_mensual_clp)
    const ib = absONulo(b?.impacto_mensual_clp)
    if (ia == null && ib != null) return 1
    if (ia != null && ib == null) return -1
    if (ia != null && ib != null && ia !== ib) return ib - ia
    const ba = absONulo(a?.brecha_pct)
    const bb = absONulo(b?.brecha_pct)
    if (ba == null && bb != null) return 1
    if (ba != null && bb == null) return -1
    if (ba != null && bb != null && ba !== bb) return bb - ba
    return 0
  })
}

const ETIQUETA_CANAL_FUENTE = {
  texto_libre: 'Texto libre',
  foto_carta: 'Foto de carta',
  web_publica: 'Carta web',
  csv: 'CSV',
  carta_fisica: 'Carta física',
}

function esUrlCapturaInterna(url) {
  return Boolean(url && String(url).toLowerCase().includes('captura.local'))
}

/** Etiqueta de tipo de fuente para badges (nunca códigos internos). */
export function textoTipoFuente(f) {
  if (!f) return '—'
  if (f.tipo_fuente && !['web_publica', 'manual', 'api_oficial', 'osintgram_experimental'].includes(f.tipo_fuente)) {
    return f.tipo_fuente
  }
  const canal = f.canal_captura
  if (canal && ETIQUETA_CANAL_FUENTE[canal]) return ETIQUETA_CANAL_FUENTE[canal]
  const url = f.url_publica || f.url
  if (f.es_captura_interna || esUrlCapturaInterna(url) || esUrlCapturaInterna(f.url)) {
    if (f.metodo === 'manual' || !f.metodo) return 'OpenStreetMap'
  }
  if (f.tipo_fuente) return ETIQUETA_CANAL_FUENTE[f.tipo_fuente] || textoMetodo(f.tipo_fuente)
  return textoMetodo(f.metodo)
}

/** ¿La fuente tiene un enlace HTTPS público (no captura.local)? */
export function hrefUrlFuente(f) {
  if (!f) return null
  const url = f.url_publica || f.url
  if (!url || esUrlCapturaInterna(url) || f.es_captura_interna) return null
  if (!/^https:\/\//i.test(String(url).trim())) return null
  return String(url).trim()
}

/** URL visible de una fuente: nunca muestra captura.local; dominio legible si hay HTTPS. */
export function etiquetaUrlFuente(f) {
  if (!f) return 'Registro manual en terreno'
  const url = f.url_publica || f.url
  if (!url || esUrlCapturaInterna(url) || f.es_captura_interna) {
    return 'Registro manual en terreno'
  }
  try {
    const u = new URL(url)
    const host = u.hostname.replace(/^www\./i, '')
    const path = u.pathname === '/' ? '' : u.pathname.replace(/\/$/, '')
    return `${host}${path}`
  } catch {
    return String(url)
  }
}

/** «17 fuentes · 12 desde caché · 5 actualizadas en 1,4 s» */
export function resumenEficienciaCaptura(resumen) {
  if (!resumen) return ''
  const e = resumen.eficiencia && typeof resumen.eficiencia === 'object' ? resumen.eficiencia : resumen
  const total = Number(e.fuentes_total ?? e.fuentes_sincronizadas ?? 0) || 0
  const cache = Number(e.desde_cache ?? 0) || 0
  const act = Number(e.actualizadas ?? 0) || 0
  const segs = e.segundos
  const tiempo = segs == null || Number.isNaN(Number(segs))
    ? ''
    : ` en ${Number(segs).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`
  const fuentes = `${total} ${total === 1 ? 'fuente' : 'fuentes'}`
  return `${fuentes} · ${cache} desde caché · ${act} actualizadas${tiempo}`
}

/** Placeholder de captura: nombres reales de la carta si hay; si no, mensaje neutro. */
export function placeholderCapturaProductos(nombres = []) {
  const reales = (nombres || []).filter(Boolean).slice(0, 3)
  if (reales.length >= 2) {
    return reales.map((n, i) => `${n} $ ${(2800 + i * 500).toLocaleString('es-CL')}`).join('\n')
  }
  if (reales.length === 1) return `${reales[0]} $ 3.500`
  return 'Nombre del producto de la carta $ 3.500\nOtro producto real $ 2.800'
}

export const ETIQUETA_TEMPORADA = {
  verano: 'Verano',
  otono: 'Otoño',
  invierno: 'Invierno',
  primavera: 'Primavera',
}

export function textoTemporada(id) {
  return ETIQUETA_TEMPORADA[id] || id || '—'
}

export function claseSemaforo(s) {
  if (s === 'rojo' || s === 'amarillo' || s === 'verde') return `semaforo-${s}`
  return 'semaforo-sin-dato'
}

/** Brecha % de un precio propuesto frente a la mediana. Null si falta dato. */
export function brechaSugeridaPct(precioClp, medianaClp) {
  if (precioClp == null || medianaClp == null || Number(medianaClp) <= 0) return null
  return Math.round(((Number(precioClp) - Number(medianaClp)) * 1000) / Number(medianaClp)) / 10
}

export function textoBrechaSugerida(precioClp, medianaClp) {
  const b = brechaSugeridaPct(precioClp, medianaClp)
  if (b == null) return 'Sin mediana de mercado para calcular la brecha'
  return `Brecha resultante: ${textoParidad(b)} vs mediana`
}

/** Impacto mensual estimado si se aplica el precio, o aviso honesto sin ventas POS. */
export function textoImpactoSugerido(precioClp, medianaClp, unidades30d) {
  if (unidades30d == null || Number(unidades30d) <= 0 || medianaClp == null || precioClp == null) {
    return 'Sin ventas POS en 30 días'
  }
  const impacto = Math.round((Number(medianaClp) - Number(precioClp)) * Number(unidades30d))
  if (impacto > 0) return `${pesos(impacto)} / mes dejados en la mesa`
  if (impacto < 0) return `${pesos(Math.abs(impacto))} / mes de ventaja vs mediana`
  return `${pesos(0)} / mes`
}

export function textoAplicarSugerencia(fila, precioClp) {
  if (!fila) return ''
  const actual = fila.precio_fadwa_clp
  const nuevo = precioClp ?? fila.precio_sugerido_clp
  return `${fila.producto}: ${pesos(actual)} → ${pesos(nuevo)}`
}

export function textoProyeccionCategoria(p) {
  if (!p) return '—'
  if (p.unidades_proyectadas == null) {
    return p.nota || 'Sin ventas históricas suficientes: no se inventa una proyección.'
  }
  const u = `${p.unidades_proyectadas} u. (${p.unidades_baja}–${p.unidades_alta})`
  if (p.ingreso_proyectado_clp == null) return u
  return `${u} · ${pesos(p.ingreso_proyectado_clp)} (${pesos(p.ingreso_baja_clp)}–${pesos(p.ingreso_alta_clp)})`
}

export function textoEstadoAlertaOsint(estado) {
  if (estado === 'nueva') return 'Nueva'
  if (estado === 'revisada') return 'Revisada'
  if (estado === 'descartada') return 'Descartada'
  return estado || '—'
}

export function textoDistanciaCompetidor(c) {
  if (!c) return '—'
  if (c.distancia_m == null) return 'Sin coordenadas'
  const min = c.minutos_caminata != null ? ` · ~${c.minutos_caminata} min a pie` : ''
  return `${Number(c.distancia_m).toLocaleString('es-CL')} m${min}`
}

export function textoClasificacionEstrategia(clasificacion) {
  return clasificacion || 'Sin clasificación aún'
}

export const FILTROS_ALCANCE_OSINT = [
  { id: 'todo', label: 'Todo' },
  { id: 'audiencia_fadwa', label: 'Audiencia Fadwa' },
  { id: 'competencia', label: 'Competencia' },
]

export function textoAlcanceOsint(alcance) {
  if (alcance === 'audiencia_fadwa') return 'Audiencia Fadwa'
  if (alcance === 'competencia') return 'Competencia'
  return 'Todo'
}

export function queryAlcanceOsint(filtro) {
  if (filtro === 'audiencia_fadwa' || filtro === 'competencia') return filtro
  return null
}

export function filtrarAlertasOsint(alertas = [], filtroAlcance) {
  if (!filtroAlcance || filtroAlcance === 'todo') return alertas
  return alertas.filter((a) => (a.alcance || (a.competidor_id ? 'competencia' : 'audiencia_fadwa')) === filtroAlcance)
}

export function textoTemaAudiencia(tema) {
  return ({
    atencion: 'Atención',
    cafe: 'Café',
    espera: 'Espera',
    productos: 'Productos',
    ambiente: 'Ambiente',
    precio: 'Precio',
  })[tema] || tema || '—'
}

/** Chips «Competidor $precio» ordenados por cercanía (orden del API). */
export function chipsCompetidoresSurtido(lista = []) {
  return (lista || [])
    .filter((c) => c && c.nombre)
    .map((c) => {
      const etiqueta = c.precio_clp != null
        ? `${c.nombre} ${pesos(c.precio_clp)}`
        : String(c.nombre)
      return {
        id: c.competidor_id || c.nombre,
        competidor_id: c.competidor_id,
        etiqueta,
        label: etiqueta,
        nombre: c.nombre,
        precio_clp: c.precio_clp,
        distancia_m: c.distancia_m,
      }
    })
}

/** Texto de penetración en el barrio para huecos de surtido. */
export function textoPenetracionSurtido(pct) {
  if (pct === null || pct === undefined || Number.isNaN(Number(pct))) {
    return 'Penetración en el barrio: sin dato'
  }
  const n = Number(pct)
  return `Penetración en el barrio: ${n.toLocaleString('es-CL', { minimumFractionDigits: 0, maximumFractionDigits: 1 })} % de competidores activos`
}

/** Badge de tendencia derivado del índice Fadwa (100 = paridad). */
export function etiquetaTendenciaIndice(indice) {
  if (indice == null || Number.isNaN(Number(indice))) return null
  const n = Number(indice)
  if (n < 98) return { clase: 'verde', texto: 'Bajo mercado' }
  if (n > 102) return { clase: 'rojo', texto: 'Sobre mercado' }
  return { clase: 'neutro', texto: 'En línea' }
}

/** Resumen corto del pulso de audiencia para UI. */
export function resumenPulsoAudiencia(pulso) {
  if (!pulso) return 'Sin señales de audiencia Fadwa aún'
  const s = pulso.sentimiento || {}
  const total = pulso.total_senales || 0
  if (!total) return 'Sin señales de audiencia Fadwa aún'
  const temas = (pulso.temas_frecuentes || []).slice(0, 3).map((t) => t.etiqueta || textoTemaAudiencia(t.tema))
  const base = `${total} señales · +${s.positivo || 0} / ≈${s.neutro || 0} / −${s.negativo || 0}`
  return temas.length ? `${base} · temas: ${temas.join(', ')}` : base
}

export function textoHuecoSurtido(fila) {
  if (!fila) return ''
  const chips = chipsCompetidoresSurtido(fila.competidores)
  if (chips.length) return chips.map((c) => c.etiqueta).join(' · ')
  const n = fila.competidores_con_producto
  return n ? `Lo ofrecen ${n} competidores (sin detalle de precio aún)` : 'Sin competidores con precio'
}

const EMOJI_STOCK = {
  ok: '🟢',
  stock_bajo: '🟡',
  bajo_minimo: '🟡',
  sin_stock: '🔴',
  agotado: '🔴',
  sin_conteo: '⚪',
  sin_dato: '⚪',
}

/** Badge legible de stock/receta (sin códigos internos). */
export function textoBadgeStock(stock) {
  if (!stock) return null
  if (stock.etiqueta) {
    const emoji = EMOJI_STOCK[stock.estado] || '⚪'
    return stock.etiqueta.startsWith('🟢') || stock.etiqueta.startsWith('🟡')
      || stock.etiqueta.startsWith('🔴') || stock.etiqueta.startsWith('⚪')
      ? stock.etiqueta
      : `${emoji} ${stock.etiqueta}`
  }
  const emoji = EMOJI_STOCK[stock.estado] || '⚪'
  const estado = stock.estado_stock || stock.estado
  if (estado === 'sin_conteo') {
    return `${emoji} Sin conteo inicial`
  }
  if (estado === 'agotado' || estado === 'sin_stock') {
    const f = stock.insumos_faltantes || []
    if (f.length === 1) return `${emoji} Agotado · falta ${f[0]}`
    if (f.length > 1) return `${emoji} Agotado · faltan ${f.length} insumos`
    return `${emoji} Agotado`
  }
  if (estado === 'bajo_minimo' || estado === 'stock_bajo') {
    const p = stock.porciones_disponibles
    return p != null ? `${emoji} Bajo mínimo · ${p} porciones` : `${emoji} Bajo mínimo`
  }
  if (estado === 'ok') {
    const p = stock.porciones_disponibles
    return p != null ? `${emoji} Stock OK · ${p} porciones` : `${emoji} Stock OK`
  }
  return `${emoji} Sin receta · stock no evaluable`
}

export function claseBadgeStock(stock) {
  if (!stock) return ''
  const estado = stock.estado_stock || stock.estado
  if (estado === 'agotado' || estado === 'sin_stock') return 'rojo'
  if (estado === 'bajo_minimo' || estado === 'stock_bajo') return 'amarillo'
  if (estado === 'sin_conteo') return 'gris'
  if (estado === 'ok') return 'verde'
  return ''
}

export function etiquetaEstadoInsumo(estado) {
  if (estado === 'sin_conteo') return 'Sin conteo inicial'
  if (estado === 'agotado') return 'Agotado'
  if (estado === 'bajo_minimo') return 'Bajo mínimo'
  if (estado === 'ok') return 'Stock OK'
  return 'Sin dato'
}

/** Badge corto para filas de tabla (~48 px). */
export function etiquetaEstadoInsumoCorta(estado) {
  if (estado === 'sin_conteo') return 'Sin conteo'
  if (estado === 'agotado') return 'Agotado'
  if (estado === 'bajo_minimo') return 'Bajo mín.'
  if (estado === 'ok') return 'OK'
  return '—'
}

/** Chips compactos de cabecera (KPI ejecutivos + legado). */
export function chipsResumenListaCompra(panel) {
  if (!panel) return []
  const r = panel.resumen || {}
  const insumos = r.insumos_a_comprar || 0
  const criticos = r.criticos ?? 0
  const reponer = r.por_reponer ?? 0
  const sinConteo = r.sin_conteo ?? 0
  const paradas = r.paradas ?? panel.ruta_compra?.total_paradas ?? 0
  const total = panel.costo_total_estimado_clp ?? r.total_estimado_clp
  const parcial = panel.costo_parcial || r.total_parcial || r.total_estimado_parcial
  if (criticos || reponer || sinConteo || paradas) {
    const chips = [
      { id: 'criticos', label: `Críticos ${criticos}`, destacado: criticos > 0 },
      { id: 'reponer', label: `Por reponer ${reponer}` },
      { id: 'sin_conteo', label: `Sin conteo ${sinConteo}` },
      { id: 'paradas', label: `Paradas ${paradas}` },
    ]
    if (total != null) {
      chips.push({
        id: 'total',
        label: `Est. total ${pesos(total)}${parcial ? ' (parcial)' : ''}`,
        destacado: true,
      })
    } else {
      chips.push({ id: 'insumos', label: `${insumos} insumos` })
    }
    return chips
  }
  const conProv = r.con_proveedor ?? r.con_mejor_proveedor ?? 0
  const sinProv = r.sin_proveedor ?? Math.max(0, insumos - conProv)
  const chips = [
    { id: 'insumos', label: `${insumos} insumos` },
    { id: 'con', label: `${conProv} con proveedor` },
    { id: 'sin', label: `${sinProv} sin proveedor` },
  ]
  if (total != null) {
    chips.push({
      id: 'total',
      label: `Est. ${pesos(total)}${parcial ? ' (parcial)' : ''}`,
      destacado: true,
    })
  }
  return chips
}

export function textoCoberturaDias(item) {
  if (!item) return '—'
  if (item.dias_cobertura != null && Number.isFinite(Number(item.dias_cobertura))) {
    return `${Number(item.dias_cobertura).toLocaleString('es-CL', { maximumFractionDigits: 1 })} d`
  }
  if (item.estado_stock === 'sin_conteo') return 'Sin conteo'
  return '—'
}

export function textoSyncAuto(iso) {
  if (!iso) return 'Sync auto: pendiente'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return 'Sync auto: pendiente'
  const hh = d.toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Santiago' })
  return `Última sync auto: ${hh} CLT`
}

export function paradasRutaCompra(panel) {
  return panel?.ruta_compra?.paradas || panel?.paradas || []
}

export function filtrarItemsListaCompra(items = [], { filtro = 'todos', busqueda = '' } = {}) {
  const q = (busqueda || '').trim().toLocaleLowerCase('es-CL')
  return (items || []).filter((it) => {
    const conProv = Boolean(it?.mejor_proveedor)
    if (filtro === 'con_proveedor' && !conProv) return false
    if (filtro === 'sin_proveedor' && conProv) return false
    if (!q) return true
    const hay = [it.nombre, ...(it.desbloquea || []).map((d) => d.producto)]
      .filter(Boolean)
      .join(' ')
      .toLocaleLowerCase('es-CL')
    return hay.includes(q)
  })
}

export function textoDesbloqueaCorto(lista = [], max = 2) {
  const nombres = (lista || []).map((x) => x.producto).filter(Boolean)
  if (!nombres.length) return '—'
  if (nombres.length <= max) return nombres.join(', ')
  return `${nombres.slice(0, max).join(', ')} +${nombres.length - max}`
}

/** Chip de proveedor con precio y marca de mejor oferta. */
export function textoChipProveedor(comp) {
  if (!comp) return ''
  if (comp.etiqueta) return comp.etiqueta
  const precio = comp.precio_unitario_clp != null ? pesos(Math.round(Number(comp.precio_unitario_clp))) : '—'
  if (comp.es_mejor) return `${comp.proveedor} ${precio} · Mejor precio`
  return `${comp.proveedor} ${precio}`
}

/**
 * Texto comercial de compra. Preferir `cantidad_compra_texto` del backend;
 * si falta, convierte unidades de receta absurdas (2 g, 10 ml) a packs reales.
 */
export function presentacionCompraLocal(item) {
  if (!item) return null
  if (item.cantidad_compra_texto) return String(item.cantidad_compra_texto)
  const nombre = String(item.nombre || '')
  const u = String(item.unidad || item.unidad_base || '').toLowerCase()
  const n = Number(item.cantidad_sugerida ?? item.cantidad_base)
  if (!Number.isFinite(n)) return null
  const nom = nombre.toLocaleLowerCase('es-CL')
  if (/\bhuevos?\b/i.test(nombre) && (u === 'u' || u === 'unidad' || u === 'porcion' || u === 'porción')) {
    return '1 bandeja (30 u)'
  }
  if (u === 'g' || u === 'gr' || u === 'gramo' || u === 'gramos') {
    const esKilo = /\b(palta|harina|az[uú]car|arroz|papa|cebolla|tomate|menta)\b/i.test(nom)
      || item.rubro_compra === 'frescos_vega'
    if (n < 500) {
      if (esKilo) return '1 kg'
      return '1 frasco (500 g)'
    }
    if (n < 1000) {
      if (esKilo) return '1 kg'
      return '1 frasco (500 g)'
    }
    const kg = Math.max(1, Math.ceil(n / 1000))
    return kg === 1 ? '1 kg' : `${kg} kg`
  }
  if (u === 'ml' || u === 'cc') {
    if (n < 1000) return '1 botella (1 L)'
    const L = Math.max(1, Math.ceil(n / 1000))
    return L === 1 ? '1 botella (1 L)' : `${L} botellas (1 L)`
  }
  return `${n.toLocaleString('es-CL', { maximumFractionDigits: 2 })} ${item.unidad || u}`.trim()
}

/**
 * Cantidad a enviar en OC / ingreso a bodega: pack comercial en unidad_base
 * (`cantidad_compra_base`), con fallback a la demanda cruda.
 */
export function cantidadCompraParaPayload(item) {
  const n = Number(item?.cantidad_compra_base ?? item?.cantidad_sugerida)
  if (Number.isFinite(n) && n > 0) return n
  return 1
}

export function textoCantidadCompra(item) {
  if (!item) return '—'
  const comercial = presentacionCompraLocal(item)
  if (comercial) return comercial
  const n = Number(item.cantidad_sugerida)
  if (!Number.isFinite(n)) return '—'
  const u = item.unidad || ''
  return `${n.toLocaleString('es-CL', { maximumFractionDigits: 2 })} ${u}`.trim()
}

export function textoDesbloqueaProductos(lista = []) {
  const nombres = (lista || []).map((x) => x.producto).filter(Boolean)
  if (!nombres.length) return 'Sin productos de carta vinculados'
  if (nombres.length === 1) return `Desbloquea: ${nombres[0]}`
  if (nombres.length === 2) return `Desbloquea: ${nombres[0]} y ${nombres[1]}`
  return `Desbloquea: ${nombres.slice(0, 2).join(', ')} y ${nombres.length - 2} más`
}

export function resumenPanelAbastecimiento(panel) {
  if (!panel) return ''
  const r = panel.resumen || {}
  const insumos = r.insumos_a_comprar || 0
  const alertas = r.productos_en_alerta || 0
  const conProv = r.con_proveedor ?? r.con_mejor_proveedor ?? 0
  const sinProv = r.sin_proveedor ?? Math.max(0, insumos - conProv)
  if (!insumos && !alertas) return 'Stock alineado con la demanda proyectada: nada urgente que comprar.'
  const total = panel.costo_total_estimado_clp ?? r.total_estimado_clp
  const parcial = panel.costo_parcial || r.total_parcial || r.total_estimado_parcial
  let costo = ''
  if (total != null) {
    costo = ` · Total estimado ${pesos(total)}${parcial ? ' (parcial)' : ''}`
  } else if (insumos > 0) {
    costo = ' · Total estimado no disponible'
  }
  return (
    `${insumos} insumos a comprar · ${conProv} con proveedor · ${sinProv} sin proveedor${costo}`
  )
}

/** ¿Mostrar nombre de proveedor/tienda bajo el rubro? Solo si está registrado o es tienda verificada con nombre útil. */
export function nombreProveedorParadaImprimible(parada) {
  if (!parada) return null
  if (parada.es_proveedor_registrado && parada.nombre) return String(parada.nombre)
  if (parada.es_tienda_verificada && parada.nombre) return String(parada.nombre)
  return null
}

/** Título de sección (PDF / WhatsApp): «N. Rubro» o «N. Rubro · Proveedor». */
export function tituloSeccionListaCompra(parada, idx = 0) {
  const n = idx + 1
  const rubroKey = String(parada?.rubro || '')
  const rubroEtiqueta = parada?.etiqueta_rubro
    || ({
      pasteleria_produccion: 'Pastelería y producción propia',
      especialidad_arabe: 'Especialidad árabe',
      frescos_vega: 'Frescos / Vega',
      supermercado: 'Supermercado',
      empaques_aseo: 'Empaques y aseo',
    })[rubroKey]
    || parada?.nombre
    || 'Parada'
  const proveedor = nombreProveedorParadaImprimible(parada)
  // Evitar «Especialidad árabe · Proveedor Especialidad Árabe»
  const rubroPlano = String(rubroEtiqueta).toLocaleLowerCase('es-CL')
  const provPlano = proveedor ? proveedor.toLocaleLowerCase('es-CL') : ''
  const redundante = proveedor && (
    provPlano.includes(rubroPlano)
    || rubroPlano.includes(provPlano)
    || /proveedor especialidad|producción propia|pastelería y producción/i.test(proveedor)
  )
  if (proveedor && !redundante) return `${n}. ${rubroEtiqueta} · ${proveedor}`
  return `${n}. ${rubroEtiqueta}`
}

/** Título de grupo WhatsApp: parada + rubro, sin spam de «Sin proveedor». */
export function tituloGrupoListaCompra(parada, idx = 0) {
  return `*${tituloSeccionListaCompra(parada, idx)}*`
}

function escHtml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function subtotalItemCompra(it) {
  if (it?.costo_reposicion_estimado_clp != null && Number.isFinite(Number(it.costo_reposicion_estimado_clp))) {
    return Math.round(Number(it.costo_reposicion_estimado_clp))
  }
  const pu = it?.mejor_precio_unitario_clp
    ?? it?.referencia_interna?.precio_unitario_clp
  // Preferir pack comercial en unidad_base (p. ej. 1000 g de «1 kg»), no la cantidad de receta.
  const cant = it?.cantidad_compra_base ?? it?.cantidad_compra ?? it?.cantidad_sugerida
  if (pu != null && cant != null && Number.isFinite(Number(pu)) && Number.isFinite(Number(cant))) {
    return Math.round(Number(pu) * Number(cant))
  }
  return null
}

/** Fecha/hora de emisión en America/Santiago para título PDF y membrete. */
function emitidoListaCompra(fechaOverride = null) {
  const ahora = new Date()
  const ymd = fechaChile(ahora.toISOString()) || ahora.toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
  const fh = fechaHoraChile(ahora.toISOString())
  let dmy = fh ? fh.slice(0, 10) : ''
  let hm = fh && fh.length >= 16 ? fh.slice(11, 16) : ''
  if (!dmy || !hm) {
    const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
      timeZone: 'America/Santiago',
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hour12: false,
    }).formatToParts(ahora).map((x) => [x.type, x.value]))
    dmy = `${p.day}-${p.month}-${p.year}`
    hm = `${p.hour === '24' ? '00' : p.hour}:${p.minute}`
  }
  let ymdOut = ymd
  let dmyOut = dmy
  if (fechaOverride) {
    const s = String(fechaOverride).trim()
    const mDmy = s.match(/^(\d{2})-(\d{2})-(\d{4})$/)
    const mYmd = s.match(/^(\d{4})-(\d{2})-(\d{2})$/)
    if (mDmy) {
      dmyOut = `${mDmy[1]}-${mDmy[2]}-${mDmy[3]}`
      ymdOut = `${mDmy[3]}-${mDmy[2]}-${mDmy[1]}`
    } else if (mYmd) {
      ymdOut = `${mYmd[1]}-${mYmd[2]}-${mYmd[3]}`
      dmyOut = `${mYmd[3]}-${mYmd[2]}-${mYmd[1]}`
    }
  }
  return {
    ymd: ymdOut,
    dmy: dmyOut,
    hm,
    tituloArchivo: `Lista-de-compra-Fadwa-${ymdOut}`,
    cabecera: `Emitido: ${dmyOut} · ${hm} CLT`,
    pie: `Emitido el ${dmyOut} ${hm} CLT`,
  }
}

/** CSS del documento A4 ejecutivo (impresión aislada). */
export function cssDocumentoListaCompra() {
  return `
@page { size: A4 portrait; margin: 10mm 12mm; }
* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0;
  font-family: "Source Sans 3", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
  font-size: 10pt; color: #1a2422; background: #fff;
  -webkit-print-color-adjust: exact; print-color-adjust: exact;
}
.doc { width: 100%; }
.cab {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 12px; padding-bottom: 8px;
  border-bottom: 2px solid #c5a059;
}
.cab-izq { display: flex; gap: 10px; align-items: center; min-width: 0; }
.cab-izq img { width: 48px; height: 54px; object-fit: contain; flex: 0 0 auto; }
.marca {
  font-family: "Cormorant Garamond", "Palatino Linotype", Georgia, serif;
  font-size: 16pt; font-weight: 700; color: #1f5f5b; margin: 0; line-height: 1.15;
  letter-spacing: .01em;
}
.sub { margin: 2px 0 0; font-size: 8.5pt; color: #4a5654; line-height: 1.35; }
.kpi {
  text-align: right; font-size: 8.5pt; color: #1a2422; white-space: nowrap;
  line-height: 1.45; padding-top: 4px;
}
.kpi strong { font-weight: 700; }
.seccion { margin: 10px 0 0; }
.seccion-header {
  background: #eef5f4; color: #1f5f5b; font-weight: 700; font-size: 9.5pt;
  padding: 5px 8px; margin: 0 0 0; border: 1px solid #d5e4e1; border-bottom: none;
  break-inside: avoid; page-break-inside: avoid;
}
table.lista {
  width: 100%; border-collapse: collapse; table-layout: fixed;
  border: 1px solid #d5e4e1; margin: 0;
}
table.lista th, table.lista td {
  padding: 4px 8px; font-size: 10pt; vertical-align: middle;
  border-bottom: 1px solid #e4ebe9;
}
table.lista th {
  background: #f7faf9; color: #3a4a48; font-weight: 600; font-size: 8pt;
  text-transform: uppercase; letter-spacing: .04em; text-align: left;
}
table.lista tr, .seccion-header { break-inside: avoid; page-break-inside: avoid; }
table.lista tbody tr { break-inside: avoid; page-break-inside: avoid; }
.col-check { width: 22px; text-align: center; }
.col-cant { width: 28%; }
.col-sub { width: 18%; text-align: right; }
.check {
  display: inline-block; width: 12px; height: 12px;
  border: 1.4px solid #1f5f5b; border-radius: 1px; vertical-align: middle;
}
.num { text-align: right; font-variant-numeric: tabular-nums; }
.muted { color: #7a8582; }
.pie {
  margin-top: 12px; padding-top: 6px; border-top: 1px solid #c5a059;
  font-size: 8.5pt; color: #3a4a48;
}
`.trim()
}

/**
 * Documento HTML completo (standalone) para imprimir / PDF la lista de compra.
 * Sin chrome de /gestion. Nunca incluye «Sin proveedor registrado (grupo)».
 * El <title> lleva la fecha (America/Santiago) para que el PDF se guarde como
 * Lista-de-compra-Fadwa-YYYY-MM-DD.pdf.
 */
export function documentoListaCompraHtml(panel, {
  local = 'Chillán',
  fecha = null,
  logoUrl = '/logo-fadwa.png',
} = {}) {
  const items = panel?.items || []
  const direccion = local.includes('Arturo Prat')
    ? local
    : `Arturo Prat 430, Local 14, ${local}`
  const emitido = emitidoListaCompra(fecha)
  const paradas = paradasRutaCompra(panel)
  const grupos = (paradas.length
    ? paradas
    : [{
      parada_id: 'todos',
      nombre: 'Lista',
      items,
      es_proveedor_registrado: items.some((it) => it.mejor_proveedor),
      etiqueta_rubro: null,
    }]).filter((p) => (p.items || []).length)

  const nItems = items.length || grupos.reduce((a, g) => a + (g.items || []).length, 0)
  const nParadas = grupos.length
  const total = panel?.costo_total_estimado_clp ?? panel?.resumen?.total_estimado_clp
  const parcial = panel?.costo_parcial || panel?.resumen?.total_parcial || panel?.resumen?.total_estimado_parcial
  const totalTxt = total != null ? pesos(total) : '—'
  const kpi = `${nItems} ítems · ${nParadas} ${nParadas === 1 ? 'parada' : 'paradas'} · Total est. ${totalTxt}${parcial && total != null ? ' (parcial)' : ''}`

  const usaReferencia = (items.length ? items : grupos.flatMap((g) => g.items || [])).some((it) => (
    Boolean(it?.precio_parcial)
    && it?.costo_reposicion_estimado_clp != null
  ) || (
    !it?.mejor_proveedor
    && it?.referencia_interna?.precio_unitario_clp != null
    && (it?.costo_reposicion_estimado_clp != null || subtotalItemCompra(it) != null)
  ))

  const secciones = grupos.map((parada, idx) => {
    const lista = parada.items || []
    const titulo = escHtml(tituloSeccionListaCompra(parada, idx))
    const filas = lista.map((it) => {
      const sub = subtotalItemCompra(it)
      const refInterna = Boolean(it?.precio_parcial) || (
        !it?.mejor_proveedor && it?.referencia_interna?.precio_unitario_clp != null
      )
      const marca = (sub != null && refInterna) ? '*' : ''
      const subTxt = sub != null
        ? `${escHtml(pesos(sub))}${marca}`
        : '<span class="muted">—</span>'
      return `<tr>
        <td class="col-check"><span class="check" aria-hidden="true"></span></td>
        <td>${escHtml(it.nombre || '—')}</td>
        <td class="col-cant">${escHtml(textoCantidadCompra(it))}</td>
        <td class="col-sub num">${subTxt}</td>
      </tr>`
    }).join('')
    return `<section class="seccion">
      <div class="seccion-header">${titulo}</div>
      <table class="lista">
        <thead>
          <tr>
            <th class="col-check" scope="col">☐</th>
            <th scope="col">Insumo / Producto</th>
            <th class="col-cant" scope="col">Cantidad a pedir</th>
            <th class="col-sub" scope="col">Subtotal est.</th>
          </tr>
        </thead>
        <tbody>${filas}</tbody>
      </table>
    </section>`
  }).join('')

  const notaReferencia = usaReferencia
    ? '<p class="nota-ref">* Subtotales con costo de referencia interno cuando no hay cotización de proveedor cargada.</p>'
    : ''
  const pieTotal = total != null
    ? `${escHtml(emitido.pie)} · Total estimado${parcial ? ' (parcial)' : ''}: ${escHtml(pesos(total))} · Cafetería Fadwa · Documento operativo interno`
    : `${escHtml(emitido.pie)} · Cafetería Fadwa · Documento operativo interno`

  return `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"/>
<title>${escHtml(emitido.tituloArchivo)}</title>
<style>${cssDocumentoListaCompra()}
.nota-ref { margin: 8px 0 0; font-size: 8pt; color: #5a6865; line-height: 1.35; }
</style>
</head>
<body>
<main class="doc" data-testid="lista-compra-pdf-doc">
  <header class="cab">
    <div class="cab-izq">
      <img src="${escHtml(logoUrl)}" alt="Cafetería Fadwa" width="48" height="54"/>
      <div>
        <p class="marca">Cafetería Fadwa · Lista de compra</p>
        <p class="sub">${escHtml(direccion)} · RUT 76.000.009-7<br/>${escHtml(emitido.cabecera)}</p>
      </div>
    </div>
    <div class="kpi"><strong>${escHtml(kpi)}</strong></div>
  </header>
  ${secciones || '<p class="sub">Sin insumos urgentes por ahora.</p>'}
  ${notaReferencia}
  <footer class="pie">${pieTotal}</footer>
</main>
</body>
</html>`
}

/**
 * Texto limpio para pegar en WhatsApp, agrupado por parada/rubro.
 * Sin spam «Sin proveedor registrado» (el título ya indica el rubro/parada).
 */
export function textoListaCompraWhatsApp(panel, { local = 'Chillán' } = {}) {
  const items = panel?.items || []
  const direccion = local.includes('Arturo Prat')
    ? local
    : `Arturo Prat 430, Local 14, ${local}`
  const lineas = [
    '*Cafetería Fadwa — Lista de compra*',
    `Local: ${direccion}`,
    '',
  ]
  if (!items.length) {
    lineas.push('Sin insumos urgentes por ahora.')
    return lineas.join('\n')
  }

  const paradas = paradasRutaCompra(panel)
  const grupos = paradas.length
    ? paradas
    : [{
      parada_id: 'todos',
      nombre: 'Lista',
      items,
      es_proveedor_registrado: items.some((it) => it.mejor_proveedor),
      etiqueta_rubro: null,
    }]

  grupos.forEach((parada, idx) => {
    const lista = parada.items || []
    if (!lista.length) return
    lineas.push(tituloGrupoListaCompra(parada, idx))
    lista.forEach((it) => {
      const cant = textoCantidadCompra(it)
      const precio = it.mejor_precio_unitario_clp != null
        ? ` · ${pesos(Math.round(Number(it.mejor_precio_unitario_clp)))}/u`
        : ''
      const prov = it.mejor_proveedor?.proveedor
        ? ` · ${it.mejor_proveedor.proveedor}${precio}`
        : ''
      lineas.push(`• ${it.nombre} — ${cant}${prov}`)
    })
    lineas.push('')
  })

  const total = panel.costo_total_estimado_clp ?? panel.resumen?.total_estimado_clp
  if (total != null) {
    lineas.push(`Total estimado${panel.costo_parcial || panel.resumen?.total_parcial ? ' (parcial)' : ''}: ${pesos(total)}`)
    lineas.push('')
  }
  lineas.push('_Lista generada desde Inteligencia Comercial · no es una orden enviada_')
  return lineas.join('\n').replace(/\n{3,}/g, '\n\n').trimEnd() + '\n'
}

export function chipsDondeComprar(donde) {
  if (!donde) return []
  const out = []
  for (const n1 of donde.nivel1_proveedor_interno || []) {
    out.push({
      id: `p-${n1.proveedor_id || n1.nombre}`,
      label: n1.etiqueta || `${n1.nombre}${n1.precio_unitario_clp != null ? ` ${pesos(Math.round(n1.precio_unitario_clp))}` : ''}`,
      href: n1.enlace || null,
      clase: 'ci-chip-mejor',
    })
  }
  for (const t of donde.tiendas_chillan_osm || []) {
    out.push({
      id: `osm-${t.nombre}-${t.distancia_m}`,
      label: `${t.nombre}${t.distancia_m != null ? ` · ${t.distancia_m} m` : ''}`,
      href: t.enlace || null,
      clase: 'ci-chip-osm',
    })
  }
  for (const c of donde.nivel2_canales_externos || []) {
    if (c.fuente !== 'busqueda_comercial' || !c.enlace) continue
    out.push({
      id: `busq-${c.nombre}`,
      label: c.nombre,
      href: c.enlace,
      clase: 'ci-chip-busqueda',
    })
  }
  return out
}

