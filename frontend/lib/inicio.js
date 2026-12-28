// Textos del resumen ejecutivo de Gestión (una pantalla, sin scroll): venta, quiebres, márgenes, mercado y reputación.
import { pesos } from './formato.js'

export function textoVentaDia(resumen) {
  if (!resumen) return { valor: '—', detalle: 'Sin datos del día' }
  const delta = (resumen.venta_dia_clp || 0) - (resumen.promedio_semana_clp || 0)
  return {
    valor: pesos(resumen.venta_dia_clp || 0),
    detalle: `Promedio 7 días ${pesos(resumen.promedio_semana_clp || 0)} (${delta >= 0 ? '+' : '−'}${pesos(Math.abs(delta))})`,
    tendencia: delta > 0 ? 'sube' : delta < 0 ? 'baja' : 'igual',
  }
}

export function textoIndiceParidad(indice) {
  if (indice == null) return { valor: '—', detalle: 'Aún sin precios de la competencia para comparar' }
  const d = Math.round((indice - 100) * 10) / 10
  const base = String(indice).replace('.', ',')
  if (d === 0) return { valor: base, detalle: 'Alineados con el mercado' }
  return { valor: base, detalle: `Fadwa ${d > 0 ? 'más cara' : 'más barata'} que el mercado en ${String(Math.abs(d)).replace('.', ',')} %` }
}

export function resumenQuiebres(resumen) {
  const q = (resumen && resumen.quiebres_stock) || []
  if (!q.length) return { cuenta: 0, texto: 'Sin quiebres hoy' }
  return { cuenta: q.length, texto: q.slice(0, 3).map((p) => p.nombre).join(', ') + (q.length > 3 ? ` y ${q.length - 3} más` : '') }
}

export function resumenMargen(datos) {
  const a = (datos && datos.alertas) || []
  if (!a.length) return { cuenta: 0, texto: 'Ningún costo subido deteriora el margen' }
  const peor = a[0]
  return { cuenta: a.length, texto: `${peor.producto}: −${String(peor.caida_pp).replace('.', ',')} pts de margen` + (peor.precio_sugerido_clp ? `; precio que lo recupera ${pesos(peor.precio_sugerido_clp)}` : '') }
}

export function textoReputacion(val) {
  const m = val && val.fadwa_vs_mercado
  if (!m) return 'Sin valoraciones comparables todavía'
  const d = Math.round((m.puntaje_fadwa - m.puntaje_promedio_competencia) * 10) / 10
  return `Fadwa ${String(m.puntaje_fadwa).replace('.', ',')} ★ frente a ${String(m.puntaje_promedio_competencia).replace('.', ',')} ★ del mercado (${d >= 0 ? '+' : '−'}${String(Math.abs(d)).replace('.', ',')})`
}
