'use client'

import { useEffect, useRef, useState } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { api, ApiCaida } from './api.js'
import { mensajeError } from './mensajes.js'
import { hrefDeItem, pilarActivo, pilaresPara } from './roles.js'
import { Avisos } from './avisos.js'
import { contadores, contadorWeb, descripcionContador } from './estaciones.js'
import { nombreEstacion, configurarFormato } from './formato.js'
import { Lateral, SHELL_V2 } from './shell.js'

// Varios componentes de una misma pantalla piden el ámbito (página, paneles, barra): una sola consulta compartida por 15 s.
let yoCompartido = null
let yoDesde = 0
function pedirYo() {
  if (yoCompartido && Date.now() - yoDesde < 15000) return yoCompartido
  yoDesde = Date.now()
  yoCompartido = api('/cafeteria/yo')
  yoCompartido.catch(() => { yoCompartido = null })
  return yoCompartido
}
export function olvidarAmbito() { yoCompartido = null }

/** Usuario, roles y sucursales que puede operar. Sin sesión, vuelve al ingreso. */
export function useAmbito() {
  const router = useRouter()
  const [ambito, setAmbito] = useState(null)
  const [sucursal, setSucursal] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    // RF-062 (ADR-0018): sin internet, la pantalla sigue con el último usuario y sucursales conocidos en este equipo.
    const memo = 'fadwa-ambito'
    const usar = (datos) => {
      configurarFormato(datos.formato)   // cómo se ven los montos de esta empresa, antes de pintar nada
      setAmbito(datos)
      if (datos.sucursales.length) setSucursal(datos.sucursales[0].sucursal_id)
    }
    pedirYo()
      .then((r) => {
        if (r.estado === 401) { olvidarAmbito(); window.localStorage.removeItem(memo); return router.replace('/') }
        if (r.estado !== 200) return setError(mensajeError(r.estado, r.datos))
        window.localStorage.setItem(memo, JSON.stringify(r.datos))
        usar(r.datos)
      })
      .catch((e) => {
        const copia = e instanceof ApiCaida ? JSON.parse(window.localStorage.getItem(memo) || 'null') : null
        if (copia) return usar(copia)
        setError(e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.')
      })
  }, [router])

  async function salir() {
    olvidarAmbito()
    window.localStorage.removeItem('fadwa-ambito')
    await api('/sesion', { metodo: 'DELETE' }).catch(() => {})
    router.replace('/')
  }

  return { ambito, sucursal, setSucursal, error, salir }
}

/** Pendientes por estación del local (se actualiza solo). Cada contador lleva a su pantalla; ámbar si hay algo por preparar. */
export function ResumenEstaciones({ sucursal }) {
  const [resumen, setResumen] = useState(null)
  useEffect(() => {
    if (!sucursal) return undefined
    let vivo = true
    const cargar = () => (typeof document !== 'undefined' && document.visibilityState === 'hidden' ? Promise.resolve() : api(`/cafeteria/sucursales/${encodeURIComponent(sucursal)}/estaciones/resumen`))
      .then((r) => { if (vivo && r && r.estado === 200) setResumen(r.datos) }).catch(() => {})
    cargar()
    const t = setInterval(cargar, 10000)
    return () => { vivo = false; clearInterval(t) }
  }, [sucursal])
  if (!sucursal || !resumen) return null
  return (
    <div className="contadores" role="status" aria-label="Pendientes por estación" data-testid="contadores-estaciones">
      {contadores(resumen).map((c) => (
        <a key={c.estacion} href={`/cocina?estacion=${c.estacion}`} className={`contador ${c.porPreparar > 0 ? 'con-pendientes' : ''}`}
          title={descripcionContador(c, nombreEstacion(c.estacion))} aria-label={descripcionContador(c, nombreEstacion(c.estacion))} data-estacion={c.estacion}>
          <span className="contador-nombre">{nombreEstacion(c.estacion)}</span>
          <strong className="contador-n">{c.porPreparar}</strong>
          {c.porEntregar > 0 && <span className="contador-listas">{c.porEntregar} {c.porEntregar === 1 ? 'lista' : 'listas'}</span>}
        </a>
      ))}
      {(() => { const w = contadorWeb(resumen); return (
        <a href="/caja#pedidos-web" className={`contador contador-web ${w.total > 0 ? 'con-pendientes' : ''}`} data-estacion="web"
          title={`Pedidos de internet: ${w.porPreparar} en preparación y ${w.porEntregar} listos para entregar`} aria-label={`Pedidos de internet: ${w.porPreparar} en preparación y ${w.porEntregar} listos para entregar`}>
          <span className="contador-nombre">Internet</span>
          <strong className="contador-n">{w.total}</strong>
          {w.porEntregar > 0 && <span className="contador-listas">{w.porEntregar} {w.porEntregar === 1 ? 'listo' : 'listos'}</span>}
        </a>) })()}
    </div>
  )
}

function MenuPilares({ pilares, pathname, search }) {
  const [abierto, setAbierto] = useState(null)
  const ref = useRef(null)

  useEffect(() => {
    function fuera(e) {
      if (ref.current && !ref.current.contains(e.target)) setAbierto(null)
    }
    function tecla(e) {
      if (e.key === 'Escape') setAbierto(null)
    }
    document.addEventListener('mousedown', fuera)
    document.addEventListener('keydown', tecla)
    return () => {
      document.removeEventListener('mousedown', fuera)
      document.removeEventListener('keydown', tecla)
    }
  }, [])

  useEffect(() => { setAbierto(null) }, [pathname, search])

  return (
    <nav className="pilares" aria-label="Pilares operativos" ref={ref}>
      {pilares.map((pilar) => {
        const activo = pilarActivo(pilar, pathname, search)
        const unico = pilar.items.length === 1
        if (unico) {
          const item = pilar.items[0]
          return (
            <a key={pilar.id} href={hrefDeItem(item)}
              className={`enlace pilar-enlace${activo ? ' activo' : ''}`}
              aria-current={activo ? 'page' : undefined}>{pilar.nombre}</a>
          )
        }
        const expandido = abierto === pilar.id
        return (
          <div key={pilar.id} className={`pilar${activo ? ' activo' : ''}${expandido ? ' abierto' : ''}`}>
            <button type="button" className={`enlace pilar-boton${activo ? ' activo' : ''}`}
              aria-expanded={expandido} aria-haspopup="true"
              aria-controls={`pilar-menu-${pilar.id}`}
              onClick={() => setAbierto(expandido ? null : pilar.id)}>
              {pilar.nombre}
              <span className="pilar-chevron" aria-hidden="true">{expandido ? '▴' : '▾'}</span>
            </button>
            {expandido && (
              <div id={`pilar-menu-${pilar.id}`} className="pilar-menu" role="menu">
                {pilar.items.map((item) => (
                  <a key={item.id} href={hrefDeItem(item)} role="menuitem" className="pilar-item"
                    onClick={() => setAbierto(null)}>
                    <span>{item.nombre}</span>
                    {item.simulacion && <span className="etiqueta-simulacion">Simulación</span>}
                  </a>
                ))}
              </div>
            )}
          </div>
        )
      })}
    </nav>
  )
}

export function Barra({ titulo, ambito, sucursal, setSucursal, salir, children }) {
  if (SHELL_V2) {
    return <Lateral titulo={titulo} ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} estaciones={<ResumenEstaciones sucursal={sucursal} />}>{children}</Lateral>
  }
  return <BarraHorizontal titulo={titulo} ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir}>{children}</BarraHorizontal>
}

function BarraHorizontal({ titulo, ambito, sucursal, setSucursal, salir, children }) {
  const pathname = usePathname() || ''
  const [search, setSearch] = useState('')
  useEffect(() => { setSearch(window.location.search || '') }, [pathname])

  const pilares = ambito ? pilaresPara(ambito.roles) : []
  // Varias entradas: menú de pilares. Una sola (o sin menú aún): título de contexto.
  const totalItems = pilares.reduce((n, p) => n + p.items.length, 0)

  return (
    <header className="barra">
      <span className="marca">Fadwa</span>
      {totalItems > 1 ? (
        <MenuPilares pilares={pilares} pathname={pathname} search={search} />
      ) : (
        titulo ? <strong>{titulo}</strong> : null
      )}
      {ambito && ambito.sucursales.length > 1 && (
        <select value={sucursal} onChange={(e) => setSucursal(e.target.value)} style={{ width: 'auto' }} aria-label="Sucursal">
          {ambito.sucursales.map((s) => <option key={s.sucursal_id} value={s.sucursal_id}>{s.nombre}</option>)}
        </select>
      )}
      {children}
      <ResumenEstaciones sucursal={sucursal} />
      <span className="esp" />
      {ambito && <Avisos />}
      {ambito && <a href="/cuenta" className="enlace chico" title="Verificación en dos pasos">{ambito.usuario} · Mi cuenta</a>}
      <button onClick={salir}>Salir</button>
    </header>
  )
}
