// Textos y reglas de las vistas de competencia (estado de fuentes, comparativa, alertas, informe, descubrimiento).
import { pesos, fechaHoraChile } from './formato.js'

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

