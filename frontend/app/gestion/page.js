'use client'

import dynamic from 'next/dynamic'
import { useEffect, useRef, useState } from 'react'
import { accion, ApiCaida } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import { SHELL_V2 } from '../../lib/shell.js'
import { mensajeError } from '../../lib/mensajes.js'
import { leerParamsGestion, pestanaEsSimulacion, seccionDePestana, seccionesGestionVisibles } from '../../lib/navegacion.js'
const PanelInteligencia = dynamic(() => import('./inteligencia.js').then((m) => m.PanelInteligencia), { loading: () => <p className="chico">Cargando…</p> })
import { InicioEjecutivo } from './inicio_ejecutivo.js'
const PanelInteligenciaSalon = dynamic(() => import('./inteligencia_salon.js').then((m) => m.PanelInteligenciaSalon), { loading: () => <p className="chico">Cargando…</p> })
const PanelFormato = dynamic(() => import('./formato.js').then((m) => m.PanelFormato), { loading: () => <p className="chico">Cargando…</p> })
const PanelFidelizacion = dynamic(() => import('./fidelizacion.js').then((m) => m.PanelFidelizacion), { loading: () => <p className="chico">Cargando…</p> })
const PanelFinanciamiento = dynamic(() => import('./financiamiento.js').then((m) => m.PanelFinanciamiento), { loading: () => <p className="chico">Cargando…</p> })
const PanelMercado = dynamic(() => import('./mercado.js').then((m) => m.PanelMercado), { loading: () => <p className="chico">Cargando…</p> })
const PanelCompetencia = dynamic(() => import('./competencia.js').then((m) => m.PanelCompetencia), { loading: () => <p className="chico">Cargando…</p> })
const PanelOperabilidad = dynamic(() => import('./operabilidad.js').then((m) => m.PanelOperabilidad), { loading: () => <p className="chico">Cargando…</p> })
const PanelIntegraciones = dynamic(() => import('./integraciones.js').then((m) => m.PanelIntegraciones), { loading: () => <p className="chico">Cargando…</p> })
const PanelSeguridad = dynamic(() => import('./seguridad.js').then((m) => m.PanelSeguridad), { loading: () => <p className="chico">Cargando…</p> })
const PanelTesoreriaExterna = dynamic(() => import('./tesoreria_externa.js').then((m) => m.PanelTesoreriaExterna), { loading: () => <p className="chico">Cargando…</p> })
const PanelPasarelas = dynamic(() => import('./pasarelas.js').then((m) => m.PanelPasarelas), { loading: () => <p className="chico">Cargando…</p> })
const PanelCredito = dynamic(() => import('./credito.js').then((m) => m.PanelCredito), { loading: () => <p className="chico">Cargando…</p> })
const PanelCierre = dynamic(() => import('./cierre.js').then((m) => m.PanelCierre), { loading: () => <p className="chico">Cargando…</p> })
const PanelContabilidadPersonal = dynamic(() => import('./contabilidad_personal.js').then((m) => m.PanelContabilidadPersonal), { loading: () => <p className="chico">Cargando…</p> })

function sincronizarUrlGestion(seccion, pestana) {
  if (typeof window === 'undefined') return
  const q = new URLSearchParams()
  if (seccion) q.set('seccion', seccion)
  if (pestana) q.set('pestana', pestana)
  const next = q.toString() ? `?${q}` : ''
  window.history.replaceState(null, '', `/gestion${next}`)
}

// Centro administrativo y gerencial: inteligencia, fidelización, financiamiento,
// mercado, salud de integraciones y paneles simulados. Agrupado por sección de pilar.
export default function Gestion() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [seccion, setSeccion] = useState('clientes')
  const [pestana, setPestana] = useState('inicio')
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  const [sinRed, setSinRed] = useState(false)
  const urlLeida = useRef(false)

  const roles = ambito?.roles || []
  const accede = ['administracion', 'finanzas', 'gerencia', 'auditoria'].some((r) => roles.includes(r))
  const esGerencia = roles.includes('gerencia')
  const puedeOperar = ['administracion', 'gerencia'].some((r) => roles.includes(r))
  const veFinanciamiento = ['finanzas', 'gerencia'].some((r) => roles.includes(r))
  const puedeTesoreria = ['administracion', 'finanzas', 'gerencia'].some((r) => roles.includes(r))
  const puedeReintentar = ['administracion', 'gerencia'].some((r) => roles.includes(r))
  const veSeguridad = ['administracion', 'gerencia', 'auditoria'].some((r) => roles.includes(r))
  const veContabilidad = ['finanzas', 'gerencia', 'auditoria'].some((r) => roles.includes(r))   // el servicio no abre «ver_contabilidad» a administración
  const gestionaSeguridad = ['administracion', 'gerencia'].some((r) => roles.includes(r))

  useEffect(() => {
    if (urlLeida.current) return
    const params = leerParamsGestion(window.location.search)
    setSeccion(params.seccion)
    setPestana(params.pestana)
    urlLeida.current = true
  }, [])

  useEffect(() => {
    if (!urlLeida.current) return
    sincronizarUrlGestion(seccion, pestana)
  }, [seccion, pestana])

  async function ejecutar(intencion, ruta, cuerpo, exito) {
    setAviso({ tipo: '', texto: '' })
    try {
      const r = await accion(intencion, ruta, cuerpo)
      setSinRed(false)
      if (r.estado === 200) {
        setAviso({ tipo: 'ok', texto: typeof exito === 'function' ? exito(r.datos) : exito })
        return true
      }
      setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch (e) {
      if (e instanceof ApiCaida) setSinRed(true)
      setAviso({ tipo: 'error', texto: 'Sin conexión: no se registró. Reintenta; no se duplicará.' })
    }
    return false
  }

  const pestanasPlanas = [
    ['inicio', 'Resumen del día'],
    ['inteligencia', 'Ventas y márgenes'],
    ['inteligencia_salon', 'Inteligencia de salón'],
    ['fidelizacion', 'Fidelización y Club'],
    ...(veFinanciamiento ? [['financiamiento', 'Financiamiento']] : []),
    ['mercado', 'Mercado y eventos'],
    ['competencia', 'Competencia'],
    ...(puedeTesoreria ? [['cierre', 'Cierre de caja y propinas'], ['pasarelas', 'Pasarelas de pago']] : []),
    ['tesoreria', 'Getnet y DTE'],
    ['credito', 'Crédito empresas'],
    ...(veContabilidad ? [['contabilidad', 'Nubox y personal']] : []),
    ['operabilidad', 'Integraciones'],
    ['formato', 'Formato y moneda'],
    ...(veSeguridad ? [['seguridad', 'Seguridad']] : []),
  ]
  const secciones = seccionesGestionVisibles(pestanasPlanas)
  const seccionActiva = secciones.find((s) => s.id === seccion) || secciones[0]
  const productivas = (seccionActiva?.pestanas || []).filter(([, , meta]) => !pestanaEsSimulacion(meta))
  const simuladas = (seccionActiva?.pestanas || []).filter(([, , meta]) => pestanaEsSimulacion(meta))
  const clavePestanas = pestanasPlanas.map(([id]) => id).join(',')
  const claveSeccion = seccionActiva ? `${seccionActiva.id}:${seccionActiva.pestanas.map(([id]) => id).join(',')}` : ''

  // Si la URL pide una pestaña fuera del rol, aterriza en la primera visible de la sección.
  useEffect(() => {
    // Sin el ámbito cargado aún no se sabe qué pestañas ve el rol: reubicar ahora rompía los enlaces directos a pestañas con permiso.
    if (!urlLeida.current || !ambito || !claveSeccion) return
    const [, lista] = claveSeccion.split(':')
    const delGrupo = (lista || '').split(',').filter(Boolean)
    const visibles = new Set(clavePestanas.split(',').filter(Boolean))
    if (visibles.has(pestana) && delGrupo.includes(pestana)) return
    if (delGrupo[0]) setPestana(delGrupo[0])
  }, [ambito, claveSeccion, pestana, clavePestanas])

  function elegirSeccion(id) {
    const s = secciones.find((x) => x.id === id)
    if (!s) return
    setSeccion(id)
    const sigue = s.pestanas.some(([pid]) => pid === pestana)
    if (!sigue && s.pestanas[0]) setPestana(s.pestanas[0][0])
    setAviso({ tipo: '', texto: '' })
  }

  function elegirPestana(id) {
    setPestana(id)
    setSeccion(seccionDePestana(id))
    setAviso({ tipo: '', texto: '' })
  }

  function BotonesPestana(lista) {
    return lista.map(([id, nombre, meta]) => (
      <button key={id} type="button" role="tab" aria-selected={pestana === id}
        className={pestana === id ? 'primario' : ''}
        onClick={() => elegirPestana(id)}>
        {nombre}
        {pestanaEsSimulacion(meta) && <span className="etiqueta-simulacion">Simulación</span>}
      </button>
    ))
  }

  return (
    <>
      <Barra titulo="Gestión" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} />
      <main className="pagina">
        <h1 className="titulo-pantalla">Gestión</h1>
        {errorAmbito && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {sinRed && <div className="aviso error" role="status">Sin conexión con el sistema.</div>}
        {aviso.texto && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {ambito && !accede && <div className="aviso error" role="alert">Esta pantalla es para administración, finanzas, gerencia o auditoría.</div>}
        {accede && (
          <div className="bloque">
            {/* Con el shell v2 el menú lateral ya lista cada módulo (y las simulaciones van al Laboratorio): se quitan las 3 filas de pestañas. */}
            {!SHELL_V2 && secciones.length > 1 && (
              <div className="nav-grupos" role="tablist" aria-label="Áreas de gestión">
                {secciones.map((s) => (
                  <button key={s.id} type="button" role="tab"
                    aria-selected={seccionActiva && seccionActiva.id === s.id}
                    className={seccionActiva && seccionActiva.id === s.id ? 'primario' : ''}
                    onClick={() => elegirSeccion(s.id)}>{s.nombre}</button>
                ))}
              </div>
            )}

            {!SHELL_V2 && productivas.length > 0 && (
              <div className="grupo-pestanas">
                <div className="pestanas pestanas-sub" role="tablist" aria-label="Módulos productivos">
                  {BotonesPestana(productivas)}
                </div>
              </div>
            )}

            {!SHELL_V2 && simuladas.length > 0 && (
              <div className="grupo-pestanas grupo-simulacion">
                <p className="chico titulo-grupo-sim">
                  <span className="etiqueta-simulacion">Simulación</span>
                  Cifras y flujos orientativos; no sustituyen operaciones reales.
                </p>
                <div className="pestanas pestanas-sub" role="tablist" aria-label="Módulos en simulación">
                  {BotonesPestana(simuladas)}
                </div>
              </div>
            )}

            {pestana === 'inicio' && sucursal && <InicioEjecutivo sucursal={sucursal} />}
            {pestana === 'inteligencia' && sucursal && <PanelInteligencia sucursal={sucursal} />}
            {pestana === 'inteligencia_salon' && sucursal && <PanelInteligenciaSalon sucursal={sucursal} />}
            {pestana === 'cierre' && sucursal && puedeTesoreria && <PanelCierre sucursal={sucursal} puedeEditar={puedeOperar} />}
            {pestana === 'fidelizacion' && <PanelFidelizacion puedeOperar={puedeOperar} ejecutar={ejecutar} />}
            {pestana === 'financiamiento' && veFinanciamiento && (
              <PanelFinanciamiento puedeGestionar={veFinanciamiento} esGerencia={esGerencia} ejecutar={ejecutar} />
            )}
            {pestana === 'competencia' && sucursal && <PanelCompetencia sucursal={sucursal} puedeGestionar={puedeOperar} />}
            {pestana === 'mercado' && sucursal && <PanelMercado sucursal={sucursal} puedeGestionar={puedeOperar} ejecutar={ejecutar} />}
            {pestana === 'pasarelas' && puedeTesoreria && (
              <PanelPasarelas puedeOperar={puedeOperar} ejecutar={ejecutar} />
            )}
            {pestana === 'tesoreria' && sucursal && (
              <PanelTesoreriaExterna sucursal={sucursal} puedeOperar={puedeTesoreria} ejecutar={ejecutar} />
            )}
            {pestana === 'credito' && sucursal && (
              <PanelCredito sucursal={sucursal} puedeOperar={puedeTesoreria} ejecutar={ejecutar} />
            )}
            {pestana === 'contabilidad' && (
              <PanelContabilidadPersonal sucursal={sucursal} puedeOperar={puedeTesoreria} esGerencia={esGerencia} ejecutar={ejecutar} />
            )}
            {pestana === 'operabilidad' && (
              <>
                <PanelIntegraciones puedeOperar={puedeOperar} ejecutar={ejecutar} />
                <PanelOperabilidad sucursal={sucursal} puedeReintentar={puedeReintentar} ejecutar={ejecutar} />
              </>
            )}
            {pestana === 'formato' && <PanelFormato puedeEditar={['administracion', 'gerencia'].some((r) => roles.includes(r))} />}
            {pestana === 'seguridad' && veSeguridad && (
              <PanelSeguridad puedeGestionar={gestionaSeguridad} ejecutar={ejecutar} />
            )}
          </div>
        )}
      </main>
    </>
  )
}
