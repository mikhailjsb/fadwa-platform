'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { etiquetaDiferencia, imprimirCorte, MEDIOS_CORTE } from '../../lib/corte.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'

const BASE = '/cafeteria/caja'

/** Panel de Corte X (parcial) y Corte Z (cierre) con vista imprimible 80 mm / A4. */
export function PanelCortes({ sucursal, turnoId, estadoTurno, roles }) {
  const [corte, setCorte] = useState(null)
  const [aviso, setAviso] = useState('')
  const [formato, setFormato] = useState('ticket')
  const [cargando, setCargando] = useState(false)
  const veFinanzas = roles.some((r) => ['administracion', 'finanzas', 'gerencia', 'auditoria', 'caja'].includes(r))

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
      {corte && <VistaCorte corte={corte} />}
    </section>
  )
}

function VistaCorte({ corte }) {
  const medio = corte.por_medio_clp || {}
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

      <div className="corte-imprimible solo-imprimir" aria-hidden="true">
        <h2 style={{ textAlign: 'center', margin: 0 }}>Cafetería Fadwa</h2>
        <p style={{ textAlign: 'center', margin: '.2rem 0' }}><strong>{corte.etiqueta}</strong></p>
        <p className="chico" style={{ textAlign: 'center' }}>
          {corte.fecha_negocio} · {corte.caja} · {corte.abierto_por}
        </p>
        <table className="tabla-corte">
          <tbody>
            <tr><td>Fondo inicial</td><td>{pesos(corte.fondo_inicial_clp)}</td></tr>
            {MEDIOS_CORTE.map(([k, n]) => (
              <tr key={k}><td>{n}</td><td>{pesos(medio[k] || 0)}</td></tr>
            ))}
            <tr><td>Ingresos</td><td>{pesos(corte.ingresos_clp)}</td></tr>
            <tr><td>Egresos</td><td>{pesos(corte.egresos_clp)}</td></tr>
            <tr><td>Retiros</td><td>{pesos(corte.retiros_clp)}</td></tr>
            <tr><td>Ventas</td><td>{corte.cantidad_ventas}</td></tr>
            <tr><td>Ticket promedio</td><td>{pesos(corte.ticket_promedio_clp)}</td></tr>
            <tr><td>Anulaciones</td><td>{pesos(corte.anulaciones_devoluciones_clp)}</td></tr>
            <tr><td><strong>Total ventas</strong></td><td><strong>{pesos(corte.total_ventas_clp)}</strong></td></tr>
            <tr><td>Efectivo esperado</td><td>{pesos(corte.efectivo_esperado_clp)}</td></tr>
            <tr><td>Efectivo contado</td><td>{corte.efectivo_contado_clp == null ? '—' : pesos(corte.efectivo_contado_clp)}</td></tr>
            <tr><td>Arqueo</td><td>{etiquetaDiferencia(corte.diferencia_arqueo_clp)}</td></tr>
          </tbody>
        </table>
        <p className="chico" style={{ textAlign: 'center', marginTop: '.6rem' }}>Documento interno · no tributario</p>
      </div>
    </div>
  )
}

/** Acceso a cortes desde Finanzas / efectivo: lista turnos del día y permite generar X/Z. */
export function CortesDesdeFinanzas({ sucursal, roles }) {
  const [turnos, setTurnos] = useState([])
  const [elegido, setElegido] = useState('')
  useEffect(() => {
    if (!sucursal) return
    api(`${BASE}/${sucursal}/turnos`).then((r) => {
      if (r.estado === 200) setTurnos(r.datos || [])
    }).catch(() => {})
  }, [sucursal])
  const turno = turnos.find((t) => t.turno_id === elegido)
  return (
    <div className="bloque">
      <section className="panel">
        <h2>Cortes X y Z</h2>
        <p className="chico">Elige un turno del día para generar el corte parcial o el de cierre.</p>
        <label>Turno
          <select value={elegido} onChange={(e) => setElegido(e.target.value)} data-testid="turno-corte-finanzas">
            <option value="">Elegir…</option>
            {turnos.map((t) => (
              <option key={t.turno_id} value={t.turno_id}>
                {t.abierto_por} · {new Date(t.abierto_en).toLocaleTimeString('es-CL')} · {t.estado}
              </option>
            ))}
          </select>
        </label>
      </section>
      {elegido && <PanelCortes sucursal={sucursal} turnoId={elegido} estadoTurno={turno?.estado} roles={roles} />}
    </div>
  )
}
