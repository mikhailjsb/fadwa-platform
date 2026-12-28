// Valoración pública, rendimiento de publicaciones y temas de comentarios (solo agregados, sin personas).

export function textoPuntaje(f) {
  if (!f || f.puntaje == null) return '—'
  return `${Number(f.puntaje).toFixed(1).replace('.', ',')} ★ (${f.total_resenas} reseñas)`
}

export function textoVariacionPuntaje(v) {
  if (v == null) return 'sin historia'
  if (v === 0) return 'sin cambio'
  return `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1).replace('.', ',')}`
}

export function textoFiabilidad(f) {
  return f && f.poco_fiable ? 'Pocas reseñas: puntaje poco fiable' : ''
}

export function textoVsMercado(m) {
  if (!m) return 'Falta el puntaje de Fadwa o de la competencia para comparar.'
  const d = Math.round((m.puntaje_fadwa - m.puntaje_promedio_competencia) * 10) / 10
  const base = `Fadwa ${String(m.puntaje_fadwa).replace('.', ',')} frente a ${String(m.puntaje_promedio_competencia).replace('.', ',')} de ${m.competidores_comparados} competidores`
  if (d === 0) return `${base}: iguales.`
  return `${base}: ${d > 0 ? 'por encima' : 'por debajo'} en ${Math.abs(d).toFixed(1).replace('.', ',')}.`
}

export function textoVecesHabitual(r) {
  if (!r) return '—'
  const n = Number(r.veces_lo_habitual)
  return `${String(n).replace('.', ',')} veces lo habitual`
}

export function textoCompartidos(r) {
  if (!r || r.compartidos_por_100_vistas == null) return 'compartidos sin dato'
  return `${String(r.compartidos_por_100_vistas).replace('.', ',')} compartidos por cada 100 vistas`
}

export function lineasTemasComentarios(tc) {
  if (!tc) return ['Aún no hay comentarios ni reseñas capturados de este competidor.']
  const s = tc.sentimiento || {}
  const lineas = [`${tc.total} comentarios y reseñas: ${s.positivo || 0} positivos, ${s.neutro || 0} neutros, ${s.negativo || 0} negativos.`]
  for (const t of tc.temas || []) lineas.push(`${t.etiqueta}: ${t.conteo}`)
  return lineas
}
