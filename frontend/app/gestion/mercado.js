'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../../lib/api.js'
import {
  etiquetaUrlFuente, hrefUrlFuente, textoEstadoFuente, textoMetodo, textoTipoFuente,
} from '../../lib/competencia.js'
import { pesos } from '../../lib/formato.js'
import { decimalEnRango, enteroPositivo, fuenteMercadoValida, senalMercadoValida } from '../../lib/gestion.js'
import { paginar } from '../../lib/paginar.js'

const BASE = '/cafeteria/mercado'
const TAMANOS_PAGINA = [10, 25, 50]
const FILTROS_ESTADO = [
  { id: 'todas', label: 'Todas' },
  { id: 'pendiente', label: 'Pendientes' },
  { id: 'aprobada', label: 'Aprobadas' },
  { id: 'revocada', label: 'Revocadas' },
]

function fechaMasDias(dias) {
  return new Date(Date.now() + dias * 86400000).toISOString().slice(0, 10)
}

function claseEstadoFuente(estado) {
  if (estado === 'aprobada') return 'ok'
  if (estado === 'pendiente') return 'pendiente'
  return ''
}

function nombreCompetidor(f, competidores = []) {
  if (f?.competidor) return f.competidor
  const c = competidores.find((x) => x.competidor_id === f?.competidor_id)
  return c?.nombre || 'Competidor'
}

function metaCompetidor(f, competidores = []) {
  const c = competidores.find((x) => x.competidor_id === f?.competidor_id)
  const cat = f?.categoria || c?.categoria
  const zona = f?.zona || c?.zona
  return [cat, zona].filter(Boolean).join(' · ')
}

function coincideBusqueda(f, q, competidores) {
  if (!q) return true
  const nom = nombreCompetidor(f, competidores).toLowerCase()
  const url = (etiquetaUrlFuente(f) || '').toLowerCase()
  const raw = `${f.url_publica || ''} ${f.url || ''}`.toLowerCase()
  return nom.includes(q) || url.includes(q) || raw.includes(q)
}

function CeldaUrlFuente({ fuente }) {
  const etiqueta = etiquetaUrlFuente(fuente)
  const href = hrefUrlFuente(fuente)
  if (href) {
    return (
      <a className="enlace chico" href={href} target="_blank" rel="noopener noreferrer" title={href}>
        {etiqueta}
      </a>
    )
  }
  return <span className="chico mi-url-manual">{etiqueta}</span>
}

function PaginacionMercado({ info, onCambiar, porPagina, onPorPagina, testId }) {
  if (!info || info.total === 0) return null
  return (
    <nav className="ci-paginacion" aria-label="Paginación de fuentes" data-testid={testId || 'paginacion-mercado-fuentes'}>
      <label className="chico">
        Por página
        <select value={porPagina} onChange={(e) => onPorPagina(Number(e.target.value))}>
          {TAMANOS_PAGINA.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <span className="ci-paginacion-ctrl">
        <button type="button" disabled={info.pagina <= 1} onClick={() => onCambiar(info.pagina - 1)}>← Anterior</button>
        <span className="chico">
          {info.desde}–{info.hasta} de {info.total} · Página {info.pagina} de {info.paginas}
        </span>
        <button type="button" disabled={info.pagina >= info.paginas} onClick={() => onCambiar(info.pagina + 1)}>Siguiente →</button>
      </span>
    </nav>
  )
}

// Gobernanza de fuentes comerciales: competidores, fuentes autorizadas, observaciones,
// normalización y revisión de señales, tendencias, eventos locales y memoria.
export function PanelMercado({ sucursal, puedeGestionar, ejecutar }) {
  const [catalogo, setCatalogo] = useState({ competidores: [], fuentes: [] })
  const [observaciones, setObservaciones] = useState([])
  const [senales, setSenales] = useState([])
  const [tendencias, setTendencias] = useState(null)
  const [eventos, setEventos] = useState({ eventos: [], propuestas: [] })
  const [experimentos, setExperimentos] = useState([])
  const [experiencias, setExperiencias] = useState([])

  const [comp, setComp] = useState({ nombre: '', categoria: 'cafeteria', zona: 'Chillán', url_publica: '' })
  const [fuente, setFuente] = useState({
    competidor_id: '', url: '', metodo: 'api_oficial', responsable: 'Administración',
    licencia: 'Uso comercial autorizado', vigencia_hasta: fechaMasDias(180), cuota_diaria_items: '100',
  })
  const [obsForm, setObsForm] = useState({ fuente_id: '', enlace: '', texto: '', interacciones_proxy: '0' })
  const [senForm, setSenForm] = useState({
    observacion_id: '', categoria: 'cafeteria', producto_nombre: '', variante_tamano: '',
    precio_clp: '', canal: 'carta_web', tipo_precio: 'regular', confianza: '0.85',
  })
  const [ev, setEv] = useState({ titulo: '', organizador: '', fecha_inicio: '' })
  const [propEv, setPropEv] = useState({ evento_id: '', titulo_actividad: '', aforo: '20', costo_fijo_clp: '60000', contribucion_unitaria_clp: '4000' })
  const intento = useRef(crypto.randomUUID())

  const [filtroEstado, setFiltroEstado] = useState('todas')
  const [busqueda, setBusqueda] = useState('')
  const [paginaFuentes, setPaginaFuentes] = useState(1)
  const [porPagina, setPorPagina] = useState(10)
  const [seleccion, setSeleccion] = useState([])
  const [ocupadoMasivo, setOcupadoMasivo] = useState(false)
  const [avisoFuentes, setAvisoFuentes] = useState('')

  const cargar = useCallback(async () => {
    if (!sucursal) return
    const [r1, r2, r3, r4, r5, r6, r7] = await Promise.all([
      api(`${BASE}/fuentes`).catch(() => null),
      api(`${BASE}/sucursales/${sucursal}/tendencias`).catch(() => null),
      api(`${BASE}/sucursales/${sucursal}/eventos`).catch(() => null),
      api(`/cafeteria/experimentos/sucursales/${sucursal}`).catch(() => null),
      api(`/cafeteria/memoria/experiencias?sucursal_id=${encodeURIComponent(sucursal)}`).catch(() => null),
      api(`${BASE}/observaciones?limite=30`).catch(() => null),
      api(`${BASE}/senales?limite=30`).catch(() => null),
    ])
    if (r1 && r1.estado === 200) setCatalogo(r1.datos)
    if (r2 && r2.estado === 200) setTendencias(r2.datos)
    if (r3 && r3.estado === 200) setEventos(r3.datos)
    if (r4 && r4.estado === 200) setExperimentos(r4.datos.experimentos || [])
    if (r5 && r5.estado === 200) setExperiencias(r5.datos.experiencias || [])
    if (r6 && r6.estado === 200) setObservaciones(r6.datos.observaciones || [])
    if (r7 && r7.estado === 200) setSenales(r7.datos.senales || [])
  }, [sucursal])

  useEffect(() => { cargar() }, [cargar])

  const fuentesFiltradas = useMemo(() => {
    const q = busqueda.trim().toLowerCase()
    return (catalogo.fuentes || []).filter((f) => {
      if (filtroEstado !== 'todas' && f.estado !== filtroEstado) return false
      return coincideBusqueda(f, q, catalogo.competidores)
    })
  }, [catalogo.fuentes, catalogo.competidores, filtroEstado, busqueda])

  const paginaInfo = useMemo(
    () => paginar(fuentesFiltradas, paginaFuentes, porPagina),
    [fuentesFiltradas, paginaFuentes, porPagina],
  )

  useEffect(() => { setPaginaFuentes(1); setSeleccion([]) }, [filtroEstado, busqueda, porPagina, catalogo.fuentes?.length])

  const pendientesVisibles = useMemo(
    () => paginaInfo.items.filter((f) => f.estado === 'pendiente'),
    [paginaInfo.items],
  )
  const pendientesSeleccionados = useMemo(
    () => seleccion.filter((id) => pendientesVisibles.some((f) => f.fuente_id === id)),
    [seleccion, pendientesVisibles],
  )
  const fuentesAprobadas = useMemo(
    () => (catalogo.fuentes || []).filter((f) => f.estado === 'aprobada'),
    [catalogo.fuentes],
  )
  const contadores = useMemo(() => {
    const todos = catalogo.fuentes || []
    return {
      todas: todos.length,
      pendiente: todos.filter((f) => f.estado === 'pendiente').length,
      aprobada: todos.filter((f) => f.estado === 'aprobada').length,
      revocada: todos.filter((f) => f.estado === 'revocada').length,
    }
  }, [catalogo.fuentes])

  async function crearCompetidor() {
    const ok = await ejecutar(
      `mi-comp:${intento.current}`,
      `${BASE}/competidores`,
      { nombre: comp.nombre.trim(), categoria: comp.categoria.trim(), zona: comp.zona.trim(), ...(comp.url_publica.trim() ? { url_publica: comp.url_publica.trim() } : {}) },
      () => 'Competidor comercial registrado.',
    )
    if (ok) { setComp({ nombre: '', categoria: 'cafeteria', zona: 'Chillán', url_publica: '' }); intento.current = crypto.randomUUID(); cargar() }
  }

  async function crearFuente() {
    if (!fuenteMercadoValida(fuente)) return
    const cuota = enteroPositivo(fuente.cuota_diaria_items) || 100
    const ok = await ejecutar(
      `mi-fnt:${fuente.competidor_id}:${Date.now()}`,
      `${BASE}/fuentes`,
      {
        competidor_id: fuente.competidor_id,
        url: fuente.url.trim(),
        metodo: fuente.metodo,
        responsable: fuente.responsable.trim(),
        licencia: fuente.licencia.trim(),
        uso_comercial: true,
        cuota_diaria_items: cuota,
        vigencia_hasta: fuente.vigencia_hasta,
      },
      () => 'Fuente registrada en estado pendiente (debe aprobarla otra persona).',
    )
    if (ok) { setFuente((x) => ({ ...x, url: '' })); cargar() }
  }

  async function aprobarFuente(fid) {
    const ok = await ejecutar(`mi-ap:${fid}:${Date.now()}`, `${BASE}/fuentes/${encodeURIComponent(fid)}/aprobar`,
      { motivo: 'Revisión de cumplimiento aprobada' }, () => 'Fuente aprobada.')
    if (ok) cargar()
  }

  async function revocarFuente(fid) {
    const ok = await ejecutar(`mi-rev:${fid}:${Date.now()}`, `${BASE}/fuentes/${encodeURIComponent(fid)}/revocar`,
      { motivo: 'Revocada desde panel de gobernanza' }, () => 'Fuente revocada y texto purgado (hash preservado).')
    if (ok) cargar()
  }

  async function sincronizarFuente(fid) {
    const ok = await ejecutar(`mi-sync:${fid}:${Date.now()}`, `${BASE}/fuentes/${encodeURIComponent(fid)}/sincronizar`,
      {}, (d) => `Sincronización oficial: ${d.estado} (${d.items_nuevos ?? 0} nuevos, ${d.items_duplicados ?? 0} duplicados).`)
    if (ok) cargar()
  }

  async function aprobarPendientesDelListado() {
    const ids = pendientesSeleccionados.length
      ? [...pendientesSeleccionados]
      : pendientesVisibles.map((f) => f.fuente_id)
    if (!ids.length || ocupadoMasivo) return
    setOcupadoMasivo(true)
    setAvisoFuentes('')
    let ok = 0
    let fallos = 0
    for (const fid of ids) {
      const r = await api(`${BASE}/fuentes/${encodeURIComponent(fid)}/aprobar`, {
        metodo: 'POST',
        cuerpo: { motivo: 'Aprobación masiva de pendientes visibles' },
      }).catch(() => null)
      if (r && r.estado === 200) ok += 1
      else fallos += 1
    }
    setOcupadoMasivo(false)
    setSeleccion([])
    await cargar()
    setAvisoFuentes(fallos
      ? `${ok} fuentes aprobadas; ${fallos} no se pudieron aprobar.`
      : `${ok} ${ok === 1 ? 'fuente pendiente aprobada' : 'fuentes pendientes aprobadas'}.`)
  }

  async function cargarObservacion() {
    if (!obsForm.fuente_id || !obsForm.texto.trim()) return
    const inter = enteroPositivo(obsForm.interacciones_proxy, true) ?? 0
    const ok = await ejecutar(
      `mi-rec:${obsForm.fuente_id}:${Date.now()}`,
      `${BASE}/fuentes/${encodeURIComponent(obsForm.fuente_id)}/recolectar`,
      {
        items: [{
          texto: obsForm.texto.trim(),
          enlace: obsForm.enlace.trim() || undefined,
          interacciones_proxy: inter,
        }],
      },
      (d) => `Recolección registrada (${d.items_nuevos ?? 0} nuevos, ${d.sospechosos_inyeccion ?? 0} sospechosos).`,
    )
    if (ok) { setObsForm((x) => ({ ...x, enlace: '', texto: '', interacciones_proxy: '0' })); cargar() }
  }

  async function crearSenal() {
    if (!senalMercadoValida(senForm)) return
    const precio = String(senForm.precio_clp).trim() === '' ? null : enteroPositivo(senForm.precio_clp)
    const conf = decimalEnRango(senForm.confianza, 0, 1)
    const ok = await ejecutar(
      `mi-sen:${senForm.observacion_id}:${Date.now()}`,
      `${BASE}/senales`,
      {
        observacion_id: senForm.observacion_id,
        salida_ia: {
          categoria: senForm.categoria.trim(),
          producto_nombre: senForm.producto_nombre.trim(),
          variante_tamano: senForm.variante_tamano.trim() || null,
          precio_clp: precio,
          moneda: 'CLP',
          impuestos_incluidos: true,
          canal: senForm.canal.trim() || 'carta_web',
          tipo_precio: senForm.tipo_precio,
          vigencia_texto: null,
          vigencia_verificable: false,
          fecha_senal: new Date().toISOString().slice(0, 10),
          enlace: null,
          extractor_version: 'ui-manual-1.0',
          confianza: conf,
        },
      },
      (d) => `Señal registrada (${d.estado_revision || 'procesada'}).`,
    )
    if (ok) { setSenForm((x) => ({ ...x, producto_nombre: '', variante_tamano: '', precio_clp: '' })); cargar() }
  }

  async function revisarSenal(sid, aprobar) {
    const ok = await ejecutar(
      `mi-revsen:${sid}:${aprobar}:${Date.now()}`,
      `${BASE}/senales/${encodeURIComponent(sid)}/revision`,
      { aprobar, motivo: aprobar ? 'Validación comercial humana' : 'Descartada en revisión humana' },
      () => `Señal ${aprobar ? 'aprobada' : 'rechazada'}.`,
    )
    if (ok) cargar()
  }

  async function crearEvento() {
    const ok = await ejecutar(
      `mi-ev:${Date.now()}`,
      `${BASE}/sucursales/${sucursal}/eventos`,
      { titulo: ev.titulo.trim(), organizador: ev.organizador.trim(), fecha_inicio: ev.fecha_inicio },
      () => 'Evento local registrado (zona America/Santiago).',
    )
    if (ok) { setEv({ titulo: '', organizador: '', fecha_inicio: '' }); cargar() }
  }

  async function proponerEvento() {
    const ok = await ejecutar(
      `mi-pe:${propEv.evento_id}:${Date.now()}`,
      `${BASE}/eventos/${encodeURIComponent(propEv.evento_id)}/propuestas`,
      {
        titulo_actividad: propEv.titulo_actividad.trim(),
        aforo: enteroPositivo(propEv.aforo),
        costo_fijo_clp: enteroPositivo(propEv.costo_fijo_clp, true),
        contribucion_unitaria_clp: enteroPositivo(propEv.contribucion_unitaria_clp),
      },
      (d) => (d.estado === 'bloqueada' ? `Bloqueada: ${d.motivo_bloqueo}` : `Propuesta creada (punto de equilibrio: ${d.punto_equilibrio} / aforo ${d.aforo}).`),
    )
    if (ok) cargar()
  }

  function toggleSeleccion(fid) {
    setSeleccion((xs) => (xs.includes(fid) ? xs.filter((id) => id !== fid) : [...xs, fid]))
  }

  function toggleTodasVisiblesPendientes() {
    const ids = pendientesVisibles.map((f) => f.fuente_id)
    const todas = ids.length > 0 && ids.every((id) => seleccion.includes(id))
    setSeleccion((xs) => (todas ? xs.filter((id) => !ids.includes(id)) : [...new Set([...xs, ...ids])]))
  }

  return (
    <div className="bloque" data-testid="panel-mercado">
      <div className="aviso" role="note">
        <strong>Gobernanza de fuentes:</strong> solo se admiten fuentes comerciales autorizadas
        (API oficial HTTPS o carga manual curada). El scraping no autorizado de perfiles personales está bloqueado.
      </div>

      <section className="panel bloque" data-testid="mercado-fuentes">
        <h2>Competidores y fuentes gobernadas</h2>
        {puedeGestionar && (
          <div className="campos campos-mercado">
            <label>Competidor<input value={comp.nombre} onChange={(e) => setComp((x) => ({ ...x, nombre: e.target.value }))} /></label>
            <label>Categoría<input value={comp.categoria} onChange={(e) => setComp((x) => ({ ...x, categoria: e.target.value }))} /></label>
            <label>Zona<input value={comp.zona} onChange={(e) => setComp((x) => ({ ...x, zona: e.target.value }))} /></label>
            <label>URL pública<input value={comp.url_publica} placeholder="https://..." onChange={(e) => setComp((x) => ({ ...x, url_publica: e.target.value }))} /></label>
            <div><button type="button" className="primario" disabled={!comp.nombre.trim()} onClick={crearCompetidor}>Registrar competidor</button></div>
          </div>
        )}

        {puedeGestionar && catalogo.competidores.length > 0 && (
          <div className="campos campos-mercado" style={{ marginTop: '.5rem' }}>
            <label>Competidor
              <select value={fuente.competidor_id} onChange={(e) => setFuente((x) => ({ ...x, competidor_id: e.target.value }))}>
                <option value="">Seleccionar…</option>
                {catalogo.competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre} ({c.zona})</option>)}
              </select>
            </label>
            <label>URL HTTPS comercial<input value={fuente.url} placeholder="https://..." onChange={(e) => setFuente((x) => ({ ...x, url: e.target.value }))} /></label>
            <label>Método
              <select value={fuente.metodo} onChange={(e) => setFuente((x) => ({ ...x, metodo: e.target.value }))}>
                <option value="api_oficial">API oficial</option>
                <option value="manual">Carga manual</option>
                <option value="web_publica">Web pública</option>
              </select>
            </label>
            <label>Licencia<input value={fuente.licencia} onChange={(e) => setFuente((x) => ({ ...x, licencia: e.target.value }))} title={fuente.licencia} /></label>
            <label>Vigencia<input type="date" value={fuente.vigencia_hasta} onChange={(e) => setFuente((x) => ({ ...x, vigencia_hasta: e.target.value }))} /></label>
            <div><button type="button" className="primario" disabled={!fuenteMercadoValida(fuente)} onClick={crearFuente}>Registrar fuente</button></div>
          </div>
        )}

        <p className="chico">
          Competidores: <strong>{catalogo.competidores.length}</strong>
          {' · '}
          Fuentes: <strong>{catalogo.fuentes.length}</strong>
          {contadores.pendiente > 0 && <> · Pendientes: <strong>{contadores.pendiente}</strong></>}
        </p>

        {catalogo.fuentes.length > 0 && (
          <>
            <div className="ci-filtros" data-testid="filtros-mercado-fuentes">
              <div className="ci-seg" role="group" aria-label="Filtrar por estado">
                {FILTROS_ESTADO.map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    className={filtroEstado === f.id ? 'on' : ''}
                    onClick={() => setFiltroEstado(f.id)}
                    data-testid={`filtro-estado-${f.id}`}
                  >
                    {f.label}
                    {f.id !== 'todas' ? ` (${contadores[f.id] || 0})` : ` (${contadores.todas})`}
                  </button>
                ))}
              </div>
              <label className="mi-busqueda">
                Buscar
                <input
                  value={busqueda}
                  onChange={(e) => setBusqueda(e.target.value)}
                  placeholder="Competidor o URL…"
                  data-testid="busqueda-mercado-fuentes"
                />
              </label>
              {puedeGestionar && pendientesVisibles.length > 0 && (
                <button
                  type="button"
                  className="primario"
                  disabled={ocupadoMasivo}
                  onClick={aprobarPendientesDelListado}
                  data-testid="aprobar-pendientes-visibles"
                >
                  {ocupadoMasivo
                    ? 'Aprobando…'
                    : pendientesSeleccionados.length
                      ? `Aprobar seleccionadas (${pendientesSeleccionados.length})`
                      : `Aprobar pendientes visibles (${pendientesVisibles.length})`}
                </button>
              )}
            </div>
            {avisoFuentes ? <p className="chico" role="status" data-testid="aviso-mercado-fuentes">{avisoFuentes}</p> : null}

            <div className="tabla-scroll">
              <table className="tabla" data-testid="tabla-mercado-fuentes">
                <thead>
                  <tr>
                    {puedeGestionar && (
                      <th style={{ width: 36 }}>
                        <input
                          type="checkbox"
                          aria-label="Seleccionar pendientes visibles"
                          checked={pendientesVisibles.length > 0 && pendientesVisibles.every((f) => seleccion.includes(f.fuente_id))}
                          onChange={toggleTodasVisiblesPendientes}
                          disabled={pendientesVisibles.length === 0}
                        />
                      </th>
                    )}
                    <th>Competidor</th>
                    <th>URL / registro</th>
                    <th>Método</th>
                    <th>Estado</th>
                    <th>Vigencia</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {paginaInfo.items.length === 0 && (
                    <tr>
                      <td colSpan={puedeGestionar ? 7 : 6} className="chico">Ninguna fuente coincide con el filtro.</td>
                    </tr>
                  )}
                  {paginaInfo.items.map((f) => {
                    const nom = nombreCompetidor(f, catalogo.competidores)
                    const meta = metaCompetidor(f, catalogo.competidores)
                    const pendiente = f.estado === 'pendiente'
                    return (
                      <tr key={f.fuente_id} data-testid={`fuente-fila-${f.fuente_id}`}>
                        {puedeGestionar && (
                          <td>
                            {pendiente ? (
                              <input
                                type="checkbox"
                                aria-label={`Seleccionar ${nom}`}
                                checked={seleccion.includes(f.fuente_id)}
                                onChange={() => toggleSeleccion(f.fuente_id)}
                              />
                            ) : null}
                          </td>
                        )}
                        <td>
                          <strong>{nom}</strong>
                          {' '}
                          <span className="ci-badge ci-b-teal">{textoTipoFuente(f)}</span>
                          {meta ? <div className="chico">{meta}</div> : null}
                        </td>
                        <td><CeldaUrlFuente fuente={f} /></td>
                        <td>{textoMetodo(f.metodo)}</td>
                        <td>
                          <span className={`insignia ${claseEstadoFuente(f.estado)}`}>
                            {textoEstadoFuente(f.estado)}
                          </span>
                        </td>
                        <td className="chico">{f.vigencia_hasta || '—'}</td>
                        <td className="fila">
                          {puedeGestionar && pendiente && (
                            <button type="button" className="primario" onClick={() => aprobarFuente(f.fuente_id)}>
                              Aprobar
                            </button>
                          )}
                          {puedeGestionar && f.estado === 'aprobada' && (f.metodo === 'api_oficial' || f.metodo === 'web_publica') && (
                            <button type="button" className="primario" onClick={() => sincronizarFuente(f.fuente_id)}>
                              {f.metodo === 'web_publica' ? 'Sincronizar web' : 'Sincronizar API'}
                            </button>
                          )}
                          {puedeGestionar && f.estado !== 'revocada' && (
                            <button type="button" onClick={() => revocarFuente(f.fuente_id)}>Revocar</button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <PaginacionMercado
              info={paginaInfo}
              onCambiar={setPaginaFuentes}
              porPagina={porPagina}
              onPorPagina={setPorPagina}
            />
          </>
        )}
      </section>

      <section className="panel bloque">
        <h3>Observaciones y señales comerciales</h3>
        {puedeGestionar && fuentesAprobadas.length > 0 && (
          <div className="campos campos-mercado">
            <label>Fuente aprobada
              <select value={obsForm.fuente_id} onChange={(e) => setObsForm((x) => ({ ...x, fuente_id: e.target.value }))}>
                <option value="">Seleccionar…</option>
                {fuentesAprobadas.map((f) => (
                  <option key={f.fuente_id} value={f.fuente_id}>
                    {nombreCompetidor(f, catalogo.competidores)} · {etiquetaUrlFuente(f)} ({textoMetodo(f.metodo)})
                  </option>
                ))}
              </select>
            </label>
            <label>Texto comercial observado<input value={obsForm.texto} placeholder="Ej. Iced Latte Grande $3.800" onChange={(e) => setObsForm((x) => ({ ...x, texto: e.target.value }))} /></label>
            <label>Enlace<input value={obsForm.enlace} placeholder="https://..." onChange={(e) => setObsForm((x) => ({ ...x, enlace: e.target.value }))} /></label>
            <label>Interacciones proxy<input inputMode="numeric" value={obsForm.interacciones_proxy} onChange={(e) => setObsForm((x) => ({ ...x, interacciones_proxy: e.target.value }))} style={{ maxWidth: 90 }} /></label>
            <div><button type="button" className="primario" disabled={!obsForm.fuente_id || !obsForm.texto.trim()} onClick={cargarObservacion}>Registrar observación</button></div>
          </div>
        )}

        {puedeGestionar && observaciones.length > 0 && (
          <div className="campos campos-mercado" style={{ marginTop: '.5rem' }}>
            <label>Observación
              <select value={senForm.observacion_id} onChange={(e) => setSenForm((x) => ({ ...x, observacion_id: e.target.value }))}>
                <option value="">Seleccionar…</option>
                {observaciones.filter((o) => !o.purgado_por_revocacion).map((o) => {
                  const f = catalogo.fuentes.find((x) => x.fuente_id === o.fuente_id)
                  const pref = f ? nombreCompetidor(f, catalogo.competidores) : 'Observación'
                  const texto = (o.texto_minimo || '').trim() || 'Sin texto'
                  return (
                    <option key={o.observacion_id} value={o.observacion_id}>
                      {pref} · {texto.slice(0, 60)}
                    </option>
                  )
                })}
              </select>
            </label>
            <label>Categoría<input value={senForm.categoria} onChange={(e) => setSenForm((x) => ({ ...x, categoria: e.target.value }))} /></label>
            <label>Producto<input value={senForm.producto_nombre} onChange={(e) => setSenForm((x) => ({ ...x, producto_nombre: e.target.value }))} /></label>
            <label>Tamaño<input value={senForm.variante_tamano} placeholder="Opcional" onChange={(e) => setSenForm((x) => ({ ...x, variante_tamano: e.target.value }))} /></label>
            <label>Precio CLP<input inputMode="numeric" value={senForm.precio_clp} placeholder="Vacío = sin precio" onChange={(e) => setSenForm((x) => ({ ...x, precio_clp: e.target.value }))} /></label>
            <label>Tipo
              <select value={senForm.tipo_precio} onChange={(e) => setSenForm((x) => ({ ...x, tipo_precio: e.target.value }))}>
                <option value="regular">Regular</option>
                <option value="promocional">Promocional</option>
                <option value="combo">Combo</option>
              </select>
            </label>
            <label>Confianza (0–1)<input value={senForm.confianza} onChange={(e) => setSenForm((x) => ({ ...x, confianza: e.target.value }))} style={{ maxWidth: 80 }} /></label>
            <div><button type="button" className="primario" disabled={!senalMercadoValida(senForm)} onClick={crearSenal}>Normalizar señal</button></div>
          </div>
        )}

        {senales.length === 0 ? <p className="chico">Sin señales normalizadas todavía.</p> : (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Producto</th><th>Categoría / Tipo</th><th>Precio</th><th>Confianza / Estado</th><th /></tr></thead>
            <tbody>
              {senales.map((s) => (
                <tr key={s.senal_id}>
                  <td><strong>{s.producto_nombre}</strong>{s.variante_tamano ? ` (${s.variante_tamano})` : ''}</td>
                  <td className="chico">{s.categoria} · {s.tipo_precio}</td>
                  <td>{s.precio_clp != null ? pesos(s.precio_clp) : 'No informado'}</td>
                  <td className={s.estado_revision === 'pendiente' ? 'alerta' : ''}>{s.confianza} · {s.estado_revision}</td>
                  <td className="fila">
                    {puedeGestionar && s.estado_revision === 'pendiente' && (
                      <>
                        <button type="button" className="primario" onClick={() => revisarSenal(s.senal_id, true)}>Aprobar</button>
                        <button type="button" onClick={() => revisarSenal(s.senal_id, false)}>Rechazar</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </section>

      <section className="panel bloque">
        <h3>Tendencias y cruce interno</h3>
        {!tendencias || tendencias.observaciones.length === 0
          ? <p className="chico">Sin señales aprobadas en el período. Las recomendaciones nunca modifican precios ni carta.</p>
          : (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Categoría / semana</th><th>Observación</th><th>Inferencia</th><th>Recomendación</th></tr></thead>
              <tbody>
                {tendencias.observaciones.map((o, idx) => (
                  <tr key={`${o.categoria}-${o.semana}`}>
                    <td><strong>{o.categoria}</strong><div className="chico">{o.semana}</div></td>
                    <td className="chico">{o.competidores_distintos} comp. · {o.publicaciones} posts · proxy {o.interaccion_proxy_total}</td>
                    <td className="chico">{tendencias.inferencias[idx]?.clasificacion} ({tendencias.inferencias[idx]?.nivel_evidencia})</td>
                    <td className="chico">{tendencias.recomendaciones[idx]?.accion_sugerida}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
      </section>

      <section className="panel bloque">
        <h3>Eventos locales y punto de equilibrio</h3>
        {puedeGestionar && (
          <div className="campos campos-mercado">
            <label>Título evento<input value={ev.titulo} onChange={(e) => setEv((x) => ({ ...x, titulo: e.target.value }))} /></label>
            <label>Organizador<input value={ev.organizador} onChange={(e) => setEv((x) => ({ ...x, organizador: e.target.value }))} /></label>
            <label>Inicio<input type="datetime-local" value={ev.fecha_inicio} onChange={(e) => setEv((x) => ({ ...x, fecha_inicio: e.target.value }))} /></label>
            <div><button type="button" disabled={!ev.titulo.trim() || !ev.organizador.trim() || !ev.fecha_inicio} onClick={crearEvento}>Registrar evento</button></div>
          </div>
        )}
        {puedeGestionar && eventos.eventos.length > 0 && (
          <div className="campos campos-mercado" style={{ marginTop: '.5rem' }}>
            <label>Evento
              <select value={propEv.evento_id} onChange={(e) => setPropEv((x) => ({ ...x, evento_id: e.target.value }))}>
                <option value="">Seleccionar…</option>
                {eventos.eventos.filter((x) => x.estado === 'vigente').map((x) => <option key={x.evento_id} value={x.evento_id}>{x.titulo}</option>)}
              </select>
            </label>
            <label>Actividad Fadwa<input value={propEv.titulo_actividad} onChange={(e) => setPropEv((x) => ({ ...x, titulo_actividad: e.target.value }))} /></label>
            <label>Aforo<input inputMode="numeric" value={propEv.aforo} onChange={(e) => setPropEv((x) => ({ ...x, aforo: e.target.value }))} style={{ maxWidth: 80 }} /></label>
            <label>Costo fijo CLP<input inputMode="numeric" value={propEv.costo_fijo_clp} onChange={(e) => setPropEv((x) => ({ ...x, costo_fijo_clp: e.target.value }))} /></label>
            <label>Contrib./persona<input inputMode="numeric" value={propEv.contribucion_unitaria_clp} onChange={(e) => setPropEv((x) => ({ ...x, contribucion_unitaria_clp: e.target.value }))} /></label>
            <div><button type="button" className="primario" disabled={!propEv.evento_id || !propEv.titulo_actividad.trim()} onClick={proponerEvento}>Calcular y proponer</button></div>
          </div>
        )}
        {eventos.propuestas.length > 0 && (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Actividad</th><th>Punto eq. / Aforo</th><th>Estado</th></tr></thead>
            <tbody>
              {eventos.propuestas.map((p) => (
                <tr key={p.propuesta_id}>
                  <td>{p.titulo_actividad}</td>
                  <td>{p.punto_equilibrio} / {p.aforo}</td>
                  <td className={p.estado === 'bloqueada' || p.estado === 'requiere_revision' ? 'alerta' : ''}>
                    {p.estado}{p.motivo_bloqueo ? ` (${p.motivo_bloqueo})` : ''}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </section>

      <section className="panel">
        <h3>Experimentos y memoria institucional</h3>
        <p className="chico">
          Experimentos registrados en esta sucursal: <strong>{experimentos.length}</strong> · Experiencias y lecciones vigentes: <strong>{experiencias.length}</strong>.
        </p>
      </section>
    </div>
  )
}
