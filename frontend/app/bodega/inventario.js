'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { useAmbito } from '../../lib/ambito.js'
import {
  cantidad, cantidadPositiva, contadoresGuardado, enUbicacion, etiquetaUnidad, filtrarExistencias,
  filtrarPorDestino, NOMBRE_MOVIMIENTO, mesAnterior, resumenGuardado, siguienteGuardado,
} from '../../lib/bodega.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { fechaHoraDocumento } from '../../lib/pos_rapido.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import { VoucherImprimibleFadwa } from '../caja/membrete_fadwa.js'

const BASE = '/cafeteria/inventario'
const FECHA = new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Santiago' })

function useDatos(ruta) {
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')
  const cargar = useCallback(async () => {
    if (!ruta) return
    try {
      const r = await api(ruta)
      if (r.estado === 200) { setDatos(r.datos); setError('') } else setError(mensajeError(r.estado, r.datos))
    } catch {
      setError('Sin conexión con el sistema.')
    }
  }, [ruta])
  useEffect(() => { cargar() }, [cargar])
  return [datos, error, cargar]
}

function ElegirInsumo({ insumos, valor, alCambiar, etiqueta = 'Insumo' }) {
  return (
    <label>{etiqueta}
      <select value={valor} onChange={(e) => alCambiar(e.target.value)}>
        <option value="">Elegir…</option>
        {insumos.map((i) => <option key={i.insumo_id} value={i.insumo_id}>{i.nombre}</option>)}
      </select>
    </label>
  )
}

// Bodega y cocina (INV, ADR-0015): cada una con su saldo. Llevar algo de la bodega a la cocina lo resta de una
// y lo suma a la otra; el inventario total no cambia. El consumo se descuenta al vender, en la cocina.
export function BodegaYTraslados({ sucursal, roles, ejecutar }) {
  const [datos, error, cargar] = useDatos(sucursal && `${BASE}/${sucursal}`)
  const [movs, , cargarMovs] = useDatos(sucursal && `${BASE}/${sucursal}/movimientos?tipo=traslados`)
  const [busqueda, setBusqueda] = useState('')
  const puede = (...lista) => lista.some((r) => roles.includes(r))

  async function hacer(...args) {
    const ok = await ejecutar(...args)
    if (ok) { await cargar(); await cargarMovs() }
    return ok
  }

  if (error && !datos) return <div className="aviso error" role="alert">{error}</div>
  if (!datos) return <p className="chico">Cargando…</p>
  const conAlgo = filtrarExistencias(
    datos.productos.filter((p) => Number(enUbicacion(p, 'almacen').saldo) !== 0 || p.guardado),
    { texto: busqueda },
  )
  const corrige = puede('administracion')
  // Traslados con sus dos movimientos: se muestra la entrada en el destino.
  const traslados = (movs || []).filter((m) => Number(m.cantidad) > 0)
  return (
    <div className="bloque">
      {puede('caja', 'produccion', 'bodega', 'administracion', 'compras') && (
        <Trasladar sucursal={sucursal} productos={datos.productos} ubicaciones={datos.ubicaciones} corrige={corrige} hacer={hacer} />
      )}
      <section className="panel">
        <h2>Lo que hay en la bodega</h2>
        <p className="chico">Lo comprado entra aquí al registrar «Recibir compra». Sale solo cuando alguien lo pasa a la cocina o se da de baja.</p>
        <label className="filtro-buscar">Buscar insumo
          <input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Nombre…" autoComplete="off" data-testid="buscar-bodega" />
        </label>
        {conAlgo.length === 0 && <p className="chico">{busqueda.trim() ? 'Ningún insumo coincide con la búsqueda.' : 'La bodega está vacía.'}</p>}
        {conAlgo.length > 0 && (
          <div className="tabla-scroll">
            <table className="tabla">
              <thead><tr><th>Insumo</th><th>En bodega</th><th>En cocina</th><th>Total</th></tr></thead>
              <tbody>
                {conAlgo.map((p) => {
                  const b = enUbicacion(p, 'almacen')
                  return (
                    <tr key={p.insumo_id}>
                      <td>{p.nombre}
                        {Number(b.saldo) - Number(b.disponible) > 0 && <div className="alerta chico">Vencido o bloqueado: {cantidad(Number(b.saldo) - Number(b.disponible), p.unidad)}</div>}
                        {Number(b.saldo) < 0 && <div className="aviso error chico">Salió más de lo que había anotado: cuenten la bodega.</div>}</td>
                      <td>{cantidad(b.saldo, p.unidad)}</td>
                      <td>{cantidad(enUbicacion(p, 'operativa').saldo, p.unidad)}</td>
                      <td>{cantidad(p.saldo, p.unidad)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="panel">
        <h2>Traslados</h2>
        {traslados.length === 0 && <p className="chico">No hay traslados en los últimos 30 días.</p>}
        {traslados.length > 0 && (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Fecha</th><th>Insumo</th><th>Cantidad</th><th>Desde → hacia</th><th>Quién</th>{corrige && <th />}</tr></thead>
            <tbody>
              {traslados.map((m) => (
                <tr key={m.id}>
                  <td>{FECHA.format(new Date(m.creado_en))}</td>
                  <td>{m.nombre}{m.motivo && <div className="chico">{m.motivo}</div>}
                    {m.excepcional && <div className="alerta chico">Corrección autorizada</div>}
                    {m.anula_a && <div className="chico">Anula un traslado anterior</div>}
                    {m.anulado && <div className="alerta chico">Anulado</div>}</td>
                  <td>{cantidad(m.cantidad, m.unidad)}</td>
                  <td>{m.origen} → {m.destino}</td>
                  <td>{m.usuario}</td>
                  {corrige && <td>{!m.anulado && !m.anula_a && <Anular traslado={m} hacer={hacer} />}</td>}
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </section>
      {puede('administracion', 'gerencia') && <QueSeGuarda productos={datos.productos} hacer={hacer} />}
    </div>
  )
}

function Trasladar({ sucursal, productos, ubicaciones, corrige, hacer }) {
  const { ambito } = useAmbito()
  const empresa = ambito?.empresa || null
  const sucursalInfo = (ambito?.sucursales || []).find((s) => s.sucursal_id === sucursal) || null
  const almacen = ubicaciones.find((u) => u.tipo === 'almacen' && u.principal) || {}
  const operativa = ubicaciones.find((u) => u.tipo === 'operativa' && u.principal) || {}
  const [insumo, setInsumo] = useState('')
  const [cuanto, setCuanto] = useState('')
  const [medida, setMedida] = useState('envases')
  const [nota, setNota] = useState('')
  const [origen, setOrigen] = useState(almacen.ubicacion_id || '')
  const [destino, setDestino] = useState(operativa.ubicacion_id || '')
  const [excepcional, setExcepcional] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [ultimoVale, setUltimoVale] = useState(null)
  const intento = useRef(crypto.randomUUID())
  const elegido = productos.find((p) => p.insumo_id === insumo)
  const contenido = elegido ? Number(elegido.contenido_envase) : 1
  const n = cantidadPositiva(cuanto)
  const enOrigen = elegido && (elegido.ubicaciones.find((u) => u.ubicacion_id === origen) || {})
  const pide = n === null ? 0 : (contenido !== 1 && medida === 'envases' ? n * contenido : n)
  const sobra = enOrigen && pide > Math.max(Number(enOrigen.disponible), 0)
  const nombreDe = (id) => (ubicaciones.find((u) => u.ubicacion_id === id) || {}).nombre || id

  async function trasladar() {
    setOcupado(true)
    const cuerpo = { insumo_id: insumo, cantidad: n, en_envases: contenido !== 1 && medida === 'envases', nota: nota.trim() || null,
      origen_id: origen, destino_id: destino, excepcional: sobra && excepcional }
    const datos = await hacer(`traslado:${intento.current}:${JSON.stringify(cuerpo)}`, `${BASE}/${sucursal}/traslados`, cuerpo,
      (d) => `Anotado: ${cantidad(d.cantidad, elegido.unidad)} de ${elegido.nombre} pasaron de ${nombreDe(origen)} a ${nombreDe(destino)}. En ${nombreDe(origen).toLowerCase()} quedan ${cantidad(d.queda_en_origen, elegido.unidad)}.`)
    if (datos) {
      setUltimoVale({
        id: datos.traslado_id,
        tipo: 'traslado',
        filas: [
          ['Tipo', 'Traslado bodega → cocina'],
          ['Insumo', elegido.nombre],
          ['Cantidad', cantidad(datos.cantidad || n, elegido.unidad)],
          ['Origen', nombreDe(origen)],
          ['Destino', nombreDe(destino)],
          ['Nota', nota.trim() || '—'],
          ['Fecha', fechaHoraDocumento()],
        ],
      })
      intento.current = crypto.randomUUID(); setInsumo(''); setCuanto(''); setNota(''); setExcepcional(false)
    }
    setOcupado(false)
  }

  return (
    <section className="panel">
      <h2>Pasar de la bodega a la cocina</h2>
      {ultimoVale && (
        <p className="chico no-imprimir">
          {ultimoVale.id && <a className="boton" href={urlApi(`${BASE}/traslados/${ultimoVale.id}/pdf`)} download>Imprimir vale (PDF)</a>}
          {' '}
          <button type="button" onClick={() => imprimirConClase('imprime-comprobante')}>Imprimir vale</button>
          <VoucherImprimibleFadwa
            titulo="VALE DE TRASLADO"
            empresa={empresa}
            sucursal={sucursalInfo}
            meta={{ fecha: fechaHoraDocumento(), folio: ultimoVale.id ? String(ultimoVale.id).slice(-8).toUpperCase() : undefined }}
            filas={ultimoVale.filas}
            firmas={['Responsable']}
            testId="vale-traslado"
          />
        </p>
      )}
      <p className="chico">Queda con tu nombre y la hora. Hazlo cada vez que saques algo de la bodega: si no, la cocina aparece en negativo y la bodega con más de lo que hay.</p>
      <div className="campos">
        <ElegirInsumo insumos={productos} valor={insumo} alCambiar={setInsumo} etiqueta="1. ¿Qué sacas?" />
        <label>2. ¿Cuánto?<input inputMode="decimal" value={cuanto} onChange={(e) => setCuanto(e.target.value)} /></label>
        {elegido && contenido !== 1 && (
          <label>En qué medida
            <select value={medida} onChange={(e) => setMedida(e.target.value)}>
              <option value="envases">envases completos de {cantidad(contenido, elegido.unidad)}</option>
              <option value="unidad">{cantidad(1, elegido.unidad).replace(/^1 /, '')} (cantidad exacta)</option>
            </select>
          </label>
        )}
        {corrige && ubicaciones.length > 0 && (
          <>
            <label>Desde
              <select value={origen} onChange={(e) => setOrigen(e.target.value)}>
                {ubicaciones.map((u) => <option key={u.ubicacion_id} value={u.ubicacion_id}>{u.nombre}</option>)}
              </select>
            </label>
            <label>Hacia
              <select value={destino} onChange={(e) => setDestino(e.target.value)}>
                {ubicaciones.map((u) => <option key={u.ubicacion_id} value={u.ubicacion_id}>{u.nombre}</option>)}
              </select>
            </label>
          </>
        )}
        <label>{sobra ? 'Motivo de la corrección' : 'Nota (opcional, ej. para el turno de la tarde)'}<input maxLength={300} value={nota} onChange={(e) => setNota(e.target.value)} /></label>
        <button className="primario" disabled={ocupado || !elegido || n === null || origen === destino || (sobra && !(corrige && excepcional && nota.trim().length >= 10))}
          onClick={trasladar}>Pasar a cocina</button>
      </div>
      {elegido && n !== null && <p className="chico" role="status" data-testid="resumen-traslado"><strong>Vas a pasar {cantidad(pide, elegido.unidad)}</strong> de {elegido.nombre} a {nombreDe(destino).toLowerCase()}{contenido !== 1 && medida === 'envases' ? ` (${cuanto} envase(s) de ${cantidad(contenido, elegido.unidad)})` : ''}.</p>}
      {enOrigen && <p className="chico">En {nombreDe(origen).toLowerCase()} hay {cantidad(enOrigen.disponible, elegido.unidad)} disponibles.</p>}
      {sobra && !corrige && <p className="alerta chico">No hay tanto en {nombreDe(origen).toLowerCase()}. Si de verdad lo sacaste, avisa a administración para que cuente la bodega.</p>}
      {sobra && corrige && (
        <label className="casilla chico">
          <input type="checkbox" checked={excepcional} onChange={(e) => setExcepcional(e.target.checked)} />
          Autorizo trasladar más de lo disponible (corrección; escribe el motivo, al menos 10 letras)
        </label>
      )}
    </section>
  )
}

function Anular({ traslado, hacer }) {
  const [motivo, setMotivo] = useState('')
  return (
    <div className="fila">
      <input aria-label={`Motivo para anular el traslado de ${traslado.nombre}`} placeholder="Motivo" value={motivo} onChange={(e) => setMotivo(e.target.value)} style={{ maxWidth: 180 }} />
      <button disabled={motivo.trim().length < 10} onClick={() => hacer(`anular:${traslado.traslado_id}`, `${BASE}/traslados/${traslado.traslado_id}/anulacion`,
        { motivo: motivo.trim() }, 'Traslado anulado: lo trasladado volvió a su lugar.')}>Anular</button>
    </div>
  )
}

function QueSeGuarda({ productos, hacer }) {
  const [abierto, setAbierto] = useState(false)
  const [busqueda, setBusqueda] = useState('')
  const [destino, setDestino] = useState('todos')
  const [locales, setLocales] = useState({})
  const [guardando, setGuardando] = useState({})
  const [errores, setErrores] = useState({})
  const productosRef = useRef(productos)

  useEffect(() => {
    if (productosRef.current !== productos) {
      productosRef.current = productos
      setLocales({})
      setErrores({})
      setGuardando({})
    }
  }, [productos])

  const conEstado = productos.map((p) => (
    p.insumo_id in locales ? { ...p, guardado: locales[p.insumo_id] } : p
  ))
  const contadores = contadoresGuardado(conEstado)
  const visibles = filtrarPorDestino(conEstado, { texto: busqueda, destino })
  const resumen = resumenGuardado(contadores)

  async function cambiarDestino(p) {
    const actual = p.insumo_id in locales ? locales[p.insumo_id] : p.guardado
    const nuevo = siguienteGuardado(actual)
    setLocales((x) => ({ ...x, [p.insumo_id]: nuevo }))
    setErrores((x) => {
      if (!(p.insumo_id in x)) return x
      const n = { ...x }
      delete n[p.insumo_id]
      return n
    })
    setGuardando((x) => ({ ...x, [p.insumo_id]: true }))
    const ok = await hacer(
      `guardado:${crypto.randomUUID()}`,
      `${BASE}/insumos/${p.insumo_id}/guardado`,
      { guardado: nuevo },
      nuevo ? `${p.nombre} entrará a la bodega.` : `${p.nombre} entrará a la cocina.`,
    )
    setGuardando((x) => {
      const n = { ...x }
      delete n[p.insumo_id]
      return n
    })
    if (!ok) {
      setLocales((x) => {
        const n = { ...x }
        delete n[p.insumo_id]
        return n
      })
      setErrores((x) => ({ ...x, [p.insumo_id]: 'No se pudo guardar. Inténtalo de nuevo.' }))
    }
  }

  function limpiarBusqueda() {
    setBusqueda('')
    setDestino('todos')
  }

  return (
    <section className="panel" data-testid="destino-insumos">
      <button
        type="button"
        className="destino-insumos-cabecera"
        aria-expanded={abierto}
        onClick={() => setAbierto((v) => !v)}
        data-testid="destino-insumos-toggle"
      >
        <div className="destino-insumos-titulo">
          <h2>Qué se guarda en la bodega</h2>
          <p className="chico destino-insumos-resumen" data-testid="destino-insumos-resumen">{resumen}</p>
        </div>
        <span className="destino-insumos-chevron" aria-hidden="true">{abierto ? '▾' : '▸'}</span>
      </button>
      {abierto && (
        <div className="destino-insumos-cuerpo">
          <p className="chico">
            Configuración de recepción: «Bodega» entra al almacén; «Cocina» va directo a la operativa
            (frutas, verduras, masa de fajitas…). Al recibir se puede elegir otro lugar.
          </p>
          <div className="destino-insumos-toolbar">
            <div className="destino-insumos-buscar">
              <input
                value={busqueda}
                onChange={(e) => setBusqueda(e.target.value)}
                placeholder="Buscar insumo…"
                autoComplete="off"
                aria-label="Buscar insumo"
                data-testid="destino-insumos-buscar"
              />
              {busqueda.trim() && (
                <button type="button" className="limpiar" onClick={() => setBusqueda('')} data-testid="destino-insumos-limpiar">
                  Limpiar
                </button>
              )}
            </div>
            <div className="destino-insumos-filtros" role="group" aria-label="Filtrar por destino">
              <button type="button" className={destino === 'todos' ? 'activo' : ''} onClick={() => setDestino('todos')} data-testid="filtro-destino-todos">
                Todos ({contadores.total})
              </button>
              <button type="button" className={destino === 'bodega' ? 'activo' : ''} onClick={() => setDestino('bodega')} data-testid="filtro-destino-bodega">
                En bodega ({contadores.bodega})
              </button>
              <button type="button" className={destino === 'cocina' ? 'activo' : ''} onClick={() => setDestino('cocina')} data-testid="filtro-destino-cocina">
                Directo a cocina ({contadores.cocina})
              </button>
            </div>
          </div>
          {visibles.length === 0 && (
            <div className="destino-vacio" data-testid="destino-insumos-vacio">
              <p className="chico">Ningún insumo coincide con la búsqueda o el filtro.</p>
              <button type="button" onClick={limpiarBusqueda}>Limpiar filtro</button>
            </div>
          )}
          {visibles.length > 0 && (
            <div className="destino-insumos-lista" data-testid="destino-insumos-lista">
              {visibles.map((p) => {
                const ocupado = !!guardando[p.insumo_id]
                const fallo = errores[p.insumo_id]
                const clase = [
                  'destino-insumo',
                  ocupado ? 'guardando' : '',
                  fallo ? 'error' : '',
                ].filter(Boolean).join(' ')
                return (
                  <div key={p.insumo_id} className={clase} data-testid={`destino-insumo-${p.insumo_id}`}>
                    <div className="destino-insumo-texto">
                      <span className="destino-insumo-nombre">{p.nombre}</span>
                      <span className="destino-insumo-meta">
                        {etiquetaUnidad(p.unidad) && <span className="destino-badge">{etiquetaUnidad(p.unidad)}</span>}
                        {fallo && <span className="chico" role="alert">{fallo}</span>}
                      </span>
                    </div>
                    <button
                      type="button"
                      className={`destino-switch ${p.guardado ? 'bodega' : 'cocina'}`}
                      aria-pressed={p.guardado}
                      aria-label={p.guardado ? `${p.nombre}: entra a bodega. Cambiar a cocina` : `${p.nombre}: entra a cocina. Cambiar a bodega`}
                      disabled={ocupado}
                      onClick={() => cambiarDestino(p)}
                      data-testid={`destino-switch-${p.insumo_id}`}
                    >
                      {p.guardado ? 'Bodega' : 'Cocina'}
                    </button>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </section>
  )
}

// Reportes (INV §9): inventario y valorización por ubicación, movimientos, traslados, consumos, mermas, producción y ajustes,
// diferencias del mes y bajas de insumos. Todo se puede descargar para Excel.
export function Reportes({ sucursal, roles, ejecutar }) {
  const hoy = new Date()
  const [periodo, setPeriodo] = useState(mesAnterior(hoy, true))
  const [tipo, setTipo] = useState('')
  const [ubicacion, setUbicacion] = useState('')
  const [datos, error, cargar] = useDatos(sucursal && `${BASE}/${sucursal}`)
  const filtro = new URLSearchParams({ ...(tipo && { tipo }), ...(ubicacion && { ubicacion }) }).toString()
  const [movs] = useDatos(sucursal && datos && `${BASE}/${sucursal}/movimientos${filtro ? `?${filtro}` : ''}`)
  const [dif, , cargarDif] = useDatos(sucursal && `${BASE}/${sucursal}/diferencias/${periodo.anio}/${periodo.mes}`)
  const administra = roles.includes('administracion')

  async function hacer(...args) {
    const ok = await ejecutar(...args)
    if (ok) { await cargar(); await cargarDif() }
    return ok
  }

  if (error && !datos) return <div className="aviso error" role="alert">{error}</div>
  if (!datos) return <p className="chico">Cargando…</p>
  const v = datos.valor
  return (
    <div className="bloque">
      <section className="panel">
        <h2>Inventario por ubicación</h2>
        {v && <p>Valor total: <strong>{pesos(v.total_clp)}</strong> · {datos.ubicaciones.map((u) => `${u.nombre} ${pesos(v.por_ubicacion[u.ubicacion_id])}`).join(' · ')}
          {v.sin_precio > 0 && <span className="chico"> ({v.sin_precio} insumo(s) sin precio conocido no suman)</span>}</p>}
        <p className="chico">Valorizado con el último precio de compra, solo para gestión.</p>
        <div className="tabla-scroll"><table className="tabla">
          <thead><tr><th>Insumo</th>{datos.ubicaciones.map((u) => <th key={u.ubicacion_id}>{u.nombre}</th>)}<th>Total</th>{v && <th>Valor</th>}</tr></thead>
          <tbody>
            {datos.productos.filter((p) => Number(p.saldo) !== 0 || p.ubicaciones.some((u) => Number(u.saldo) !== 0)).map((p) => (
              <tr key={p.insumo_id}>
                <td>{p.nombre}<div className="chico">{p.insumo_id}{p.ultima_recepcion && ` · recibido ${p.ultima_recepcion}`}{p.proximo_vencimiento && ` · vence ${p.proximo_vencimiento}`}</div></td>
                {p.ubicaciones.map((u) => <td key={u.ubicacion_id}>{cantidad(u.saldo, p.unidad)}</td>)}
                <td>{cantidad(p.saldo, p.unidad)}</td>
                {v && <td>{p.valor_clp === null ? 'sin precio' : pesos(p.valor_clp)}</td>}
              </tr>
            ))}
          </tbody>
        </table></div>
        <div className="fila" style={{ flexWrap: 'wrap', gap: '.5rem' }}>
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/reportes/inventario.csv`)} download>CSV</a>
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/reportes/inventario.xlsx`)} download>Excel</a>
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/reportes/inventario.pdf`)} download>PDF</a>
        </div>
      </section>
      <Kardex sucursal={sucursal} productos={datos.productos} />
      <MermaRapida sucursal={sucursal} datos={datos} hacer={hacer} administra={administra} />
      <ProduccionTanda sucursal={sucursal} hacer={hacer} roles={roles} />
      <section className="panel">
        <h2>Movimientos de los últimos 30 días</h2>
        <div className="campos">
          <label>Qué
            <select value={tipo} onChange={(e) => setTipo(e.target.value)}>
              <option value="">Todos</option>
              <option value="ingresos">Ingresos (compras recibidas)</option>
              <option value="traslados">Traslados bodega ↔ cocina</option>
              <option value="consumos">Consumos por ventas</option>
              <option value="mermas">Mermas y bajas</option>
              <option value="produccion">Producción</option>
              <option value="ajustes">Ajustes por conteo</option>
            </select>
          </label>
          <label>Dónde
            <select value={ubicacion} onChange={(e) => setUbicacion(e.target.value)}>
              <option value="">Bodega y cocina</option>
              {datos.ubicaciones.map((u) => <option key={u.ubicacion_id} value={u.ubicacion_id}>{u.nombre}</option>)}
            </select>
          </label>
        </div>
        {movs && movs.length === 0 && <p className="chico">No hay movimientos.</p>}
        {movs && movs.length > 0 && (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Fecha</th><th>Insumo</th><th>Dónde</th><th>Qué pasó</th><th>Cantidad</th><th>Queda ahí</th><th>Quién</th></tr></thead>
            <tbody>
              {movs.map((m) => (
                <tr key={m.id}>
                  <td>{FECHA.format(new Date(m.creado_en))}</td>
                  <td>{m.nombre}</td>
                  <td>{m.ubicacion}</td>
                  <td>{NOMBRE_MOVIMIENTO[m.causa] || m.causa}{m.motivo && <div className="chico">{m.motivo}</div>}</td>
                  <td>{Number(m.cantidad) > 0 ? '+' : ''}{cantidad(m.cantidad, m.unidad)}</td>
                  <td>{cantidad(m.saldo, m.unidad)}</td>
                  <td>{m.usuario}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
        {movs && movs.length >= 500 && <p className="chico">Se muestran los 500 más recientes; la planilla trae todos.</p>}
        <div className="fila" style={{ flexWrap: 'wrap', gap: '.5rem' }}>
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/reportes/movimientos.csv${filtro ? `?${filtro}` : ''}`)} download>CSV</a>
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/reportes/movimientos.xlsx${filtro ? `?${filtro}` : ''}`)} download>Excel</a>
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/reportes/movimientos.pdf${filtro ? `?${filtro}` : ''}`)} download>PDF</a>
        </div>
      </section>
      <section className="panel">
        <h2>Diferencias de conteo del mes</h2>
        <div className="campos">
          <label>Mes<input type="month" value={`${periodo.anio}-${String(periodo.mes).padStart(2, '0')}`}
            onChange={(e) => { const [a, m] = e.target.value.split('-').map(Number); if (a && m) setPeriodo({ anio: a, mes: m }) }} /></label>
        </div>
        {dif && dif.filas.length === 0 && <p className="chico">Sin diferencias en ese mes.</p>}
        {dif && dif.filas.length > 0 && (
          <>
            {'total_clp' in dif && <p>Valor de las diferencias: <strong>{pesos(dif.total_clp)}</strong>{dif.pendientes > 0 && ` · ${dif.pendientes} por revisar`}</p>}
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Insumo</th><th>Dónde</th><th>Sistema / contado</th><th>Diferencia</th><th>Decisión</th>{'total_clp' in dif && <th>Valor</th>}</tr></thead>
              <tbody>
                {dif.filas.map((f) => (
                  <tr key={f.conteo_id}>
                    <td>{f.nombre}<div className="chico">{f.causa} · {f.contado_por}</div></td>
                    <td>{f.ubicacion}</td>
                    <td>{cantidad(f.sistema, f.unidad)} / {cantidad(f.contado, f.unidad)}</td>
                    <td>{cantidad(f.diferencia, f.unidad)}</td>
                    <td>{f.decision === 'aprobado' ? 'Ajustado' : f.decision === 'rechazado' ? 'No se ajustó' : 'Por revisar'}
                      {f.autorizado_por && <div className="chico">{f.autorizado_por}: {f.motivo_autorizacion}</div>}</td>
                    {'total_clp' in dif && <td>{f.valor_clp === null ? 'sin precio' : pesos(f.valor_clp)}</td>}
                  </tr>
                ))}
              </tbody>
            </table></div>
          </>
        )}
        <a className="enlace" href={urlApi(`${BASE}/${sucursal}/reportes/diferencias/${periodo.anio}/${periodo.mes}.csv`)} download>Descargar para Excel</a>
      </section>
      {administra && <DarDeBaja sucursal={sucursal} datos={datos} hacer={hacer} />}
    </div>
  )
}

function DarDeBaja({ sucursal, datos, hacer }) {
  const { ambito } = useAmbito()
  const empresa = ambito?.empresa || null
  const sucursalInfo = (ambito?.sucursales || []).find((s) => s.sucursal_id === sucursal) || null
  const [f, setF] = useState({ insumo_id: '', ubicacion_id: '', cantidad: '', tipo: 'vencido', motivo: '' })
  const [ultimoVale, setUltimoVale] = useState(null)
  const intento = useRef(crypto.randomUUID())
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))
  const elegido = datos.productos.find((p) => p.insumo_id === f.insumo_id)
  const n = cantidadPositiva(f.cantidad)

  async function registrar() {
    const cuerpo = { ...f, cantidad: n, motivo: f.motivo.trim() }
    const datosResp = await hacer(`baja:${intento.current}`, `${BASE}/${sucursal}/bajas`, cuerpo, `Baja registrada: salió ${cantidad(n, elegido.unidad)} de ${elegido.nombre}.`)
    if (datosResp) {
      setUltimoVale({
        id: datosResp.baja_id,
        filas: [
          ['Tipo', f.tipo === 'vencido' ? 'Vencido / bloqueado' : 'Dañado'],
          ['Insumo', elegido.nombre],
          ['Cantidad', cantidad(n, elegido.unidad)],
          ['Motivo', f.motivo.trim()],
          ['Fecha', fechaHoraDocumento()],
        ],
      })
      intento.current = crypto.randomUUID(); setF((x) => ({ ...x, cantidad: '', motivo: '' }))
    }
  }

  return (
    <section className="panel">
      <h2>Dar de baja un insumo</h2>
      <p className="chico">Para lo vencido o dañado que se bota. Sale de la ubicación donde estaba y queda como merma, no como venta.</p>
      <div className="campos">
        <ElegirInsumo insumos={datos.productos} valor={f.insumo_id} alCambiar={(v) => setF((x) => ({ ...x, insumo_id: v }))} />
        <label>Dónde estaba
          <select value={f.ubicacion_id} onChange={set('ubicacion_id')}>
            <option value="">Elegir…</option>
            {datos.ubicaciones.map((u) => <option key={u.ubicacion_id} value={u.ubicacion_id}>{u.nombre}</option>)}
          </select>
        </label>
        <label>Por qué
          <select value={f.tipo} onChange={set('tipo')}>
            <option value="vencido">Vencido o bloqueado</option>
            <option value="danado">Dañado</option>
          </select>
        </label>
        <label>Cantidad{elegido ? ` (${cantidad(1, elegido.unidad).replace(/^1 /, '')})` : ''}<input inputMode="decimal" value={f.cantidad} onChange={set('cantidad')} /></label>
        <label>Qué pasó<input maxLength={300} value={f.motivo} onChange={set('motivo')} /></label>
        <button className="peligro" disabled={!elegido || !f.ubicacion_id || n === null || !f.motivo.trim()} onClick={registrar}>Dar de baja</button>
      </div>
      {ultimoVale && (
        <p className="chico no-imprimir">
          {ultimoVale.id && <a className="boton" href={urlApi(`${BASE}/bajas/${ultimoVale.id}/pdf`)} download>Imprimir vale (PDF)</a>}
          {' '}
          <button type="button" onClick={() => imprimirConClase('imprime-comprobante')}>Imprimir vale</button>
          <VoucherImprimibleFadwa
            titulo="VALE DE MERMA / BAJA"
            empresa={empresa}
            sucursal={sucursalInfo}
            meta={{ fecha: fechaHoraDocumento(), folio: ultimoVale.id ? String(ultimoVale.id).slice(-8).toUpperCase() : undefined }}
            filas={ultimoVale.filas}
            firmas={['Responsable']}
            testId="vale-baja"
          />
        </p>
      )}
    </section>
  )
}

const MOTIVOS_MERMA_UI = [
  ['vencimiento', 'Vencimiento'],
  ['preparacion', 'Preparación'],
  ['rotura', 'Rotura'],
  ['cortesia', 'Cortesía'],
]

function MermaRapida({ sucursal, datos, hacer, administra }) {
  const { ambito } = useAmbito()
  const empresa = ambito?.empresa || null
  const sucursalInfo = (ambito?.sucursales || []).find((s) => s.sucursal_id === sucursal) || null
  const [insumo, setInsumo] = useState('')
  const [motivo, setMotivo] = useState('vencimiento')
  const [cantTxt, setCant] = useState('')
  const [ultimoVale, setUltimoVale] = useState(null)
  const intento = useRef(crypto.randomUUID())
  const elegido = datos.productos.find((p) => p.insumo_id === insumo)
  const n = cantidadPositiva(cantTxt)
  const ubicacionId = (elegido && (elegido.ubicaciones.find((u) => Number(u.saldo) > 0) || {}).ubicacion_id)
    || (datos.ubicaciones[0] || {}).ubicacion_id
  if (!administra) return null

  async function registrar() {
    if (!elegido || !ubicacionId || n === null) return
    const glosa = MOTIVOS_MERMA_UI.find(([k]) => k === motivo)?.[1] || motivo
    const cuerpo = {
      insumo_id: insumo,
      ubicacion_id: ubicacionId,
      cantidad: n,
      tipo: motivo,
      motivo: glosa,
    }
    const datosResp = await hacer(`merma:${intento.current}`, `${BASE}/${sucursal}/bajas`, cuerpo,
      `Merma anotada: ${cantidad(n, elegido.unidad)} de ${elegido.nombre}.`)
    if (datosResp) {
      setUltimoVale({
        id: datosResp.baja_id,
        filas: [
          ['Tipo', `Merma · ${glosa}`],
          ['Insumo', elegido.nombre],
          ['Cantidad', cantidad(n, elegido.unidad)],
          ['Motivo', glosa],
          ['Fecha', fechaHoraDocumento()],
        ],
      })
      intento.current = crypto.randomUUID(); setCant(''); setInsumo('')
    }
  }

  return (
    <section className="panel" data-testid="merma-rapida">
      <h2>Merma en 2 clics</h2>
      <p className="chico">Elige el insumo, el motivo y la cantidad. Queda como merma, no como venta.</p>
      <div className="campos">
        <ElegirInsumo insumos={datos.productos} valor={insumo} alCambiar={setInsumo} />
        <label>Motivo
          <select value={motivo} onChange={(e) => setMotivo(e.target.value)}>
            {MOTIVOS_MERMA_UI.map(([k, n]) => <option key={k} value={k}>{n}</option>)}
          </select>
        </label>
        <label>Cantidad<input inputMode="decimal" value={cantTxt} onChange={(e) => setCant(e.target.value)} /></label>
        <button className="peligro" disabled={!elegido || n === null} onClick={registrar}>Registrar merma</button>
      </div>
      {ultimoVale && (
        <p className="chico no-imprimir">
          {ultimoVale.id && <a className="boton" href={urlApi(`${BASE}/bajas/${ultimoVale.id}/pdf`)} download>Imprimir vale (PDF)</a>}
          {' '}
          <button type="button" onClick={() => imprimirConClase('imprime-comprobante')}>Imprimir vale</button>
          <VoucherImprimibleFadwa
            titulo="VALE DE MERMA"
            empresa={empresa}
            sucursal={sucursalInfo}
            meta={{ fecha: fechaHoraDocumento(), folio: ultimoVale.id ? String(ultimoVale.id).slice(-8).toUpperCase() : undefined }}
            filas={ultimoVale.filas}
            firmas={['Responsable']}
            testId="vale-merma"
          />
        </p>
      )}
    </section>
  )
}

function Kardex({ sucursal, productos }) {
  const hoy = new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
  const [insumo, setInsumo] = useState('')
  const [desde, setDesde] = useState(() => {
    const d = new Date(); d.setDate(d.getDate() - 30)
    return d.toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
  })
  const [hasta, setHasta] = useState(hoy)
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')

  async function cargar() {
    if (!insumo || !sucursal) return
    setError('')
    try {
      const q = new URLSearchParams({ desde, hasta })
      const r = await api(`${BASE}/${sucursal}/kardex/${encodeURIComponent(insumo)}?${q}`)
      if (r.estado === 200) setDatos(r.datos)
      else setError(mensajeError(r.estado, r.datos))
    } catch {
      setError('Sin conexión con el sistema.')
    }
  }

  const exportBase = insumo ? `${BASE}/${sucursal}/kardex/${encodeURIComponent(insumo)}?${new URLSearchParams({ desde, hasta })}` : ''

  return (
    <section className="panel" data-testid="kardex">
      <h2>Kardex por producto o insumo</h2>
      <p className="chico">Movimientos en orden cronológico con saldo acumulado, referencia y quién lo registró.</p>
      <div className="campos">
        <ElegirInsumo insumos={productos} valor={insumo} alCambiar={setInsumo} etiqueta="Producto / insumo" />
        <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
        <label>Hasta<input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
        <button className="primario" disabled={!insumo} onClick={cargar}>Ver kardex</button>
      </div>
      {error && <p className="alerta chico" role="alert">{error}</p>}
      {datos && (
        <>
          <p className="chico">
            {datos.nombre} · saldo inicial {cantidad(datos.saldo_inicial, datos.unidad)} ·
            saldo del período {cantidad(datos.saldo_final_periodo, datos.unidad)} ·
            saldo actual {cantidad(datos.saldo_actual, datos.unidad)}
          </p>
          {datos.movimientos.length === 0 && <p className="chico">Sin movimientos en ese rango.</p>}
          {datos.movimientos.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Fecha</th><th>Tipo</th><th>Cantidad</th><th>Saldo</th><th>Ubicación</th><th>Referencia / motivo</th><th>Usuario</th></tr></thead>
              <tbody>
                {datos.movimientos.map((m) => (
                  <tr key={m.id}>
                    <td>{FECHA.format(new Date(m.creado_en))}</td>
                    <td>{m.tipo}</td>
                    <td>{Number(m.cantidad) > 0 ? '+' : ''}{cantidad(m.cantidad, datos.unidad)}</td>
                    <td>{cantidad(m.saldo, datos.unidad)}</td>
                    <td>{m.ubicacion}</td>
                    <td>{m.motivo || m.referencia || '—'}</td>
                    <td>{m.usuario || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
          <div className="fila" style={{ flexWrap: 'wrap', gap: '.5rem' }}>
            <a className="boton" href={urlApi(`${exportBase}&formato=csv`)} download>CSV</a>
            <a className="boton" href={urlApi(`${exportBase}&formato=xlsx`)} download>Excel</a>
            <a className="boton" href={urlApi(`${exportBase}&formato=pdf`)} download>PDF</a>
          </div>
        </>
      )}
    </section>
  )
}

function ProduccionTanda({ sucursal, hacer, roles }) {
  const [carta, setCarta] = useState([])
  const [producto, setProducto] = useState('')
  const [cant, setCant] = useState('1')
  const intento = useRef(crypto.randomUUID())
  const puede = roles.some((r) => ['bodega', 'produccion', 'administracion', 'caja', 'gerencia'].includes(r))
  useEffect(() => {
    if (!sucursal || !puede) return
    api(`/cafeteria/sucursales/${sucursal}/carta`).then((r) => {
      if (r.estado === 200) setCarta(r.datos || [])
    }).catch(() => {})
  }, [sucursal, puede])
  if (!puede) return null
  const n = cantidadPositiva(cant)
  const elegido = carta.find((p) => p.producto_id === producto)

  async function producir() {
    const cuerpo = { producto_id: producto, cantidad: n }
    const ok = await hacer(`prod:${intento.current}`, `${BASE}/${sucursal}/produccion`, cuerpo,
      (d) => `Producción anotada: ${d.cantidad} × ${d.nombre}.`)
    if (ok) { intento.current = crypto.randomUUID(); setCant('1') }
  }

  return (
    <section className="panel" data-testid="produccion-tanda">
      <h2>Producción por tanda</h2>
      <p className="chico">Descuenta los insumos de la receta en cocina. Si el producto terminado también es un insumo, lo suma al stock.</p>
      <div className="campos">
        <label>Producto de la carta
          <select value={producto} onChange={(e) => setProducto(e.target.value)}>
            <option value="">Elegir…</option>
            {carta.filter((p) => p.disponible !== false).map((p) => (
              <option key={p.producto_id} value={p.producto_id}>{p.nombre}</option>
            ))}
          </select>
        </label>
        <label>Cantidad a producir<input inputMode="decimal" value={cant} onChange={(e) => setCant(e.target.value)} /></label>
        <button className="primario" disabled={!elegido || n === null} onClick={producir}>Producir tanda</button>
      </div>
    </section>
  )
}
