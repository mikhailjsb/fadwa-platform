/** Textos y filtros de identificación de clientes / Club Fadwa (sin red). */

const FACTOR_PESO_POR_PUNTO = 5
const CANJE_PESOS_MINIMO_PTS = 200

const NIVELES = { bronce: 'Bronce', plata: 'Plata', oro: 'Oro' }
const CANALES = {
  mesa: 'Mesa',
  salon: 'Salón',
  mostrador: 'Mostrador',
  llevar: 'Para llevar',
  web_retiro: 'Web retiro',
  web_mesa: 'Web mesa',
  web: 'Internet',
}

/** Canales de visita del salón, en el orden de pantalla. */
export const CANALES_SALON = ['mesa', 'mostrador', 'llevar', 'web_retiro', 'web_mesa']

export function nombreNivelClub(nivel) {
  if (!nivel) return ''
  const clave = String(nivel).toLowerCase()
  return NIVELES[clave] || String(nivel)
}

export function equivalentePesos(puntos) {
  const n = Number(puntos)
  if (!Number.isFinite(n)) return 0
  return Math.round(n * FACTOR_PESO_POR_PUNTO)
}

export function canjePesosDisponible(saldoPuntos) {
  const saldo = Number(saldoPuntos)
  return Number.isFinite(saldo) && saldo >= CANJE_PESOS_MINIMO_PTS
}

export function etiquetaClub(club) {
  if (!club) return ''
  const nivel = nombreNivelClub(club.nivel) || 'socio'
  const pts = Number(club.saldo_puntos)
  const puntos = Number.isFinite(pts) ? pts : 0
  return `Club Fadwa · ${nivel} · ${puntos} pts`
}

/** Línea extra en caja: vencimiento y equivalente en pesos. */
export function detalleSaldoClub(club) {
  if (!club) return ''
  const partes = []
  const venc = Number(club.puntos_por_vencer_30d)
  if (Number.isFinite(venc) && venc > 0) partes.push(`${venc} pts vencen en 30 días`)
  const eq = club.equivalente_pesos_clp != null
    ? Number(club.equivalente_pesos_clp)
    : equivalentePesos(club.saldo_puntos)
  if (Number.isFinite(eq) && eq > 0) partes.push(`≈ ${eq.toLocaleString('es-CL')} $ en beneficios`)
  return partes.join(' · ')
}

function limpiarRunEntrada(texto) {
  if (texto == null || texto === '') return ''
  return String(texto).replace(/[^0-9Kk]/g, '').toUpperCase()
}

function digitoVerificadorRun(cuerpo) {
  if (!/^\d{6,8}$/.test(cuerpo)) return null
  let suma = 0
  let multiplo = 2
  for (let i = cuerpo.length - 1; i >= 0; i -= 1) {
    suma += Number(cuerpo[i]) * multiplo
    multiplo = multiplo === 7 ? 2 : multiplo + 1
  }
  const resto = 11 - (suma % 11)
  if (resto === 11) return '0'
  if (resto === 10) return 'K'
  return String(resto)
}

/** Devuelve `12345678-9` o null si el RUN no pasa módulo 11. */
export function normalizarRun(texto) {
  const limpio = limpiarRunEntrada(texto)
  if (limpio.length < 2) return null
  const cuerpo = limpio.slice(0, -1)
  const dv = limpio.slice(-1)
  if (!/^\d{6,8}$/.test(cuerpo)) return null
  const esperado = digitoVerificadorRun(cuerpo)
  if (esperado !== dv) return null
  return `${cuerpo}-${dv}`
}

export function validarRunModulo11(run) {
  return normalizarRun(run) !== null
}

/** `12345678-9` → `12.345.678-9` para pantalla. */
export function formatearRun(run) {
  const canon = typeof run === 'string' && run.includes('-') ? run : normalizarRun(run)
  if (!canon) return run ? String(run) : ''
  const m = /^(\d{6,8})-([0-9K])$/.exec(canon)
  if (!m) return canon
  let cuerpo = m[1]
  const dv = m[2]
  const partes = []
  while (cuerpo.length) {
    partes.push(cuerpo.slice(-3))
    cuerpo = cuerpo.slice(0, -3)
  }
  return `${partes.reverse().join('.')}-${dv}`
}

export function etiquetaConsentimientoWhatsapp(consentimiento, consentimientoEn) {
  if (!consentimiento) return 'No recibe WhatsApp'
  if (consentimientoEn) {
    try {
      const f = new Date(consentimientoEn)
      if (!Number.isNaN(f.getTime())) {
        return `WhatsApp desde ${f.toLocaleDateString('es-CL')}`
      }
    } catch { /* ignore */ }
  }
  return 'Acepta WhatsApp'
}

/** Cuerpo POST /cafeteria/clientes (alta rápida). Al menos teléfono o RUN. */
export function cuerpoAltaCliente({
  nombre,
  telefono,
  run,
  correo,
  consentimiento_whatsapp = false,
  inscribir_club = true,
}) {
  const body = {
    nombre: String(nombre || '').trim(),
    inscribir_club: !!inscribir_club,
    consentimiento_whatsapp: !!consentimiento_whatsapp,
  }
  const tel = telefono ? String(telefono).trim() : ''
  if (tel) body.telefono = tel
  const runNorm = run ? normalizarRun(run) : null
  if (runNorm) body.run = runNorm
  const mail = correo ? String(correo).trim() : ''
  if (mail) body.correo = mail
  return body
}

export function identificadorClienteFila(fila) {
  if (!fila) return ''
  const run = fila.run_normalizado || fila.rut
  if (run) return formatearRun(run)
  if (fila.codigo_socio) return `Cód. ${fila.codigo_socio}`
  return fila.telefono_e164 || ''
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

/** Conteos por canal de salón; acepta claves nuevas o el trío antiguo salon/web. */
export function canalesSalonDesde(canales) {
  if (!canales || typeof canales !== 'object') return null
  const n = (k) => {
    const v = Number(canales[k])
    return Number.isFinite(v) ? v : 0
  }
  const hayNuevos = ['mesa', 'llevar', 'web_retiro', 'web_mesa'].some((k) => canales[k] != null)
  if (hayNuevos) {
    return Object.fromEntries(CANALES_SALON.map((k) => [k, n(k)]))
  }
  if (canales.salon != null || canales.mostrador != null || canales.web != null) {
    return {
      mesa: n('salon'),
      mostrador: n('mostrador'),
      llevar: 0,
      web_retiro: n('web'),
      web_mesa: 0,
    }
  }
  return null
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
