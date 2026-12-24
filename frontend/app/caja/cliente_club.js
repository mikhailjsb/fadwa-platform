'use client'

import { useEffect, useState } from 'react'
import { api, accion, ApiCaida } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import {
  canjePesosDisponible,
  catalogoCanjeable,
  cuerpoAltaCliente,
  cuerpoVinculoCliente,
  detalleSaldoClub,
  equivalentePesos,
  etiquetaClub,
  identificadorClienteFila,
  nombreNivelClub,
  normalizarRun,
} from '../../lib/clientes.js'
import { normalizarTelefonoCl } from '../../lib/telefono_cl.js'

export async function desvincularClienteCuenta(cuentaId, onRefrescar, onAviso) {
  if (!cuentaId) return
  try {
    const r = await accion(`cuenta-cli-off:${cuentaId}:${Date.now()}`, `/cafeteria/cuentas/${cuentaId}/cliente`, { desvincular: true })
    if (r.estado === 200) {
      onAviso?.({ tipo: 'ok', texto: 'Cliente desvinculado de esta cuenta.' })
      await onRefrescar?.()
    } else {
      onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    }
  } catch (e) {
    onAviso?.({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
  }
}

/** Chip compacto + cajón (cerrado por defecto) con búsqueda, alta y canjes del Club. */
export function ClienteClubDrawer({ abierto, onCerrar, cuentaId, detalle, ocupado, onRefrescar, onAviso, onClienteLocal }) {
  const [clienteQ, setClienteQ] = useState('')
  const [clientes, setClientes] = useState(null)
  const [buscando, setBuscando] = useState(false)
  const [mostrarAlta, setMostrarAlta] = useState(false)
  const [altaNombre, setAltaNombre] = useState('')
  const [altaTel, setAltaTel] = useState('')
  const [altaRun, setAltaRun] = useState('')
  const [altaCorreo, setAltaCorreo] = useState('')
  const [altaWa, setAltaWa] = useState(false)
  const [canjePesosPts, setCanjePesosPts] = useState('')
  const [eligiendo, setEligiendo] = useState(false)
  const club = detalle?.club
  const canjes = catalogoCanjeable(detalle?.catalogo_fidelizacion, club?.saldo_puntos)
  const puedeCanjePesos = canjePesosDisponible(club?.saldo_puntos)

  useEffect(() => {
    setClienteQ('')
    setClientes(null)
    setMostrarAlta(false)
    setAltaNombre('')
    setAltaTel('')
    setAltaRun('')
    setAltaCorreo('')
    setAltaWa(false)
    setCanjePesosPts('')
  }, [cuentaId, abierto])

  useEffect(() => {
    if (!abierto) return
    function onTecla(e) {
      if (e.key === 'Escape') {
        e.preventDefault()
        onCerrar()
      }
    }
    window.addEventListener('keydown', onTecla)
    return () => window.removeEventListener('keydown', onTecla)
  }, [abierto, onCerrar])

  if (!abierto) return null

  async function buscarCliente(e) {
    e?.preventDefault?.()
    const q = clienteQ.trim()
    if (q.length < 2) return
    setBuscando(true)
    try {
      const r = await api(`/cafeteria/clientes?q=${encodeURIComponent(q)}`)
      if (r.estado === 200) setClientes(r.datos)
      else setClientes({ clientes: [], error: mensajeError(r.estado, r.datos) })
    } catch {
      setClientes({ clientes: [], error: 'Sin conexión' })
    } finally {
      setBuscando(false)
    }
  }

  async function vincularFila(fila) {
    const cuerpo = cuerpoVinculoCliente(fila)
    if (!cuerpo) return
    if (!cuentaId) {
      // Ticket de mostrador aún sin cuenta: guardar cliente localmente para el alta implícita.
      onClienteLocal?.(fila)
      onAviso?.({ tipo: 'ok', texto: `Cliente listo: ${fila.nombre || fila.club?.nombre || 'cliente'}. Se vinculará al cobrar.` })
      onCerrar()
      return
    }
    setEligiendo(true)
    try {
      const clave = cuerpo.cliente_id || cuerpo.socio_id
      const r = await accion(`cuenta-cli:${cuentaId}:${clave}`, `/cafeteria/cuentas/${cuentaId}/cliente`, cuerpo)
      if (r.estado === 200) {
        const nom = fila.nombre || fila.club?.nombre || 'cliente'
        onAviso?.({ tipo: 'ok', texto: `Quedó vinculado: ${nom}.` })
        setClientes(null)
        setClienteQ('')
        await onRefrescar?.()
        onCerrar()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
    } catch (e) {
      onAviso?.({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  async function altaYVincular(e) {
    e.preventDefault()
    const nombre = altaNombre.trim()
    const tel = altaTel.trim() ? normalizarTelefonoCl(altaTel) : null
    const runNorm = altaRun.trim() ? normalizarRun(altaRun) : null
    if (nombre.length < 2) return onAviso?.({ tipo: 'error', texto: 'Escribe el nombre del cliente.' })
    if (!tel && !runNorm) {
      return onAviso?.({ tipo: 'error', texto: 'Indica celular o RUN (al menos uno).' })
    }
    if (altaTel.trim() && !tel) return onAviso?.({ tipo: 'error', texto: 'El celular debe ser +56 9 y ocho dígitos.' })
    if (altaRun.trim() && !runNorm) return onAviso?.({ tipo: 'error', texto: 'El RUN no es válido (revisa el dígito verificador).' })
    const cuerpoAlta = cuerpoAltaCliente({
      nombre,
      telefono: tel,
      run: runNorm,
      correo: altaCorreo,
      consentimiento_whatsapp: altaWa,
    })
    const claveAlta = tel || runNorm
    setEligiendo(true)
    try {
      const alta = await accion(`cli-alta:${claveAlta}`, '/cafeteria/clientes', cuerpoAlta)
      if (alta.estado !== 200) {
        onAviso?.({ tipo: 'error', texto: mensajeError(alta.estado, alta.datos) })
        return
      }
      const cid = alta.datos.cliente_id
      if (!cuentaId) {
        onClienteLocal?.({ cliente_id: cid, nombre, ...alta.datos })
        onAviso?.({ tipo: 'ok', texto: `${nombre} quedó en el Club. Se vinculará al cobrar.` })
        setMostrarAlta(false)
        onCerrar()
        return
      }
      const vin = await accion(`cuenta-cli:${cuentaId}:${cid}`, `/cafeteria/cuentas/${cuentaId}/cliente`, { cliente_id: cid })
      if (vin.estado === 200) {
        onAviso?.({ tipo: 'ok', texto: `${nombre} quedó en el Club y en esta cuenta.` })
        setMostrarAlta(false)
        await onRefrescar?.()
        onCerrar()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(vin.estado, vin.datos) })
      }
    } catch (err) {
      onAviso?.({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  async function canjearPesos(e) {
    e?.preventDefault?.()
    if (!cuentaId) return onAviso?.({ tipo: 'error', texto: 'Abre o cobra una cuenta para canjear.' })
    const saldo = Number(club?.saldo_puntos)
    const pts = Number(String(canjePesosPts).replace(/\D/g, ''))
    if (!Number.isFinite(pts) || pts < 200) {
      return onAviso?.({ tipo: 'error', texto: 'El canje en pesos requiere al menos 200 puntos.' })
    }
    if (pts > saldo) return onAviso?.({ tipo: 'error', texto: 'No alcanzan los puntos para ese monto.' })
    setEligiendo(true)
    try {
      const r = await accion(
        `cuenta-canje-pesos:${cuentaId}:${pts}`,
        `/cafeteria/cuentas/${cuentaId}/canje-fidelizacion`,
        { puntos: pts, tipo: 'pesos' },
      )
      if (r.estado === 200) {
        const desc = equivalentePesos(pts)
        onAviso?.({
          tipo: 'ok',
          texto: `Canje en pesos por ${desc.toLocaleString('es-CL')} $. Quedan ${r.datos.saldo_puntos} pts.`,
        })
        setCanjePesosPts('')
        await onRefrescar?.()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
    } catch (err) {
      onAviso?.({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  async function canjear(codigo) {
    if (!cuentaId || !codigo) return
    setEligiendo(true)
    try {
      const r = await accion(`cuenta-canje:${cuentaId}:${codigo}`, `/cafeteria/cuentas/${cuentaId}/canje-fidelizacion`, { codigo })
      if (r.estado === 200) {
        const nom = r.datos.beneficio?.nombre || 'beneficio'
        onAviso?.({ tipo: 'ok', texto: `Canje listo: ${nom}. Quedan ${r.datos.saldo_puntos} pts.` })
        await onRefrescar?.()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
    } catch (e) {
      onAviso?.({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  const lista = clientes?.clientes || []
  const bloqueado = ocupado || eligiendo

  return (
    <div className="pos-modal-fondo" role="presentation" onClick={onCerrar}>
      <div className="pos-modal pos-modal-club" role="dialog" aria-modal="true" aria-label="Cliente y Club" onClick={(e) => e.stopPropagation()}>
        <div className="pos-modal-cabecera">
          <h3>Cliente / Club</h3>
          <button type="button" className="btn-cant" onClick={onCerrar} aria-label="Cerrar">✕</button>
        </div>
        <div className="cliente-cuenta" data-testid="cliente-cobro">
          {club && (
            <p className="fila club-cuenta" data-testid="badge-club-cuenta">
              <span className="insignia ok">{etiquetaClub(club)}</span>
              {club.nombre ? <span className="chico">{club.nombre}</span> : null}
              {detalleSaldoClub(club) ? <span className="chico">{detalleSaldoClub(club)}</span> : null}
              {detalle?.estado === 'abierta' && !detalle?.local && cuentaId && (
                <button type="button" disabled={bloqueado} data-testid="desvincular-cliente-cuenta"
                  onClick={() => desvincularClienteCuenta(cuentaId, onRefrescar, onAviso)}>
                  Desvincular
                </button>
              )}
            </p>
          )}
          <label>Buscar por celular +56 9, RUN o nombre
            <span className="fila" style={{ gap: '.4rem' }}>
              <input value={clienteQ} onChange={(e) => setClienteQ(e.target.value)} placeholder="+56 9 … o nombre" autoComplete="off"
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); buscarCliente(e) } }} />
              <button type="button" onClick={buscarCliente} disabled={bloqueado || clienteQ.trim().length < 2}>
                {buscando ? 'Buscando…' : 'Buscar'}
              </button>
            </span>
          </label>
          {clientes && (
            <ul className="lista chico resultados-cliente">
              {lista.map((c) => (
                <li key={c.cliente_id || c.club?.socio_id}>
                  <button type="button" className="resultado-cliente" disabled={bloqueado} onClick={() => vincularFila(c)}>
                    <span>
                      {c.nombre || 'Sin nombre'}
                      {c.club ? ` · Club ${nombreNivelClub(c.club.nivel)}` : ''}
                      {c.credito ? ` · fiado ${c.credito.autorizado ? '' : '(sin crédito)'}` : ''}
                    </span>
                    <span>
                      {c.club ? `${c.club.saldo_puntos} pts` : identificadorClienteFila(c)}
                      {c.credito ? ` · saldo ${pesos(c.credito.saldo_pendiente_clp)}` : ''}
                    </span>
                  </button>
                </li>
              ))}
              {!lista.length && <li>{clientes.error || 'Sin coincidencias'}</li>}
            </ul>
          )}
          <button type="button" data-testid="nuevo-cliente-club" disabled={bloqueado} onClick={() => setMostrarAlta((v) => !v)}>
            Nuevo cliente / Club
          </button>
          {mostrarAlta && (
            <form className="alta-cliente-caja" onSubmit={altaYVincular}>
              <label>Nombre
                <input value={altaNombre} onChange={(e) => setAltaNombre(e.target.value)} autoComplete="name" required minLength={2} />
              </label>
              <label>Celular +56 9 <span className="chico">(opcional si hay RUN)</span>
                <input type="tel" inputMode="tel" value={altaTel} onChange={(e) => setAltaTel(e.target.value)} placeholder="+56 9 1234 5678" autoComplete="tel" />
              </label>
              <label>RUN <span className="chico">(opcional si hay celular)</span>
                <input value={altaRun} onChange={(e) => setAltaRun(e.target.value)} placeholder="12.345.678-9" autoComplete="off" />
              </label>
              <label>Correo
                <input type="email" value={altaCorreo} onChange={(e) => setAltaCorreo(e.target.value)} autoComplete="email" />
              </label>
              <label className="fila" style={{ alignItems: 'center', gap: '.5rem' }}>
                <input type="checkbox" checked={altaWa} onChange={(e) => setAltaWa(e.target.checked)} />
                Acepto recibir WhatsApp
              </label>
              <button className="primario" disabled={bloqueado}>Inscribir y vincular</button>
            </form>
          )}
          {club && Number(club.saldo_puntos) > 0 && (
            <div className="canje-fidelizacion" data-testid="canje-fidelizacion">
              <h3>Canjear beneficio</h3>
              {canjes.length === 0 ? (
                <p className="chico">Con {club.saldo_puntos} pts todavía no alcanza para un beneficio del catálogo.</p>
              ) : (
                <ul className="lista">
                  {canjes.map((b) => (
                    <li key={b.codigo}>
                      <span>{b.nombre || b.codigo} <span className="chico">· {b.puntos} pts</span></span>
                      <button type="button" disabled={bloqueado || !cuentaId} onClick={() => canjear(b.codigo)}>Canjear</button>
                    </li>
                  ))}
                </ul>
              )}
              {puedeCanjePesos && (
                <form className="canje-pesos" data-testid="canje-pesos" onSubmit={canjearPesos} style={{ marginTop: '.75rem' }}>
                  <p className="chico">Canje en pesos (mín. 200 pts, 1 pt = $5)</p>
                  <span className="fila" style={{ gap: '.4rem', flexWrap: 'wrap' }}>
                    <input
                      inputMode="numeric"
                      value={canjePesosPts}
                      onChange={(e) => setCanjePesosPts(e.target.value.replace(/\D/g, ''))}
                      placeholder="Puntos a canjear"
                      style={{ maxWidth: 140 }}
                    />
                    <span className="chico">
                      {canjePesosPts ? `≈ ${equivalentePesos(Number(canjePesosPts)).toLocaleString('es-CL')} $` : ''}
                    </span>
                    <button type="submit" className="primario" disabled={bloqueado || !cuentaId}>Canjear en $</button>
                  </span>
                </form>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
