// Textos de la alerta de margen (sube un costo → qué producto pierde margen y qué precio lo recupera). Solo informativo.
import { pesos } from './formato.js'

const pct = (n) => String(n).replace('.', ',')

export function textoCaida(a) {
  return `Margen ${pct(a.margen_antes_pct)} % → ${pct(a.margen_ahora_pct)} % (−${pct(a.caida_pp)} pts)`
}

export function textoInsumo(i) {
  const v = i.variacion_pct == null ? '' : ` (${i.variacion_pct > 0 ? '+' : ''}${pct(i.variacion_pct)} %)`
  return `${i.nombre}${v}`
}

export function textoSugerencia(a) {
  if (a.precio_sugerido_clp == null) return 'Sin precio sugerido: el precio actual ya cubre el margen anterior.'
  const base = `Para recuperar el margen: ${pesos(a.precio_sugerido_clp)}`
  if (a.mediana_mercado_clp == null) return `${base} (sin referencia de competencia).`
  return `${base} · mercado ${pesos(a.mediana_mercado_clp)}${a.sugerido_dentro_de_mercado ? ' · dentro de mercado' : ' · sobre el mercado'}.`
}
