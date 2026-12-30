'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { etiquetaDisponibilidad } from '../../lib/gestion.js'
import { puedeVerCostos } from '../../lib/roles.js'
import { useAmbito } from '../../lib/ambito.js'
import { paginar } from '../../lib/paginar.js'
import { Paginacion } from './paginacion.js'
import { AlertasMargen } from './alertas_margen.js'
import { metricasClub, nombreCanal, nombreNivelClub } from '../../lib/clientes.js'

const BASE = '/cafeteria/inteligencia'

// Inteligencia comercial interna y estadísticas (sin descuentos ni devoluciones en D-14).
export function PanelInteligencia({ sucursal }) {
  const { ambito } = useAmbito()
  const veCostos = puedeVerCostos(ambito?.roles || [])
  const hoy = new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
  const [desde, setDesde] = useState(hoy)
  const [hasta, setHasta] = useState(hoy)
  const [canal, setCanal] = useState('')
  const [agrupar, setAgrupar] = useState('dia')
  const [comercial, setComercial] = useState(null)
  const [d14, setD14] = useState(null)
  const [resumen, setResumen] = useState(null)
  const [paginaRanking, setPaginaRanking] = useState(1)

  const cargar = useCallback(async () => {
    if (!sucursal) return
    const q1 = new URLSearchParams({ desde, hasta, ...(canal ? { canal } : {}) })
    const q2 = new URLSearchParams({ desde, hasta, agrupar_por: agrupar })
    const [r1, r2, r3] = await Promise.all([
      api(`${BASE}/sucursales/${sucursal}/comercial?${q1}`).catch(() => null),
      api(`${BASE}/sucursales/${sucursal}/estadisticas?${q2}`).catch(() => null),
      api(`${BASE}/sucursales/${sucursal}/resumen-diario`).catch(() => null),
    ])
    if (r1 && r1.estado === 200) { setComercial(r1.datos); setPaginaRanking(1) }
    if (r2 && r2.estado === 200) setD14(r2.datos)
    if (r3 && r3.estado === 200) setResumen(r3.datos)
  }, [sucursal, desde, hasta, canal, agrupar])

  useEffect(() => { cargar() }, [cargar])

  const qExport = new URLSearchParams({ desde, hasta, ...(canal ? { canal } : {}) })
  const csvHref = urlApi(`${BASE}/sucursales/${sucursal}/exportar.csv?${qExport}`)
  const xlsxHref = urlApi(`${BASE}/sucursales/${sucursal}/exportar.xlsx?${qExport}`)
  const pdfHref = urlApi(`${BASE}/sucursales/${sucursal}/exportar.pdf?${qExport}`)

  return (
    <div className="bloque">
      {resumen && <ResumenDiario resumen={resumen} />}

      <section className="panel bloque">
        <h2>{veCostos ? 'Ventas, márgenes y disponibilidad' : 'Ventas y disponibilidad'}</h2>
        <p className="chico">
          Precios{veCostos ? ' y costos' : ''} históricos congelados al momento de cada venta. La cobranza diferida de crédito se muestra aparte y
          nunca se suma como venta nueva.
        </p>
        <div className="campos campos-en-fila">
          <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>Hasta<input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
          <label>Canal
            <select value={canal} onChange={(e) => setCanal(e.target.value)}>
              <option value="">Todos (excl. crédito)</option>
              <option value="pos">POS caja</option>
              <option value="qr_publico">QR / Web</option>
              <option value="virtual">Cuenta virtual</option>
              <option value="credito">Crédito empresarial</option>
            </select>
          </label>
          <div className="fila" style={{ flexWrap: 'wrap', gap: '.5rem' }}>
            <button className="primario" onClick={cargar}>Actualizar</button>
            <a className="boton" href={csvHref} download={`inteligencia_${sucursal}_${desde}_${hasta}.csv`}>CSV</a>
            <a className="boton" href={xlsxHref} download>Excel</a>
            <a className="boton" href={pdfHref} download>PDF</a>
          </div>
        </div>

        {veCostos && <AlertasMargen sucursal={sucursal} />}

        {comercial && metricasClub(comercial) && <MetricasClubCompactas datos={comercial} />}

        {comercial && (
          <>
            <p>
              Ventas netas <strong>{pesos(comercial.totales.ventas_netas_clp)}</strong> ({comercial.totales.unidades_netas} u)
              {' '}· Devoluciones <strong>{pesos(comercial.totales.devoluciones_clp)}</strong> ({comercial.totales.unidades_devueltas} u)
              {veCostos && <>{' '}· Margen ref. <strong>{comercial.totales.margen_contribucion_ref_clp === null ? 'parcial' : pesos(comercial.totales.margen_contribucion_ref_clp)}</strong></>}
              {' '}· Cobranza diferida (aparte) <strong>{pesos(comercial.totales.cobranza_diferida_clp)}</strong>
              {' '}· Merma <strong>{comercial.totales.merma_unidades}</strong>
            </p>
            {veCostos && (
              <p className="chico">
                Cobertura de costos: {comercial.metadatos.cobertura_costo_pct != null ? `${comercial.metadatos.cobertura_costo_pct}%` : 'sin ventas en el período'} · Denominador: {comercial.metadatos.denominador}
                {comercial.metadatos.datos_faltantes.length > 0 && (
                  <span className="alerta"> · Faltantes: {comercial.metadatos.datos_faltantes.join(', ')}</span>
                )}
              </p>
            )}
            <div className="tabla-scroll"><table className="tabla">
              <thead>
                <tr>
                  <th>#</th><th>Producto</th><th>Netas (u / $)</th>
                  {veCostos && <th>Costo / Margen</th>}
                  <th>Rotación/día</th><th>Disponibilidad</th>
                </tr>
              </thead>
              <tbody>
                {paginar(comercial.ranking, paginaRanking, 8).items.map((r) => (
                  <tr key={r.producto_id}>
                    <td>{r.posicion}</td>
                    <td><strong>{r.nombre}</strong><div className="chico">{r.estacion} · brutas {r.unidades_brutas} / dev. {r.unidades_devueltas}</div></td>
                    <td>{r.unidades_netas} u · {pesos(r.ventas_netas_clp)}</td>
                    {veCostos && (
                      <td className="chico">
                        {r.costo_historico_clp === null ? 'sin costo' : `${pesos(r.costo_historico_clp)} / ${pesos(r.margen_contribucion_ref_clp)} (${r.margen_contribucion_pct}%)`}
                      </td>
                    )}
                    <td>{r.rotacion_diaria}</td>
                    <td className={r.disponibilidad === 'quiebre_stock' ? 'alerta' : ''}>
                      {etiquetaDisponibilidad(r.disponibilidad)}
                      {r.insumos_sin_stock?.length > 0 && <div className="chico">Sin stock: {r.insumos_sin_stock.join(', ')}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            <Paginacion info={paginar(comercial.ranking, paginaRanking, 8)} onCambiar={setPaginaRanking} testId="paginacion-ranking" />
          </>
        )}
      </section>

      <section className="panel bloque">
        <h3>Estadísticas de ventas (sin descuentos ni devoluciones)</h3>
        <div className="campos">
          <label>Agrupar por
            <select value={agrupar} onChange={(e) => setAgrupar(e.target.value)}>
              <option value="dia">Día</option>
              <option value="semana">Semana</option>
              <option value="mes">Mes</option>
              <option value="hora">Hora (Chile)</option>
              <option value="tipo">Tipo / estación</option>
            </select>
          </label>
        </div>
        {d14 && (
          <>
            <p className="chico">
              Total bruto: <strong>{d14.totales.unidades} unidades · {pesos(d14.totales.ventas_clp)}</strong>
            </p>
            {d14.series.length > 0 ? (
              <div className="tabla-scroll"><table className="tabla">
                <thead><tr><th>Período / tipo</th><th>Unidades</th><th>Ventas brutas CLP</th></tr></thead>
                <tbody>
                  {d14.series.map((s) => (
                    <tr key={s.clave}><td>{s.clave}</td><td>{s.unidades}</td><td>{pesos(s.ventas_clp)}</td></tr>
                  ))}
                </tbody>
              </table></div>
            ) : <p className="chico">Sin ventas liquidadas en el período seleccionado.</p>}
          </>
        )}
      </section>
    </div>
  )
}

function MetricasClubCompactas({ datos }) {
  const m = metricasClub(datos)
  if (!m) return null
  const canales = m.canales || {}
  return (
    <section className="bloque" data-testid="inteligencia-club" style={{ margin: '.8rem 0' }}>
      <h3>Club Fadwa</h3>
      <div className="senales-dia">
        <div>
          <strong>Ticket Club vs nuevos</strong>
          <div>{m.ticket_club_clp != null ? pesos(m.ticket_club_clp) : '—'} · {m.ticket_nuevos_clp != null ? pesos(m.ticket_nuevos_clp) : '—'}</div>
          <span className="chico">Club / clientes nuevos</span>
        </div>
        <div>
          <strong>% ventas Club</strong>
          <div>{m.pct_ventas_club != null ? `${m.pct_ventas_club}%` : '—'}</div>
          <span className="chico">{m.ventas_club ?? '—'} ventas Club · {m.ventas_nuevos ?? '—'} nuevas</span>
        </div>
        <div>
          <strong>Tasa de recurrencia</strong>
          <div>{m.tasa_recurrencia_pct != null ? `${m.tasa_recurrencia_pct}%` : '—'}</div>
          <span className="chico">socios con 2 o más visitas</span>
        </div>
        {m.canales && (
          <div>
            <strong>Canales</strong>
            <div className="chico">
              {nombreCanal('salon')} {canales.salon ?? 0} · {nombreCanal('mostrador')} {canales.mostrador ?? 0} · {nombreCanal('web')} {canales.web ?? 0}
            </div>
          </div>
        )}
      </div>
      {m.top_clientes.length > 0 && (
        <ul className="lista chico" style={{ marginTop: '.6rem' }}>
          {m.top_clientes.slice(0, 5).map((c) => (
            <li key={c.socio_id || c.cliente_id || c.nombre}>
              <span>{c.nombre || 'Socio Club'}{c.nivel ? ` · ${nombreNivelClub(c.nivel)}` : ''}</span>
              <span>{c.visitas ?? 0} vis. · {pesos(c.gasto_clp)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function ResumenDiario({ resumen }) {
  const delta = resumen.delta_vs_promedio_clp || 0
  return (
    <section className="panel resumen-diario" data-testid="resumen-diario">
      <h2>Resumen del día</h2>
      <p className="chico">{resumen.fecha}</p>
      <div className="senales-dia">
        <div>
          <strong>Venta del día</strong>
          <div>{pesos(resumen.venta_dia_clp)}</div>
          <span className="chico">Promedio 7 días {pesos(resumen.promedio_semana_clp)}
            {' '}({delta >= 0 ? '+' : ''}{pesos(delta)})</span>
        </div>
        <div>
          <strong>Hora punta</strong>
          <div>{resumen.hora_punta ? resumen.hora_punta.hora : '—'}</div>
          <span className="chico">{resumen.hora_punta ? pesos(resumen.hora_punta.ventas_clp) : 'Sin datos'}</span>
        </div>
        <div>
          <strong>Top 5</strong>
          <ul className="chico" style={{ margin: '.2rem 0 0', paddingLeft: '1.1rem' }}>
            {(resumen.top5 || []).length === 0 && <li>Sin ventas aún</li>}
            {(resumen.top5 || []).map((p) => <li key={p.producto_id}>{p.nombre} ({p.unidades_netas})</li>)}
          </ul>
        </div>
        <div>
          <strong>Stock bajo / quiebre</strong>
          <ul className="chico" style={{ margin: '.2rem 0 0', paddingLeft: '1.1rem' }}>
            {(resumen.quiebres_stock || []).length === 0 && <li>Sin alertas</li>}
            {(resumen.quiebres_stock || []).slice(0, 5).map((p) => <li key={p.producto_id}>{p.nombre}</li>)}
          </ul>
        </div>
        <div>
          <strong>Mermas del día</strong>
          <div>{resumen.mermas_dia?.unidades ?? 0} u</div>
          <span className="chico">{resumen.mermas_dia?.movimientos ?? 0} movimientos</span>
        </div>
      </div>
    </section>
  )
}
