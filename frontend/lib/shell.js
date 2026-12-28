'use client'

import { useEffect, useMemo, useState } from 'react'
import { usePathname } from 'next/navigation'
import { Avisos } from './avisos.js'
import { hrefDe, menuPara, migas, ubicacion } from './menu.js'

/** Shell v2 (sidebar colapsable + migas). Apagado con NEXT_PUBLIC_SHELL_V2=0 (vuelve a la barra horizontal). */
export const SHELL_V2 = process.env.NEXT_PUBLIC_SHELL_V2 !== '0'
const CLAVE = 'fadwa-lateral'

export function Lateral({ titulo, ambito, sucursal, setSucursal, salir, estaciones, children }) {
  const pathname = usePathname() || ''
  const [search, setSearch] = useState(null)             // null hasta leer la URL: antes de eso no se abre ningún grupo
  const [colapsado, setColapsado] = useState(null)         // null = aún no se lee la preferencia
  const [movil, setMovil] = useState(false)
  const [abiertos, setAbiertos] = useState({})
  const [labAbierto, setLabAbierto] = useState(false)

  useEffect(() => { setMovil(false) }, [pathname])
  // La query cambia sin cambiar de ruta (pestañas de /gestion y /bodega): se relee en cada render, sin estado extra si no cambió.
  useEffect(() => { const q = window.location.search || ''; if (q !== search) setSearch(q) })
  const menu = useMemo(() => (ambito ? menuPara(ambito.roles, { adminPlataforma: !!ambito.admin_plataforma }) : []), [ambito])
  const ubic = ubicacion(menu, pathname, search ?? '')
  const enVivo = ubic.modo?.id === 'operacion'

  useEffect(() => {
    const guardado = window.localStorage.getItem(CLAVE)
    setColapsado(guardado === null ? (enVivo || window.matchMedia('(max-width: 1100px)').matches) : guardado === '1')
  }, [enVivo])
  useEffect(() => {
    document.body.classList.add('shell-v2')
    document.body.classList.toggle('lateral-colapsado', !!colapsado)
    return () => document.body.classList.remove('shell-v2', 'lateral-colapsado')
  }, [colapsado])
  useEffect(() => { if (search !== null && ubic.item) setAbiertos((a) => ({ ...a, [ubic.item.id]: true })) }, [ubic.item?.id, search])

  function alternar() {
    if (window.matchMedia('(max-width: 900px)').matches) return setMovil((v) => !v)
    const nuevo = !colapsado
    setColapsado(nuevo)
    window.localStorage.setItem(CLAVE, nuevo ? '1' : '0')
  }

  const ruta = migas(ubic)
  return (
    <>
      <aside className={`lateral${movil ? ' abierto' : ''}`} aria-label="Navegación principal">
        <a className="lateral-marca" href="/" aria-label="Fadwa, inicio"><span className="marca">Fadwa</span></a>
        <nav className="lateral-nav">
          {menu.map((m) => {
            const lab = m.plegado
            const items = lab && !labAbierto && ubic.modo?.id !== 'laboratorio' ? [] : m.items
            return (
              <div key={m.id} className={`lateral-modo modo-${m.id}`}>
                {lab ? (
                  <button type="button" className="lateral-modo-titulo plegable" aria-expanded={labAbierto || ubic.modo?.id === 'laboratorio'} onClick={() => setLabAbierto((v) => !v)}>
                    <span className="lateral-texto">{m.nombre}</span><span className="lateral-chev" aria-hidden="true">{labAbierto || ubic.modo?.id === 'laboratorio' ? '▾' : '▸'}</span>
                  </button>
                ) : <p className="lateral-modo-titulo"><span className="lateral-texto">{m.nombre}</span></p>}
                {items.map((it) => {
                  const activo = ubic.item?.id === it.id
                  if (!it.hijos) {
                    return (
                      <a key={it.id} href={hrefDe(it)} className={`lateral-item${activo ? ' activo' : ''}`} aria-current={activo ? 'page' : undefined} title={it.nombre}>
                        <span className="lateral-icono" aria-hidden="true">{it.icono}</span><span className="lateral-texto">{it.nombre}</span>
                      </a>
                    )
                  }
                  const abierto = !!abiertos[it.id] && !colapsado
                  // 1 clic entra a la primera hoja del grupo; la flecha solo pliega o despliega sus accesos.
                  return (
                    <div key={it.id} className="lateral-grupo">
                      <div className="lateral-fila">
                        <a href={hrefDe(it)} className={`lateral-item${activo ? ' activo' : ''}`} aria-current={activo && !ubic.hijo ? 'page' : undefined} title={it.nombre}>
                          <span className="lateral-icono" aria-hidden="true">{it.icono}</span><span className="lateral-texto">{it.nombre}</span>
                        </a>
                        {!colapsado && (
                          <button type="button" className="lateral-chev-boton" aria-expanded={abierto} aria-label={`${abierto ? 'Plegar' : 'Desplegar'} ${it.nombre}`}
                            onClick={() => setAbiertos((a) => ({ ...a, [it.id]: !a[it.id] }))}>{abierto ? '▾' : '▸'}</button>
                        )}
                      </div>
                      {abierto && (
                        <div className="lateral-hijos">
                          {it.hijos.map((h) => (
                            <a key={h.id} href={hrefDe(h)} className={`lateral-hijo${ubic.hijo?.id === h.id ? ' activo' : ''}`} aria-current={ubic.hijo?.id === h.id ? 'page' : undefined}>{h.nombre}</a>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )
          })}
        </nav>
        <button type="button" className="lateral-colapsar" onClick={alternar} aria-label={colapsado ? 'Expandir menú' : 'Colapsar menú'}>
          <span aria-hidden="true">{colapsado ? '»' : '«'}</span><span className="lateral-texto"> Colapsar</span>
        </button>
      </aside>
      {movil && <button type="button" className="lateral-velo" aria-label="Cerrar menú" onClick={() => setMovil(false)} />}
      <header className="barra-v2">
        <button type="button" className="barra-v2-menu" onClick={alternar} aria-label="Menú" aria-expanded={movil}>☰</button>
        {ruta.length > 0
          ? <nav className="migas" aria-label="Ubicación">{ruta.map((t, i) => <span key={t + i} className={i === ruta.length - 1 ? 'migas-actual' : ''}>{t}</span>)}</nav>
          : <strong className="barra-v2-titulo" aria-hidden="true">{titulo || ubic.item?.nombre}</strong>}
        {ambito && ambito.sucursales.length > 1 && (
          <select value={sucursal} onChange={(e) => setSucursal(e.target.value)} style={{ width: 'auto' }} aria-label="Sucursal">
            {ambito.sucursales.map((s) => <option key={s.sucursal_id} value={s.sucursal_id}>{s.nombre}</option>)}
          </select>
        )}
        {children}
        {enVivo && estaciones}
        <span className="esp" />
        {ambito && <Avisos />}
        {ambito && <a href="/cuenta" className="enlace chico" title="Verificación en dos pasos">{ambito.usuario} · Mi cuenta</a>}
        <button onClick={salir}>Salir</button>
      </header>
    </>
  )
}
