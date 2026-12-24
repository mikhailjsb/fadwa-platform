'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, accion, ApiCaida } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import { agregar, aItems, cantidadCarritoEnCategoria, cantidadEnCarrito, cantidadEnCarritoVariante, categoriasCarta, claveLinea, filtrarCarta, precioDesde, quitar, sumarLinea, totalReferencia } from '../../lib/carrito.js'
import { nombreEstado, pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { limpiarCodigoRetiro, mensajeRetiro, resumenPedidoWeb } from '../../lib/retiro.js'
import { ColaSinConexion, NOMBRE_ACCION, esLocal, estimarCuenta } from '../../lib/cola.js'
import { Turno } from './turno.js'
import PlanoSalon from '../salon/plano.js'
import AmpliarPlano from '../salon/ampliar.js'
import { AVISO_COMPROBANTE, lineasComprobante, pagosComprobante, puedeImprimir } from '../../lib/comprobante.js'
import {
  avisoPuntosGanados,
  canjePesosDisponible,
  catalogoCanjeable,
  cuerpoAltaCliente,
  cuerpoVinculoCliente,
  detalleSaldoClub,
  equivalentePesos,
  etiquetaClub,
  identificadorClienteFila,
  nombreNivelClub,
  normalizarRun,
} from '../../lib/clientes.js'
import { normalizarTelefonoCl } from '../../lib/telefono_cl.js'

// Caja: pestaña Venta (mesas, cuenta abierta, carta, envío a cocina y cobro) y pestaña Turno
// (apertura, movimientos, arqueo y cierre, Incremento 3).
// Todos los montos los calcula el servicio; aquí solo se muestran.
export default function Caja() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [mesas, setMesas] = useState([])
  const [carta, setCarta] = useState([])
  const [abiertas, setAbiertas] = useState([])
  const [cuentaId, setCuentaId] = useState('')
  const [detalle, setDetalle] = useState(null)
  const [carrito, setCarrito] = useState([])
  const [aviso, setAviso] = useState(null)
  const [mesaQr, setMesaQr] = useState('')
  const [codigoRetiro, setCodigoRetiro] = useState('')
  const [pedidoWeb, setPedidoWeb] = useState(null)
  const [pedidosWeb, setPedidosWeb] = useState([])
  const [salon, setSalon] = useState(null)
  const [vistaMesas, setVistaMesas] = useState('plano')
  const [ampliarPlano, setAmpliarPlano] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [sinRed, setSinRed] = useState(false)
  const [cola, setCola] = useState(null)
  const [enCola, setEnCola] = useState({ pendientes: [], conflictos: [] })
  const [pestana, setPestana] = useState('venta')
  const sincronizando = useRef(false)

  // Cola local por usuario y sucursal (RF-062, ADR-0018). Guarda las acciones de caja hechas sin internet; nunca claves de acceso.
  useEffect(() => {
    if (!ambito || !sucursal || typeof window === 'undefined') return
    setCola(new ColaSinConexion(window.localStorage, `fadwa-cola:${ambito.usuario}:${sucursal}`))
  }, [ambito, sucursal])

  // La pantalla de caja queda guardada en el equipo para abrir aunque se recargue sin internet (public/sw.js).
  useEffect(() => {
    if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js', { scope: '/', updateViaCache: 'none' }).catch(() => {})
    }
  }, [])

  const refrescarCola = useCallback(() => {
    if (cola) setEnCola({ pendientes: cola.pendientes(), conflictos: cola.conflictos() })
  }, [cola])

  const cargarSucursal = useCallback(async () => {
    if (!sucursal) return
    const memo = `fadwa-copia:${sucursal}`
    try {
      const [m, c, a, w, sl] = await Promise.all([
        api(`/cafeteria/sucursales/${sucursal}/mesas`),
        api(`/cafeteria/sucursales/${sucursal}/carta`),
        api(`/cafeteria/sucursales/${sucursal}/cuentas-abiertas`),
        api(`/cafeteria/sucursales/${sucursal}/pedidos-web`),
        api(`/cafeteria/sucursales/${sucursal}/salon`),
      ])
      if (w.estado === 200) setPedidosWeb(w.datos)
      if (sl.estado === 200) setSalon(sl.datos)
      if (m.estado === 200) setMesas(m.datos)
      if (c.estado === 200) setCarta(c.datos)
      if (a.estado === 200) setAbiertas(a.datos)
      if (m.estado === 200 && c.estado === 200) window.localStorage.setItem(memo, JSON.stringify({ mesas: m.datos, carta: c.datos }))
      setSinRed(false)
    } catch (e) {
      if (!(e instanceof ApiCaida)) throw e
      setSinRed(true)
      // Sin red: última carta y mesas conocidas, para seguir tomando pedidos.
      const copia = JSON.parse(window.localStorage.getItem(memo) || 'null')
      if (copia) {
        setMesas((x) => (x.length ? x : copia.mesas))
        setCarta((x) => (x.length ? x : copia.carta))
      }
    }
  }, [sucursal])

  const cargarCuenta = useCallback(async (id) => {
    if (!id || esLocal(id)) return setDetalle(id ? detalleLocal(id) : null)
    const memo = `fadwa-cuenta:${id}`
    try {
      const r = await api(`/cafeteria/cuentas/${id}/detalle`)
      if (r.estado === 200) { setDetalle(r.datos); window.localStorage.setItem(memo, JSON.stringify(r.datos)) }
      else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch {
      setSinRed(true)
      // Sin red: lo último que dijo el servicio de esta cuenta (ADR-0018).
      const copia = JSON.parse(window.localStorage.getItem(memo) || 'null')
      if (copia) setDetalle(copia)
    }
  }, [])

  const sincronizar = useCallback(async () => {
    if (!cola || cola.pendientes().length === 0 || sincronizando.current) return
    sincronizando.current = true // una sola sincronización a la vez en esta pestaña
    let r
    try {
      r = await cola.sincronizar((ruta, cuerpo, clave, ocurrido) => api(ruta, { metodo: 'POST', cuerpo, clave, ocurrido }))
    } finally {
      sincronizando.current = false
    }
    refrescarCola()
    if (r.requiereIngreso) setAviso({ tipo: 'error', texto: 'Tu sesión venció: vuelve a ingresar para enviar lo guardado en este equipo. No se pierde nada.' })
    if (r.enviados) {
      setSinRed(r.pendientes > 0)
      setAviso({ tipo: r.conflictos ? 'error' : 'ok', texto: `Se enviaron ${r.enviados} acciones guardadas sin conexión.${r.conflictos ? ' Revisa los conflictos.' : ''}` })
      if (esLocal(cuentaId) && r.mapa[cuentaId]) setCuentaId(r.mapa[cuentaId])
      await cargarSucursal().catch(() => {})
    }
  }, [cola, refrescarCola, cargarSucursal, cuentaId])

  useEffect(() => { cargarSucursal().catch(() => setAviso({ tipo: 'error', texto: 'Error inesperado.' })) }, [cargarSucursal])
  useEffect(() => { cargarCuenta(cuentaId) }, [cuentaId, cargarCuenta])
  useEffect(() => {
    refrescarCola()
    sincronizar().catch(() => {}) // al abrir la pantalla, enviar lo que quedó guardado
    const t = setInterval(() => { sincronizar().catch(() => {}) }, 10000)
    window.addEventListener('online', sincronizar)
    return () => { clearInterval(t); window.removeEventListener('online', sincronizar) }
  }, [refrescarCola, sincronizar])

  /** ADR-0020: caja cierra o reabre el canal de pedidos por QR de una mesa. El servicio decide si puede (idempotente). */
  async function canalQr(abrir) {
    if (!mesaQr) return setAviso({ tipo: 'error', texto: 'Elige una mesa.' })
    setOcupado(true)
    setAviso(null)
    try {
      const r = await api(`/cafeteria/mesas/${encodeURIComponent(mesaQr)}/qr`, { metodo: 'POST', cuerpo: { sucursal_id: sucursal, accion: abrir ? 'abrir' : 'cerrar' } })
      if (r.estado === 200) setAviso({ tipo: 'ok', texto: abrir ? 'Pedidos por QR abiertos en esa mesa.' : 'Pedidos por QR cerrados en esa mesa.' })
      else setAviso({ tipo: 'error', texto: r.estado === 404 ? 'Esa mesa todavía no tiene QR emitido.' : mensajeError(r.estado, r.datos) })
    } catch {
      setAviso({ tipo: 'error', texto: 'Sin conexión. Vuelve a intentarlo.' })
    } finally {
      setOcupado(false)
    }
  }

  /** Ejecuta una acción y recarga. Si la red cae y la acción es encolable, se guarda con la misma clave. */
  async function hacer(intencion, ruta, cuerpo, exito, encolable) {
    setOcupado(true)
    setAviso(null)
    // Si ya hay acciones guardadas sin conexión, esta se guarda detrás de ellas para que lleguen en el orden en que se hicieron.
    if (encolable && cola && cola.pendientes().length) {
      encolable(undefined)
      refrescarCola()
      setOcupado(false)
      setAviso({ tipo: 'ok', texto: 'Quedó guardado en este equipo detrás de lo pendiente; se enviará en orden.' })
      sincronizar().catch(() => {})
      return { encolado: true }
    }
    try {
      const r = await accion(intencion, ruta, cuerpo)
      if (r.estado === 200) {
        if (exito) setAviso({ tipo: 'ok', texto: exito(r.datos) })
        return r.datos
      }
      setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      return null
    } catch (e) {
      if (!(e instanceof ApiCaida)) {
        setAviso({ tipo: 'error', texto: 'Error inesperado.' })
        return null
      }
      setSinRed(true)
      if (encolable && cola) {
        encolable(e.clave)
        refrescarCola()
        setAviso({ tipo: 'ok', texto: 'Sin conexión: quedó guardado en este equipo y se enviará solo al volver internet.' })
        return { encolado: true }
      }
      setAviso({ tipo: 'error', texto: 'Sin conexión. Vuelve a presionar cuando regrese: no se duplicará.' })
      return null
    } finally {
      setOcupado(false)
      await cargarSucursal().catch(() => {})
    }
  }

  function detalleLocal(ref) {
    const items = cola ? cola.pendientes().filter((i) => i.cuentaRef === ref) : []
    const unidades = items.flatMap((i, k) => i.tipo !== 'lineas' ? [] : i.cuerpo.items.map((x, n) => ({
      unidad_id: `${i.id}-${n}`, producto: (carta.find((p) => p.producto_id === x.producto_id) || {}).nombre || x.producto_id,
      precio_clp: (carta.find((p) => p.producto_id === x.producto_id) || {}).precio_clp ?? null, cantidad: x.cantidad,
      // Si después de agregarlo se pidió enviar a cocina, ya no se ofrece enviar de nuevo.
      estado: items.slice(k + 1).some((j) => j.tipo === 'comanda') ? 'guardada_envio' : 'guardada' })))
    return { id: ref, local: true, estado: 'abierta', modalidad: 'ordinaria', unidades, pagos: [], version: null,
      total_clp: null, pagado_clp: null, saldo_clp: null }
  }

  async function buscarRetiro(e) {
    e.preventDefault()
    if (!sucursal) return // el local se conoce al cargar el ámbito: sin él la ruta sería /sucursales//pedidos-web/…
    setPedidoWeb(null)
    const codigo = limpiarCodigoRetiro(codigoRetiro)
    if (!codigo) return setAviso({ tipo: 'error', texto: mensajeRetiro(422) })
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/pedidos-web/${codigo}`)
      if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeRetiro(r.estado) })
      setPedidoWeb(r.datos)
      setCuentaId(r.datos.cuenta_id) // la cuenta del pedido queda abierta a la derecha para entregar y cobrar
      setCodigoRetiro('')
      setAviso({ tipo: 'ok', texto: resumenPedidoWeb(r.datos, pesos) })
    } catch (err) {
      setAviso({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : mensajeRetiro(0) })
    }
  }

  async function abrirCuenta(modalidad, mesaId, responsable) {
    const cuerpo = { sucursal_id: sucursal, modalidad, mesa_id: mesaId || null, responsable: responsable || null }
    let ref = null
    const r = await hacer(`abrir:${modalidad}:${mesaId || responsable}`, '/cafeteria/cuentas', cuerpo, () => 'Cuenta abierta.',
      (clave) => { ref = cola.nuevaCuentaLocal(); cola.encolar('abrir', ref, cuerpo, clave) })
    if (r && r.encolado) setCuentaId(ref)
    else if (r) setCuentaId(r.cuenta_id)
  }

  async function agregarALaCuenta() {
    if (detalle.local) {
      cola.encolar('lineas', cuentaId, { items: aItems(carrito) })
      setCarrito([])
      refrescarCola()
      return setDetalle(detalleLocal(cuentaId))
    }
    const cuerpo = { items: aItems(carrito), version_esperada: detalle.version }
    const r = await hacer(`lineas:${cuentaId}:${JSON.stringify(cuerpo)}`, `/cafeteria/cuentas/${cuentaId}/lineas`, cuerpo,
      () => 'Agregado a la cuenta.', (clave) => cola.encolar('lineas', cuentaId, cuerpo, clave))
    if (r) setCarrito([])
    await cargarCuenta(cuentaId)
  }

  async function enviarACocina() {
    if (detalle.local) {
      cola.encolar('comanda', cuentaId)
      refrescarCola()
      setDetalle(detalleLocal(cuentaId))
      return setAviso({ tipo: 'ok', texto: 'Guardado: se enviará a cocina al volver internet.' })
    }
    await hacer(`comanda:${cuentaId}:${detalle.version}`, `/cafeteria/cuentas/${cuentaId}/comandas`, {},
      () => 'Enviado a cocina y barra.', (clave) => cola.encolar('comanda', cuentaId, {}, clave))
    await cargarCuenta(cuentaId)
  }

  async function cancelar(unidadId) {
    const motivo = window.prompt('Motivo de la cancelación')
    if (!motivo) return
    await hacer(`cancelar:${unidadId}`, `/cafeteria/unidades/${unidadId}/cancelacion`, { motivo }, () => 'Producto cancelado.',
      (clave) => cola.encolar('cancelacion', cuentaId, { motivo }, clave, { unidad: unidadId }))
    await cargarCuenta(cuentaId)
  }

  async function cobrar(medio, monto, referencia) {
    const cuerpo = { medio, monto_clp: monto, referencia_externa: referencia }
    const vuelto = vista && vista.saldo_clp !== null && medio === 'efectivo' && monto > vista.saldo_clp ? monto - vista.saldo_clp : 0
    if (detalle.local) { // cuenta abierta sin conexión: el cobro espera junto a ella (ADR-0018)
      cola.encolar('pago', cuentaId, cuerpo, undefined, { aplicado: monto - vuelto })
      refrescarCola()
      setAviso({ tipo: 'ok', texto: `Cobro guardado sin conexión.${vuelto ? ` Vuelto estimado: ${pesos(vuelto)}.` : ''} Se enviará al volver internet.` })
      return true
    }
    const r = await hacer(`pago:${cuentaId}:${medio}:${monto}:${referencia}`, `/cafeteria/cuentas/${cuentaId}/pagos`, cuerpo,
      (d) => {
        const base = d.cambio_clp ? `Pago registrado. Vuelto: ${pesos(d.cambio_clp)}` : 'Pago registrado.'
        const pts = avisoPuntosGanados(d.fidelizacion)
        return pts ? `${base} ${pts}` : base
      },
      (clave) => cola.encolar('pago', cuentaId, cuerpo, clave, { aplicado: monto - vuelto }))
    if (r && r.encolado && vuelto) setAviso({ tipo: 'ok', texto: `Sin conexión: el cobro quedó guardado. Vuelto estimado: ${pesos(vuelto)}.` })
    await cargarCuenta(cuentaId)
    return r !== null
  }

  // Lo guardado sin conexión para esta cuenta cambia lo que se muestra: total y saldo estimados (ADR-0018).
  const guardadoCuenta = enCola.pendientes.filter((i) => i.cuentaRef === cuentaId)
  const vista = detalle && (detalle.local || guardadoCuenta.length)
    ? { ...detalle, ...estimarCuenta(detalle, guardadoCuenta, carta), estimado: true,
        pagos: [...detalle.pagos, ...guardadoCuenta.filter((i) => i.tipo === 'pago').map((i) => ({
          pago_id: i.id, medio: i.cuerpo.medio, estado: 'guardado sin conexión', aplicado_clp: i.cuerpo.monto_clp, cambio_clp: 0 }))] }
    : detalle

  // Mesa abierta sin conexión: se muestra ocupada y lleva a su cuenta local (evita abrirla dos veces).
  const localDeMesa = (m) => (enCola.pendientes.find((i) => i.tipo === 'abrir' && i.cuerpo.mesa_id === m.mesa_id) || {}).cuentaRef
  const cuentaDeMesa = (m) => m.cuenta_id || localDeMesa(m)
  const conPlano = !!salon && !!salon.plano && salon.mesas.some((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const mesasSinUbicar = conPlano ? salon.mesas.filter((m) => m.activa !== false && (m.pos_x === null || m.pos_x === undefined)) : []
  const puedeOrdenarSalon = !!ambito && ['administracion', 'gerencia'].some((r) => ambito.roles.includes(r))
  // Ocupación de la lista de mesas (incluye cuentas locales sin red) sobre el dibujo del salón.
  const mesasPlano = conPlano ? salon.mesas.map((m) => {
    const lista = mesas.find((x) => x.mesa_id === m.mesa_id)
    const cuenta = lista ? cuentaDeMesa(lista) : m.cuenta_id
    return {
      ...m,
      cuenta_id: cuenta || null,
      saldo_clp: lista && lista.cuenta_id ? lista.saldo_clp : m.saldo_clp,
    }
  }) : []
  const sinMesa = [
    ...abiertas.filter((a) => !a.mesa_id && !pedidosWeb.some((p) => p.cuenta_id === a.cuenta_id)),
    ...enCola.pendientes.filter((i) => i.tipo === 'abrir' && !i.cuerpo.mesa_id)
      .map((i) => ({ cuenta_id: i.cuentaRef, responsable: `${i.cuerpo.responsable} (sin conexión)`, modalidad: i.cuerpo.modalidad, total_clp: null, pagado_clp: 0 })),
  ]

  return (
    <>
      <Barra titulo="Caja" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} />
      <main className="pagina">
        <h1 className="titulo-pantalla">Caja</h1>
        {errorAmbito && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {aviso && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        <EstadoConexion sinRed={sinRed} enCola={enCola} onSincronizar={() => sincronizar().catch(() => {})}
          onDescartar={(id) => { cola.descartarConflicto(id); refrescarCola() }} />
        <div className="pestanas" role="tablist">
          {[['venta', 'Venta'], ['turno', 'Turno de caja']].map(([id, nombre]) => (
            <button key={id} role="tab" aria-selected={pestana === id} className={pestana === id ? 'primario' : ''}
              onClick={() => { setPestana(id); setAviso(null) }}>{nombre}</button>
          ))}
        </div>
        {pestana === 'turno' && ambito && <Turno sucursal={sucursal} roles={ambito.roles} cola={cola} enCola={enCola} refrescarCola={refrescarCola} />}
        {pestana === 'venta' && <div className="columnas columnas-caja">
          <section className="panel">
            <form onSubmit={buscarRetiro} className="retiro-busqueda" aria-label="Retiro de pedidos por internet">
              <label>Retiro de pedido web
                <input value={codigoRetiro} onChange={(e) => setCodigoRetiro(e.target.value)} placeholder="Escanea el QR o escribe el código" autoComplete="off" disabled={!sucursal}
                  autoCapitalize="characters" spellCheck={false} maxLength={14} data-testid="codigo-retiro" />
              </label>
              <button className="primario" disabled={ocupado || !sucursal || !codigoRetiro.trim()} data-testid="buscar-retiro">Buscar pedido</button>
            </form>
            <PanelPedidosWeb pedidos={pedidosWeb} cuentaId={cuentaId} onAbrir={setCuentaId} />
            {pedidoWeb && <ul className="lista" data-testid="pedido-web">{pedidoWeb.items.map((i, k) => <li key={k}><span>{i.quantity} × {i.title}</span></li>)}</ul>}
            <div className="fila" style={{ justifyContent: 'space-between' }}>
              <h2 style={{ margin: 0 }}>Mesas</h2>
              {conPlano && <span className="fila" role="group" aria-label="Cómo ver las mesas">
                <button className={vistaMesas === 'plano' ? 'primario' : ''} onClick={() => setVistaMesas('plano')} data-testid="vista-plano">Plano</button>
                <button className={vistaMesas === 'lista' ? 'primario' : ''} onClick={() => setVistaMesas('lista')}>Lista</button>
              </span>}
            </div>
            {conPlano && vistaMesas === 'plano' && (
              <div className="plano-contenedor plano-caja" data-testid="plano-caja">
                <PlanoSalon plano={salon.plano} mesas={mesasPlano} elementos={salon.plano.elementos}
                  seleccionadas={mesas.filter((m) => cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId).map((m) => m.mesa_id)}
                  onSeleccionar={(id) => { const m = mesas.find((x) => x.mesa_id === id); if (m && !ocupado) (cuentaDeMesa(m) ? setCuentaId(cuentaDeMesa(m)) : abrirCuenta('ordinaria', m.mesa_id)) }} />
                <div className="plano-caja-acciones">
                  <button type="button" className="primario" onClick={() => { cargarSucursal(); setAmpliarPlano(true) }} data-testid="ampliar-plano-btn">
                    {puedeOrdenarSalon ? 'Ordenar salón' : 'Ampliar plano'}
                  </button>
                  <span className="chico">{mesasPlano.filter((m) => m.activa !== false && m.pos_x != null).length} en el plano</span>
                </div>
              </div>
            )}
            {conPlano && vistaMesas === 'plano' && mesasSinUbicar.length > 0 && (
              <div className="bandeja-mesas" data-testid="bandeja-caja-sin-ubicar">
                <h3>Mesas sin ubicar</h3>
                <p className="chico">Ábrelas aquí o ubícalas con «{puedeOrdenarSalon ? 'Ordenar salón' : 'Ampliar plano'}».</p>
                <div className="grilla">
                  {mesasSinUbicar.map((sm) => {
                    const m = mesas.find((x) => x.mesa_id === sm.mesa_id) || sm
                    return (
                      <button key={m.mesa_id} type="button" className={`mesa ${cuentaDeMesa(m) ? 'ocupada' : ''} ${cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId ? 'activa' : ''}`}
                        disabled={ocupado}
                        onClick={() => (cuentaDeMesa(m) ? setCuentaId(cuentaDeMesa(m)) : abrirCuenta('ordinaria', m.mesa_id))}>
                        <strong>{m.nombre}</strong>
                        <span className="chico">{cuentaDeMesa(m) ? (m.cuenta_id ? `Saldo ${pesos(m.saldo_clp)}` : 'Sin conexión') : 'Libre · abrir'}</span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
            <div className="grilla" hidden={conPlano && vistaMesas === 'plano'}>
              {mesas.map((m) => (
                <button key={m.cuenta_id || m.mesa_id} className={`mesa ${cuentaDeMesa(m) ? 'ocupada' : ''} ${cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId ? 'activa' : ''}`}
                  disabled={ocupado}
                  onClick={() => (cuentaDeMesa(m) ? setCuentaId(cuentaDeMesa(m)) : abrirCuenta('ordinaria', m.mesa_id))}>
                  <strong>{m.nombre}</strong>
                  <span className="chico">{m.cuenta_id ? `Saldo ${pesos(m.saldo_clp)}` : localDeMesa(m) ? 'Guardada sin conexión' : 'Libre · abrir'}</span>
                </button>
              ))}
            </div>
            <h3 style={{ marginTop: '1rem' }}>Pedidos por QR</h3>
            <div className="fila">
              <select aria-label="Mesa del QR" value={mesaQr} onChange={(e) => setMesaQr(e.target.value)}>
                <option value="">Mesa…</option>
                {[...new Map(mesas.map((m) => [m.mesa_id, m])).values()].map((m) => <option key={m.mesa_id} value={m.mesa_id}>{m.nombre}</option>)}
              </select>
              <button onClick={() => canalQr(false)} disabled={ocupado}>Cerrar QR</button>
              <button onClick={() => canalQr(true)} disabled={ocupado}>Abrir QR</button>
            </div>
            <h3 style={{ marginTop: '1rem' }}>Sin mesa</h3>
            <ul className="lista">
              {sinMesa.map((a) => (
                <li key={a.cuenta_id}>
                  <button className={a.cuenta_id === cuentaId ? 'primario' : ''} onClick={() => setCuentaId(a.cuenta_id)}>
                    {a.responsable || 'Cliente'} · {a.modalidad === 'virtual' ? 'en línea' : a.modalidad}
                  </button>
                  <span className="chico">{pesos(a.total_clp === null ? null : a.total_clp - a.pagado_clp)}</span>
                </li>
              ))}
            </ul>
            <NuevaSinMesa onAbrir={abrirCuenta} ocupado={ocupado} enLinea={!!ambito && ambito.roles.includes('administracion')} />
          </section>

          {vista ? (
            <Cuenta detalle={vista} carta={carta} carrito={carrito} ocupado={ocupado} sucursal={sucursal}
              cuentaId={cuentaId} onRefrescar={() => cargarCuenta(cuentaId)} onAviso={setAviso}
              onSumar={(p, v, ex) => setCarrito((c) => agregar(c, p, v, ex))} onSumarLinea={(clave) => setCarrito((c) => sumarLinea(c, clave))} onRestar={(clave) => setCarrito((c) => quitar(c, clave))}
              onAgregar={agregarALaCuenta} onEnviar={enviarACocina} onCancelar={cancelar} onCobrar={cobrar} />
          ) : (
            <section className="panel"><p className="chico">Elige una mesa o una cuenta para trabajar.</p></section>
          )}
        </div>}
      </main>
      {ampliarPlano && conPlano && (
        <AmpliarPlano abierto={ampliarPlano} onCerrar={() => setAmpliarPlano(false)} sucursal={sucursal}
          puedeEditar={puedeOrdenarSalon} salonInicial={salon} onGuardado={cargarSucursal}
          seleccionadas={mesas.filter((m) => cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId).map((m) => m.mesa_id)}
          cuentaDeMesa={cuentaDeMesa}
          onSeleccionarVista={(id) => {
            const m = mesas.find((x) => x.mesa_id === id)
            if (!m || ocupado) return
            if (cuentaDeMesa(m)) setCuentaId(cuentaDeMesa(m))
            else abrirCuenta('ordinaria', m.mesa_id)
            setAmpliarPlano(false)
          }} />
      )}
    </>
  )
}

/** Pedidos hechos por internet que siguen abiertos: el código que el cliente muestra, su estado y lo que falta cobrar. */
function PanelPedidosWeb({ pedidos, cuentaId, onAbrir }) {
  if (!pedidos.length) return <p className="chico" id="pedidos-web" data-testid="pedidos-web-vacio">No hay pedidos de internet pendientes.</p>
  return (
    <section id="pedidos-web" aria-label="Pedidos de internet" data-testid="pedidos-web">
      <h3>Pedidos de internet ({pedidos.length})</h3>
      <ul className="pedidos-web">
        {pedidos.map((p) => (
          <li key={p.cuenta_id} className={`pedido-web ${p.estado} ${p.cuenta_id === cuentaId ? 'activo' : ''}`}>
            <button onClick={() => onAbrir(p.cuenta_id)} aria-label={`Abrir el pedido ${p.codigo || p.cuenta_id}`}>
              <strong className="pedido-codigo">{p.pago_confirmado === false ? 'pago…' : (p.codigo || '·····')}</strong>
              <span className="pedido-nombre">{String(p.nombre || '').replace(/^Pedido web\s*/i, '') || 'Cliente'}</span>
              <span className="insignia">{ESTADO_WEB[p.estado] || p.estado}</span>
              <span className="chico">{p.por_cobrar_clp > 0 ? `por cobrar ${pesos(p.por_cobrar_clp)}` : 'pagado'}</span>
              {p.aviso && (
                <span className="chico" data-testid={`aviso-${p.cuenta_id}`}>
                  Aviso: {AVISO_ESTADO[p.aviso.estado] || p.aviso.estado}
                </span>
              )}
            </button>
            {p.aviso?.wa_me && (
              <a className="chico" href={p.aviso.wa_me} target="_blank" rel="noopener noreferrer"
                data-testid={`wa-listo-${p.cuenta_id}`}
                onClick={(e) => e.stopPropagation()}>
                Avisar por WhatsApp
              </a>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

const ESTADO_WEB = {
  pendiente_pago: 'pago pendiente',
  en_preparacion: 'en preparación',
  listo: 'listo para entregar',
  entregado: 'entregado',
}
const AVISO_ESTADO = { pendiente: 'pendiente', enviado: 'enviado', manual: 'manual' }

function NuevaSinMesa({ onAbrir, ocupado, enLinea }) {
  const [nombre, setNombre] = useState('')
  const [modalidad, setModalidad] = useState('ordinaria')
  return (
    <form className="fila" style={{ marginTop: '.8rem' }} onSubmit={(e) => { e.preventDefault(); onAbrir(modalidad, null, nombre); setNombre('') }}>
      <input placeholder="Nombre del cliente" value={nombre} onChange={(e) => setNombre(e.target.value)} required style={{ flex: 2 }} />
      <select value={modalidad} onChange={(e) => setModalidad(e.target.value)} style={{ flex: 1 }} aria-label="Tipo de cuenta">
        <option value="ordinaria">Para llevar</option>
        {enLinea && <option value="virtual">Pedido en línea</option>}
      </select>
      <button disabled={ocupado}>Abrir</button>
    </form>
  )
}

function TarjetaProducto({ producto, carrito, onSumar, onRestar }) {
  const [abierto, setAbierto] = useState(false)
  const [elegidos, setElegidos] = useState([])   // extras marcados para la próxima unidad que se agregue
  const n = cantidadEnCarrito(carrito, producto.producto_id)
  const variantes = producto.variantes || []
  const extras = producto.modificadores || []
  const marcados = extras.filter((e) => elegidos.includes(e.modificador_id))
  const alternar = (id) => setElegidos((xs) => (xs.includes(id) ? xs.filter((x) => x !== id) : [...xs, id]))
  const selectorExtras = extras.length > 0 && (
    <div className="fila" role="group" aria-label={`Extras de ${producto.nombre}`} style={{ flexWrap: 'wrap', gap: '.3rem' }} data-testid={`extras-${producto.producto_id}`}>
      {extras.map((e) => (
        <button key={e.modificador_id} type="button" className="btn-cant" aria-pressed={elegidos.includes(e.modificador_id)}
          style={elegidos.includes(e.modificador_id) ? { fontWeight: 700, outline: '2px solid currentColor' } : undefined}
          onClick={() => alternar(e.modificador_id)} data-testid={`extra-${producto.producto_id}-${e.modificador_id}`}>
          {e.nombre}{e.precio_extra_clp > 0 ? ` +${pesos(e.precio_extra_clp)}` : ''}
        </button>
      ))}
    </div>
  )
  if (variantes.length > 0) {
    // Un producto con tamaños (chico, grande…) no se agrega a ciegas: el tamaño decide el precio y lo que se descuenta del inventario.
    return (
      <div className={`producto-carta ${n > 0 ? 'ocupada' : ''}`} data-testid={`producto-${producto.producto_id}`}>
        <button type="button" className="producto-sumar" onClick={() => setAbierto((x) => !x)} aria-expanded={abierto}
          aria-label={`Elegir el tamaño de ${producto.nombre}`}>
          <strong>{producto.nombre}</strong>
          <span className="chico">desde {pesos(precioDesde(producto))}</span>
          {n > 0 && <span className="badge-cant" aria-live="polite">{n}</span>}
        </button>
        {(abierto || n > 0) && (
          <div className="tamanos" role="group" aria-label={`Tamaños de ${producto.nombre}`} data-testid={`tamanos-${producto.producto_id}`}>
            {variantes.map((v) => {
              const nv = cantidadEnCarritoVariante(carrito, producto.producto_id, v.variante_id, marcados)
              return (
                <div key={v.variante_id} className="fila" style={{ justifyContent: 'space-between' }}>
                  <button type="button" className="btn-cant" onClick={() => onSumar(producto, v, marcados)} aria-label={`Agregar ${producto.nombre} ${v.nombre}`}
                    data-testid={`tamano-${producto.producto_id}-${v.variante_id}`}>
                    {v.nombre} · {pesos(v.precio_clp + marcados.reduce((s, e) => s + e.precio_extra_clp, 0))}{nv > 0 ? ` (${nv})` : ''}
                  </button>
                  {nv > 0 && (
                    <button type="button" className="btn-cant" onClick={() => onRestar(claveLinea(producto.producto_id, v.variante_id, marcados))}
                      aria-label={`Quitar ${producto.nombre} ${v.nombre}`}>−</button>
                  )}
                </div>
              )
            })}
            {selectorExtras}
          </div>
        )}
      </div>
    )
  }
  return (
    <div className={`producto-carta ${n > 0 ? 'ocupada' : ''}`} data-testid={`producto-${producto.producto_id}`}>
      <button type="button" className="producto-sumar" onClick={() => onSumar(producto, null, marcados)} aria-label={`Agregar ${producto.nombre}`}>
        <strong>{producto.nombre}</strong>
        <span className="chico">{pesos(producto.precio_clp + marcados.reduce((s, e) => s + e.precio_extra_clp, 0))}</span>
        {n > 0 && <span className="badge-cant" aria-live="polite">{n}</span>}
      </button>
      {selectorExtras}
      {n > 0 && (
        <div className="cantidad-producto">
          <button type="button" className="btn-cant" onClick={() => onRestar(claveLinea(producto.producto_id, null, marcados))} aria-label={`Restar ${producto.nombre}`}>−</button>
          <span className="chico" aria-hidden="true">{n}</span>
          <button type="button" className="btn-cant" onClick={() => onSumar(producto, null, marcados)} aria-label={`Sumar ${producto.nombre}`}>+</button>
        </div>
      )}
    </div>
  )
}

function Cuenta({ detalle, carta, carrito, ocupado, onSumar, onSumarLinea, onRestar, onAgregar, onEnviar, onCancelar, onCobrar, sucursal, cuentaId, onRefrescar, onAviso }) {
  const [busqueda, setBusqueda] = useState('')
  const [abiertaCat, setAbiertaCat] = useState('')
  const [favoritos, setFavoritos] = useState([])
  const [mostrarCobro, setMostrarCobro] = useState(false)
  const buscarRef = useRef(null)
  const cuentaClave = detalle.cuenta_id || detalle.id
  useEffect(() => { setBusqueda(''); setAbiertaCat(''); setMostrarCobro(false) }, [cuentaClave])
  useEffect(() => {
    if (!sucursal) return
    api(`/cafeteria/caja/${sucursal}/productos-rapidos`).then((r) => {
      if (r.estado === 200) setFavoritos(r.datos.productos || [])
    }).catch(() => {})
  }, [sucursal])
  useEffect(() => {
    function onTecla(e) {
      if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) && e.key !== 'Escape' && e.key !== 'F2' && e.key !== 'F4') return
      if (e.key === 'F2') {
        e.preventDefault()
        buscarRef.current?.focus()
      } else if (e.key === 'F4') {
        e.preventDefault()
        setMostrarCobro(true)
        document.getElementById('panel-cobro')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
      } else if (e.key === 'Escape') {
        setBusqueda('')
        setMostrarCobro(false)
      }
    }
    window.addEventListener('keydown', onTecla)
    return () => window.removeEventListener('keydown', onTecla)
  }, [])
  const porEnviar = detalle.unidades.filter((u) => u.estado === (detalle.local ? 'guardada' : 'registrada')).length
  const abierta = detalle.estado === 'abierta'
  const esperaPagoWeb = detalle.pedido_web === true && detalle.pago_confirmado === false
  const categorias = categoriasCarta(carta)
  const buscando = busqueda.trim().length > 0
  const coincidencias = buscando ? filtrarCarta(carta, { texto: busqueda }).filter((p) => p.disponible) : []
  const unidadesCarrito = carrito.reduce((s, x) => s + x.cantidad, 0)
  const mapaCarta = new Map(carta.map((p) => [p.producto_id, p]))
  const favoritosVisibles = favoritos
    .map((f) => mapaCarta.get(f.producto_id) || f)
    .filter((p) => p.disponible !== false)
    .slice(0, 10)

  return (
    <section className="panel cuenta-venta">
      <div className="cabecera-cuenta">
        <h2>Cuenta {detalle.modalidad === 'virtual' ? 'en línea' : ''}</h2>
        <span className="total">Saldo {pesos(detalle.saldo_clp)}{detalle.estimado ? ' (estimado)' : ''}</span>
      </div>
      {detalle.club && (
        <p className="fila club-cuenta" data-testid="badge-club-cuenta">
          <span className="insignia ok">{etiquetaClub(detalle.club)}</span>
          {detalle.club.nombre ? <span className="chico">{detalle.club.nombre}</span> : null}
          {detalleSaldoClub(detalle.club) ? (
            <span className="chico">{detalleSaldoClub(detalle.club)}</span>
          ) : null}
          {detalle.estado === 'abierta' && !detalle.local && (
            <button type="button" disabled={ocupado} data-testid="desvincular-cliente-cuenta"
              onClick={() => desvincularClienteCuenta(cuentaId, onRefrescar, onAviso)}>
              Desvincular
            </button>
          )}
        </p>
      )}
      <p className="chico">Total {pesos(detalle.total_clp)} · Pagado {pesos(detalle.pagado_clp)} · Estado: {detalle.estado}</p>
      <p className="chico leyenda-atajos" title="Atajos de teclado">Atajos: <kbd>F2</kbd> buscar · <kbd>F4</kbd> cobrar · <kbd>Esc</kbd> limpiar</p>
      {esperaPagoWeb && (
        <p className="aviso" role="status" data-testid="espera-pago-web">
          Pedido de internet: espera pago confirmado antes de enviarlo a cocina.
        </p>
      )}
      {detalle.estimado && <p className="chico alerta">Hay acciones guardadas sin conexión: los montos son una estimación con los últimos precios conocidos. Al volver internet, el sistema los confirma.</p>}

      <ul className="lista">
        {detalle.unidades.map((u) => (
          <li key={u.unidad_id}>
            <span className={`estado-${u.estado}`}>{u.cantidad ? `${u.cantidad} × ` : ''}{u.producto} <span className="chico">· {nombreEstado(u.estado)}</span></span>
            <span className="fila">
              {pesos(u.precio_clp)}
              {abierta && ['registrada', 'enviada'].includes(u.estado) && <button className="peligro" onClick={() => onCancelar(u.unidad_id)} disabled={ocupado}>Cancelar</button>}
            </span>
          </li>
        ))}
      </ul>
      {abierta && porEnviar > 0 && !esperaPagoWeb && (
        <button className="primario" onClick={onEnviar} disabled={ocupado}>Enviar {porEnviar} a cocina y barra</button>
      )}
      {abierta && porEnviar > 0 && esperaPagoWeb && (
        <button className="primario" disabled data-testid="enviar-cocina-bloqueado">
          Enviar a cocina (pago pendiente)
        </button>
      )}

      {abierta && (
        <>
          <div className="carrito-pedido" data-testid="carrito-pedido">
            {carrito.length === 0 ? (
              <p className="chico" style={{ margin: 0 }}>Elige productos abajo; el pedido en curso queda aquí arriba.</p>
            ) : (
              <>
                <ul className="lista">
                  {carrito.map((x) => (
                    <li key={x.clave || x.producto_id}>
                      <span>{x.cantidad} × {x.nombre}</span>
                      <span className="fila">
                        <button type="button" className="btn-cant" onClick={() => onRestar(x.clave || x.producto_id)} aria-label={`Quitar ${x.nombre}`}>−</button>
                        <button type="button" className="btn-cant" onClick={() => onSumarLinea(x.clave || x.producto_id)} aria-label={`Sumar ${x.nombre}`}>+</button>
                        {pesos(x.precio_clp * x.cantidad)}
                      </span>
                    </li>
                  ))}
                </ul>
                <div className="fila" style={{ justifyContent: 'space-between', marginTop: '.6rem' }}>
                  <span className="chico">{unidadesCarrito} {unidadesCarrito === 1 ? 'unidad' : 'unidades'} · referencia {pesos(totalReferencia(carrito))}</span>
                  <button className="primario" onClick={onAgregar} disabled={ocupado} data-testid="agregar-a-cuenta">Agregar a la cuenta</button>
                </div>
              </>
            )}
          </div>

          {favoritosVisibles.length > 0 && (
            <div className="favoritos-pos" data-testid="favoritos-pos">
              <h3 style={{ margin: '0 0 .4rem' }}>Más vendidos</h3>
              <div className="grilla-favoritos">
                {favoritosVisibles.map((p) => (
                  <button key={p.producto_id} type="button" className="fav-pos" onClick={() => onSumar(p)}
                    title={`Agregar ${p.nombre}`} disabled={ocupado}>
                    <strong>{p.nombre}</strong>
                    <span className="chico">{pesos(p.precio_clp)}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="carta-caja" data-testid="carta-caja">
            <div className="carta-caja-cabecera">
              <h3 style={{ margin: 0 }}>Carta</h3>
              <label className="filtro-buscar">Buscar en toda la carta
                <input ref={buscarRef} value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Ej.: latte, sándwich, sopa…"
                  autoComplete="off" data-testid="buscar-producto" />
              </label>
            </div>

            {buscando ? (
              <>
                <p className="chico">{coincidencias.length === 0 ? 'Ningún producto coincide.' : `${coincidencias.length} coincidencia${coincidencias.length === 1 ? '' : 's'}`}</p>
                <div className="grilla-carta" data-testid="resultados-busqueda">
                  {coincidencias.map((p) => (
                    <TarjetaProducto key={p.producto_id} producto={p} carrito={carrito} onSumar={onSumar} onRestar={onRestar} />
                  ))}
                </div>
              </>
            ) : (
              <div className="acordeon-carta" data-testid="acordeon-carta">
                {categorias.length === 0 && <p className="chico">Este local no tiene productos en su carta.</p>}
                {categorias.map((cat) => {
                  const abiertaEsta = abiertaCat === cat.id
                  const enCarrito = cantidadCarritoEnCategoria(carrito, carta, cat.id)
                  const productos = filtrarCarta(carta, { categoria: cat.id }).filter((p) => p.disponible)
                  return (
                    <section key={cat.id} className={`acordeon-cat ${abiertaEsta ? 'abierta' : ''}`}>
                      <button type="button" className="acordeon-cat-btn" aria-expanded={abiertaEsta}
                        data-testid={`cat-${cat.id}`}
                        onClick={() => setAbiertaCat((a) => (a === cat.id ? '' : cat.id))}>
                        <span className="acordeon-cat-titulo">{cat.titulo}</span>
                        <span className="acordeon-cat-meta">
                          <span className="chico">{cat.n}</span>
                          {enCarrito > 0 && <span className="badge-cant cat-badge" aria-label={`${enCarrito} en el pedido`}>{enCarrito}</span>}
                          <span className="acordeon-chevron" aria-hidden="true">{abiertaEsta ? '▾' : '▸'}</span>
                        </span>
                      </button>
                      {abiertaEsta && (
                        <div className="grilla-carta" data-testid={`productos-${cat.id}`}>
                          {productos.map((p) => (
                            <TarjetaProducto key={p.producto_id} producto={p} carrito={carrito} onSumar={onSumar} onRestar={onRestar} />
                          ))}
                        </div>
                      )}
                    </section>
                  )
                })}
              </div>
            )}
          </div>
          {!detalle.local && (
            <ClienteCuenta
              cuentaId={cuentaId}
              detalle={detalle}
              ocupado={ocupado}
              onRefrescar={onRefrescar}
              onAviso={onAviso}
            />
          )}
          <Cobro saldo={detalle.saldo_clp} ocupado={ocupado} onCobrar={onCobrar} destacado={mostrarCobro}
            cuentaId={cuentaId} detalle={detalle} onRefrescar={onRefrescar} />
        </>
      )}

      {detalle.pagos.length > 0 && (
        <>
          <h3>Pagos</h3>
          <ul className="lista">
            {detalle.pagos.map((p) => (
              <li key={p.pago_id}>
                <span>{p.medio} · {p.estado}{p.revertido ? ' · revertido' : ''}</span>
                <span>{pesos(p.aplicado_clp)}{p.cambio_clp ? ` (vuelto ${pesos(p.cambio_clp)})` : ''}</span>
              </li>
            ))}
          </ul>
          {puedeImprimir(detalle) && <button className="no-imprimir" onClick={imprimirComprobante}>Imprimir comprobante</button>}
        </>
      )}
      {puedeImprimir(detalle) && <Comprobante detalle={detalle} />}
    </section>
  )
}

/** Recibo interno de la cuenta, en ancho de ticket. Solo se ve al imprimir; no es boleta ni factura (VT-01, RF-042). */
function Comprobante({ detalle }) {
  const ahora = new Date().toLocaleString('es-CL', { timeZone: 'America/Santiago', dateStyle: 'short', timeStyle: 'short' })
  return (
    <div className="comprobante solo-imprimir" aria-hidden="true">
      <h2 style={{ textAlign: 'center' }}>Cafetería Fadwa</h2>
      <p className="chico" style={{ textAlign: 'center' }}>{ahora} · cuenta {String(detalle.cuenta_id || detalle.id || '').slice(-6)}</p>
      <div className="tabla-scroll"><table className="tabla">
        <tbody>
          {lineasComprobante(detalle).map((l) => (
            <tr key={`${l.producto}|${l.precio_clp}`}><td>{l.cantidad} × {l.producto}</td><td style={{ textAlign: 'right' }}>{pesos(l.subtotal_clp)}</td></tr>
          ))}
          <tr><td><strong>Total</strong></td><td style={{ textAlign: 'right' }}><strong>{pesos(detalle.total_clp)}</strong></td></tr>
          {pagosComprobante(detalle).map((p, i) => (
            <tr key={i}><td>Pagado con {p.medio}{p.cambio_clp ? ` (vuelto ${pesos(p.cambio_clp)})` : ''}</td><td style={{ textAlign: 'right' }}>{pesos(p.aplicado_clp)}</td></tr>
          ))}
        </tbody>
      </table></div>
      <p className="chico" style={{ textAlign: 'center', marginTop: '.6rem' }}><strong>{AVISO_COMPROBANTE}</strong></p>
    </div>
  )
}

/** Imprime solo el comprobante: el resto de la pantalla se oculta mientras dura la impresión (ver globals.css). */
function imprimirComprobante() {
  const quitar = () => { document.body.classList.remove('imprime-comprobante'); window.removeEventListener('afterprint', quitar) }
  window.addEventListener('afterprint', quitar)
  document.body.classList.add('imprime-comprobante')
  window.print()
}

const BILLETES_CLP = [1000, 2000, 5000, 10000, 20000]

async function desvincularClienteCuenta(cuentaId, onRefrescar, onAviso) {
  if (!cuentaId) return
  try {
    const r = await accion(`cuenta-cli-off:${cuentaId}:${Date.now()}`, `/cafeteria/cuentas/${cuentaId}/cliente`, { desvincular: true })
    if (r.estado === 200) {
      onAviso?.({ tipo: 'ok', texto: 'Cliente desvinculado de esta cuenta.' })
      await onRefrescar?.()
    } else {
      onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    }
  } catch (e) {
    onAviso?.({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
  }
}

/** Busca, da de alta y canjea beneficios del Club en la cuenta abierta. */
function ClienteCuenta({ cuentaId, detalle, ocupado, onRefrescar, onAviso }) {
  const [clienteQ, setClienteQ] = useState('')
  const [clientes, setClientes] = useState(null)
  const [buscando, setBuscando] = useState(false)
  const [mostrarAlta, setMostrarAlta] = useState(false)
  const [altaNombre, setAltaNombre] = useState('')
  const [altaTel, setAltaTel] = useState('')
  const [altaRun, setAltaRun] = useState('')
  const [altaCorreo, setAltaCorreo] = useState('')
  const [altaWa, setAltaWa] = useState(false)
  const [canjePesosPts, setCanjePesosPts] = useState('')
  const [eligiendo, setEligiendo] = useState(false)
  const club = detalle?.club
  const canjes = catalogoCanjeable(detalle?.catalogo_fidelizacion, club?.saldo_puntos)
  const puedeCanjePesos = canjePesosDisponible(club?.saldo_puntos)

  useEffect(() => {
    setClienteQ('')
    setClientes(null)
    setMostrarAlta(false)
    setAltaNombre('')
    setAltaTel('')
    setAltaRun('')
    setAltaCorreo('')
    setAltaWa(false)
    setCanjePesosPts('')
  }, [cuentaId])

  async function buscarCliente(e) {
    e?.preventDefault?.()
    const q = clienteQ.trim()
    if (q.length < 2) return
    setBuscando(true)
    try {
      const r = await api(`/cafeteria/clientes?q=${encodeURIComponent(q)}`)
      if (r.estado === 200) setClientes(r.datos)
      else setClientes({ clientes: [], error: mensajeError(r.estado, r.datos) })
    } catch {
      setClientes({ clientes: [], error: 'Sin conexión' })
    } finally {
      setBuscando(false)
    }
  }

  async function vincularFila(fila) {
    const cuerpo = cuerpoVinculoCliente(fila)
    if (!cuerpo || !cuentaId) return
    setEligiendo(true)
    try {
      const clave = cuerpo.cliente_id || cuerpo.socio_id
      const r = await accion(`cuenta-cli:${cuentaId}:${clave}`, `/cafeteria/cuentas/${cuentaId}/cliente`, cuerpo)
      if (r.estado === 200) {
        const nom = fila.nombre || fila.club?.nombre || 'cliente'
        onAviso?.({ tipo: 'ok', texto: `Quedó vinculado: ${nom}.` })
        setClientes(null)
        setClienteQ('')
        await onRefrescar?.()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
    } catch (e) {
      onAviso?.({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  async function altaYVincular(e) {
    e.preventDefault()
    const nombre = altaNombre.trim()
    const tel = altaTel.trim() ? normalizarTelefonoCl(altaTel) : null
    const runNorm = altaRun.trim() ? normalizarRun(altaRun) : null
    if (nombre.length < 2) return onAviso?.({ tipo: 'error', texto: 'Escribe el nombre del cliente.' })
    if (!tel && !runNorm) {
      return onAviso?.({ tipo: 'error', texto: 'Indica celular o RUN (al menos uno).' })
    }
    if (altaTel.trim() && !tel) return onAviso?.({ tipo: 'error', texto: 'El celular debe ser +56 9 y ocho dígitos.' })
    if (altaRun.trim() && !runNorm) return onAviso?.({ tipo: 'error', texto: 'El RUN no es válido (revisa el dígito verificador).' })
    const cuerpoAlta = cuerpoAltaCliente({
      nombre,
      telefono: tel,
      run: runNorm,
      correo: altaCorreo,
      consentimiento_whatsapp: altaWa,
    })
    const claveAlta = tel || runNorm
    setEligiendo(true)
    try {
      const alta = await accion(`cli-alta:${claveAlta}`, '/cafeteria/clientes', cuerpoAlta)
      if (alta.estado !== 200) {
        onAviso?.({ tipo: 'error', texto: mensajeError(alta.estado, alta.datos) })
        return
      }
      const cid = alta.datos.cliente_id
      const vin = await accion(`cuenta-cli:${cuentaId}:${cid}`, `/cafeteria/cuentas/${cuentaId}/cliente`, { cliente_id: cid })
      if (vin.estado === 200) {
        onAviso?.({ tipo: 'ok', texto: `${nombre} quedó en el Club y en esta cuenta.` })
        setMostrarAlta(false)
        setAltaNombre('')
        setAltaTel('')
        setAltaRun('')
        setAltaCorreo('')
        setAltaWa(false)
        await onRefrescar?.()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(vin.estado, vin.datos) })
      }
    } catch (err) {
      onAviso?.({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  async function canjearPesos(e) {
    e?.preventDefault?.()
    const saldo = Number(club?.saldo_puntos)
    const pts = Number(String(canjePesosPts).replace(/\D/g, ''))
    if (!Number.isFinite(pts) || pts < 200) {
      return onAviso?.({ tipo: 'error', texto: 'El canje en pesos requiere al menos 200 puntos.' })
    }
    if (pts > saldo) return onAviso?.({ tipo: 'error', texto: 'No alcanzan los puntos para ese monto.' })
    setEligiendo(true)
    try {
      const r = await accion(
        `cuenta-canje-pesos:${cuentaId}:${pts}`,
        `/cafeteria/cuentas/${cuentaId}/canje-fidelizacion`,
        { puntos: pts, tipo: 'pesos' },
      )
      if (r.estado === 200) {
        const desc = equivalentePesos(pts)
        onAviso?.({
          tipo: 'ok',
          texto: `Canje en pesos por ${desc.toLocaleString('es-CL')} $. Quedan ${r.datos.saldo_puntos} pts.`,
        })
        setCanjePesosPts('')
        await onRefrescar?.()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
    } catch (err) {
      onAviso?.({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  async function canjear(codigo) {
    if (!cuentaId || !codigo) return
    setEligiendo(true)
    try {
      const r = await accion(`cuenta-canje:${cuentaId}:${codigo}`, `/cafeteria/cuentas/${cuentaId}/canje-fidelizacion`, { codigo })
      if (r.estado === 200) {
        const nom = r.datos.beneficio?.nombre || 'beneficio'
        onAviso?.({ tipo: 'ok', texto: `Canje listo: ${nom}. Quedan ${r.datos.saldo_puntos} pts.` })
        await onRefrescar?.()
      } else {
        onAviso?.({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
    } catch (e) {
      onAviso?.({ tipo: 'error', texto: e instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : 'Error inesperado.' })
    } finally {
      setEligiendo(false)
    }
  }

  const lista = clientes?.clientes || []
  const bloqueado = ocupado || eligiendo

  return (
    <div className="cliente-cuenta">
      <div className="cliente-cobro" data-testid="cliente-cobro">
        <label>Cliente / club / fiado
          <span className="fila" style={{ gap: '.4rem' }}>
            <input value={clienteQ} onChange={(e) => setClienteQ(e.target.value)} placeholder="Celular, RUN, nombre o código" autoComplete="off"
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); buscarCliente(e) } }} />
            <button type="button" onClick={buscarCliente} disabled={bloqueado || clienteQ.trim().length < 2}>
              {buscando ? 'Buscando…' : 'Buscar'}
            </button>
          </span>
        </label>
        {clientes && (
          <ul className="lista chico resultados-cliente">
            {lista.map((c) => (
              <li key={c.cliente_id || c.club?.socio_id}>
                <button type="button" className="resultado-cliente" disabled={bloqueado} onClick={() => vincularFila(c)}>
                  <span>
                    {c.nombre || 'Sin nombre'}
                    {c.club ? ` · Club ${nombreNivelClub(c.club.nivel)}` : ''}
                    {c.credito ? ` · fiado ${c.credito.autorizado ? '' : '(sin crédito)'}` : ''}
                  </span>
                  <span>
                    {c.club ? `${c.club.saldo_puntos} pts` : identificadorClienteFila(c)}
                    {c.credito ? ` · saldo ${pesos(c.credito.saldo_pendiente_clp)}` : ''}
                  </span>
                </button>
              </li>
            ))}
            {!lista.length && <li>{clientes.error || 'Sin coincidencias'}</li>}
          </ul>
        )}
        <button type="button" data-testid="nuevo-cliente-club" disabled={bloqueado} onClick={() => setMostrarAlta((v) => !v)}>
          Nuevo cliente / Club
        </button>
        {mostrarAlta && (
          <form className="alta-cliente-caja" onSubmit={altaYVincular}>
            <label>Nombre
              <input value={altaNombre} onChange={(e) => setAltaNombre(e.target.value)} autoComplete="name" required minLength={2} />
            </label>
            <label>Celular +56 9 <span className="chico">(opcional si hay RUN)</span>
              <input type="tel" inputMode="tel" value={altaTel} onChange={(e) => setAltaTel(e.target.value)} placeholder="+56 9 1234 5678" autoComplete="tel" />
            </label>
            <label>RUN <span className="chico">(opcional si hay celular)</span>
              <input value={altaRun} onChange={(e) => setAltaRun(e.target.value)} placeholder="12.345.678-9" autoComplete="off" />
            </label>
            <label>Correo
              <input type="email" value={altaCorreo} onChange={(e) => setAltaCorreo(e.target.value)} autoComplete="email" />
            </label>
            <label className="fila" style={{ alignItems: 'center', gap: '.5rem' }}>
              <input type="checkbox" checked={altaWa} onChange={(e) => setAltaWa(e.target.checked)} />
              Acepto recibir WhatsApp
            </label>
            <button className="primario" disabled={bloqueado}>Inscribir y vincular</button>
          </form>
        )}
      </div>
      {club && (
        <p className="chico club-saldo-extra" data-testid="club-saldo-detalle">
          Nivel {nombreNivelClub(club.nivel) || '—'} · Saldo {club.saldo_puntos} pts
          {detalleSaldoClub(club) ? ` · ${detalleSaldoClub(club)}` : ''}
        </p>
      )}
      {club && Number(club.saldo_puntos) > 0 && (
        <div className="canje-fidelizacion" data-testid="canje-fidelizacion">
          <h3>Canjear beneficio</h3>
          {canjes.length === 0 ? (
            <p className="chico">Con {club.saldo_puntos} pts todavía no alcanza para un beneficio del catálogo.</p>
          ) : (
            <ul className="lista">
              {canjes.map((b) => (
                <li key={b.codigo}>
                  <span>{b.nombre || b.codigo} <span className="chico">· {b.puntos} pts</span></span>
                  <button type="button" disabled={bloqueado} onClick={() => canjear(b.codigo)}>Canjear</button>
                </li>
              ))}
            </ul>
          )}
          {puedeCanjePesos && (
            <form className="canje-pesos" data-testid="canje-pesos" onSubmit={canjearPesos} style={{ marginTop: '.75rem' }}>
              <p className="chico">Canje en pesos (mín. 200 pts, 1 pt = $5)</p>
              <span className="fila" style={{ gap: '.4rem', flexWrap: 'wrap' }}>
                <input
                  inputMode="numeric"
                  value={canjePesosPts}
                  onChange={(e) => setCanjePesosPts(e.target.value.replace(/\D/g, ''))}
                  placeholder="Puntos a canjear"
                  style={{ maxWidth: 140 }}
                />
                <span className="chico">
                  {canjePesosPts ? `≈ ${equivalentePesos(Number(canjePesosPts)).toLocaleString('es-CL')} $` : ''}
                </span>
                <button type="submit" className="primario" disabled={bloqueado}>Canjear en $</button>
              </span>
            </form>
          )}
        </div>
      )}
    </div>
  )
}

function Cobro({ saldo, ocupado, onCobrar, destacado, cuentaId, detalle, onRefrescar }) {
  const [medio, setMedio] = useState('efectivo')
  const [monto, setMonto] = useState('')
  const [referencia, setReferencia] = useState('')
  // Referencia del efectivo fija hasta que el pago se registre: un reintento no crea otro pago.
  const [refEfectivo, setRefEfectivo] = useState(() => `EF-${globalThis.crypto.randomUUID()}`)
  if (saldo !== null && saldo <= 0) return null
  const valor = monto === '' ? saldo : Number(monto) // con saldo desconocido hay que escribir el monto
  const necesitaRef = medio !== 'efectivo'
  const vuelto = medio === 'efectivo' && saldo !== null && valor > saldo ? valor - saldo : 0

  return (
    <form id="panel-cobro" className={`panel cobro-pos ${destacado ? 'cobro-destacado' : ''}`} style={{ display: 'grid', gap: '.6rem' }}
      data-cuenta-id={cuentaId || ''}
      onReset={() => onRefrescar?.()}
      onSubmit={async (e) => {
        e.preventDefault()
        if (await onCobrar(medio, valor, necesitaRef ? referencia : refEfectivo)) {
          setMonto(''); setReferencia(''); setRefEfectivo(`EF-${globalThis.crypto.randomUUID()}`)
        }
      }}>
      <h3>Cobrar</h3>
      {detalle?.club && (
        <p className="chico">{etiquetaClub(detalle.club)}</p>
      )}
      <div className="fila">
        {['efectivo', 'tarjeta', 'transferencia'].map((m) => (
          <button type="button" key={m} className={m === medio ? 'primario' : ''} onClick={() => setMedio(m)}>{m[0].toUpperCase() + m.slice(1)}</button>
        ))}
      </div>
      <label>{saldo === null ? 'Monto recibido (el total no se conoce sin conexión: escríbelo)' : `Monto recibido (vacío = saldo ${pesos(saldo)})`}
        <input inputMode="numeric" value={monto} onChange={(e) => setMonto(e.target.value.replace(/\D/g, ''))} data-testid="monto-cobro" />
      </label>
      {medio === 'efectivo' && saldo !== null && (
        <div className="billetes-rapidos" data-testid="billetes-rapidos">
          <button type="button" onClick={() => setMonto(String(saldo))}>Exacto</button>
          {BILLETES_CLP.filter((b) => b >= saldo).map((b) => (
            <button type="button" key={b} onClick={() => setMonto(String(b))}>{pesos(b)}</button>
          ))}
          {vuelto > 0 && <span className="chico" data-testid="vuelto-estimado">Vuelto {pesos(vuelto)}</span>}
        </div>
      )}
      {necesitaRef && (
        <label>N.º de comprobante o voucher
          <input value={referencia} onChange={(e) => setReferencia(e.target.value)} required />
        </label>
      )}
      <button className="primario" disabled={ocupado || !(valor > 0)}>Registrar pago de {pesos(valor)}</button>
    </form>
  )
}

function EstadoConexion({ sinRed, enCola, onSincronizar, onDescartar }) {
  const n = enCola.pendientes.length
  if (!sinRed && n === 0 && enCola.conflictos.length === 0) return null
  return (
    <div className="aviso error" role="status">
      {sinRed && <strong>Sin conexión. </strong>}
      {n > 0 && <span>{n === 1 ? '1 acción guardada' : `${n} acciones guardadas`} en este equipo, a la espera de enviarse. </span>}
      {n > 0 && <button onClick={onSincronizar}>Enviar ahora</button>}
      {enCola.conflictos.length > 0 && (
        <div style={{ marginTop: '.5rem' }}>
          <strong>No se pudo aplicar al reconectar:</strong>
          <ul className="lista">
            {enCola.conflictos.map((c) => (
              <li key={c.id}>
                <span>{NOMBRE_ACCION[c.tipo] || c.tipo}: {c.motivo || mensajeError(c.estado, c.datos)}</span>
                <button onClick={() => onDescartar(c.id)}>Entendido</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
