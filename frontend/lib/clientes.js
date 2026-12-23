/** Textos y filtros de identificación de clientes / Club Fadwa (sin red). */

const NIVELES = { bronce: 'Bronce', plata: 'Plata', oro: 'Oro' }
const CANALES = { salon: 'Salón', mostrador: 'Mostrador', web: 'Internet' }

export function nombreNivelClub(nivel) {
  if (!nivel) return ''
  const clave = String(nivel).toLowerCase()
  return NIVELES[clave] || String(nivel)
}

export function etiquetaClub(club) {
  if (!club) return ''
  const nivel = nombreNivelClub(club.nivel) || 'socio'
  const pts = Number(club.saldo_puntos)
  const puntos = Number.isFinite(pts) ? pts : 0
  return `Club Fadwa · ${nivel} · ${puntos} pts`
}

export function avisoPuntosGanados(fidelizacion) {
  if (!fidelizacion || fidelizacion.puntos_ganados == null) return ''
  const ganados = Number(fidelizacion.puntos_ganados)
  const saldo = Number(fidelizacion.saldo_puntos)
  if (!Number.isFinite(ganados)) return ''
  const saldoTxt = Number.isFinite(saldo) ? saldo : 0
  return `Sumaste ${ganados} puntos. Saldo: ${saldoTxt}`
}

export function catalogoCanjeable(catalogo, saldoPuntos) {
  const saldo = Number(saldoPuntos)
  const pts = Number.isFinite(saldo) ? saldo : 0
  return (Array.isArray(catalogo) ? catalogo : []).filter((b) => {
    if (!b || b.activa === false) return false
    const costo = Number(b.puntos)
    return Number.isFinite(costo) && costo > 0 && costo <= pts && String(b.codigo || '').trim()
  })
}

/** Cuerpo para vincular un resultado de búsqueda a la cuenta. */
export function cuerpoVinculoCliente(fila) {
  if (!fila) return null
  if (fila.cliente_id) return { cliente_id: fila.cliente_id }
  if (fila.club?.socio_id) return { socio_id: fila.club.socio_id }
  if (fila.socio_id) return { socio_id: fila.socio_id }
  return null
}

export function nombreCanal(canal) {
  if (!canal) return '—'
  return CANALES[canal] || String(canal)
}

/** Unifica métricas Club que pueden venir en comercial o en inteligencia de salón. */
export function metricasClub(datos) {
  if (!datos) return null
  const bloque = datos.clientes_club || null
  const fid = datos.fidelizacion || null
  if (!bloque && !fid) return null
  const top = (bloque && bloque.top_clientes) || (fid && fid.top_clientes) || []
  const canales = (bloque && bloque.canales) || (fid && fid.canales) || null
  const pct = bloque?.pct_ventas_club ?? fid?.pct_ventas_club ?? datos.kpis?.pct_club ?? null
  const ticketClub = bloque?.ticket_club_clp ?? fid?.ticket_club_clp ?? null
  const ticketNuevos = bloque?.ticket_nuevos_clp ?? fid?.ticket_nuevos_clp ?? null
  const recurrencia = bloque?.tasa_recurrencia_pct
    ?? fid?.tasa_recurrencia_pct
    ?? fid?.recompra_30d?.pct_recurrentes
    ?? null
  const hayAlgo = pct != null || ticketClub != null || ticketNuevos != null
    || recurrencia != null || (Array.isArray(top) && top.length > 0) || canales
  if (!hayAlgo) return null
  return {
    pct_ventas_club: pct,
    ticket_club_clp: ticketClub,
    ticket_nuevos_clp: ticketNuevos,
    tasa_recurrencia_pct: recurrencia,
    top_clientes: Array.isArray(top) ? top : [],
    canales,
    ventas_club: bloque?.ventas_club ?? fid?.visitas_club ?? null,
    ventas_nuevos: bloque?.ventas_nuevos ?? fid?.visitas_nuevos ?? null,
  }
}
