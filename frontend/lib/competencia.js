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

/** Fadwa vs mediana de mercado: «+6,2 %» = Fadwa más cara. */
export function textoParidad(pct) {
  if (pct === null || pct === undefined || Number.isNaN(Number(pct))) return '—'
  const n = Number(pct)
  if (n === 0) return 'alineada'
  return `${n > 0 ? '+' : '−'}${Math.abs(n).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`
}

export function textoPosicion(pos) {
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
  if (!e.habilitada) return ['La vigilancia automática está apagada en este ambiente (falta MERCADO_VIGILANCIA=1).']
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
  if (!b.habilitado) return ['El barrido diario de vencimientos está apagado en este ambiente (falta FIDELIZACION_BARRIDO=1).']
  const l = [`Corre cada día a las ${b.hora} (hora de Chile); próxima: ${fechaHoraChile(b.proxima)}.`]
  l.push(b.ultimo_vencimiento ? `Último vencimiento descontado: ${fechaHoraChile(b.ultimo_vencimiento)}; en 24 h: ${b.puntos_vencidos_24h} puntos.` : 'Aún no ha vencido ningún punto.')
  if (b.puntos_vencidos_sin_descontar > 0) l.push(`${b.puntos_vencidos_sin_descontar} puntos vencidos esperan el próximo barrido (las pantallas ya no los cuentan).`)
  return l
}

