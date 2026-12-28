'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { CANALES_SALON, canalesSalonDesde, metricasClub, nombreCanal, nombreNivelClub } from '../../lib/clientes.js'

const BASE = '/cafeteria/inteligencia'

function fechaChileHoy() {
  return new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
}

function haceDias(n) {
  const d = new Date()
  d.setDate(d.getDate() - n)
  return d.toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
}

function nivelCalor(valor, maximo) {
  if (!maximo || !valor) return 0
  const r = valor / maximo
  if (r >= 0.85) return 5
  if (r >= 0.65) return 4
  if (r >= 0.45) return 3
  if (r >= 0.25) return 2
  return 1
}

function muestraNota(m) {
  if (!m) return null
  return m.suficiente
    ? `n=${m.n}`
    : `muestra inicial (n=${m.n})`
}

// Dashboard de ciencia de datos del salón: permanencia, rotación, Club y equipo.
export function PanelInteligenciaSalon({ sucursal }) {
  const hoy = fechaChileHoy()
  const [desde, setDesde] = useState(haceDias(6))
  const [hasta, setHasta] = useState(hoy)
  const [turno, setTurno] = useState('todo')
  const [zona, setZona] = useState('')
  const [datos, setDatos] = useState(null)
  const [cargando, setCargando] = useState(false)
  const [hoja, setHoja] = useState('resumen')

  const cargar = useCallback(async () => {
    if (!sucursal) return
    setCargando(true)
    const q = new URLSearchParams({
      desde, hasta,
      ...(turno && turno !== 'todo' ? { turno } : {}),
      ...(zona ? { zona } : {}),
    })
    try {
      const r = await api(`${BASE}/sucursales/${sucursal}/salon?${q}`)
      if (r.estado === 200) setDatos(r.datos)
      else setDatos(null)
    } catch {
      setDatos(null)
    } finally {
      setCargando(false)
    }
  }, [sucursal, desde, hasta, turno, zona])

  useEffect(() => { cargar() }, [cargar])

  function preset(dias) {
    setDesde(dias === 0 ? hoy : haceDias(dias - 1))
    setHasta(hoy)
  }

  const qExport = new URLSearchParams({
    desde, hasta,
    ...(turno && turno !== 'todo' ? { turno } : {}),
    ...(zona ? { zona } : {}),
  })
  const csvHref = urlApi(`${BASE}/sucursales/${sucursal}/salon/exportar.csv?${qExport}`)
  const xlsxHref = urlApi(`${BASE}/sucursales/${sucursal}/salon/exportar.xlsx?${qExport}`)
  const csvVisitasHref = urlApi(`${BASE}/sucursales/${sucursal}/salon/exportar-visitas.csv?${qExport}`)
  const jsonVisitasHref = urlApi(`${BASE}/sucursales/${sucursal}/salon/exportar-visitas.json?${qExport}`)
  const k = datos?.kpis
  const calor = datos?.mapa_calor
  const clubM = metricasClub(datos)
  const revpash = k?.revpash_clp ?? k?.venta_hora_mesa_clp
  const revpashFallback = k?.revpash_clp == null && k?.venta_hora_mesa_clp != null
  const canalesPeriodo = canalesSalonDesde(datos?.canales || k?.canales || datos?.fidelizacion?.canales || clubM?.canales)

  return (
    <div className="bloque" data-testid="inteligencia-salon">
      <section className="panel bloque">
        <h2>Inteligencia de salón</h2>
        <p className="chico">
          Permanencia, rotación por zona y franja, ticket y Club Fadwa frente a clientes nuevos.
          Los tiempos se muestran como mediana (p50) y p90. Si la muestra es chica, lo avisamos.
        </p>
        <div className="campos campos-en-fila">
          <div className="fila" style={{ flexWrap: 'wrap', gap: '.45rem' }}>
            <button type="button" onClick={() => preset(0)}>Hoy</button>
            <button type="button" onClick={() => preset(7)}>7 días</button>
            <button type="button" onClick={() => preset(30)}>30 días</button>
          </div>
          <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>Hasta<input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
          <label>Turno
            <select value={turno} onChange={(e) => setTurno(e.target.value)}>
              <option value="todo">Todo el día</option>
              <option value="manana">Mañana (06–12)</option>
              <option value="tarde">Tarde (12–18)</option>
              <option value="noche">Noche (18–24)</option>
            </select>
          </label>
          <label>Zona
            <select value={zona} onChange={(e) => setZona(e.target.value)}>
              <option value="">Todas</option>
              {(datos?.por_zona || []).map((z) => (
                <option key={z.zona} value={z.zona}>{z.zona}</option>
              ))}
            </select>
          </label>
          <div className="fila" style={{ flexWrap: 'wrap', gap: '.5rem' }}>
            <button className="primario" onClick={cargar} disabled={cargando}>
              {cargando ? 'Cargando…' : 'Actualizar'}
            </button>
            <a className="boton" href={csvHref} download={`salon_${sucursal}_${desde}_${hasta}.csv`}>CSV</a>
            <a className="boton" href={xlsxHref} download>Excel</a>
            <a className="boton" href={csvVisitasHref} download={`visitas_salon_${sucursal}_${desde}_${hasta}.csv`} data-testid="exportar-visitas-csv">CSV visitas</a>
            <a className="boton" href={jsonVisitasHref} download={`visitas_salon_${sucursal}_${desde}_${hasta}.json`} data-testid="exportar-visitas-json">JSON visitas</a>
          </div>
        </div>
      </section>

      <div className="pestanas pestanas-sub" role="tablist" aria-label="Vistas de inteligencia de salón" data-testid="salon-hojas">
        {[['resumen', 'Resumen'], ['zonas', 'Zonas, mesas y equipo'], ['calor', 'Mapa de calor']].map(([id, nombre]) => (
          <button key={id} type="button" role="tab" aria-selected={hoja === id} className={hoja === id ? 'primario' : ''} onClick={() => setHoja(id)}>{nombre}</button>
        ))}
      </div>

      {hoja === 'resumen' && k && (
        <section className="panel resumen-diario" data-testid="kpis-salon">
          <h2>Indicadores del período</h2>
          <p className="chico">{datos.periodo.desde} → {datos.periodo.hasta} · {muestraNota(k.muestra)}</p>
          <div className="senales-dia">
            <div>
              <strong>RevPASH</strong>
              <div>{revpash != null ? pesos(revpash) : '—'}</div>
              <span className="chico">
                {revpashFallback ? 'venta por hora-mesa · ' : ''}venta total {pesos(k.venta_total_clp)}
              </span>
            </div>
            <div>
              <strong>Ticket por persona</strong>
              <div>{k.ticket_persona_clp != null ? pesos(k.ticket_persona_clp) : '—'}</div>
              <span className="chico">
                promedio mesa {k.ticket_promedio_clp != null ? pesos(k.ticket_promedio_clp) : '—'}
                {' · '}cobertura {k.cobertura_comensales_pct != null ? `${k.cobertura_comensales_pct}%` : '—'}
              </span>
            </div>
            <div>
              <strong>Servicio p50 / p90</strong>
              <div>
                {k.servicio_p50_min != null ? `${k.servicio_p50_min}` : '—'}
                {' / '}
                {k.servicio_p90_min != null ? `${k.servicio_p90_min}` : '—'} min
              </div>
              <span className="chico">
                permanencia {k.permanencia_p50_min ?? '—'} / {k.permanencia_p90_min ?? '—'} min
              </span>
            </div>
            <div>
              <strong>% Club Fadwa</strong>
              <div>{k.pct_club != null ? `${k.pct_club}%` : '—'}</div>
              <span className="chico">sobre visitas con mesa</span>
            </div>
          </div>
        </section>
      )}

      {hoja === 'resumen' && datos?.insights?.length > 0 && (
        <section className="panel bloque">
          <h3>Lecturas del período</h3>
          {datos.insights.map((ins, i) => (
            <p key={i} className="insight-salon chico">{ins.texto}</p>
          ))}
        </section>
      )}

      {hoja === 'zonas' && datos?.por_zona && (
        <section className="panel bloque">
          <h3>Comparativa por zona</h3>
          <div className="tabla-scroll"><table className="tabla">
            <thead>
              <tr>
                <th>Zona</th><th>Visitas</th><th>Venta</th><th>$/hora-mesa</th>
                <th>Permanencia</th><th>Ticket</th><th>Muestra</th>
              </tr>
            </thead>
            <tbody>
              {datos.por_zona.map((z) => (
                <tr key={z.zona}>
                  <td><strong>{z.zona}</strong></td>
                  <td>{z.visitas}</td>
                  <td>{pesos(z.venta_clp)}</td>
                  <td>{z.venta_hora_mesa_clp != null ? pesos(z.venta_hora_mesa_clp) : '—'}</td>
                  <td>{z.permanencia_media_min != null ? `${z.permanencia_media_min} min` : '—'}</td>
                  <td>{z.ticket_promedio_clp != null ? pesos(z.ticket_promedio_clp) : '—'}</td>
                  <td className="chico">{muestraNota(z.muestra)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}

      {hoja === 'calor' && calor && (
        <section className="panel bloque">
          <h3>Mapa de calor · día × hora</h3>
          <p className="chico">Rotación de mesas liquidadas. Intensidad = cantidad de visitas en esa franja.</p>
          <div className="tabla-scroll">
            <table className="mapa-calor" aria-label="Mapa de calor del salón">
              <thead>
                <tr>
                  <th>Día</th>
                  {calor.horas.filter((h) => h >= 8 && h <= 22).map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {calor.dias.map((dia, di) => (
                  <tr key={dia}>
                    <th scope="row">{dia}</th>
                    {calor.horas.filter((h) => h >= 8 && h <= 22).map((h) => {
                      const v = calor.valores[di][h]
                      return (
                        <td key={h} className={`calor-${nivelCalor(v, calor.maximo)}`} title={`${v} visitas`}>
                          {v || ''}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {hoja === 'resumen' && canalesPeriodo && (
        <section className="panel bloque" data-testid="canales-salon">
          <h3>Canales del período</h3>
          <div className="senales-dia">
            {CANALES_SALON.map((c) => (
              <div key={c}>
                <strong>{nombreCanal(c)}</strong>
                <div>{canalesPeriodo[c] ?? 0}</div>
                <span className="chico">visitas</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {hoja === 'resumen' && datos?.fidelizacion && (
        <section className="panel bloque" data-testid="inteligencia-salon-club">
          <h3>Club Fadwa y clientes nuevos</h3>
          <div className="senales-dia">
            <div>
              <strong>Visitas Club</strong>
              <div>{datos.fidelizacion.visitas_club}</div>
              <span className="chico">ticket {datos.fidelizacion.ticket_club_clp != null ? pesos(datos.fidelizacion.ticket_club_clp) : '—'}</span>
            </div>
            <div>
              <strong>Visitas nuevos</strong>
              <div>{datos.fidelizacion.visitas_nuevos}</div>
              <span className="chico">ticket {datos.fidelizacion.ticket_nuevos_clp != null ? pesos(datos.fidelizacion.ticket_nuevos_clp) : '—'}</span>
            </div>
            <div>
              <strong>Recompra en el período</strong>
              <div>
                {datos.fidelizacion.recompra_30d?.pct_recurrentes != null
                  ? `${datos.fidelizacion.recompra_30d.pct_recurrentes}%`
                  : '—'}
              </div>
              <span className="chico">
                {datos.fidelizacion.recompra_30d?.socios_recurrentes ?? 0} de{' '}
                {datos.fidelizacion.recompra_30d?.socios_con_visita ?? 0} socios
              </span>
            </div>
            {clubM && (
              <>
                <div>
                  <strong>% ventas Club</strong>
                  <div>{clubM.pct_ventas_club != null ? `${clubM.pct_ventas_club}%` : '—'}</div>
                  <span className="chico">sobre ventas del período</span>
                </div>
                <div>
                  <strong>Tasa de recurrencia</strong>
                  <div>{clubM.tasa_recurrencia_pct != null ? `${clubM.tasa_recurrencia_pct}%` : '—'}</div>
                  <span className="chico">socios que volvieron</span>
                </div>
              </>
            )}
          </div>
          {(clubM?.top_clientes || []).length > 0 && (
            <ul className="lista chico" style={{ marginTop: '.7rem' }}>
              {clubM.top_clientes.slice(0, 5).map((c) => (
                <li key={c.socio_id || c.nombre}>
                  <span>{c.nombre || 'Socio Club'}{c.nivel ? ` · ${nombreNivelClub(c.nivel)}` : ''}</span>
                  <span>{c.visitas ?? 0} vis. · {pesos(c.gasto_clp)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {hoja === 'zonas' && datos?.equipo && (
        <section className="panel bloque">
          <h3>Equipo · mesas atendidas</h3>
          <div className="tabla-scroll"><table className="tabla">
            <thead>
              <tr>
                <th>Persona</th><th>Mesas</th><th>Venta</th><th>Ticket</th><th>Respuesta p50</th><th>Muestra</th>
              </tr>
            </thead>
            <tbody>
              {datos.equipo.map((e) => (
                <tr key={e.usuario_id || 'sin'}>
                  <td><strong>{e.nombre}</strong></td>
                  <td>{e.mesas_atendidas}</td>
                  <td>{pesos(e.venta_clp)}</td>
                  <td>{pesos(e.ticket_promedio_clp)}</td>
                  <td>{e.respuesta_p50_min != null ? `${e.respuesta_p50_min} min` : '—'}</td>
                  <td className="chico">{muestraNota(e.muestra)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}

      {hoja === 'zonas' && datos?.ranking_mesas?.length > 0 && (
        <section className="panel bloque">
          <h3>Ranking de mesas</h3>
          <div className="tabla-scroll"><table className="tabla">
            <thead>
              <tr>
                <th>#</th><th>Mesa</th><th>Zona</th><th>Visitas</th><th>Venta</th><th>Ticket</th><th>Permanencia</th>
              </tr>
            </thead>
            <tbody>
              {datos.ranking_mesas.slice(0, 15).map((m, i) => (
                <tr key={m.mesa_id}>
                  <td>{i + 1}</td>
                  <td><strong>{m.nombre}</strong></td>
                  <td>{m.zona}</td>
                  <td>{m.visitas}</td>
                  <td>{pesos(m.venta_clp)}</td>
                  <td>{pesos(m.ticket_promedio_clp)}</td>
                  <td>{m.permanencia_media_min != null ? `${m.permanencia_media_min} min` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}
    </div>
  )
}
