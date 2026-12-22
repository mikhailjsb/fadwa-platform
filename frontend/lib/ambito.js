'use client'

import { useEffect, useState } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { api, ApiCaida } from './api.js'
import { mensajeError } from './mensajes.js'
import { pantallasPara } from './roles.js'
import { Avisos } from './avisos.js'
import { contadores, contadorWeb, descripcionContador } from './estaciones.js'
import { nombreEstacion } from './formato.js'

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
      setAmbito(datos)
      if (datos.sucursales.length) setSucursal(datos.sucursales[0].sucursal_id)
    }
    api('/cafeteria/yo')
      .then((r) => {
        if (r.estado === 401) { window.localStorage.removeItem(memo); return router.replace('/') }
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
    window.localStorage.removeItem('fadwa-ambito')
    await api('/sesion', { metodo: 'DELETE' }).catch(() => {})
    router.replace('/')
  }

  return { ambito, sucursal, setSucursal, error, salir }
}

function pantallaActiva(pathname, ruta) {
  return pathname === ruta || (pathname || '').startsWith(`${ruta}/`)
}

/** Pendientes por estación del local (se actualiza solo). Cada contador lleva a su pantalla; ámbar si hay algo por preparar. */
export function ResumenEstaciones({ sucursal }) {
  const [resumen, setResumen] = useState(null)
  useEffect(() => {
    if (!sucursal) return undefined
    let vivo = true
    const cargar = () => api(`/cafeteria/sucursales/${encodeURIComponent(sucursal)}/estaciones/resumen`)
      .then((r) => { if (vivo && r.estado === 200) setResumen(r.datos) }).catch(() => {})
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

export function Barra({ titulo, ambito, sucursal, setSucursal, salir, children }) {
  const pathname = usePathname() || ''
  const pantallas = ambito ? pantallasPara(ambito.roles) : []
  // Con varias pantallas el ítem activo basta: no repetir el título junto a «Fadwa · Caja · Caja…».
  // Con una sola (o sin menú aún), se muestra el título para no dejar la barra sin contexto.
  return (
    <header className="barra">
      <span className="marca">Fadwa</span>
      {pantallas.length > 1 ? (
        <nav className="fila" aria-label="Pantallas">
          {pantallas.map((p) => {
            const activa = pantallaActiva(pathname, p.ruta)
            return (
              <a key={p.ruta} href={p.ruta} className={`enlace${activa ? ' activo' : ''}`}
                aria-current={activa ? 'page' : undefined}>{p.nombre}</a>
            )
          })}
        </nav>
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
