'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, accion, ApiCaida } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import { agregar, aItems, quitar, sumarLinea, totalReferencia } from '../../lib/carrito.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { limpiarCodigoRetiro, mensajeRetiro, resumenPedidoWeb } from '../../lib/retiro.js'
import { ColaSinConexion, esLocal, estimarCuenta } from '../../lib/cola.js'
import { cuerpoVinculoCliente } from '../../lib/clientes.js'
import { cuentaSaldada, decisionTicketTrasCobroOffline, fechaHoraDocumento, resumenTicketRapido } from '../../lib/pos_rapido.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import { Turno } from './turno.js'
import { useDialogoMotivo } from './dialogo_motivo.js'
import AmpliarPlano from '../salon/ampliar.js'
import { CatalogoPos } from './catalogo_pos.js'
import { TicketPos, BarraMovilCobro, avisoPuntosGanados, puedeImprimir } from './ticket_pos.js'
import { MOTIVO_ANULAR_MINIMO, anularUnaVez } from '../../lib/anular_cuenta.js'
import { VistaMesas, VistaPedidosWeb, MenuMas, ChipConexion } from './vistas_caja.js'
import { VoucherImprimibleFadwa } from './membrete_fadwa.js'
import { mesasUnicas } from '../../lib/salon.js'

const PESTANAS = [
  ['mostrador', 'Mostrador'],
  ['mesas', 'Mesas'],
  ['pedidos', 'Pedidos web'],
  ['turno', 'Turno'],
]

// Caja POS: Mostrador (default) con catálogo 1-toque + ticket/cobro sticky;
// Mesas y Pedidos web reutilizan el mismo ticket derecho; Turno intacto.
export default function Caja() {
  const [pedirMotivo, dialogoMotivo] = useDialogoMotivo()
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [mesas, setMesas] = useState([])
  const [carta, setCarta] = useState([])
  const [abiertas, setAbiertas] = useState([])
  const [cuentaId, setCuentaId] = useState('')
  const [detalle, setDetalle] = useState(null)
  const [carrito, setCarrito] = useState([])
  const [aviso, setAviso] = useState(null)
  const [voucherAnulacion, setVoucherAnulacion] = useState(null)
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
  const [pestana, setPestana] = useState('mostrador')
  const [busqueda, setBusqueda] = useState('')
  const [menuMas, setMenuMas] = useState(false)
  const [clienteLocal, setClienteLocal] = useState(null)
  const [ventaCobrada, setVentaCobrada] = useState(null)
  const [destacarCobro, setDestacarCobro] = useState(false)
  const [sheetTicket, setSheetTicket] = useState(false)
  const [paraLlevar, setParaLlevar] = useState(true)
  const [ticketKey, setTicketKey] = useState(0)
  const buscarRef = useRef(null)
  const sincronizando = useRef(false)
  const flujoRef = useRef(false)
  const cambiarPestanaRef = useRef(() => {})

  useEffect(() => {
    if (!ambito || !sucursal || typeof window === 'undefined') return
    setCola(new ColaSinConexion(window.localStorage, `fadwa-cola:${ambito.usuario}:${sucursal}`))
  }, [ambito, sucursal])

  useEffect(() => {
    if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js', { scope: '/', updateViaCache: 'none' }).catch(() => {})
    }
  }, [])

  // Hash #pedidos-web desde la barra de contadores.
  useEffect(() => {
    function leerHash() {
      if (typeof window === 'undefined') return
      if (window.location.hash === '#pedidos-web') setPestana('pedidos')
    }
    leerHash()
    window.addEventListener('hashchange', leerHash)
    return () => window.removeEventListener('hashchange', leerHash)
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
      if (sl.estado === 200) setSalon({ ...sl.datos, mesas: mesasUnicas(sl.datos.mesas) })
      if (m.estado === 200) setMesas(mesasUnicas(m.datos))
      if (c.estado === 200) setCarta(c.datos)
      if (a.estado === 200) setAbiertas(a.datos)
      if (m.estado === 200 && c.estado === 200) window.localStorage.setItem(memo, JSON.stringify({ mesas: m.datos, carta: c.datos }))
      setSinRed(false)
    } catch (e) {
      if (!(e instanceof ApiCaida)) throw e
      setSinRed(true)
      const copia = JSON.parse(window.localStorage.getItem(memo) || 'null')
      if (copia) {
        setMesas((x) => (x.length ? x : mesasUnicas(copia.mesas)))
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
      const copia = JSON.parse(window.localStorage.getItem(memo) || 'null')
      if (copia) setDetalle(copia)
    }
  }, [])

  const sincronizar = useCallback(async () => {
    if (!cola || cola.pendientes().length === 0 || sincronizando.current) return
    sincronizando.current = true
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
    sincronizar().catch(() => {})
    const t = setInterval(() => { sincronizar().catch(() => {}) }, 10000)
    window.addEventListener('online', sincronizar)
    return () => { clearInterval(t); window.removeEventListener('online', sincronizar) }
  }, [refrescarCola, sincronizar])

  // Auto-refresco de pedidos web y cuentas abiertas cada 10 s (solo con pestaña visible).
  useEffect(() => {
    if (!sucursal) return
    let id = null
    function tick() {
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return
      cargarSucursal().catch(() => {})
      if (cuentaId && !esLocal(cuentaId)) cargarCuenta(cuentaId).catch(() => {})
    }
    id = setInterval(tick, 10000)
    function onVis() {
      if (document.visibilityState === 'visible') tick()
    }
    document.addEventListener('visibilitychange', onVis)
    return () => {
      clearInterval(id)
      document.removeEventListener('visibilitychange', onVis)
    }
  }, [sucursal, cuentaId, cargarSucursal, cargarCuenta])

  // Atajos globales F2 / F4 / Esc. F2 usa cambiarPestana para no arrastrar mesa/pedido web.
  useEffect(() => {
    function onTecla(e) {
      if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) && !['F2', 'F4', 'Escape'].includes(e.key)) return
      if (e.key === 'F2') {
        e.preventDefault()
        cambiarPestanaRef.current('mostrador')
        setTimeout(() => buscarRef.current?.focus(), 0)
      } else if (e.key === 'F4') {
        e.preventDefault()
        setDestacarCobro(true)
        setSheetTicket(true)
        document.getElementById('panel-cobro')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
      } else if (e.key === 'Escape') {
        setBusqueda('')
        setDestacarCobro(false)
        setMenuMas(false)
        setSheetTicket(false)
      }
    }
    window.addEventListener('keydown', onTecla)
    return () => window.removeEventListener('keydown', onTecla)
  }, [])

  function detalleLocal(ref) {
    const items = cola ? cola.pendientes().filter((i) => i.cuentaRef === ref) : []
    const unidades = items.flatMap((i, k) => i.tipo !== 'lineas' ? [] : i.cuerpo.items.map((x, n) => ({
      unidad_id: `${i.id}-${n}`, producto: (carta.find((p) => p.producto_id === x.producto_id) || {}).nombre || x.producto_id,
      precio_clp: (carta.find((p) => p.producto_id === x.producto_id) || {}).precio_clp ?? null, cantidad: x.cantidad,
      estado: items.slice(k + 1).some((j) => j.tipo === 'comanda') ? 'guardada_envio' : 'guardada',
    })))
    return {
      id: ref, local: true, estado: 'abierta', modalidad: 'ordinaria', unidades, pagos: [], version: null,
      total_clp: null, pagado_clp: null, saldo_clp: null,
      responsable: items.find((i) => i.tipo === 'abrir')?.cuerpo?.responsable || 'Mostrador',
    }
  }

  async function canalQr(abrir) {
    if (!mesaQr) return setAviso({ tipo: 'error', texto: 'Elige una mesa.' })
    setOcupado(true)
    setAviso(null)
    try {
      const r = await api(`/cafeteria/mesas/${encodeURIComponent(mesaQr)}/qr`, {
        metodo: 'POST', cuerpo: { sucursal_id: sucursal, accion: abrir ? 'abrir' : 'cerrar' },
      })
      if (r.estado === 200) setAviso({ tipo: 'ok', texto: abrir ? 'Pedidos por QR abiertos en esa mesa.' : 'Pedidos por QR cerrados en esa mesa.' })
      else setAviso({ tipo: 'error', texto: r.estado === 404 ? 'Esa mesa todavía no tiene QR emitido.' : mensajeError(r.estado, r.datos) })
    } catch {
      setAviso({ tipo: 'error', texto: 'Sin conexión. Vuelve a intentarlo.' })
    } finally {
      setOcupado(false)
    }
  }

  async function hacer(intencion, ruta, cuerpo, exito, encolable) {
    setOcupado(true)
    setAviso(null)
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
      if (!flujoRef.current) setOcupado(false)
      await cargarSucursal().catch(() => {})
    }
  }

  async function buscarRetiro(e) {
    e.preventDefault()
    if (!sucursal) return
    setPedidoWeb(null)
    const codigo = limpiarCodigoRetiro(codigoRetiro)
    if (!codigo) return setAviso({ tipo: 'error', texto: mensajeRetiro(422) })
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/pedidos-web/${codigo}`)
      if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeRetiro(r.estado) })
      setPedidoWeb(r.datos)
      setCuentaId(r.datos.cuenta_id)
      setCodigoRetiro('')
      setVentaCobrada(null)
      setAviso({ tipo: 'ok', texto: resumenPedidoWeb(r.datos, pesos) })
    } catch (err) {
      setAviso({ tipo: 'error', texto: err instanceof ApiCaida ? 'Sin conexión. Vuelve a intentarlo.' : mensajeRetiro(0) })
    }
  }

  async function abrirCuenta(modalidad, mesaId, responsable, { silencioso = false } = {}) {
    const cuerpo = { sucursal_id: sucursal, modalidad, mesa_id: mesaId || null, responsable: responsable || null }
    let ref = null
    const r = await hacer(
      `abrir:${modalidad}:${mesaId || responsable}`,
      '/cafeteria/cuentas',
      cuerpo,
      silencioso ? null : () => 'Cuenta abierta.',
      (clave) => { ref = cola.nuevaCuentaLocal(); cola.encolar('abrir', ref, cuerpo, clave) },
    )
    if (r && r.encolado) { setCuentaId(ref); return ref }
    if (r) { setCuentaId(r.cuenta_id); return r.cuenta_id }
    return null
  }

  /** Crea cuenta Mostrador si hace falta, envía líneas del carrito y opcionalmente vincula cliente Club. */
  async function asegurarCuentaYLineas() {
    let id = cuentaId
    let det = detalle
    if (!id) {
      const base = clienteLocal?.nombre || 'Mostrador'
      const nombre = clienteLocal?.nombre
        ? base
        : (paraLlevar ? 'Mostrador · Para llevar' : 'Mostrador · En local')
      id = await abrirCuenta('ordinaria', null, nombre, { silencioso: true })
      if (!id) return null
      // Vincular cliente Club si ya se eligió antes de abrir cuenta.
      if (clienteLocal && !esLocal(id)) {
        const cuerpo = cuerpoVinculoCliente(clienteLocal) || (clienteLocal.cliente_id ? { cliente_id: clienteLocal.cliente_id } : null)
        if (cuerpo) {
          try {
            await accion(`cuenta-cli:${id}:${cuerpo.cliente_id || cuerpo.socio_id}`, `/cafeteria/cuentas/${id}/cliente`, cuerpo)
          } catch { /* el cobro sigue; el vínculo se puede reintentar */ }
        }
      }
    }
    if (carrito.length > 0) {
      if (esLocal(id)) {
        cola.encolar('lineas', id, { items: aItems(carrito) })
        setCarrito([])
        refrescarCola()
        det = detalleLocal(id)
        setDetalle(det)
      } else {
        // Necesitamos la versión actual.
        if (!det || det.id !== id) {
          const r = await api(`/cafeteria/cuentas/${id}/detalle`)
          if (r.estado === 200) det = r.datos
          else {
            setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
            return null
          }
        }
        const cuerpo = { items: aItems(carrito), version_esperada: det.version }
        const r = await hacer(`lineas:${id}:${JSON.stringify(cuerpo)}`, `/cafeteria/cuentas/${id}/lineas`, cuerpo,
          null, (clave) => cola.encolar('lineas', id, cuerpo, clave))
        if (!r) return null
        setCarrito([])
        const r2 = await api(`/cafeteria/cuentas/${id}/detalle`)
        if (r2.estado === 200) {
          det = r2.datos
          setDetalle(det)
        }
      }
    }
    return { id, detalle: det }
  }

  async function enviarACocina() {
    if (flujoRef.current) return false
    flujoRef.current = true
    setOcupado(true)
    try {
      const ctx = await asegurarCuentaYLineas()
      if (!ctx) return
      const { id, detalle: det } = ctx
      if (det?.pedido_web === true && det?.pago_confirmado === false) {
        setAviso({ tipo: 'error', texto: 'Pedido de internet: espera pago confirmado antes de enviarlo a cocina.' })
        return
      }
      if (esLocal(id) || det?.local) {
        cola.encolar('comanda', id)
        refrescarCola()
        setDetalle(detalleLocal(id))
        return setAviso({ tipo: 'ok', texto: 'Guardado: se enviará a cocina al volver internet.' })
      }
      await hacer(`comanda:${id}:${det.version}`, `/cafeteria/cuentas/${id}/comandas`, {},
        () => 'Enviado a cocina y barra.', (clave) => cola.encolar('comanda', id, {}, clave))
      await cargarCuenta(id)
    } finally {
      flujoRef.current = false
      setOcupado(false)
    }
  }

  function mostrarVoucherOperacion({ titulo, filas, folio }) {
    setVoucherAnulacion({
      titulo,
      meta: {
        fecha: fechaHoraDocumento(),
        folio: folio || (String(cuentaId || '').slice(-8).toUpperCase() || undefined),
      },
      filas,
      firmas: ['Cajero / Autorizado'],
    })
  }

  // Anular una cuenta vacía (sin consumo ni cobros): libera la mesa. Un doble clic manda una sola anulación (candado síncrono); el servidor exige además la
  // clave de idempotencia. `enviarAnulacion` se reasigna en cada render para usar siempre el `hacer` vigente (el candado se crea una sola vez).
  const enviarAnulacion = useRef(null)
  enviarAnulacion.current = async ({ id, motivo }) => {
    const r = await hacer(`anular-cuenta:${id}`, `/cafeteria/cuentas/${id}/anular`, { motivo }, () => 'Cuenta anulada: la mesa quedó libre.')
    if (r && !r.encolado) {
      setCuentaId('')
      setDetalle(null)
      await cargarSucursal().catch(() => {})
    }
    return r
  }
  const anularUnaVezRef = useRef(null)
  if (!anularUnaVezRef.current) anularUnaVezRef.current = anularUnaVez((peticion) => enviarAnulacion.current(peticion))
  async function anularCuenta() {
    if (!cuentaId || esLocal(cuentaId)) return
    const motivo = await pedirMotivo('Anular cuenta',
      'La cuenta no tiene consumo ni cobros: se anula y la mesa queda libre. Queda registrado con tu nombre y la hora.', { minimo: MOTIVO_ANULAR_MINIMO })
    if (!motivo) return
    await anularUnaVezRef.current({ id: cuentaId, motivo })
  }

  async function cancelar(unidadId) {
    const motivo = await pedirMotivo('Motivo de la anulación')
    if (!motivo) return
    const unidad = (detalle?.unidades || []).find((u) => u.unidad_id === unidadId)
    const ok = await hacer(`cancelar:${unidadId}`, `/cafeteria/unidades/${unidadId}/cancelacion`, { motivo }, () => 'Producto anulado.',
      (clave) => cola.encolar('cancelacion', cuentaId, { motivo }, clave, { unidad: unidadId }))
    if (ok) {
      mostrarVoucherOperacion({
        titulo: 'COMPROBANTE DE ANULACIÓN',
        filas: [
          ['N.º cuenta', String(cuentaId || '—').slice(-12).toUpperCase()],
          ['Ítem anulado', unidad?.producto || unidadId],
          ['Monto', unidad?.precio_clp != null ? pesos(unidad.precio_clp) : '—'],
          ['Motivo', motivo],
          ['Cajero', ambito?.nombre || ambito?.usuario || '—'],
          ['Fecha / hora', fechaHoraDocumento()],
        ],
      })
    }
    await cargarCuenta(cuentaId)
  }

  async function revertirPago(pagoId) {
    const pago = (detalle?.pagos || []).find((p) => p.pago_id === pagoId)
    if (!pago || pago.revertido) return
    const motivo = await pedirMotivo('Motivo de la reversa de pago', 'Queda registrado con tu nombre y la hora.')
    if (!motivo) return
    const ok = await hacer(
      `reversa:${pagoId}`,
      `/cafeteria/pagos/${pagoId}/reversa`,
      { motivo },
      () => 'Pago revertido.',
    )
    if (ok) {
      mostrarVoucherOperacion({
        titulo: 'COMPROBANTE DE REVERSA DE PAGO',
        folio: String(pagoId || '').slice(-8).toUpperCase() || undefined,
        filas: [
          ['N.º cuenta', String(cuentaId || '—').slice(-12).toUpperCase()],
          ['Pago', String(pagoId || '—').slice(-12).toUpperCase()],
          ['Medio', pago.medio || '—'],
          ['Monto', pesos(pago.aplicado_clp ?? pago.monto_clp)],
          ['Motivo', motivo],
          ['Autorizado por', ambito?.nombre || ambito?.usuario || '—'],
          ['Fecha / hora', fechaHoraDocumento()],
        ],
      })
    }
    await cargarCuenta(cuentaId)
  }

  async function cobrarRapido(medio, monto, referencia) {
    if (flujoRef.current) return false
    flujoRef.current = true
    setOcupado(true)
    setAviso(null)
    try {
      const ctx = await asegurarCuentaYLineas()
      if (!ctx) return false
      const { id, detalle: det } = ctx
      const cuerpo = { medio, monto_clp: monto, referencia_externa: referencia }
      const saldo = det?.saldo_clp
      const vuelto = saldo !== null && saldo !== undefined && medio === 'efectivo' && monto > saldo ? monto - saldo : 0

      if (esLocal(id) || det?.local) {
        cola.encolar('pago', id, cuerpo, undefined, { aplicado: monto - vuelto })
        refrescarCola()
        aplicarCobroOffline({ id, local: true, monto, saldo, vuelto })
        return true
      }

      const r = await hacer(
        `pago:${id}:${medio}:${monto}:${referencia}`,
        `/cafeteria/cuentas/${id}/pagos`,
        cuerpo,
        (d) => {
          if (d.saldo_clp > 0) {
            return `Pago parcial registrado. Saldo restante ${pesos(d.saldo_clp)}.`
          }
          const base = d.cambio_clp ? `Pago registrado. Vuelto: ${pesos(d.cambio_clp)}` : 'Pago registrado.'
          const pts = avisoPuntosGanados(d.fidelizacion)
          return pts ? `${base} ${pts}` : base
        },
        (clave) => cola.encolar('pago', id, cuerpo, clave, { aplicado: monto - vuelto }),
      )
      if (!r) return false
      if (r.encolado) {
        // Misma regla que cuenta local: pago parcial no resetea el ticket.
        aplicarCobroOffline({ id, local: false, monto, saldo, vuelto })
        return true
      }

      let detFinal = null
      try {
        const rf = await api(`/cafeteria/cuentas/${id}/detalle`)
        if (rf.estado === 200) detFinal = rf.datos
      } catch { /* ok */ }

      const saldoRestante = detFinal?.saldo_clp ?? r.saldo_clp ?? 0
      const sigueAbierta = detFinal ? !cuentaSaldada(detFinal) : (r.saldo_clp > 0)
      const cambio = r.cambio_clp || vuelto || 0

      if (sigueAbierta) {
        setCuentaId(id)
        if (detFinal) setDetalle(detFinal)
        else await cargarCuenta(id)
        setCarrito([])
        setVentaCobrada({
          parcial: true,
          vuelto: cambio,
          saldoRestante,
          textoExtra: avisoPuntosGanados(r.fidelizacion) || '',
          puedeImprimir: detFinal ? puedeImprimir(detFinal) : false,
          detalle: detFinal,
        })
        setAviso({ tipo: 'ok', texto: `Pago parcial registrado · Saldo restante ${pesos(saldoRestante)}` })
        setSheetTicket(true)
        return true
      }

      setVentaCobrada({
        vuelto: cambio,
        textoExtra: avisoPuntosGanados(r.fidelizacion) || '',
        puedeImprimir: detFinal ? puedeImprimir(detFinal) : false,
        detalle: detFinal,
      })
      resetTicketMostrador(false)
      // Mantener sheet abierto en móvil para poder tocar «Imprimir comprobante».
      setSheetTicket(true)
      return true
    } finally {
      flujoRef.current = false
      setOcupado(false)
    }
  }

  /** Cobro encolado/offline: parcial mantiene cuenta; total resetea el ticket. */
  function aplicarCobroOffline({ id, local, monto, saldo, vuelto }) {
    const decision = decisionTicketTrasCobroOffline({ monto, saldoAntes: saldo, vuelto })
    if (decision.parcial) {
      if (local) setDetalle(detalleLocal(id))
      else {
        setCuentaId(id)
        setCarrito([])
      }
      setVentaCobrada({
        parcial: true,
        vuelto: 0,
        saldoRestante: decision.saldoRestante,
        textoExtra: 'Guardado sin conexión',
        puedeImprimir: false,
        detalle: null,
      })
      setAviso({
        tipo: 'ok',
        texto: `Pago parcial guardado sin conexión. Saldo restante estimado ${pesos(decision.saldoRestante)}.`,
      })
      setSheetTicket(true)
      return
    }
    setVentaCobrada({
      vuelto: decision.vuelto,
      textoExtra: 'Guardado sin conexión',
      puedeImprimir: false,
      detalle: null,
    })
    setAviso({
      tipo: 'ok',
      texto: `Cobro guardado sin conexión.${decision.vuelto ? ` Vuelto estimado: ${pesos(decision.vuelto)}.` : ''} Se enviará al volver internet.`,
    })
    resetTicketMostrador(false)
    setSheetTicket(true)
  }

  function resetTicketMostrador(limpiarBanner = true) {
    setCuentaId('')
    setDetalle(null)
    setCarrito([])
    setClienteLocal(null)
    setPedidoWeb(null)
    setTicketKey((k) => k + 1)
    if (limpiarBanner) setVentaCobrada(null)
    if (pestana !== 'mostrador' && pestana !== 'turno') setPestana('mostrador')
  }

  function nuevoTicket() {
    resetTicketMostrador(true)
    setAviso(null)
    setSheetTicket(false)
    setParaLlevar(true)
  }

  function quitarLineaCompleta(clave) {
    setCarrito((c) => c.filter((x) => (x.clave || x.producto_id) !== clave))
  }

  const guardadoCuenta = enCola.pendientes.filter((i) => i.cuentaRef === cuentaId)
  const vista = detalle && (detalle.local || guardadoCuenta.length)
    ? {
        ...detalle,
        ...estimarCuenta(detalle, guardadoCuenta, carta),
        estimado: true,
        pagos: [...detalle.pagos, ...guardadoCuenta.filter((i) => i.tipo === 'pago').map((i) => ({
          pago_id: i.id, medio: i.cuerpo.medio, estado: 'guardado sin conexión', aplicado_clp: i.cuerpo.monto_clp, cambio_clp: 0,
        }))],
      }
    : detalle

  const localDeMesa = (m) => (enCola.pendientes.find((i) => i.tipo === 'abrir' && i.cuerpo.mesa_id === m.mesa_id) || {}).cuentaRef
  const cuentaDeMesa = (m) => m.cuenta_id || localDeMesa(m)

  /** Al ir a Mostrador: no arrastrar una mesa/pedido web al cobro de mostrador. */
  function cambiarPestana(id) {
    setMenuMas(false)
    setAviso(null)
    if (id === 'mostrador') {
      const esMesa = !!cuentaId && !!mesas.find((m) => cuentaDeMesa(m) === cuentaId)
      const esWeb = !!pedidosWeb.find((p) => p.cuenta_id === cuentaId) || (pedidoWeb && pedidoWeb.cuenta_id === cuentaId)
      if (esMesa || esWeb || detalle?.mesa_id || detalle?.pedido_web) {
        if (carrito.length > 0) {
          const ok = typeof window === 'undefined' || window.confirm('Hay productos sin guardar en el ticket. ¿Descartarlos y abrir Mostrador limpio?')
          if (!ok) return
        }
        setCuentaId('')
        setDetalle(null)
        setCarrito([])
        setPedidoWeb(null)
        setClienteLocal(null)
        setVentaCobrada(null)
        setTicketKey((k) => k + 1)
      }
    }
    setPestana(id)
  }
  cambiarPestanaRef.current = cambiarPestana
  const conPlano = !!salon && !!salon.plano && salon.mesas.some((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const puedeOrdenarSalon = !!ambito && ['administracion', 'gerencia'].some((r) => ambito.roles.includes(r))
  const puedeRevertirPago = !!ambito && ['administracion', 'finanzas'].some((r) => ambito.roles.includes(r))
  const sinMesa = [
    ...abiertas.filter((a) => !a.mesa_id && !pedidosWeb.some((p) => p.cuenta_id === a.cuenta_id)),
    ...enCola.pendientes.filter((i) => i.tipo === 'abrir' && !i.cuerpo.mesa_id)
      .map((i) => ({
        cuenta_id: i.cuentaRef,
        responsable: `${i.cuerpo.responsable} (sin conexión)`,
        modalidad: i.cuerpo.modalidad,
        total_clp: null,
        pagado_clp: 0,
      })),
  ]

  const mesaActiva = mesas.find((m) => cuentaDeMesa(m) === cuentaId)
  const pedidoActivo = pedidosWeb.find((p) => p.cuenta_id === cuentaId) || (pedidoWeb?.cuenta_id === cuentaId ? pedidoWeb : null)
  const resumen = resumenTicketRapido({ carrito, unidades: vista?.unidades || [], local: !!vista?.local })
  const totalBarra = vista?.saldo_clp ?? vista?.total_clp ?? totalReferencia(carrito)
  const nPedidos = pedidosWeb.length
  const enVenta = pestana === 'mostrador' || pestana === 'mesas' || pestana === 'pedidos'
  const sucursalInfo = (ambito?.sucursales || []).find((s) => s.sucursal_id === sucursal) || null
  const empresaInfo = ambito?.empresa || null

  return (
    <>
      <Barra titulo="Caja" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} />
      <main className="pagina pagina-caja-pos">
        <div className="caja-encabezado">
          <h1 className="titulo-pantalla" style={{ margin: 0 }}>Caja</h1>
          <ChipConexion
            sinRed={sinRed}
            enCola={enCola}
            onSincronizar={() => sincronizar().catch(() => {})}
            onDescartar={(id) => { cola.descartarConflicto(id); refrescarCola() }}
          />
          <div className="menu-mas-wrap">
            <button type="button" className="menu-mas-btn" aria-expanded={menuMas} onClick={() => setMenuMas((v) => !v)} data-testid="menu-mas-btn">
              Más ⋯
            </button>
            <MenuMas
              abierto={menuMas}
              onCerrar={() => setMenuMas(false)}
              mesas={mesas}
              mesaQr={mesaQr}
              setMesaQr={setMesaQr}
              onCanalQr={canalQr}
              ocupado={ocupado}
              puedeOrdenarSalon={puedeOrdenarSalon}
              onOrdenarSalon={() => { cargarSucursal(); setAmpliarPlano(true) }}
              onIrTurno={() => setPestana('turno')}
            />
          </div>
        </div>

        {errorAmbito && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {aviso && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {voucherAnulacion && (
          <p className="chico no-imprimir" data-testid="voucher-anulacion">
            <button type="button" className="primario" onClick={() => imprimirConClase('imprime-comprobante')}>
              Imprimir comprobante
            </button>
            {' '}
            <button type="button" onClick={() => setVoucherAnulacion(null)}>Ocultar</button>
            <VoucherImprimibleFadwa
              titulo={voucherAnulacion.titulo}
              empresa={empresaInfo}
              sucursal={sucursalInfo}
              meta={voucherAnulacion.meta}
              filas={voucherAnulacion.filas}
              firmas={voucherAnulacion.firmas}
              testId="comprobante-anulacion"
            />
          </p>
        )}

        <div className="pestanas pestanas-caja" role="tablist">
          {PESTANAS.map(([id, nombre]) => (
            <button
              key={id}
              role="tab"
              aria-selected={pestana === id}
              className={pestana === id ? 'primario' : ''}
              onClick={() => cambiarPestana(id)}
            >
              {id === 'pedidos' ? `${nombre} (${nPedidos})` : nombre}
            </button>
          ))}
        </div>

        {pestana === 'turno' && ambito && (
          <Turno sucursal={sucursal} roles={ambito.roles} cola={cola} enCola={enCola} refrescarCola={refrescarCola}
            onIrACuenta={(id) => { setCuentaId(id); setPestana('mesas') }} />
        )}

        {enVenta && (
          <div className="columnas columnas-caja-pos">
            <div className="caja-col-izq">
              {pestana === 'mostrador' && (
                <CatalogoPos
                  carta={carta}
                  carrito={carrito}
                  sucursal={sucursal}
                  ocupado={ocupado}
                  busqueda={busqueda}
                  setBusqueda={setBusqueda}
                  buscarRef={buscarRef}
                  onSumar={(p, v, ex) => { setVentaCobrada(null); setCarrito((c) => agregar(c, p, v, ex)) }}
                  onRestar={(clave) => setCarrito((c) => quitar(c, clave))}
                />
              )}
              {pestana === 'mesas' && (
                <VistaMesas
                  mesas={mesas}
                  salon={salon}
                  abiertas={abiertas}
                  pedidosWeb={pedidosWeb}
                  cuentaId={cuentaId}
                  ocupado={ocupado}
                  vistaMesas={vistaMesas}
                  setVistaMesas={setVistaMesas}
                  cuentaDeMesa={cuentaDeMesa}
                  localDeMesa={localDeMesa}
                  sinMesa={sinMesa}
                  puedeOrdenarSalon={puedeOrdenarSalon}
                  onAbrirMesa={(m) => {
                    setVentaCobrada(null)
                    const c = cuentaDeMesa(m)
                    if (c) setCuentaId(c)
                    else abrirCuenta('ordinaria', m.mesa_id)
                  }}
                  onSeleccionarCuenta={(id) => { setVentaCobrada(null); setCuentaId(id) }}
                  onAmpliarPlano={() => { cargarSucursal(); setAmpliarPlano(true) }}
                />
              )}
              {pestana === 'pedidos' && (
                <VistaPedidosWeb
                  codigoRetiro={codigoRetiro}
                  setCodigoRetiro={setCodigoRetiro}
                  onBuscar={buscarRetiro}
                  ocupado={ocupado}
                  sucursal={sucursal}
                  pedidos={pedidosWeb}
                  cuentaId={cuentaId}
                  onAbrir={(id) => { setVentaCobrada(null); setCuentaId(id) }}
                  pedidoWeb={pedidoWeb}
                />
              )}
              {/* En mesas/pedidos también se puede sumar desde carta si hay cuenta o ticket activo */}
              {(pestana === 'mesas' || pestana === 'pedidos') && (
                <CatalogoPos
                  carta={carta}
                  carrito={carrito}
                  sucursal={sucursal}
                  ocupado={ocupado}
                  busqueda={busqueda}
                  setBusqueda={setBusqueda}
                  buscarRef={buscarRef}
                  onSumar={(p, v, ex) => { setVentaCobrada(null); setCarrito((c) => agregar(c, p, v, ex)) }}
                  onRestar={(clave) => setCarrito((c) => quitar(c, clave))}
                />
              )}
            </div>

            <div className={`caja-col-der ${sheetTicket ? 'sheet-visible' : ''}`}>
              <TicketPos
                pestana={pestana}
                detalle={vista}
                carrito={carrito}
                ocupado={ocupado}
                cuentaId={cuentaId}
                mesaNombre={mesaActiva?.nombre || vista?.mesa_nombre}
                pedidoCodigo={pedidoActivo?.codigo}
                clienteLocal={clienteLocal}
                onClienteLocal={setClienteLocal}
                onSumarLinea={(clave) => setCarrito((c) => sumarLinea(c, clave))}
                onRestar={(clave) => setCarrito((c) => quitar(c, clave))}
                onQuitarLinea={quitarLineaCompleta}
                onCancelar={cancelar}
                onAnularCuenta={anularCuenta}
                onRevertirPago={puedeRevertirPago ? revertirPago : undefined}
                onEnviar={enviarACocina}
                onCobrarRapido={cobrarRapido}
                onRefrescar={() => cargarCuenta(cuentaId)}
                onAviso={setAviso}
                onNuevoTicket={nuevoTicket}
                ventaCobrada={ventaCobrada}
                destacarCobro={destacarCobro}
                sheetAbierto={sheetTicket}
                onCerrarSheet={() => setSheetTicket(false)}
                paraLlevar={paraLlevar}
                onParaLlevar={setParaLlevar}
                empresa={empresaInfo}
                sucursalInfo={sucursalInfo}
                atendidoPor={ambito?.usuario}
                ticketKey={ticketKey}
              />
            </div>
          </div>
        )}

        {enVenta && (
          <BarraMovilCobro
            resumen={resumen}
            total={totalBarra}
            onAbrir={() => setSheetTicket(true)}
          />
        )}
      </main>

      {dialogoMotivo}

      {ampliarPlano && conPlano && (
        <AmpliarPlano
          abierto={ampliarPlano}
          onCerrar={() => setAmpliarPlano(false)}
          sucursal={sucursal}
          puedeEditar={puedeOrdenarSalon}
          salonInicial={salon}
          onGuardado={cargarSucursal}
          seleccionadas={mesas.filter((m) => cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId).map((m) => m.mesa_id)}
          cuentaDeMesa={cuentaDeMesa}
          onSeleccionarVista={(id) => {
            const m = mesas.find((x) => x.mesa_id === id)
            if (!m || ocupado) return
            if (cuentaDeMesa(m)) setCuentaId(cuentaDeMesa(m))
            else abrirCuenta('ordinaria', m.mesa_id)
            setAmpliarPlano(false)
            setPestana('mesas')
          }}
        />
      )}
    </>
  )
}
