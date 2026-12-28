'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, accion, ApiCaida } from '../../lib/api.js'
import { Barra, ResumenEstaciones, useAmbito } from '../../lib/ambito.js'
import { minutosDesde, nombreEstacion, nombreEstado, fechaHoraChile } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { SHELL_V2 } from '../../lib/shell.js'
import { Paginacion } from '../../lib/Paginacion.js'
import {
  ESTACIONES,
  FILTROS_HISTORICO,
  claveComanda,
  clasificarComandas,
  filtrarHistorico,
  formatoAntiguedad,
  leerParametros,
  nivelAntiguedad,
  paginaActivos,
  paginaHistorico,
  porImprimir,
  textoListosAntiguos,
  unirHistorico,
} from '../../lib/cocina.js'

const CADA_MS = 5000
const DEMORA_MIN = 15

// Pantalla de cocina/barra (KDS): Activos (tickets vivos) e Histórico (grilla paginada).
export default function Cocina() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [estacion, setEstacion] = useState('cocina')
  const [comandas, setComandas] = useState([])
  const [historicoApi, setHistoricoApi] = useState([])
  const [error, setError] = useState('')
  const [sinRed, setSinRed] = useState(false)
  const [ahora, setAhora] = useState(Date.now())
  const [cargado, setCargado] = useState(false)
  const [vista, setVista] = useState('activos') // activos | historico
  const [paginaA, setPaginaA] = useState(1)
  const [paginaH, setPaginaH] = useState(1)
  const [filtroH, setFiltroH] = useState('todos')
  const [busquedaH, setBusquedaH] = useState('')
  const [limpiando, setLimpiando] = useState(false)
  const [pantalla, setPantalla] = useState(false)
  const [auto, setAuto] = useState(false)
  const [imprimiendo, setImprimiendo] = useState(null)
  const vistas = useRef(null)
  const cola = useRef([])

  useEffect(() => {
    const p = leerParametros(window.location.search)
    if (p.estacion) setEstacion(p.estacion)
    setPantalla(p.pantalla)
    setAuto(p.autoimprimir)
  }, [])

  useEffect(() => {
    if (!pantalla || !('wakeLock' in navigator)) return undefined
    let cerrojo = null
    const pedir = () => navigator.wakeLock.request('screen').then((w) => { cerrojo = w }).catch(() => {})
    pedir()
    const volver = () => { if (document.visibilityState === 'visible') pedir() }
    document.addEventListener('visibilitychange', volver)
    return () => { document.removeEventListener('visibilitychange', volver); if (cerrojo) cerrojo.release().catch(() => {}) }
  }, [pantalla])

  const cargar = useCallback(async () => {
    if (!sucursal) return
    try {
      const [rPend, rHist] = await Promise.all([
        api(`/cafeteria/sucursales/${sucursal}/estaciones/${estacion}/pendientes`),
        api(`/cafeteria/sucursales/${sucursal}/estaciones/${estacion}/historico`),
      ])
      setSinRed(false)
      if (rPend.estado === 200) {
        setComandas(rPend.datos)
        setCargado(true)
        setError('')
      } else setError(mensajeError(rPend.estado, rPend.datos))
      if (rHist.estado === 200) setHistoricoApi(rHist.datos)
    } catch (e) {
      if (e instanceof ApiCaida) setSinRed(true)
    }
    setAhora(Date.now())
  }, [sucursal, estacion])

  useEffect(() => { vistas.current = null; cola.current = []; setPaginaA(1); setPaginaH(1) }, [sucursal, estacion])
  useEffect(() => {
    if (!cargado) return
    if (vistas.current === null) { vistas.current = new Set(comandas.map(claveComanda)); return }
    const nuevas = porImprimir(comandas, vistas.current)
    nuevas.forEach((c) => vistas.current.add(claveComanda(c)))
    if (auto && nuevas.length) { cola.current.push(...nuevas.map(claveComanda)); if (!imprimiendo) setImprimiendo(cola.current.shift()) }
  }, [comandas, cargado, auto, imprimiendo])
  useEffect(() => {
    if (!imprimiendo) return undefined
    const terminar = () => {
      document.body.classList.remove('imprime-comanda')
      window.removeEventListener('afterprint', terminar)
      setImprimiendo(cola.current.shift() || null)
    }
    window.addEventListener('afterprint', terminar)
    document.body.classList.add('imprime-comanda')
    const t = setTimeout(() => window.print(), 60)
    return () => { clearTimeout(t); window.removeEventListener('afterprint', terminar); document.body.classList.remove('imprime-comanda') }
  }, [imprimiendo])

  useEffect(() => {
    cargar()
    const t = setInterval(cargar, CADA_MS)
    return () => clearInterval(t)
  }, [cargar])

  const { activos, listosAntiguos } = useMemo(() => clasificarComandas(comandas, ahora), [comandas, ahora])
  const filasHist = useMemo(
    () => unirHistorico(listosAntiguos, historicoApi, ahora),
    [listosAntiguos, historicoApi, ahora],
  )
  const filasFiltradas = useMemo(
    () => filtrarHistorico(filasHist, { filtro: filtroH, busqueda: busquedaH }),
    [filasHist, filtroH, busquedaH],
  )
  const infoActivos = useMemo(() => paginaActivos(activos, paginaA), [activos, paginaA])
  const infoHist = useMemo(() => paginaHistorico(filasFiltradas, paginaH), [filasFiltradas, paginaH])
  const rezagados = useMemo(() => filasHist.filter((f) => f.rezagado).length, [filasHist])

  useEffect(() => { setPaginaA(1) }, [activos.length])
  useEffect(() => { setPaginaH(1) }, [filtroH, busquedaH, filasHist.length])

  async function lista(unidadId) {
    let fallo = ''
    try {
      const r = await accion(`preparada:${unidadId}`, `/cafeteria/unidades/${unidadId}/preparada`)
      if (r.estado !== 200) fallo = mensajeError(r.estado, r.datos)
    } catch {
      setSinRed(true)
    }
    await cargar()
    if (fallo) setError(fallo)
  }

  async function entregada(unidadId) {
    let fallo = ''
    try {
      const r = await accion(`entrega:${unidadId}`, `/cafeteria/unidades/${unidadId}/entrega`)
      if (r.estado !== 200) fallo = mensajeError(r.estado, r.datos)
    } catch {
      setSinRed(true)
    }
    await cargar()
    if (fallo) setError(fallo)
  }

  async function entregarFila(fila) {
    for (const id of fila.unidad_ids || []) await entregada(id)
  }

  async function limpiarRezagados() {
    if (!sucursal || limpiando) return
    const n = rezagados
    if (!n) return
    if (!window.confirm(`¿Marcar entregados los ${n} listos rezagados (>24 h) de ${nombreEstacion(estacion)}? Queda registro en auditoría.`)) return
    setLimpiando(true)
    let fallo = ''
    try {
      const r = await accion(
        `rezagados:${sucursal}:${estacion}`,
        `/cafeteria/sucursales/${sucursal}/estaciones/${estacion}/entregar-rezagados`,
      )
      if (r.estado !== 200) fallo = mensajeError(r.estado, r.datos)
    } catch {
      setSinRed(true)
    }
    await cargar()
    setLimpiando(false)
    if (fallo) setError(fallo)
  }

  function irHistorico() {
    setVista('historico')
    setFiltroH('listos')
  }

  const switcherVista = (
    <div className="kds-vista" role="tablist" aria-label="Vista de cocina" data-testid="cocina-vista">
      <button type="button" role="tab" aria-selected={vista === 'activos'} className={vista === 'activos' ? 'primario' : ''}
        data-testid="vista-activos" onClick={() => setVista('activos')}>
        Activos ({activos.length})
      </button>
      <button type="button" role="tab" aria-selected={vista === 'historico'} className={vista === 'historico' ? 'primario' : ''}
        data-testid="vista-historico" onClick={() => setVista('historico')}>
        Histórico ({filasHist.length})
      </button>
    </div>
  )

  const avisoAntiguos = listosAntiguos.length > 0 && vista === 'activos' && (
    <button type="button" className="kds-aviso-antiguos" data-testid="aviso-listos-antiguos" onClick={irHistorico}>
      {textoListosAntiguos(listosAntiguos.length)}
    </button>
  )

  return (
    <>
      {pantalla ? (
        <header className="barra kds-cabecera">
          <h1 className="titulo-pantalla" style={{ margin: 0, fontSize: '1.6rem' }}>{nombreEstacion(estacion)}</h1>
          <span className="chico">{activos.length} {activos.length === 1 ? 'activo' : 'activos'}</span>
          {switcherVista}
          {avisoAntiguos}
          <ResumenEstaciones sucursal={sucursal} />
          <span className="esp" />
          {sinRed && <span className="alerta">Sin conexión</span>}
          <span className="chico">{new Date(ahora).toLocaleTimeString('es-CL', { timeZone: 'America/Santiago', hour: '2-digit', minute: '2-digit' })}</span>
        </header>
      ) : (
        <Barra titulo="Cocina y barra" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir}>
          {!SHELL_V2 && (
            <div className="fila">
              {ESTACIONES.map((e) => (
                <button key={e} className={e === estacion ? 'primario' : ''} onClick={() => { setEstacion(e); setCargado(false) }}>{nombreEstacion(e)}</button>
              ))}
            </div>
          )}
        </Barra>
      )}
      <main className={`pagina pagina-cocina ${pantalla ? 'kds-grande' : ''}`}>
        {!pantalla && <h1 className="titulo-pantalla">Cocina y barra</h1>}
        {!pantalla && (
          <div className="kds-toolbar" data-testid="cocina-toolbar">
            {SHELL_V2 && (
              <div className="pestanas" role="tablist" aria-label="Estación" data-testid="cocina-hojas">
                {ESTACIONES.map((e) => (
                  <button key={e} type="button" role="tab" aria-selected={e === estacion} className={e === estacion ? 'primario' : ''}
                    onClick={() => { setEstacion(e); setCargado(false); window.history.replaceState(null, '', `${window.location.pathname}?estacion=${e}`) }}>{nombreEstacion(e)}</button>
                ))}
              </div>
            )}
            {switcherVista}
            {avisoAntiguos}
          </div>
        )}
        {(errorAmbito || error) && <div className="aviso error" role="alert">{errorAmbito || error}</div>}
        {sinRed && !pantalla && <div className="aviso error" role="status">Sin conexión. Lo que ves puede estar desactualizado; se reintenta solo.</div>}

        {vista === 'activos' && (
          <>
            {cargado && activos.length === 0 && (
              <p className="chico">No hay pedidos activos en {nombreEstacion(estacion).toLowerCase()}.
                {listosAntiguos.length > 0 ? ' Los listos antiguos están en Histórico.' : ''}
              </p>
            )}
            <section className="kds" data-testid="kds-activos">
              {infoActivos.items.map((c) => {
                const min = minutosDesde(c.enviada_en, ahora)
                return (
                  <article key={c.comanda_id} className={`ticket ${min !== null && min >= DEMORA_MIN ? 'demorado' : ''}${imprimiendo === claveComanda(c) ? ' imprimiendo' : ''}`}>
                    <div className="fila" style={{ justifyContent: 'space-between' }}>
                      <h3>{c.mesa_id ? (c.mesa || `Mesa ${c.mesa_id}`) : c.responsable || 'Para llevar'}</h3>
                      <span className={`kds-antiguedad kds-antiguedad-${nivelAntiguedad(min)}`}>
                        {formatoAntiguedad(min)}{c.revision > 1 ? ` · cambio ${c.revision}` : ''}
                      </span>
                      <button type="button" className="no-imprimir" onClick={() => setImprimiendo(claveComanda(c))} aria-label="Imprimir comanda" title="Imprimir comanda">🖨</button>
                    </div>
                    <ul className="lista">
                      {c.unidades.map((u) => (
                        <li key={u.unidad_id}>
                          <span className={`estado-${u.estado}`}>
                            {u.producto}
                            {u.observacion && <span className="chico"> · {u.observacion}</span>}
                            {u.estado !== 'enviada' && <span className="chico"> ({nombreEstado(u.estado)})</span>}
                          </span>
                          {u.estado === 'enviada' && <button className="primario" onClick={() => lista(u.unidad_id)}>Listo</button>}
                          {u.estado === 'preparada' && <button onClick={() => entregada(u.unidad_id)}>Entregado</button>}
                        </li>
                      ))}
                    </ul>
                  </article>
                )
              })}
            </section>
            <Paginacion info={infoActivos} onCambiar={setPaginaA} />
          </>
        )}

        {vista === 'historico' && (
          <section className="kds-historico" data-testid="kds-historico">
            <div className="kds-hist-toolbar">
              <div className="kds-hist-filtros" role="group" aria-label="Filtro de histórico">
                {FILTROS_HISTORICO.map((f) => (
                  <button key={f.id} type="button" className={filtroH === f.id ? 'primario' : ''}
                    data-testid={`filtro-hist-${f.id}`} onClick={() => setFiltroH(f.id)}>{f.etiqueta}</button>
                ))}
              </div>
              <label className="kds-hist-buscar">Buscar
                <input type="search" value={busquedaH} onChange={(e) => setBusquedaH(e.target.value)}
                  placeholder="Pedido, mesa o producto" data-testid="buscar-historico" />
              </label>
              <button type="button" className="kds-hist-bulk" data-testid="limpiar-rezagados"
                disabled={!rezagados || limpiando} onClick={limpiarRezagados}
                title={rezagados ? `Hay ${rezagados} listos con más de 24 h` : 'No hay rezagados'}>
                {limpiando ? 'Marcando…' : `Marcar entregados los rezagados (>24h)${rezagados ? ` · ${rezagados}` : ''}`}
              </button>
            </div>
            {cargado && filasFiltradas.length === 0 && (
              <p className="chico">No hay pedidos en este filtro de histórico.</p>
            )}
            {filasFiltradas.length > 0 && (
              <div className="tabla-scroll kds-hist-tabla">
                <table className="tabla" data-testid="tabla-historico">
                  <thead>
                    <tr>
                      <th>Pedido / Mesa</th>
                      <th>Ítems</th>
                      <th>Estado</th>
                      <th>Antigüedad / Hora</th>
                      <th>Acción</th>
                    </tr>
                  </thead>
                  <tbody>
                    {infoHist.items.map((f) => (
                      <tr key={f.comanda_id}>
                        <td>
                          <strong>{f.comanda_id}</strong>
                          <div className="chico">{f.mesa}</div>
                        </td>
                        <td className="kds-hist-items">{f.itemsTexto || '—'}</td>
                        <td>
                          <span className={`kds-estado-badge estado-${f.estado}`}>{nombreEstado(f.estado)}</span>
                        </td>
                        <td>
                          <span className={`kds-antiguedad kds-antiguedad-${f.nivel}`} data-testid="badge-antiguedad">
                            {f.antiguedad || '—'}
                          </span>
                          {f.iso && <div className="chico">{fechaHoraChile(f.iso)}</div>}
                        </td>
                        <td className="kds-hist-acciones">
                          {f.estado === 'preparada' && f.unidad_ids.length > 0 && (
                            <button type="button" onClick={() => entregarFila(f)}>Entregado</button>
                          )}
                          <button type="button" className="no-imprimir" onClick={() => setImprimiendo(claveComanda(f.comanda))}
                            aria-label="Reimprimir 80mm" title="Reimprimir 80mm">Reimprimir 80mm</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Paginacion info={infoHist} onCambiar={setPaginaH} />
          </section>
        )}
      </main>
    </>
  )
}
