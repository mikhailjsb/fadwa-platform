'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { etiquetaDiferencia, imprimirCorte, MEDIOS_CORTE } from '../../lib/corte.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { useAmbito } from '../../lib/ambito.js'
import { CorteImprimibleFadwa } from './membrete_fadwa.js'

const BASE = '/cafeteria/caja'

/** Panel de Corte X (parcial) y Corte Z (cierre) con vista imprimible 80 mm / A4. */
export function PanelCortes({ sucursal, turnoId, estadoTurno, roles }) {
  const { ambito } = useAmbito()
  const [corte, setCorte] = useState(null)
  const [aviso, setAviso] = useState('')
  const [formato, setFormato] = useState('ticket')
  const [cargando, setCargando] = useState(false)
  const veFinanzas = roles.some((r) => ['administracion', 'finanzas', 'gerencia', 'auditoria', 'caja'].includes(r))
  const empresa = ambito?.empresa || null
  const sucursalInfo = (ambito?.sucursales || []).find((s) => s.sucursal_id === sucursal) || null

  const cargar = useCallback(async (tipo) => {
    if (!turnoId) return
    setCargando(true)
    setAviso('')
    try {
      const r = await api(`${BASE}/turnos/${turnoId}/corte-${tipo}`)
      if (r.estado === 200) setCorte(r.datos)
      else setAviso(mensajeError(r.estado, r.datos))
    } catch {
      setAviso('Sin conexión: no se pudo cargar el corte.')
    } finally {
      setCargando(false)
    }
  }, [turnoId])

  useEffect(() => { setCorte(null) }, [turnoId])

  if (!veFinanzas || !turnoId) return null

  return (
    <section className="panel bloque no-imprimir" data-testid="panel-cortes">
      <h2>Cortes de caja</h2>
      <p className="chico">
        El Corte X es una lectura parcial del turno (no lo cierra). El Corte Z es el documento del cierre
        definitivo, cuando el turno ya está cerrado.
      </p>
      <div className="fila" style={{ flexWrap: 'wrap', gap: '.5rem' }}>
        <button type="button" className="primario" disabled={cargando} onClick={() => cargar('x')} data-testid="btn-corte-x">
          Generar Corte X
        </button>
        <button type="button" disabled={cargando || estadoTurno !== 'cerrado'} onClick={() => cargar('z')} data-testid="btn-corte-z"
          title={estadoTurno !== 'cerrado' ? 'Cierra el turno primero' : ''}>
          Generar Corte Z
        </button>
        {corte && (
          <>
            <label className="chico" style={{ display: 'flex', alignItems: 'center', gap: '.35rem' }}>
              Formato
              <select value={formato} onChange={(e) => setFormato(e.target.value)} aria-label="Formato de impresión">
                <option value="ticket">Térmico 80 mm</option>
                <option value="a4">Carta / A4</option>
              </select>
            </label>
            <button type="button" className="primario" onClick={() => imprimirCorte(formato)} data-testid="btn-imprimir-corte">
              Imprimir
            </button>
            <a className="boton" href={urlApi(`${BASE}/turnos/${turnoId}/corte-${corte.tipo_corte}?formato=xlsx`)} download>
              Excel
            </a>
            <a className="boton" href={urlApi(`${BASE}/turnos/${turnoId}/corte-${corte.tipo_corte}?formato=pdf`)} download>
              PDF
            </a>
          </>
        )}
      </div>
      {aviso && <p className="alerta chico" role="alert">{aviso}</p>}
      {corte && <VistaCorte corte={corte} empresa={empresa} sucursalInfo={sucursalInfo} />}
    </section>
  )
}

function VistaCorte({ corte, empresa, sucursalInfo }) {
  const medio = corte.por_medio_clp || {}
  const filasImpresion = [
    ['Fondo inicial', pesos(corte.fondo_inicial_clp)],
    ...MEDIOS_CORTE.map(([k, n]) => [n, pesos(medio[k] || 0)]),
    ['Ingresos', pesos(corte.ingresos_clp)],
    ['Egresos', pesos(corte.egresos_clp)],
    ['Retiros', pesos(corte.retiros_clp)],
    ['Ventas', String(corte.cantidad_ventas)],
    ['Ticket promedio', pesos(corte.ticket_promedio_clp)],
    ['Anulaciones', pesos(corte.anulaciones_devoluciones_clp)],
    ['Total ventas', pesos(corte.total_ventas_clp)],
    ['Efectivo esperado', pesos(corte.efectivo_esperado_clp)],
    ['Efectivo contado', corte.efectivo_contado_clp == null ? '—' : pesos(corte.efectivo_contado_clp)],
    ['Arqueo', etiquetaDiferencia(corte.diferencia_arqueo_clp)],
  ]
  // N.º turno / apertura / cierre / firmas viven en CorteImprimibleFadwa (sin duplicar abierto_por).
  return (
    <div className="corte-caja" data-testid="vista-corte">
      <div className="corte-pantalla">
        <h3>{corte.etiqueta}</h3>
        <p className="chico">
          {corte.fecha_negocio} · caja {corte.caja} · {corte.abierto_por}
          {corte.cerrado_en ? ` · cerrado ${new Date(corte.cerrado_en).toLocaleString('es-CL')}` : ' · turno abierto'}
        </p>
        <div className="tabla-scroll"><table className="tabla">
          <tbody>
            <tr><td>Fondo inicial</td><td>{pesos(corte.fondo_inicial_clp)}</td></tr>
            {MEDIOS_CORTE.map(([k, n]) => (
              <tr key={k}><td>{n}</td><td>{pesos(medio[k] || 0)}</td></tr>
            ))}
            <tr><td>Ingresos de caja</td><td>{pesos(corte.ingresos_clp)}</td></tr>
            <tr><td>Egresos de caja</td><td>{pesos(corte.egresos_clp)}</td></tr>
            <tr><td>Retiros</td><td>{pesos(corte.retiros_clp)}</td></tr>
            <tr><td>Cantidad de ventas</td><td>{corte.cantidad_ventas}</td></tr>
            <tr><td>Ticket promedio</td><td>{pesos(corte.ticket_promedio_clp)}</td></tr>
            <tr><td>Anulaciones / devoluciones</td><td>{pesos(corte.anulaciones_devoluciones_clp)}</td></tr>
            <tr><th>Total ventas</th><th>{pesos(corte.total_ventas_clp)}</th></tr>
            <tr><td>Efectivo esperado</td><td>{pesos(corte.efectivo_esperado_clp)}</td></tr>
            <tr><td>Efectivo contado</td><td>{corte.efectivo_contado_clp == null ? '—' : pesos(corte.efectivo_contado_clp)}</td></tr>
            <tr><td>Diferencia de arqueo</td><td className={corte.diferencia_arqueo_clp ? 'alerta' : ''}>
              {etiquetaDiferencia(corte.diferencia_arqueo_clp)}
            </td></tr>
          </tbody>
        </table></div>
      </div>

      <CorteImprimibleFadwa
        corte={corte}
        empresa={empresa}
        sucursal={sucursalInfo}
        filas={filasImpresion}
      />
    </div>
  )
}

/** Acceso a cortes desde Finanzas / efectivo: lista turnos del día y permite generar X/Z. */
export function CortesDesdeFinanzas({ sucursal, roles }) {
  const hoy = new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
  const [fecha, setFecha] = useState(hoy)
  const [turnos, setTurnos] = useState(null) // null: cargando
  const [error, setError] = useState('')
  const [elegido, setElegido] = useState('')
  useEffect(() => {
    if (!sucursal || !fecha) return undefined
    let vigente = true
    setTurnos(null); setError(''); setElegido('')
    api(`${BASE}/${sucursal}/turnos?desde=${fecha}&hasta=${fecha}`).then((r) => {
      if (!vigente) return
      if (r.estado === 200) setTurnos(r.datos || [])
      else { setTurnos([]); setError(mensajeError(r.estado, r.datos)) }
    }).catch(() => { if (vigente) { setTurnos([]); setError('Sin conexión: no se pudieron cargar los turnos.') } })
    return () => { vigente = false }
  }, [sucursal, fecha])
  const turno = (turnos || []).find((t) => t.turno_id === elegido)
  return (
    <div className="bloque">
      <section className="panel">
        <h2>Cortes X y Z</h2>
        <p className="chico">Elige el día y el turno para generar el corte parcial (X) o el de cierre (Z).</p>
        <div className="fila-campos">
          <label>Día
            <input type="date" value={fecha} max={hoy} onChange={(e) => setFecha(e.target.value || hoy)} data-testid="fecha-corte-finanzas" />
          </label>
          <label>Turno
            <select value={elegido} onChange={(e) => setElegido(e.target.value)} disabled={!turnos || turnos.length === 0} data-testid="turno-corte-finanzas">
              <option value="">{turnos === null ? 'Cargando…' : turnos.length ? 'Elegir…' : 'Sin turnos'}</option>
              {(turnos || []).map((t) => (
                <option key={t.turno_id} value={t.turno_id}>
                  Caja {t.caja || 1} · {t.abierto_por} · {new Date(t.abierto_en).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit' })} · {t.estado === 'cerrado' ? 'cerrado' : 'abierto'}
                </option>
              ))}
            </select>
          </label>
        </div>
        {error && <p className="alerta chico" role="alert">{error}</p>}
        {turnos && turnos.length === 0 && !error && <p className="chico">No hubo turnos de caja ese día.</p>}
      </section>
      {elegido && <PanelCortes sucursal={sucursal} turnoId={elegido} estadoTurno={turno?.estado} roles={roles} />}
    </div>
  )
}
