'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, accion, ApiCaida } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import {
  categoriasDeProductos,
  contadorCarta,
  filtrarProductosCarta,
  paginarLista,
  precioDeTexto,
  problemaPrecio,
  resumenImportacion,
  resumenPendiente,
  textoCanalQr,
} from '../../lib/carta.js'
import { nombreEstacion, pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { compararMesasNatural } from '../../lib/salon.js'
import { resolverQrSvg } from '../../lib/qr_mesa.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import { EditorAtrilQr } from './editor_atril_qr.js'
import { CicloVida } from './ciclo_vida.js'
import { ComercialCarta } from './comercial_carta.js'

// Hojas, de izquierda a derecha, como las de una planilla: la carta y el menú Interludio son hojas hermanas.
const HOJAS = [
  ['carta', 'Carta principal'],
  ['interludio', 'Menú Interludio'],
  ['ciclo', 'Ciclo de vida'],
  ['promociones', 'Promociones'],
  ['qr', 'QR de mesas'],
  ['estudio', 'Estudio de diseño'],
]
const HOJA_A_PESTANA = { carta: 'carta', interludio: 'carta', ciclo: 'ciclo', promociones: 'comercial', qr: 'qr', estudio: 'estudio' }

function Paginacion({ info, onCambiar, porPagina, onPorPagina, opciones = [8, 12, 25], testId }) {
  return (
    <nav className="paginacion" aria-label="Paginación" data-testid={testId}>
      <label className="chico">Mostrar:{' '}
        <select value={porPagina} onChange={(e) => onPorPagina(Number(e.target.value))} aria-label="Filas por página">
          {opciones.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <div className="botones">
        <button type="button" disabled={info.pagina <= 1} onClick={() => onCambiar(info.pagina - 1)}>Anterior</button>
        <span className="chico">Página {info.pagina} de {info.paginas}</span>
        <button type="button" disabled={info.pagina >= info.paginas} onClick={() => onCambiar(info.pagina + 1)}>Siguiente</button>
      </div>
    </nav>
  )
}

// Carta y QR de mesa: precios, publicación, QR y estudio de impresión (en pestañas separadas).
export default function Carta() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [estado, setEstado] = useState(null)
  const [pestana, setPestana] = useState('carta')
  const [mesas, setMesas] = useState(null)
  const [precios, setPrecios] = useState({})
  const [motivo, setMotivo] = useState('')
  const [qr, setQr] = useState(null)
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  const [ocupado, setOcupado] = useState(false)
  const [cantMesas, setCantMesas] = useState('10')
  const [sinRed, setSinRed] = useState(false)
  const [menu, setMenu] = useState('carta')
  const hoja = pestana === 'carta' ? menu : (Object.entries(HOJA_A_PESTANA).find(([, p]) => p === pestana) || [pestana])[0]
  const hojaLeida = useRef(false)
  function elegirHoja(id) {
    const p = HOJA_A_PESTANA[id]
    if (!p) return
    setPestana(p)
    if (p === 'carta') setMenu(id)
    setAviso({ tipo: '', texto: '' })
    // ?tab= (y ?hoja= por enlaces previos) deja la hoja en la URL: sobrevive a recargar.
    window.history.replaceState(null, '', `${window.location.pathname}?tab=${id}`)
  }
  useEffect(() => {
    if (hojaLeida.current) return
    hojaLeida.current = true
    const q = new URLSearchParams(window.location.search)
    const id = q.get('tab') || q.get('hoja')
    if (id && HOJA_A_PESTANA[id]) { setPestana(HOJA_A_PESTANA[id]); if (HOJA_A_PESTANA[id] === 'carta') setMenu(id) }
  }, [])
  const [categoriaId, setCategoriaId] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const [paginaCarta, setPaginaCarta] = useState(1)
  const [porPaginaCarta, setPorPaginaCarta] = useState(8)
  const [paginaMesas, setPaginaMesas] = useState(1)
  const [porPaginaMesas, setPorPaginaMesas] = useState(12)
  const [editando, setEditando] = useState(null) // { producto_id, descripcion, nota }
  const cambiaPrecios = !!ambito && ambito.roles.includes('gerencia')
  const gestiona = !!ambito && ['administracion', 'gerencia'].some((r) => ambito.roles.includes(r))

  const cargar = useCallback(async () => {
    if (!sucursal) return
    try {
      const [c, m] = await Promise.all([api(`/cafeteria/sucursales/${sucursal}/carta-publica`), api(`/cafeteria/sucursales/${sucursal}/mesas-qr`)])
      setSinRed(false)
      if (c.estado === 200) setEstado(c.datos)
      else setAviso({ tipo: 'error', texto: mensajeError(c.estado, c.datos) })
      if (m.estado === 200) setMesas([...m.datos].sort(compararMesasNatural))
    } catch (e) {
      if (e instanceof ApiCaida) setSinRed(true)
    }
  }, [sucursal])
  useEffect(() => { setQr(null); setPrecios({}); setEstado(null); setMesas(null); cargar() }, [cargar])
  useEffect(() => { setPaginaCarta(1); setCategoriaId('') }, [menu, busqueda, porPaginaCarta])
  useEffect(() => { setPaginaMesas(1) }, [porPaginaMesas, mesas?.length])

  async function ejecutar(intencion, ruta, cuerpo, exito) {
    setOcupado(true)
    setAviso({ tipo: '', texto: '' })
    try {
      const r = await accion(intencion, ruta, cuerpo)
      if (r.estado === 200) {
        setAviso({ tipo: 'ok', texto: exito(r.datos) })
        await cargar()
        return true
      }
      setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch {
      setAviso({ tipo: 'error', texto: 'Sin conexión: no se registró. Reintenta; no se duplicará.' })
    } finally {
      setOcupado(false)
    }
    return false
  }

  async function guardarPrecio(p) {
    const precio = precioDeTexto(precios[p.producto_id])
    if (precio === null) return setAviso({ tipo: 'error', texto: 'Escribe el precio en pesos, sin decimales y mayor que cero.' })
    const ok = await ejecutar(`precio:${sucursal}:${p.producto_id}:${precio}`,
      `/cafeteria/sucursales/${sucursal}/productos/${encodeURIComponent(p.producto_id)}/precio`, { precio_clp: precio, motivo },
      (d) => (d.cambio
        ? `${p.nombre}: ahora ${pesos(d.precio_clp)} en caja y cocina. El público lo verá al publicar la carta.`
        : `${p.nombre} ya costaba ${pesos(precio)}.`))
    if (ok) setPrecios((x) => { const { [p.producto_id]: _quitado, ...resto } = x; return resto })
  }

  async function guardarFicha(e) {
    e.preventDefault()
    if (!editando) return
    const ok = await ejecutar(
      `ficha:${sucursal}:${editando.producto_id}:${editando.nota}:${editando.descripcion}`,
      `/cafeteria/sucursales/${sucursal}/productos/${encodeURIComponent(editando.producto_id)}/ficha`,
      { descripcion: editando.descripcion, nota: editando.nota },
      (d) => (d.cambio ? 'Ficha actualizada. Se verá al publicar la carta.' : 'Sin cambios en la ficha.'),
    )
    if (ok) setEditando(null)
  }

  const publicar = () => ejecutar(`publicar:${sucursal}:${estado?.revision?.numero ?? 0}:${motivo}`, '/cafeteria/catalogo/publicar',
    { sucursal_id: sucursal, motivo },
    (d) => (d.cambio ? `Carta publicada (revisión ${d.revision}). La web la muestra en unos segundos.` : `No había cambios: sigue la revisión ${d.revision}.`))

  async function emitir(m) {
    if (m.emitido && !window.confirm(`Esto invalida el QR y el PIN impresos de ${m.nombre}. ¿Emitir uno nuevo?`)) return
    setOcupado(true)
    setAviso({ tipo: '', texto: '' })
    try {
      const r = await api(`/cafeteria/mesas/${encodeURIComponent(m.mesa_id)}/qr`, { metodo: 'POST', cuerpo: { sucursal_id: sucursal, accion: 'emitir' } })
      if (r.estado === 200) {
        const origenLanding = (typeof process !== 'undefined' && process.env.NEXT_PUBLIC_ORIGEN_LANDING) || ''
        const resuelto = await resolverQrSvg({
          token: r.datos.token,
          enlace: r.datos.enlace,
          origenLanding,
          qrSvgApi: r.datos.qr_svg,
        })
        setQr({
          ...r.datos,
          nombre: m.nombre,
          enlace: resuelto.enlace || r.datos.enlace || '',
          qr_svg: resuelto.qr_svg || '',
        })
        await cargar()
      } else {
        setAviso({ tipo: 'error', texto: r.estado === 503 ? 'El QR de mesa no está configurado en este servidor (MESA_QR_SECRET).' : mensajeError(r.estado, r.datos) })
      }
    } catch {
      setAviso({ tipo: 'error', texto: 'Sin conexión. Si no ves el QR, vuelve a emitirlo.' })
    } finally {
      setOcupado(false)
    }
  }

  async function importarCarta() {
    setOcupado(true)
    setAviso({ tipo: '', texto: '' })
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/carta/importar`, { metodo: 'POST' })
      if (r.estado === 200) {
        setAviso({ tipo: 'ok', texto: resumenImportacion(r.datos) })
        await cargar()
      } else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setOcupado(false)
    }
  }

  async function crearMesas(e) {
    e.preventDefault()
    const n = Number(cantMesas)
    if (!Number.isInteger(n) || n < 1 || n > 100) return setAviso({ tipo: 'error', texto: 'Indica un número de mesas entre 1 y 100.' })
    setOcupado(true)
    setAviso({ tipo: '', texto: '' })
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/mesas/asegurar`, { metodo: 'POST', cuerpo: { cantidad: n } })
      if (r.estado === 200) {
        setAviso({ tipo: 'ok', texto: r.datos.creadas.length ? `Mesas creadas: ${r.datos.creadas.length}. El local tiene ${r.datos.total}.` : `El local ya tenía ${r.datos.total} mesas: no se cambió nada.` })
        await cargar()
      } else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch (err) {
      setAviso({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setOcupado(false)
    }
  }

  async function canal(m, abrir) {
    const r = await api(`/cafeteria/mesas/${encodeURIComponent(m.mesa_id)}/qr`,
      { metodo: 'POST', cuerpo: { sucursal_id: sucursal, accion: abrir ? 'abrir' : 'cerrar' } }).catch(() => null)
    if (r && r.estado === 200) {
      setAviso({ tipo: 'ok', texto: `${m.nombre}: pedidos por QR ${abrir ? 'abiertos' : 'cerrados'}.` })
      await cargar()
    } else {
      setAviso({ tipo: 'error', texto: r ? mensajeError(r.estado, r.datos) : 'Sin conexión. Vuelve a intentarlo.' })
    }
  }

  const productosFiltrados = useMemo(
    () => filtrarProductosCarta(estado?.productos, { menu, categoriaId, busqueda }),
    [estado?.productos, menu, categoriaId, busqueda],
  )
  const contador = useMemo(() => contadorCarta(productosFiltrados), [productosFiltrados])
  const categoriasMenu = useMemo(
    () => categoriasDeProductos(estado?.productos, menu),
    [estado?.productos, menu],
  )
  const paginaProductos = useMemo(
    () => paginarLista(productosFiltrados, paginaCarta, porPaginaCarta),
    [productosFiltrados, paginaCarta, porPaginaCarta],
  )
  const paginaMesasInfo = useMemo(
    () => paginarLista(mesas || [], paginaMesas, porPaginaMesas),
    [mesas, paginaMesas, porPaginaMesas],
  )
  const hayPrecioEscrito = Object.values(precios).some((v) => String(v).trim() !== '')

  return (
    <>
      <Barra titulo="Carta y QR" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} />
      <main className="pagina pagina-carta">
        <h1 className="titulo-pantalla">Carta y QR</h1>
        {errorAmbito && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {sinRed && <div className="aviso error" role="status">Sin conexión con el sistema. Lo que ves puede estar desactualizado.</div>}
        {aviso.texto && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {ambito && !gestiona && <div className="aviso error" role="alert">Esta pantalla es de administración y gerencia.</div>}
        {gestiona && (
          <div className="bloque">
            <div className="pestanas" role="tablist" data-testid="carta-pestanas">
              {HOJAS.map(([id, nombre]) => (
                <button key={id} role="tab" aria-selected={hoja === id} className={hoja === id ? 'primario' : ''}
                  onClick={() => elegirHoja(id)}>{nombre}</button>
              ))}
            </div>

            {pestana === 'ciclo' && <CicloVida ejecutar={ejecutar} />}
            {pestana === 'comercial' && estado && (
              <ComercialCarta sucursal={sucursal} productos={estado.productos} esGerencia={cambiaPrecios} ejecutar={ejecutar} />
            )}

            {pestana === 'carta' && (
              <section className="panel panel-carta-precios" data-testid="carta-precios">
                <div className="carta-toolbar" data-testid="carta-toolbar">
                  <label className="carta-filtro">Categoría
                    <select value={categoriaId} onChange={(e) => { setCategoriaId(e.target.value); setPaginaCarta(1) }} data-testid="filtro-categoria">
                      <option value="">Todas</option>
                      {categoriasMenu.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
                    </select>
                  </label>
                  <label className="carta-filtro carta-buscar">Buscar
                    <input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Nombre del producto" data-testid="buscar-producto" />
                  </label>
                  <span className="carta-contador chico" data-testid="carta-contador">{contador.total} productos · {contador.activos} activos</span>
                  {estado?.pendientes ? <span className="pill-pendiente" data-testid="pill-pendientes">{estado.pendientes} sin publicar</span> : null}
                  <div className="carta-acciones">
                    <label className="carta-motivo">Motivo
                      <input value={motivo} onChange={(e) => setMotivo(e.target.value)} maxLength={200} placeholder="Ej.: alza del café" />
                    </label>
                    <button type="button" onClick={importarCarta} disabled={ocupado || !sucursal} data-testid="importar-carta">Importar</button>
                    <button type="button" className="primario" disabled={ocupado || !estado || !estado.productos?.length} onClick={publicar} data-testid="publicar-carta">Publicar carta</button>
                  </div>
                </div>
                {estado && (
                  <p className="chico carta-meta">
                    {resumenPendiente(estado)}{estado.retirados ? ` (${estado.retirados} retirados)` : ''}
                    {estado.revision ? ` · Rev. ${estado.revision.numero}, ${estado.revision.publicada_en.slice(0, 16).replace('T', ' ')} UTC` : ''}
                  </p>
                )}
                {!estado && !errorAmbito && <p className="chico">Cargando…</p>}
                {estado && (
                  <div className="tabla-carta" data-testid="tabla-carta">
                    <table className="tabla">
                      <thead>
                        <tr>
                          <th>Producto</th>
                          <th>Categoría</th>
                          <th>Estación</th>
                          <th>En caja</th>
                          <th>Público</th>
                          {cambiaPrecios && <th>Nuevo precio</th>}
                          <th></th>
                        </tr>
                      </thead>
                      <tbody>
                        {paginaProductos.filas.map((p) => (
                          <tr key={p.producto_id}>
                            <td>{p.nombre}</td>
                            <td>{p.categoria || '—'}</td>
                            <td>{nombreEstacion(p.estacion)}</td>
                            <td>{pesos(p.precio_clp)}</td>
                            <td className={p.pendiente ? 'alerta' : ''}>{p.precio_publicado_clp === null ? 'sin publicar' : pesos(p.precio_publicado_clp)}</td>
                            {cambiaPrecios && (
                              <td>
                                <div className="fila">
                                  <input value={precios[p.producto_id] ?? ''} inputMode="numeric" placeholder="$" style={{ width: '7rem' }}
                                    aria-label={`Nuevo precio de ${p.nombre}`}
                                    onChange={(e) => setPrecios((x) => ({ ...x, [p.producto_id]: e.target.value }))} />
                                  <button type="button" disabled={ocupado || precioDeTexto(precios[p.producto_id]) === null} title={precioDeTexto(precios[p.producto_id]) === null ? 'Escribe el nuevo precio para guardarlo' : undefined} onClick={() => guardarPrecio(p)}>Guardar</button>
                                </div>
                                {problemaPrecio(precios[p.producto_id]) && <div className="chico alerta">{problemaPrecio(precios[p.producto_id])}</div>}
                              </td>
                            )}
                            <td>
                              <button type="button" disabled={ocupado} onClick={() => setEditando({
                                producto_id: p.producto_id,
                                nombre: p.nombre,
                                descripcion: p.descripcion || '',
                                nota: p.nota || '',
                              })}>Editar</button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <Paginacion
                      info={paginaProductos}
                      onCambiar={setPaginaCarta}
                      porPagina={porPaginaCarta}
                      onPorPagina={setPorPaginaCarta}
                      testId="paginacion-carta"
                    />
                  </div>
                )}
                {estado && productosFiltrados.length === 0 && <p className="chico">No hay productos con este filtro.</p>}
                {hayPrecioEscrito && <p className="chico">Hay precios escritos sin guardar: se guardan de a uno con «Guardar».</p>}

                {editando && (
                  <form className="panel ficha-producto" onSubmit={guardarFicha} data-testid="ficha-producto">
                    <h3>Editar · {editando.nombre}</h3>
                    <label>Descripción
                      <textarea value={editando.descripcion} rows={3} onChange={(e) => setEditando((x) => ({ ...x, descripcion: e.target.value }))} />
                    </label>
                    <label>Nota del producto (opcional)
                      <input value={editando.nota} maxLength={300} onChange={(e) => setEditando((x) => ({ ...x, nota: e.target.value }))} placeholder="Ej.: También disponible en versión frappé." data-testid="nota-producto" />
                    </label>
                    <div className="fila">
                      <button type="submit" className="primario" disabled={ocupado}>Guardar ficha</button>
                      <button type="button" disabled={ocupado} onClick={() => setEditando(null)}>Cancelar</button>
                    </div>
                  </form>
                )}
              </section>
            )}

            {pestana === 'qr' && (
              <section className="panel" data-testid="qr-mesas">
                <form onSubmit={crearMesas} className="carta-toolbar carta-toolbar-mesas">
                  <strong>Mesas del local</strong>
                  <label className="carta-filtro">Cantidad
                    <input type="number" min="1" max="100" value={cantMesas} onChange={(e) => setCantMesas(e.target.value)} data-testid="cantidad-mesas" />
                  </label>
                  <button type="submit" disabled={ocupado || !sucursal} data-testid="crear-mesas">Crear las que faltan</button>
                  <p className="chico" style={{ margin: 0 }}>Crea Mesa 1…N. No renombra ni borra las existentes.</p>
                </form>
                <p className="chico">Cada mesa tiene un QR firmado y un PIN de 4 dígitos. Emitir uno nuevo anula el anterior.</p>
                {qr && (
                  <div className="panel no-imprimir" role="status" style={{ borderColor: 'var(--teal)' }} data-testid="qr-emitido">
                    <h3>{qr.nombre}: QR nuevo</h3>
                    {qr.qr_svg
                      ? <img src={qr.qr_svg} alt={`Código QR de ${qr.nombre}`} width={160} height={160} />
                      : <p className="chico alerta">No hay dirección de la web pública (ORIGEN_LANDING) para dibujar el QR. Código de la mesa: <code>{qr.token}</code></p>}
                    <p style={{ fontSize: '1.6rem', margin: '.4rem 0' }}>PIN <strong style={{ letterSpacing: '.2em' }}>{qr.pin}</strong></p>
                    <p className="chico">Vence el {new Date(qr.expira * 1000).toLocaleDateString('es-CL', { timeZone: 'America/Santiago' })}. No se podrá ver de nuevo.</p>
                    <div className="fila">
                      <button type="button" disabled={!qr.qr_svg} onClick={() => imprimirConClase('imprime-qr-mesa')} data-testid="imprimir-qr-emitido">Imprimir</button>
                      <button type="button" onClick={() => setQr(null)}>Ya lo imprimí, ocultar</button>
                    </div>
                  </div>
                )}
                {mesas && mesas.length === 0 && <p className="chico">Este local no tiene mesas.</p>}
                {mesas && mesas.length > 0 && (
                  <div className="tabla-carta">
                    <table className="tabla">
                      <thead><tr><th>Mesa</th><th>Estado</th><th></th></tr></thead>
                      <tbody>
                        {paginaMesasInfo.filas.map((m) => (
                          <tr key={m.mesa_id}>
                            <td>{m.nombre}</td>
                            <td className={m.bloqueada ? 'alerta' : ''}>{textoCanalQr(m)}</td>
                            <td className="fila">
                              <button type="button" className={m.emitido ? '' : 'primario'} disabled={ocupado} onClick={() => emitir(m)}>{m.emitido ? 'Emitir nuevo' : 'Emitir QR'}</button>
                              {m.emitido && <button type="button" disabled={ocupado} onClick={() => canal(m, m.canal === 'cerrado')}>{m.canal === 'cerrado' ? 'Abrir pedidos' : 'Cerrar pedidos'}</button>}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <Paginacion
                      info={paginaMesasInfo}
                      onCambiar={setPaginaMesas}
                      porPagina={porPaginaMesas}
                      onPorPagina={setPorPaginaMesas}
                      opciones={[10, 12, 25]}
                      testId="paginacion-mesas"
                    />
                  </div>
                )}
              </section>
            )}

            {pestana === 'estudio' && (
              <section className="panel panel-estudio" data-testid="estudio-diseno">
                <EditorAtrilQr
                  sucursalId={sucursal}
                  empresa={ambito?.empresa}
                  sucursal={(ambito?.sucursales || []).find((x) => x.sucursal_id === sucursal) || {}}
                  qrEmitido={qr}
                  siempreAbierto
                  onAviso={setAviso}
                />
              </section>
            )}
          </div>
        )}
      </main>
    </>
  )
}
