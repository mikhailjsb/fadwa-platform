'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { accion, api, ApiCaida } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import { minutosDesde, pesos } from '../../lib/formato.js'
import {
  COLORES_AMBIENTE, ESTADOS_MANUALES_CUENTA, FORMAS, MEDIDA_OBJETO, MODOS_PLANO, PLANTILLA_EXPANSION, PLANTILLA_OFICINA_14, TIPOS_OBJETO,
  cambios, colorAmbiente, cuadroUnion, esZona, estadoOperativo, etiquetaOperativo, fichaSocioRapida, lugarLibre, lugarLibreElemento,
  conMesa, etiquetaMesa, lugaresLibres, mensajeSalon, mesasConCuenta, mesasEnChoque, mesasLibresDestino, mesasUnicas, numerarMesas, ordenarSalonFadwa, partesMesasSalon, quitarElemento, textoAgregado, textoConfirmarEliminar,
  resumenCargaGarzon, siguientePasoCiclo, textoMinutos,
} from '../../lib/salon.js'
import AccionesRapidas from './acciones.js'
import GaleriaAgregar from './galeria.js'
import PlanoSalon from './plano.js'
import { normalizarTelefonoCl } from '../../lib/telefono_cl.js'
import {
  cuerpoAltaCliente,
  cuerpoVinculoCliente,
  identificadorClienteFila,
  nombreNivelClub,
  normalizarRun,
} from '../../lib/clientes.js'

// Plano del salón: ver cómo está el local y, quien lo administra, ubicar y mover las mesas (eventos) y guardar distribuciones.
export default function Salon() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [datos, setDatos] = useState(null)
  const [mesas, setMesas] = useState([])
  const [elementos, setElementos] = useState([])
  const [medidas, setMedidas] = useState({ ancho_cm: PLANTILLA_OFICINA_14.ancho_cm, alto_cm: PLANTILLA_OFICINA_14.alto_cm })
  const [editar, setEditar] = useState(false)
  const [moverFijos, setMoverFijos] = useState(true)
  const [sels, setSels] = useState([])
  const [selFijo, setSelFijo] = useState(null)
  const [variasAlTocar, setVariasAlTocar] = useState(false)
  const [cuantas, setCuantas] = useState(4)
  const [aviso, setAviso] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [nombreDist, setNombreDist] = useState('')
  const [distElegida, setDistElegida] = useState('')
  const [detalleAbierto, setDetalleAbierto] = useState(false)
  const [resumen, setResumen] = useState(null)
  const [equipo, setEquipo] = useState([])
  const [ahora, setAhora] = useState(() => Date.now())
  const [clubQ, setClubQ] = useState('')
  const [clubResultados, setClubResultados] = useState([])
  const [clubBuscando, setClubBuscando] = useState(false)
  const [preferenciasRapidas, setPreferenciasRapidas] = useState('')
  const [altaClubNombre, setAltaClubNombre] = useState('')
  const [altaClubTel, setAltaClubTel] = useState('')
  const [altaClubRun, setAltaClubRun] = useState('')
  const [altaClubCorreo, setAltaClubCorreo] = useState('')
  const [altaClubWa, setAltaClubWa] = useState(false)
  const [modoPlano, setModoPlano] = useState('operacion')
  const [garzonId, setGarzonId] = useState('')
  const [rankingPorId, setRankingPorId] = useState({})
  const [fichaSocio, setFichaSocio] = useState(null)
  const [trasladoDestino, setTrasladoDestino] = useState('')
  const [unirCuentas, setUnirCuentas] = useState(false)
  const [unirDestino, setUnirDestino] = useState('')
  const [pestanaInspector, setPestanaInspector] = useState('mobiliario')
  const [filtroMobiliario, setFiltroMobiliario] = useState('tradicion')
  const puedeEditar = !!ambito && ['administracion', 'gerencia'].some((r) => ambito.roles.includes(r))
  const puedeOperar = !!ambito && ['caja', 'administracion', 'gerencia'].some((r) => ambito.roles.includes(r))
  const puedeVerInteligencia = !!ambito && ['administracion', 'gerencia', 'finanzas'].some((r) => ambito.roles.includes(r))

  const cargar = useCallback(async (conservar = false) => {
    if (!sucursal) return
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/salon`)
      if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeSalon(r.estado, r.datos) })
      const mesasCargadas = mesasUnicas(r.datos.mesas)
      setDatos({ ...r.datos, mesas: mesasCargadas })
      setResumen(r.datos.resumen || null)
      if (!conservar) {
        setMesas(mesasCargadas)
        setElementos(r.datos.plano ? r.datos.plano.elementos : [])
        if (r.datos.plano) setMedidas({ ancho_cm: r.datos.plano.ancho_cm, alto_cm: r.datos.plano.alto_cm })
      } else {
        // Conserva posiciones en edición; actualiza señales en vivo.
        setMesas((prev) => {
          const viva = new Map(mesasUnicas(r.datos.mesas).map((m) => [m.mesa_id, m]))
          return prev.map((m) => {
            const live = viva.get(m.mesa_id)
            if (!live) return m
            return {
              ...m,
              cuenta_id: live.cuenta_id,
              saldo_clp: live.saldo_clp,
              estado_operativo: live.estado_operativo,
              abierta_en: live.abierta_en,
              minutos_abierta: live.minutos_abierta,
              alerta_permanencia: live.alerta_permanencia,
              alerta_sla: live.alerta_sla,
              comensales: live.comensales,
              atendido_por: live.atendido_por,
              atendido_nombre: live.atendido_nombre,
              fidelizacion: live.fidelizacion,
              tiempos: live.tiempos,
              por_limpiar: live.por_limpiar,
              revpash_clp: live.revpash_clp,
              rotacion_visitas: live.rotacion_visitas,
            }
          })
        })
      }
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
    }
  }, [sucursal])
  useEffect(() => { cargar() }, [cargar])

  // Polling en vivo (cada 10 s) y tick de minutos cada 30 s.
  useEffect(() => {
    if (!sucursal || editar) return undefined
    const poll = setInterval(() => { if (document.visibilityState !== 'hidden') cargar(true) }, 10000)  // pestaña oculta: no sondea
    const tick = setInterval(() => setAhora(Date.now()), 30000)
    return () => { clearInterval(poll); clearInterval(tick) }
  }, [sucursal, editar, cargar])

  useEffect(() => {
    if (!sucursal) return
    api(`/cafeteria/sucursales/${sucursal}/salon/equipo`).then((r) => {
      if (r.estado === 200) setEquipo(r.datos.equipo || [])
    }).catch(() => {})
  }, [sucursal])

  // Recalcula minutos en el cliente entre polls.
  const mesasVivas = useMemo(() => mesas.map((m) => {
    if (!m.abierta_en) return m
    const mins = minutosDesde(m.abierta_en, ahora)
    return mins === null ? m : { ...m, minutos_abierta: mins }
  }), [mesas, ahora])

  const plano = useMemo(() => ({ ancho_cm: medidas.ancho_cm, alto_cm: medidas.alto_cm }), [medidas])
  const lista = cambios(datos ? datos.mesas : [], mesas)
  const planoCambiado = !!datos && (!datos.plano
    || datos.plano.ancho_cm !== medidas.ancho_cm || datos.plano.alto_cm !== medidas.alto_cm || JSON.stringify(datos.plano.elementos) !== JSON.stringify(elementos))
  const sucio = lista.length > 0 || (editar && planoCambiado && !!datos && !!datos.plano)
  const sel = sels.length === 1 ? sels[0] : ''
  const elegida = mesasVivas.find((m) => m.mesa_id === sel)
  const elegidas = mesasVivas.filter((m) => sels.includes(m.mesa_id))
  const union = elegidas.length >= 2 ? cuadroUnion(elegidas) : null
  const cargaGarzon = useMemo(() => resumenCargaGarzon(mesasVivas, garzonId), [mesasVivas, garzonId])
  const destinosLibres = elegida ? mesasLibresDestino(mesasVivas, elegida.mesa_id) : []
  const candidatasUnion = mesasConCuenta(mesasVivas)
  const setSel = (id) => { setSels(id ? [id] : []); setSelFijo(null); setDetalleAbierto(false) }
  const tocar = (id, junta) => {
    setSelFijo(null)
    setDetalleAbierto(false)
    const varias = (junta || variasAlTocar) && editar
    const variasUnion = unirCuentas && !editar
    setSels((a) => ((varias || variasUnion) ? (a.includes(id) ? a.filter((x) => x !== id) : [...a, id]) : [id]))
  }
  const tocarFijo = (i) => { setSels([]); setSelFijo(i); setDetalleAbierto(false); setMoverFijos(true) }

  // Al cambiar de mesa, limpia el buscador Club y carga preferencias actuales.
  useEffect(() => {
    setClubQ('')
    setClubResultados([])
    setPreferenciasRapidas(elegida?.fidelizacion?.preferencias || '')
    setAltaClubNombre('')
    setAltaClubTel('')
    setAltaClubRun('')
    setAltaClubCorreo('')
    setAltaClubWa(false)
    setTrasladoDestino('')
    setFichaSocio(null)
  }, [elegida?.mesa_id]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!sucursal || modoPlano === 'operacion' || !puedeVerInteligencia) {
      setRankingPorId({})
      return undefined
    }
    let cancelado = false
    const hasta = new Date().toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
    const d = new Date()
    d.setDate(d.getDate() - 6)
    const desde = d.toLocaleDateString('sv-SE', { timeZone: 'America/Santiago' })
    api(`/cafeteria/inteligencia/sucursales/${sucursal}/salon?desde=${desde}&hasta=${hasta}`).then((r) => {
      if (cancelado || r.estado !== 200) return
      const mapa = {}
      for (const fila of r.datos.ranking_mesas || []) mapa[fila.mesa_id] = fila
      for (const fila of r.datos.por_mesa || []) mapa[fila.mesa_id] = { ...mapa[fila.mesa_id], ...fila }
      setRankingPorId(mapa)
    }).catch(() => { if (!cancelado) setRankingPorId({}) })
    return () => { cancelado = true }
  }, [sucursal, modoPlano, puedeVerInteligencia])

  useEffect(() => {
    const socioId = elegida?.fidelizacion?.club?.socio_id
    if (!socioId || !puedeOperar) {
      setFichaSocio(null)
      return undefined
    }
    let cancelado = false
    ;(async () => {
      try {
        let r = await api(`/cafeteria/sucursales/${sucursal}/salon/socios/${encodeURIComponent(socioId)}`)
        if (r.estado !== 200) r = await api(`/cafeteria/clientes/${encodeURIComponent(socioId)}`)
        if (!cancelado && r.estado === 200) setFichaSocio(fichaSocioRapida(r.datos))
        else if (!cancelado) setFichaSocio(fichaSocioRapida(elegida.fidelizacion?.club || elegida.fidelizacion))
      } catch {
        if (!cancelado) setFichaSocio(fichaSocioRapida(elegida.fidelizacion?.club || elegida.fidelizacion))
      }
    })()
    return () => { cancelado = true }
  }, [elegida?.fidelizacion?.club?.socio_id, sucursal, puedeOperar]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!sucursal || !puedeOperar || !elegida?.cuenta_id) return undefined
    const q = clubQ.trim()
    if (q.length < 2) {
      setClubResultados([])
      return undefined
    }
    let cancelado = false
    const t = setTimeout(async () => {
      setClubBuscando(true)
      try {
        const r = await api(`/cafeteria/clientes?q=${encodeURIComponent(q)}`)
        if (!cancelado && r.estado === 200) setClubResultados(r.datos.clientes || [])
        else if (!cancelado) setClubResultados([])
      } catch {
        if (!cancelado) setClubResultados([])
      } finally {
        if (!cancelado) setClubBuscando(false)
      }
    }, 280)
    return () => { cancelado = true; clearTimeout(t) }
  }, [clubQ, sucursal, puedeOperar, elegida?.cuenta_id])

  async function operarMesa(intencion, ruta, cuerpo, ok) {
    setOcupado(true)
    try {
      const r = await accion(intencion, ruta, cuerpo)
      if (r.estado === 200) {
        setAviso({ tipo: 'ok', texto: ok })
        await cargar(!editar)
        return true
      }
      setAviso({ tipo: 'error', texto: mensajeSalon(r.estado, r.datos) })
      return false
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
      return false
    } finally {
      setOcupado(false)
    }
  }

  async function avanzarCiclo(mesa) {
    const paso = siguientePasoCiclo(estadoOperativo(mesa))
    if (!paso) return
    if (paso.tipo === 'caja' || paso.tipo === 'abrir_caja') {
      window.location.href = '/caja'
      return
    }
    if (paso.tipo === 'cuenta_pedida') {
      await operarMesa(
        `salon-cuenta-${mesa.mesa_id}`,
        `/cafeteria/sucursales/${sucursal}/salon/mesas/${mesa.mesa_id}/cuenta-pedida`,
        {},
        'Cuenta pedida. Cobra en caja cuando llegue el pago.',
      )
      return
    }
    await operarMesa(
      `salon-ciclo-${mesa.mesa_id}-${paso.estado}`,
      `/cafeteria/sucursales/${sucursal}/salon/mesas/${mesa.mesa_id}/estado`,
      { estado: paso.estado },
      paso.estado === 'libre' ? 'Mesa lista para sentar.' : `Quedó ${etiquetaOperativo(paso.estado).toLowerCase()}.`,
    )
  }

  async function trasladarMesa() {
    if (!elegida?.cuenta_id || !trasladoDestino) return
    const dest = mesasVivas.find((m) => m.mesa_id === trasladoDestino)
    if (!dest) return
    if (!window.confirm(`¿Trasladar la cuenta de «${elegida.nombre}» a «${dest.nombre}»? «${elegida.nombre}» quedará por limpiar.`)) return
    const ok = await operarMesa(
      `salon-traslado-${elegida.mesa_id}-${dest.mesa_id}`,
      `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/trasladar`,
      { mesa_destino_id: dest.mesa_id },
      `La cuenta pasó a «${dest.nombre}».`,
    )
    if (ok) {
      setSels([dest.mesa_id])
      setTrasladoDestino('')
    }
  }

  async function confirmarUnirCuentas() {
    const ids = sels.filter((id) => mesasVivas.find((m) => m.mesa_id === id)?.cuenta_id)
    const destino = unirDestino || (ids.includes(sel) ? sel : ids[0])
    if (ids.length < 2 || !destino) {
      setAviso({ tipo: 'error', texto: 'Elige al menos dos mesas con cuenta y una mesa destino.' })
      return
    }
    const nombres = ids.map((id) => mesasVivas.find((m) => m.mesa_id === id)?.nombre || id).join(', ')
    const nomDest = mesasVivas.find((m) => m.mesa_id === destino)?.nombre || destino
    if (!window.confirm(`¿Unir las cuentas de ${nombres} en «${nomDest}»? Las otras mesas quedarán por limpiar.`)) return
    const ok = await operarMesa(
      `salon-unir-${ids.join('-')}-${destino}`,
      `/cafeteria/sucursales/${sucursal}/salon/mesas/unir-cuentas`,
      { mesa_ids: ids, mesa_destino_id: destino },
      `Las cuentas quedaron en «${nomDest}».`,
    )
    if (ok) {
      setUnirCuentas(false)
      setUnirDestino('')
      setSels([destino])
    }
  }

  function sacarMesaDelPlano(m) {
    if (m.fusion_de && m.fusion_de.length) return
    cambiar(m.mesa_id, { pos_x: null, pos_y: null })
    setSels([])
    setDetalleAbierto(false)
    setAviso({ tipo: 'ok', texto: `«${m.nombre}» pasó a Mesas sin ubicar. Su QR y su historial se conservan.` })
  }

  const enChoque = mesasEnChoque(mesas, elementos)
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const { sinUbicar, guardadas } = partesMesasSalon(mesas)
  const fijo = selFijo !== null ? elementos[selFijo] : null
  const zonas = elementos.filter((e) => esZona(e.tipo))

  const cambiar = (id, parche) => setMesas((ms) => ms.map((m) => (m.mesa_id === id ? { ...m, ...parche } : m)))
  const cambiarFijo = (i, parche) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...parche } : e)))

  /** Quita de inmediato el objeto/zona seleccionado (sin confirm: el basurero ya es explícito). */
  const borrarSeleccionFija = useCallback(() => {
    setSelFijo((i) => {
      if (i === null) return null
      setElementos((es) => {
        const nombre = es[i]?.nombre
        const next = quitarElemento(es, i)
        if (nombre) setAviso({ tipo: 'ok', texto: `Se quitó «${nombre}» del plano. Guarda para que la caja lo vea así.` })
        return next
      })
      setDetalleAbierto(false)
      return null
    })
  }, [])

  // Delete / Backspace quita el objeto o zona seleccionado (no interfiere con inputs).
  useEffect(() => {
    if (!editar) return undefined
    function tecla(e) {
      if (e.key !== 'Delete' && e.key !== 'Backspace') return
      const t = e.target
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
      if (selFijo === null) return
      e.preventDefault()
      borrarSeleccionFija()
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [editar, selFijo, borrarSeleccionFija])

  function agregarZona(plantilla) {
    const ancho = plantilla.ancho
    const alto = plantilla.alto
    const pos = lugarLibreElemento(elementos, plano, ancho, alto, { comoZona: true })
    const nueva = { tipo: plantilla.nombre === 'Área de espera' ? 'zona_espera' : 'zona', nombre: plantilla.nombre, color: plantilla.color, rotacion: 0, ancho, alto, ...pos }
    const idx = elementos.length
    setElementos((es) => [...es, nueva])
    setSelFijo(idx)
    setMoverFijos(true)
    setDetalleAbierto(true)
  }

  function agregarObjeto(tipo, nombrePreferido) {
    const [ancho, alto] = MEDIDA_OBJETO[tipo] || [80, 80]
    const pos = lugarLibreElemento(elementos, plano, ancho, alto)
    const nombre = nombrePreferido || (TIPOS_OBJETO.find(([t]) => t === tipo) || [tipo, tipo])[1]
    const idx = elementos.length
    const color = (tipo === 'meson_l' || tipo === 'meson_barra' || tipo === 'meson') ? 'menta' : 'crema'
    setElementos((es) => [...es, { tipo, nombre, ancho, alto, rotacion: 0, color, ...pos }])
    setSelFijo(idx)
    setMoverFijos(true)
    setDetalleAbierto(true)
  }

  async function agregarDesdeGaleria(item) {
    if (item.clase === 'zona') return agregarZona(item)
    if (item.clase === 'objeto') return agregarObjeto(item.tipo, item.nombre)
    if (item.clase === 'mesa') {
      if (!datos?.plano) {
        setAviso({ tipo: 'error', texto: 'Guarda el plano primero para agregar mesas.' })
        return
      }
      const base = { ancho_cm: item.ancho_cm, alto_cm: item.alto_cm, forma: item.forma, asientos: item.asientos }
      const pos = lugarLibre(puestas, elementos, plano, base.ancho_cm, base.alto_cm)
      const nueva = await llamar('POST', '/mesas', { ...pos, ...base }, null)
      if (!nueva) return
      setDatos((d) => ({ ...d, mesas: [...d.mesas, nueva] }))
      setMesas((ms) => [...ms, nueva])
      setSel(nueva.mesa_id)
      setDetalleAbierto(true)
    }
  }

  async function llamar(metodo, ruta, cuerpo, ok) {
    setOcupado(true)
    setAviso(null)
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/salon${ruta}`, { metodo, cuerpo })
      if (r.estado !== 200) { setAviso({ tipo: 'error', texto: mensajeSalon(r.estado, r.datos) }); return null }
      if (ok) setAviso({ tipo: 'ok', texto: ok })
      return r.datos
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
      return null
    } finally {
      setOcupado(false)
    }
  }

  async function guardar() {
    if (planoCambiado) {
      const p = await llamar('PUT', '/plano', { ancho_cm: medidas.ancho_cm, alto_cm: medidas.alto_cm, elementos })
      if (!p) return
    }
    if (lista.length) {
      const m = await llamar('PUT', '/mesas', { mesas: lista })
      if (!m) return
    }
    setAviso({ tipo: 'ok', texto: 'Plano guardado. La caja ya lo ve así.' })
    await cargar()
  }

  async function agregarMesa() {
    const base = { ancho_cm: 80, alto_cm: 80 }
    const pos = lugarLibre(puestas, elementos, plano, base.ancho_cm, base.alto_cm)
    const nueva = await llamar('POST', '/mesas', { ...pos, ...base, forma: 'cuadrada', asientos: 2 }, null)
    if (!nueva) return
    setDatos((d) => ({ ...d, mesas: conMesa(d.mesas, nueva) }))
    setMesas((ms) => conMesa(ms, nueva))
    setSel(nueva.mesa_id)
    setAviso({ tipo: 'ok', texto: textoAgregado(nueva, 'Arrástrala a su lugar y pulsa «Guardar».') })
  }

  async function agregarVarias() {
    const n = Math.min(Math.max(Number(cuantas) || 1, 1), 20)
    const lugares = lugaresLibres(n, puestas, elementos, plano)
    const r = await llamar('POST', '/mesas/lote', { mesas: lugares.map((p) => ({ ...p, ancho_cm: 80, alto_cm: 80, forma: 'cuadrada', asientos: 2 })) }, null)
    if (!r) return
    setDatos((d) => ({ ...d, mesas: r.creadas.reduce(conMesa, d.mesas) }))
    setMesas((ms) => r.creadas.reduce(conMesa, ms))
    setSels(r.creadas.map((m) => m.mesa_id))
    setAviso({ tipo: 'ok', texto: textoAgregado(r.creadas, 'Arrástralas a su lugar y pulsa «Guardar».') })
  }

  async function juntar() {
    const r = await llamar('POST', '/mesas/fusionar', { mesa_ids: sels }, null)
    if (!r) return
    setAviso({ tipo: 'ok', texto: `Quedó «${r.mesa.nombre}» con ${r.mesa.asientos} asientos. Para deshacerlo, elígela y pulsa «Separar».` })
    setSels([r.mesa.mesa_id])
    await cargar()
  }

  async function eliminarMesas(aEliminar) {
    if (!aEliminar.length) return
    if (sucio) { setAviso({ tipo: 'error', texto: 'Guarda o descarta los cambios del plano antes de eliminar mesas.' }); return }
    if (!window.confirm(textoConfirmarEliminar(aEliminar))) return
    const r = await llamar('POST', '/mesas/eliminar', { mesa_ids: aEliminar.map((m) => m.mesa_id) }, null)
    if (!r) return
    setAviso({ tipo: 'ok', texto: r.eliminadas.length === 1 ? 'Mesa eliminada. Ya no aparece en el salón ni en la caja.' : `${r.eliminadas.length} mesas eliminadas. Ya no aparecen en el salón ni en la caja.` })
    setSel(null)
    setSels([])
    await cargar()
  }

  async function separar() {
    const r = await llamar('POST', `/mesas/${elegida.mesa_id}/separar`, undefined, null)
    if (!r) return
    setAviso({ tipo: 'ok', texto: 'Las mesas volvieron a su lugar.' })
    setSels([])
    await cargar()
  }

  async function guardarDistribucion() {
    const d = await llamar('POST', '/distribuciones', { nombre: nombreDist.trim() }, null)
    if (!d) return
    setAviso({ tipo: 'ok', texto: d.reemplazo ? `Se actualizó «${d.nombre}».` : `Guardé «${d.nombre}»: ${d.mesas} mesas.` })
    setNombreDist('')
    await cargar(true)
  }

  async function aplicarDistribucion() {
    const d = datos.distribuciones.find((x) => x.id === distElegida)
    if (!d || !window.confirm(`Poner el salón como «${d.nombre}»? Las mesas se moverán; las cuentas abiertas no se pierden.`)) return
    const r = await llamar('POST', `/distribuciones/${distElegida}/aplicar`, undefined, null)
    if (!r) return
    setAviso({ tipo: r.omitidas.length ? 'error' : 'ok', texto: r.omitidas.length
      ? `Listo, con avisos: ${r.omitidas.map((o) => `${o.mesa} (${o.motivo})`).join(', ')}.` : `El salón quedó como «${r.nombre}».` })
    setSels([])
    await cargar()
  }

  async function borrarDistribucion() {
    const d = datos.distribuciones.find((x) => x.id === distElegida)
    if (!d || !window.confirm(`Borrar la distribución «${d.nombre}»? Las mesas no cambian.`)) return
    if (await llamar('DELETE', `/distribuciones/${distElegida}`, undefined, 'Distribución borrada.')) { setDistElegida(''); await cargar(true) }
  }

  const usarPlantilla = (plantilla = PLANTILLA_OFICINA_14) => {
    setMedidas({ ancho_cm: plantilla.ancho_cm, alto_cm: plantilla.alto_cm })
    setElementos(plantilla.elementos.map((e) => ({ ...e })))
    setSelFijo(null)
    setSels([])
  }

  /** Ordena zonas, cultura, operación y las mesas reales (conserva id/nombre). */
  const ordenarSalon = (plantilla = PLANTILLA_OFICINA_14) => {
    const r = ordenarSalonFadwa(mesas, plantilla)
    setMedidas(r.medidas)
    setElementos(r.elementos)
    setMesas(r.mesas)
    setSelFijo(null)
    setSels([])
    setAviso({ tipo: 'ok', texto: `Salón ordenado como «${plantilla.nombre}». Revisa y pulsa Guardar.` })
  }

  function descartar() {
    setMesas(datos.mesas)
    setElementos(datos.plano ? datos.plano.elementos : [])
    if (datos.plano) setMedidas({ ancho_cm: datos.plano.ancho_cm, alto_cm: datos.plano.alto_cm })
    setSels([])
    setSelFijo(null)
  }

  const categoriasMobiliario = filtroMobiliario === 'tradicion'
    ? ['tradicion']
    : filtroMobiliario === 'zonas'
      ? ['espacios']
      : ['operacion', 'arquitectura']
  const sinUbicarEliminables = sinUbicar.filter((m) => !m.cuenta_id)

  return (
    <>
      <Barra titulo="Salón" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} />
      <main className="pagina pagina-salon">
        <h1 className="titulo-pantalla">Salón</h1>
        {(errorAmbito) && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {aviso && <div className={`aviso ${aviso.tipo === 'error' ? 'error' : ''}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {datos && !datos.plano && !editar && (
          <section className="panel salon-vacio" data-testid="salon-sin-plano">
            <h2>Este local aún no tiene plano</h2>
            <p>Dibújalo una vez y la caja verá dónde está cada mesa. Puedes partir con el orden real de la Oficina N°14 (Edificio Los Roques, Chillán) según la tradición de Cafetería Fadwa.</p>
            {puedeEditar
              ? <div className="fila">
                <button className="primario" onClick={() => { ordenarSalon(PLANTILLA_OFICINA_14); setEditar(true) }} data-testid="usar-plano-oficina-14">Ordenar plano real Fadwa (Oficina 14)</button>
                <button onClick={() => { setMedidas({ ancho_cm: PLANTILLA_OFICINA_14.ancho_cm, alto_cm: PLANTILLA_OFICINA_14.alto_cm }); setElementos([]); setEditar(true) }}>Empezar en blanco</button>
              </div>
              : <p className="chico">Pídele a administración que lo configure.</p>}
          </section>
        )}
        {datos && (datos.plano || editar) && (
          <div className="salon">
            <section className="panel salon-plano">
              {!editar && resumen && (
                <div className="salon-resumen" data-testid="salon-resumen" aria-label="Resumen del salón">
                  <div>
                    <strong>Ocupación</strong>
                    <div>{resumen.mesas_ocupadas}/{resumen.mesas_activas} mesas</div>
                    <span className="chico">{resumen.ocupacion_pct}% del salón</span>
                  </div>
                  <div>
                    <strong>Permanencia</strong>
                    <div>{resumen.permanencia_promedio_min != null ? `${resumen.permanencia_promedio_min} min` : '—'}</div>
                    <span className="chico">promedio mesas activas</span>
                  </div>
                  <div>
                    <strong>Espera / servicio</strong>
                    <div>{resumen.espera_servicio_promedio_min != null ? `${resumen.espera_servicio_promedio_min} min` : '—'}</div>
                    <span className="chico">sin pedido o en cocina</span>
                  </div>
                  {resumen.mesas_sesion_olvidada > 0 && (
                    <div data-testid="salon-sesiones-olvidadas">
                      <strong>Abiertas hace días</strong>
                      <div>{resumen.mesas_sesion_olvidada}</div>
                      <span className="chico">más de {Math.round(resumen.umbral_sesion_olvidada_min / 60)} h: ciérralas o anúlalas; no entran al promedio</span>
                    </div>
                  )}
                  {resumen.mesas_por_limpiar > 0 && (
                    <div>
                      <strong>Por limpiar</strong>
                      <div>{resumen.mesas_por_limpiar}</div>
                      <span className="chico">listas para voltear</span>
                    </div>
                  )}
                </div>
              )}
              <div className="fila salon-barra">
                <h2 style={{ margin: 0 }}>Plano del salón</h2>
                <span className="esp" />
                {puedeEditar && !editar && <button className="primario" onClick={() => setEditar(true)} data-testid="editar-plano">Editar plano</button>}
                {editar && <>
                  <button onClick={agregarMesa} disabled={ocupado || !datos.plano} title={datos.plano ? '' : 'Guarda el plano primero'} data-testid="agregar-mesa">+ Agregar mesa</button>
                  <button onClick={() => setMesas(numerarMesas(mesas))} disabled={ocupado} title="Nombra las mesas Mesa 1, 2, 3… de arriba abajo y de izquierda a derecha" data-testid="numerar">Numerar en orden</button>
                  <button className="primario" onClick={guardar} disabled={ocupado || !(sucio || planoCambiado)} data-testid="guardar-plano">Guardar</button>
                  <button onClick={() => { descartar(); setEditar(false) }} disabled={ocupado}>{sucio || planoCambiado ? 'Descartar' : 'Salir de edición'}</button>
                </>}
              </div>
              {!editar && (
                <div className="salon-modos" role="group" aria-label="Modo del plano" data-testid="modo-plano">
                  {MODOS_PLANO.map(([id, nombre]) => (
                    <button key={id} type="button" className={modoPlano === id ? 'primario' : ''} onClick={() => setModoPlano(id)}>{nombre}</button>
                  ))}
                </div>
              )}
              {editar && <p className="chico salon-ayuda">Arrastra para mover; con el tirador de esquina redimensionas (cada 10 cm). Lápiz: nombre, color y giro; basurero: quitar (las mesas van a «Mesas sin ubicar» sin perder el QR). Escala: 1 cuadro = 1 m. {enChoque.size > 0 && <strong className="salon-alerta"> Hay {enChoque.size} mesas que se pisan o chocan con el mobiliario (en rojo).</strong>}</p>}
              <div className="plano-envoltorio">
                {editar && elegida && (
                  <AccionesRapidas
                    titulo={elegida.nombre}
                    editando={detalleAbierto}
                    onEditar={() => setDetalleAbierto((v) => !v)}
                    onBorrar={() => sacarMesaDelPlano(elegida)}
                    disabled={ocupado || !!(elegida.fusion_de && elegida.fusion_de.length)}
                    borrarTitulo="Sacar del plano hacia Mesas sin ubicar. El QR y el historial se conservan."
                    borrarLabel={`Sacar ${elegida.nombre} hacia Mesas sin ubicar`}
                  />
                )}
                {editar && fijo && (
                  <AccionesRapidas
                    titulo={fijo.nombre}
                    editando={detalleAbierto}
                    onEditar={() => setDetalleAbierto((v) => !v)}
                    onBorrar={borrarSeleccionFija}
                    disabled={ocupado}
                    borrarTitulo={esZona(fijo.tipo) ? 'Quitar este ambiente del plano' : 'Quitar este objeto del plano'}
                    borrarLabel={`Quitar ${fijo.nombre} del plano`}
                  />
                )}
                <div className="plano-contenedor">
                  <PlanoSalon plano={plano} mesas={editar ? mesas : mesasVivas} elementos={elementos} seleccionadas={sels} seleccionElemento={selFijo}
                    onSeleccionar={tocar} onSeleccionarElemento={editar ? tocarFijo : undefined}
                    editable={editar} editarFijos={editar && moverFijos}
                    modoPlano={editar ? 'operacion' : modoPlano} garzonId={editar ? '' : garzonId} rankingPorId={rankingPorId}
                    onMoverMesa={(id, pos) => cambiar(id, pos)}
                    onMoverElemento={(i, pos) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...pos } : e)))}
                    onRedimensionarMesa={(id, parche) => cambiar(id, parche)}
                    onRedimensionarElemento={(i, parche) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...parche } : e)))} />
                </div>
              </div>
              <ul className="leyenda chico" data-testid="leyenda-salon">
                {modoPlano === 'operacion' || editar ? (
                  <>
                    <li><i className="l-libre" /> Libre</li>
                    <li><i className="l-espera" /> Esperando atención</li>
                    <li><i className="l-prep" /> En preparación</li>
                    <li><i className="l-lista" /> Lista para retiro</li>
                    <li><i className="l-servida" /> Servida</li>
                    <li><i className="l-cuenta" /> Cuenta pedida</li>
                    <li><i className="l-limpiar" /> Por limpiar</li>
                    <li><i className="l-sla" /> Espera de pedido</li>
                    <li><i className="l-sla-cocina" /> Demora en cocina</li>
                    <li><i className="l-ambar" /> +{resumen?.umbrales?.permanencia_ambar_min ?? 45} min</li>
                    <li><i className="l-alerta75" /> +{resumen?.umbrales?.permanencia_alerta_min ?? 75} min</li>
                  </>
                ) : (
                  <>
                    <li><i className="l-calor-1" /> Menos</li>
                    <li><i className="l-calor-3" /> Medio</li>
                    <li><i className="l-calor-5" /> Más</li>
                    <li className="chico">{modoPlano === 'calor_permanencia' ? 'Minutos de permanencia' : modoPlano === 'calor_rotacion' ? 'Visitas o mesas ocupadas' : 'RevPASH o saldo por hora'}</li>
                  </>
                )}
                <li><i className="l-choque" /> Choca</li>
                <li>{puestas.length} mesas · local {medidas.ancho_cm / 100} × {medidas.alto_cm / 100} m</li>
              </ul>
              {zonas.length > 0 && (
                <ul className="leyenda leyenda-ambientes chico" aria-label="Ambientes">
                  {zonas.map((z, i) => {
                    const c = colorAmbiente(z.color || (z.tipo === 'zona_espera' ? 'teal_claro' : 'salvia'))
                    return <li key={`${z.nombre}-${i}`}><i className="l-ambiente" style={{ background: c.fill, borderColor: c.stroke }} /> {z.nombre} · {(z.ancho / 100).toFixed(1)} × {(z.alto / 100).toFixed(1)} m</li>
                  })}
                </ul>
              )}
            </section>

            <aside className="salon-lateral">
              {!editar && (
                <section className="panel salon-garzon" data-testid="filtro-garzon">
                  <h3>Carga por garzón</h3>
                  <label>Quién atiende
                    <select value={garzonId} onChange={(e) => setGarzonId(e.target.value)} data-testid="selector-garzon">
                      <option value="">Todo el salón</option>
                      <option value="_sin_asignar">Sin asignar</option>
                      {equipo.map((p) => (
                        <option key={p.usuario_id} value={p.usuario_id}>{p.nombre}</option>
                      ))}
                    </select>
                  </label>
                  <p className="chico">
                    {cargaGarzon.mesas_abiertas} mesas abiertas · {cargaGarzon.comensales} comensales · {cargaGarzon.alertas} alertas
                  </p>
                  {puedeOperar && (
                    <button type="button" className={unirCuentas ? 'primario' : ''} data-testid="modo-unir-cuentas"
                      onClick={() => { setUnirCuentas((v) => !v); setSels([]); setUnirDestino('') }}>
                      {unirCuentas ? 'Salir de unir cuentas' : 'Unir cuentas'}
                    </button>
                  )}
                  {unirCuentas && <p className="chico">Toca dos o más mesas con cuenta y elige dónde queda el cobro.</p>}
                </section>
              )}
              <section className={`panel${(elegida || elegidas.length > 1 || (editar && fijo && detalleAbierto)) ? ' salon-panel-mesa-compacto' : ''}`} data-testid="panel-mesa">
                <h3>{elegida ? elegida.nombre : elegidas.length > 1 ? `${elegidas.length} mesas elegidas` : 'Mesa'}</h3>
                {!elegida && elegidas.length < 2 && !fijo && <p className="chico">{editar ? 'Toca una mesa, ambiente u objeto del plano. Aparecerán el lápiz y el basurero.' : (unirCuentas ? 'Toca las mesas cuyas cuentas quieres unir.' : 'Toca una mesa para ver su estado.')}</p>}
                {editar && elegidas.length > 1 && (
                  <div className="salon-editor" data-testid="panel-juntar">
                    <p className="chico">{elegidas.map((m) => m.nombre).join(' · ')}</p>
                    <button type="button" className="peligro" onClick={() => eliminarMesas(elegidas)} disabled={ocupado || elegidas.some((m) => m.cuenta_id)} data-testid="eliminar-elegidas">Eliminar estas {elegidas.length} mesas</button>
                    <p>Juntadas ocuparían <strong>{union.ancho} × {union.alto} cm</strong> y sumarían <strong>{Math.min(elegidas.reduce((t, m) => t + m.asientos, 0), 30)} asientos</strong>.</p>
                    {!union.cabe && <p className="salon-alerta">Quedan muy separadas (máximo 4 m): acércalas antes.</p>}
                    {elegidas.some((m) => m.cuenta_id) && <p className="salon-alerta">Hay una cuenta abierta: ciérrala antes de juntar.</p>}
                    {sucio && <p className="chico">Guarda los cambios del plano antes de juntar.</p>}
                    <button className="primario" onClick={juntar} disabled={ocupado || sucio || !union.cabe || elegidas.some((m) => m.cuenta_id)} data-testid="juntar">Juntar en una sola mesa</button>
                    <button onClick={() => setSels([])}>Quitar la selección</button>
                  </div>
                )}
                {!editar && unirCuentas && (
                  <div className="salon-editor" data-testid="panel-unir-cuentas">
                    <p className="chico">{elegidas.length ? elegidas.map((m) => m.nombre).join(' · ') : 'Ninguna mesa elegida aún.'}</p>
                    {elegidas.some((m) => !m.cuenta_id) && <p className="salon-alerta">Solo se unen mesas con cuenta abierta.</p>}
                    <label>Dejar el cobro en
                      <select value={unirDestino} onChange={(e) => setUnirDestino(e.target.value)} data-testid="destino-union">
                        <option value="">Elegir mesa…</option>
                        {elegidas.filter((m) => m.cuenta_id).map((m) => (
                          <option key={m.mesa_id} value={m.mesa_id}>{m.nombre}</option>
                        ))}
                      </select>
                    </label>
                    <button className="primario" onClick={confirmarUnirCuentas}
                      disabled={ocupado || elegidas.filter((m) => m.cuenta_id).length < 2 || !(unirDestino || elegidas.some((m) => m.cuenta_id))}
                      data-testid="confirmar-unir-cuentas">Unir cuentas</button>
                    <button type="button" onClick={() => { setSels([]); setUnirDestino('') }}>Quitar la selección</button>
                    {candidatasUnion.length < 2 && <p className="chico">Hace falta al menos dos mesas con cuenta.</p>}
                  </div>
                )}
                {elegida && !editar && !unirCuentas && (
                  <div className="salon-estado" data-testid="ficha-mesa-viva">
                    <p>
                      <span className={`insignia ${estadoOperativo(elegida) === 'libre' ? 'ok' : 'pendiente'}`}>
                        {etiquetaOperativo(estadoOperativo(elegida))}
                      </span>
                      {' '}· {elegida.comensales != null ? `${elegida.comensales}/` : ''}{elegida.asientos} asientos
                      {elegida.minutos_abierta != null && <> · {textoMinutos(elegida.minutos_abierta)}</>}
                    </p>
                    {elegida.cuenta_id && <p className="chico">Saldo por cobrar {pesos(elegida.saldo_clp)}</p>}
                    {elegida.alerta_sla === 'espera_pedido' && (
                      <p className="salon-alerta chico">Llevan más de {resumen?.umbrales?.espera_sin_pedido_min ?? 10} min sin pedido.</p>
                    )}
                    {elegida.alerta_sla === 'cocina' && (
                      <p className="salon-alerta chico">Hay preparación con más de {resumen?.umbrales?.cocina_min ?? 15} min.</p>
                    )}
                    {elegida.fidelizacion?.tipo === 'club' && (
                      <div className="salon-ficha-club" data-testid="ficha-club">
                        <p className="chico">
                          <span className="insignia ok">Club Fadwa</span>
                          {(fichaSocio?.nombre || elegida.fidelizacion.club?.nombre) ? ` · ${fichaSocio?.nombre || elegida.fidelizacion.club.nombre}` : ''}
                        </p>
                        {(fichaSocio?.nivel || elegida.fidelizacion.club?.nivel) && (
                          <p className="chico">Nivel {nombreNivelClub(fichaSocio?.nivel || elegida.fidelizacion.club.nivel)}</p>
                        )}
                        {(fichaSocio?.saldo_puntos ?? elegida.fidelizacion.club?.saldo_puntos) != null && (
                          <p className="chico">Saldo vigente: {fichaSocio?.saldo_puntos ?? elegida.fidelizacion.club.saldo_puntos} pts</p>
                        )}
                        {(fichaSocio?.puntos_por_vencer_30d ?? elegida.fidelizacion.club?.puntos_por_vencer_30d) != null && (
                          <p className="chico">Por vencer en 30 días: {fichaSocio?.puntos_por_vencer_30d ?? elegida.fidelizacion.club.puntos_por_vencer_30d} pts</p>
                        )}
                        {(fichaSocio?.visitas ?? elegida.fidelizacion.club?.visitas_mes) != null && (
                          <p className="chico">Visitas: {fichaSocio?.visitas ?? elegida.fidelizacion.club.visitas_mes}</p>
                        )}
                        {fichaSocio?.gasto_historico_clp != null && (
                          <p className="chico">Gasto histórico: {pesos(fichaSocio.gasto_historico_clp)}</p>
                        )}
                        {(fichaSocio?.favoritos || []).length > 0 && (
                          <p className="chico">Favoritos: {fichaSocio.favoritos.join(', ')}</p>
                        )}
                        {(fichaSocio?.preferencias || elegida.fidelizacion?.preferencias) && (
                          <p className="chico">Preferencias: {fichaSocio?.preferencias || elegida.fidelizacion.preferencias}</p>
                        )}
                      </div>
                    )}
                    {elegida.fidelizacion?.tipo === 'nuevo' && (
                      <p className="chico"><span className="insignia pendiente">Cliente nuevo</span></p>
                    )}
                    {elegida.fidelizacion?.tipo !== 'club' && elegida.fidelizacion?.preferencias && (
                      <p className="chico">Preferencias: {elegida.fidelizacion.preferencias}</p>
                    )}
                    {elegida.fidelizacion?.telefono_enmascarado && (
                      <p className="chico">Celular {elegida.fidelizacion.telefono_enmascarado}</p>
                    )}
                    {elegida.tiempos && (
                      <ul className="chico salon-tiempos" aria-label="Tiempos por etapa">
                        <li>Apertura: {elegida.tiempos.apertura ? new Date(elegida.tiempos.apertura).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Santiago' }) : '—'}</li>
                        <li>Pedido: {elegida.tiempos.pedido ? 'sí' : (elegida.tiempos.minutos_espera_pedido != null ? `espera ${elegida.tiempos.minutos_espera_pedido} min` : '—')}</li>
                        <li>Cocina: {elegida.tiempos.cocina ? (elegida.tiempos.listo ? 'lista' : `${elegida.tiempos.minutos_en_cocina ?? '…'} min`) : '—'}</li>
                        <li>Entrega: {elegida.tiempos.entrega ? 'sí' : '—'}</li>
                      </ul>
                    )}
                    {puedeOperar && (() => {
                      const paso = siguientePasoCiclo(estadoOperativo(elegida))
                      if (!paso) return null
                      if (paso.tipo === 'abrir_caja') {
                        return <p className="chico">Para sentar, abre la mesa en caja.</p>
                      }
                      if (paso.tipo === 'caja') {
                        return <a className="boton salon-ciclo" href="/caja" data-testid="ciclo-caja">{paso.etiqueta}</a>
                      }
                      return (
                        <button type="button" className="primario salon-ciclo" disabled={ocupado}
                          onClick={() => avanzarCiclo(elegida)} data-testid="ciclo-mesa">
                          {paso.etiqueta}
                        </button>
                      )
                    })()}
                    {puedeOperar && elegida.cuenta_id && (
                      <div className="salon-editor" style={{ marginTop: '.6rem' }}>
                        <label>Trasladar a mesa libre
                          <select value={trasladoDestino} disabled={ocupado || destinosLibres.length === 0}
                            onChange={(e) => setTrasladoDestino(e.target.value)} data-testid="destino-traslado">
                            <option value="">{destinosLibres.length ? 'Elegir mesa…' : 'No hay mesas libres'}</option>
                            {destinosLibres.map((m) => (
                              <option key={m.mesa_id} value={m.mesa_id}>{m.nombre}</option>
                            ))}
                          </select>
                        </label>
                        <button type="button" disabled={ocupado || !trasladoDestino} onClick={trasladarMesa} data-testid="trasladar-mesa">
                          Trasladar mesa
                        </button>
                        <label>Quién atiende
                          <select
                            value={elegida.atendido_por || ''}
                            disabled={ocupado}
                            onChange={(e) => operarMesa(
                              `salon-resp-${elegida.mesa_id}`,
                              `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/responsable`,
                              { usuario_id: e.target.value || null },
                              e.target.value ? 'Responsable asignado.' : 'Responsable quitado.',
                            )}
                            data-testid="asignar-responsable"
                          >
                            <option value="">Sin asignar</option>
                            {equipo.map((p) => (
                              <option key={p.usuario_id} value={p.usuario_id}>{p.nombre}</option>
                            ))}
                          </select>
                        </label>
                        <label>Comensales
                          <input
                            type="number"
                            min={1}
                            max={30}
                            defaultValue={elegida.comensales || ''}
                            disabled={ocupado}
                            onBlur={(e) => {
                              const n = Number(e.target.value)
                              if (!n || n === elegida.comensales) return
                              operarMesa(
                                `salon-com-${elegida.mesa_id}`,
                                `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/comensales`,
                                { comensales: n },
                                'Comensales actualizados.',
                              )
                            }}
                            data-testid="fijar-comensales"
                          />
                        </label>
                        <label>Estado
                          <select
                            value={estadoOperativo(elegida)}
                            disabled={ocupado}
                            onChange={(e) => operarMesa(
                              `salon-est-${elegida.mesa_id}`,
                              e.target.value === 'cuenta_pedida'
                                ? `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/cuenta-pedida`
                                : `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/estado`,
                              e.target.value === 'cuenta_pedida' ? {} : { estado: e.target.value },
                              'Estado actualizado.',
                            )}
                            data-testid="fijar-estado"
                          >
                            {ESTADOS_MANUALES_CUENTA.map((e) => (
                              <option key={e} value={e}>{etiquetaOperativo(e)}</option>
                            ))}
                          </select>
                        </label>
                        <div className="salon-club" data-testid="vincular-club">
                          <p className="chico" style={{ marginBottom: '.35rem' }}>Club Fadwa</p>
                          {elegida.fidelizacion?.tipo === 'club' ? (
                            <button
                              type="button"
                              disabled={ocupado}
                              data-testid="desvincular-club"
                              onClick={() => operarMesa(
                                `salon-cli-${elegida.mesa_id}`,
                                `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/cliente`,
                                { socio_id: null },
                                'Cliente marcado como nuevo.',
                              )}
                            >
                              Quitar del Club (marcar nuevo)
                            </button>
                          ) : (
                            <>
                              <label>Buscar socio
                                <input
                                  type="search"
                                  value={clubQ}
                                  disabled={ocupado}
                                  placeholder="Celular, RUN, nombre o código"
                                  onChange={(e) => setClubQ(e.target.value)}
                                  data-testid="buscar-club"
                                />
                              </label>
                              {clubBuscando && <p className="chico">Buscando…</p>}
                              {clubResultados.length > 0 && (
                                <ul className="salon-club-lista" data-testid="resultados-club">
                                  {clubResultados.map((s) => {
                                    const sid = s.cliente_id || s.club?.socio_id || s.socio_id
                                    return (
                                      <li key={sid}>
                                        <button
                                          type="button"
                                          disabled={ocupado}
                                          onClick={() => {
                                            const vinculo = cuerpoVinculoCliente(s) || (sid ? { socio_id: sid } : null)
                                            if (!vinculo) return
                                            operarMesa(
                                              `salon-cli-${elegida.mesa_id}`,
                                              `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/cliente`,
                                              {
                                                ...vinculo,
                                                preferencias: preferenciasRapidas.trim() || null,
                                              },
                                              `Vinculado: ${s.nombre || 'socio Club'}.`,
                                            )
                                            setClubQ('')
                                            setClubResultados([])
                                          }}
                                        >
                                          {s.nombre || 'Sin nombre'}
                                          {s.club?.nivel ? ` · ${s.club.nivel}` : ''}
                                          {identificadorClienteFila(s) ? ` · ${identificadorClienteFila(s)}` : ''}
                                        </button>
                                      </li>
                                    )
                                  })}
                                </ul>
                              )}
                              <label>O celular del Club
                                <input
                                  type="tel"
                                  inputMode="tel"
                                  disabled={ocupado}
                                  placeholder="+56 9 …"
                                  data-testid="telefono-club"
                                  onKeyDown={(e) => {
                                    if (e.key !== 'Enter') return
                                    const tel = e.currentTarget.value.trim()
                                    if (!tel) return
                                    operarMesa(
                                      `salon-cli-${elegida.mesa_id}`,
                                      `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/cliente`,
                                      {
                                        telefono: tel,
                                        preferencias: preferenciasRapidas.trim() || null,
                                      },
                                      'Socio del Club vinculado por celular.',
                                    )
                                    e.currentTarget.value = ''
                                  }}
                                />
                              </label>
                            </>
                          )}
                          <form
                            className="alta-rapida-club"
                            data-testid="alta-rapida-club"
                            onSubmit={async (e) => {
                              e.preventDefault()
                              const nombre = altaClubNombre.trim()
                              const tel = altaClubTel.trim() ? normalizarTelefonoCl(altaClubTel) : null
                              const runNorm = altaClubRun.trim() ? normalizarRun(altaClubRun) : null
                              if (nombre.length < 2) {
                                setAviso({ tipo: 'error', texto: 'Escribe el nombre para inscribir al Club.' })
                                return
                              }
                              if (!tel && !runNorm) {
                                setAviso({ tipo: 'error', texto: 'Indica celular o RUN (al menos uno).' })
                                return
                              }
                              if (altaClubTel.trim() && !tel) {
                                setAviso({ tipo: 'error', texto: 'El celular debe ser +56 9 y ocho dígitos.' })
                                return
                              }
                              if (altaClubRun.trim() && !runNorm) {
                                setAviso({ tipo: 'error', texto: 'El RUN no es válido (revisa el dígito verificador).' })
                                return
                              }
                              const alta = cuerpoAltaCliente({
                                nombre,
                                telefono: tel,
                                run: runNorm,
                                correo: altaClubCorreo,
                                consentimiento_whatsapp: altaClubWa,
                              })
                              const okAlta = await operarMesa(
                                `salon-alta-${elegida.mesa_id}-${tel || runNorm}`,
                                `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/cliente`,
                                {
                                  ...alta,
                                  run: alta.run,
                                  telefono: alta.telefono,
                                  correo: alta.correo,
                                  consentimiento_whatsapp: alta.consentimiento_whatsapp,
                                  preferencias: preferenciasRapidas.trim() || null,
                                },
                                `${nombre} quedó inscrito en el Club y vinculado a la mesa.`,
                              )
                              if (okAlta) {
                                setAltaClubNombre('')
                                setAltaClubTel('')
                                setAltaClubRun('')
                                setAltaClubCorreo('')
                                setAltaClubWa(false)
                              }
                            }}
                          >
                            <p className="chico" style={{ margin: 0 }}>Alta rápida</p>
                            <label>Nombre
                              <input
                                value={altaClubNombre}
                                disabled={ocupado}
                                autoComplete="name"
                                onChange={(e) => setAltaClubNombre(e.target.value)}
                              />
                            </label>
                            <label>Celular +56 9 <span className="chico">(opcional si hay RUN)</span>
                              <input
                                type="tel"
                                inputMode="tel"
                                value={altaClubTel}
                                disabled={ocupado}
                                placeholder="+56 9 1234 5678"
                                autoComplete="tel"
                                onChange={(e) => setAltaClubTel(e.target.value)}
                              />
                            </label>
                            <label>RUN <span className="chico">(opcional si hay celular)</span>
                              <input
                                value={altaClubRun}
                                disabled={ocupado}
                                placeholder="12.345.678-9"
                                autoComplete="off"
                                onChange={(e) => setAltaClubRun(e.target.value)}
                              />
                            </label>
                            <label>Correo
                              <input
                                type="email"
                                value={altaClubCorreo}
                                disabled={ocupado}
                                autoComplete="email"
                                onChange={(e) => setAltaClubCorreo(e.target.value)}
                              />
                            </label>
                            <label className="fila" style={{ alignItems: 'center', gap: '.5rem' }}>
                              <input
                                type="checkbox"
                                checked={altaClubWa}
                                disabled={ocupado}
                                onChange={(e) => setAltaClubWa(e.target.checked)}
                              />
                              Acepto recibir WhatsApp
                            </label>
                            <button
                              type="submit"
                              className="primario"
                              disabled={
                                ocupado
                                || altaClubNombre.trim().length < 2
                                || (!altaClubTel.trim() && !altaClubRun.trim())
                              }
                            >
                              Inscribir y vincular
                            </button>
                          </form>
                          <label>Preferencias rápidas
                            <input
                              type="text"
                              maxLength={240}
                              value={preferenciasRapidas}
                              disabled={ocupado}
                              placeholder="Ej. leche vegetal"
                              onChange={(e) => setPreferenciasRapidas(e.target.value)}
                              onBlur={() => {
                                const p = preferenciasRapidas.trim()
                                if (!p || p === (elegida.fidelizacion?.preferencias || '')) return
                                const cuerpo = { preferencias: p }
                                if (elegida.fidelizacion?.tipo === 'club') {
                                  const sid = elegida.fidelizacion.club?.socio_id
                                  if (!sid) return
                                  cuerpo.socio_id = sid
                                } else {
                                  cuerpo.socio_id = null
                                }
                                operarMesa(
                                  `salon-pref-${elegida.mesa_id}`,
                                  `/cafeteria/sucursales/${sucursal}/salon/mesas/${elegida.mesa_id}/cliente`,
                                  cuerpo,
                                  'Preferencias guardadas.',
                                )
                              }}
                              data-testid="preferencias-club"
                            />
                          </label>
                        </div>
                      </div>
                    )}
                    {elegida.atendido_nombre && (
                      <p className="chico">Atiende: {elegida.atendido_nombre}</p>
                    )}
                    <a className="boton" href="/caja">Ir a la caja</a>
                  </div>
                )}
                {elegida && editar && detalleAbierto && (
                  <div className="salon-editor" data-testid="detalle-mesa">
                    <label>Nombre<input value={elegida.nombre} maxLength={40} onChange={(e) => cambiar(elegida.mesa_id, { nombre: e.target.value })} /></label>
                    <div className="fila">
                      <label>Forma<select value={elegida.forma} onChange={(e) => cambiar(elegida.mesa_id, { forma: e.target.value })}>{FORMAS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
                      <label>Asientos<input type="number" min={1} max={30} value={elegida.asientos} onChange={(e) => cambiar(elegida.mesa_id, { asientos: Math.min(Math.max(Number(e.target.value) || 1, 1), 30) })} /></label>
                    </div>
                    <div className="fila">
                      <label>Ancho (cm)<input type="number" min={30} max={400} step={10} value={elegida.ancho_cm} onChange={(e) => cambiar(elegida.mesa_id, { ancho_cm: Math.min(Math.max(Number(e.target.value) || 30, 30), 400) })} /></label>
                      <label>Largo (cm)<input type="number" min={30} max={400} step={10} value={elegida.alto_cm} onChange={(e) => cambiar(elegida.mesa_id, { alto_cm: Math.min(Math.max(Number(e.target.value) || 30, 30), 400) })} /></label>
                    </div>
                    <div className="fila" role="group" aria-label="Girar">
                      <button onClick={() => cambiar(elegida.mesa_id, { rotacion: (elegida.rotacion + 345) % 360 })} aria-label="Girar a la izquierda">↺ 15°</button>
                      <button onClick={() => cambiar(elegida.mesa_id, { rotacion: (elegida.rotacion + 15) % 360 })} aria-label="Girar a la derecha">↻ 15°</button>
                      <button onClick={() => cambiar(elegida.mesa_id, { rotacion: (elegida.rotacion + 90) % 360 })}>90°</button>
                      <span className="chico">{elegida.rotacion}°</span>
                    </div>
                    <div className="flechas" role="group" aria-label="Mover 10 centímetros">
                      {[['↑', 0, -10], ['←', -10, 0], ['→', 10, 0], ['↓', 0, 10]].map(([t, dx, dy]) => (
                        <button key={t} aria-label={`Mover ${t}`} onClick={() => cambiar(elegida.mesa_id, { pos_x: Math.max((elegida.pos_x || 0) + dx, 0), pos_y: Math.max((elegida.pos_y || 0) + dy, 0) })}>{t}</button>))}
                    </div>
                    {elegida.fusion_de && elegida.fusion_de.length > 0 && (
                      <button onClick={separar} disabled={ocupado || sucio || !!elegida.cuenta_id} data-testid="separar">Separar las {elegida.fusion_de.length} mesas</button>)}
                    <button type="button" className="peligro" onClick={() => eliminarMesas([elegida])} disabled={ocupado || !!elegida.cuenta_id || (elegida.fusion_de && elegida.fusion_de.length > 0)}
                      title={elegida.cuenta_id ? 'Tiene una cuenta abierta' : 'Eliminar la mesa definitivamente'} data-testid="eliminar-mesa">Eliminar esta mesa</button>
                    <p className="chico">Eliminar es definitivo y solo vale para mesas sin uso. Si ya tuvo cuentas, quítala del plano con el basurero y queda inactiva.</p>
                  </div>
                )}
              </section>

              {editar && fijo && detalleAbierto && (
                <section className="panel salon-editor salon-panel-mesa-compacto" data-testid="panel-fijo">
                  <h3>{esZona(fijo.tipo) ? 'Ambiente' : 'Objeto'}: {fijo.nombre}</h3>
                  <label>Nombre<input value={fijo.nombre} maxLength={60} onChange={(e) => cambiarFijo(selFijo, { nombre: e.target.value })} /></label>
                  <div className="colores-ambiente" role="group" aria-label="Color">
                    {COLORES_AMBIENTE.map((c) => (
                      <button key={c.id} type="button" className={`swatch ${fijo.color === c.id ? 'activo' : ''}`}
                        title={c.nombre} aria-label={c.nombre}
                        style={{ background: c.fill, borderColor: c.stroke }}
                        onClick={() => cambiarFijo(selFijo, { color: c.id })} />
                    ))}
                  </div>
                  <div className="fila">
                    <label>Ancho (cm)<input type="number" min={10} max={2000} step={10} value={fijo.ancho}
                      onChange={(e) => cambiarFijo(selFijo, { ancho: Math.min(Math.max(Number(e.target.value) || 10, 10), 2000) })} /></label>
                    <label>Largo (cm)<input type="number" min={10} max={2000} step={10} value={fijo.alto}
                      onChange={(e) => cambiarFijo(selFijo, { alto: Math.min(Math.max(Number(e.target.value) || 10, 10), 2000) })} /></label>
                  </div>
                  <p className="chico">{(fijo.ancho / 100).toFixed(2)} × {(fijo.alto / 100).toFixed(2)} m</p>
                  <div className="fila" role="group" aria-label="Girar">
                    <button type="button" onClick={() => cambiarFijo(selFijo, { rotacion: ((fijo.rotacion || 0) + 345) % 360 })}>↺ 15°</button>
                    <button type="button" onClick={() => cambiarFijo(selFijo, { rotacion: ((fijo.rotacion || 0) + 15) % 360 })}>↻ 15°</button>
                    <button type="button" onClick={() => cambiarFijo(selFijo, { rotacion: ((fijo.rotacion || 0) + 90) % 360 })}>90°</button>
                    <span className="chico">{fijo.rotacion || 0}°</span>
                  </div>
                  <div className="flechas" role="group" aria-label="Mover 10 centímetros">
                    {[['↑', 0, -10], ['←', -10, 0], ['→', 10, 0], ['↓', 0, 10]].map(([t, dx, dy]) => (
                      <button key={t} type="button" aria-label={`Mover ${t}`}
                        onClick={() => cambiarFijo(selFijo, { x: Math.max((fijo.x || 0) + dx, 0), y: Math.max((fijo.y || 0) + dy, 0) })}>{t}</button>))}
                  </div>
                  <button type="button" className="peligro" data-testid="panel-borrar-fijo"
                    onPointerDown={(e) => e.stopPropagation()}
                    onClick={(e) => { e.preventDefault(); e.stopPropagation(); borrarSeleccionFija() }}>
                    Quitar del plano
                  </button>
                  <p className="chico">También con la tecla Supr o Retroceso.</p>
                </section>
              )}

              {editar ? (
                <section className="panel salon-inspector" data-testid="salon-inspector">
                  <div className="salon-inspector-pestanas" role="tablist" aria-label="Herramientas del salón">
                    <button type="button" role="tab" aria-selected={pestanaInspector === 'mobiliario'}
                      className={pestanaInspector === 'mobiliario' ? 'activo' : ''}
                      data-testid="pestana-mobiliario"
                      onClick={() => setPestanaInspector('mobiliario')}>Mobiliario</button>
                    <button type="button" role="tab" aria-selected={pestanaInspector === 'mesas'}
                      className={pestanaInspector === 'mesas' ? 'activo' : ''}
                      data-testid="pestana-mesas"
                      onClick={() => setPestanaInspector('mesas')}>
                      Mesas
                      {sinUbicar.length > 0 && <span className="salon-badge" aria-label={`${sinUbicar.length} sin ubicar`}>{sinUbicar.length}</span>}
                    </button>
                    <button type="button" role="tab" aria-selected={pestanaInspector === 'local'}
                      className={pestanaInspector === 'local' ? 'activo' : ''}
                      data-testid="pestana-local"
                      onClick={() => setPestanaInspector('local')}>Local</button>
                  </div>

                  <div className="salon-inspector-cuerpo" role="tabpanel">
                    {pestanaInspector === 'mobiliario' && (
                      <div data-testid="panel-agregar">
                        <label className="casilla">
                          <input type="checkbox" checked={moverFijos} onChange={(e) => setMoverFijos(e.target.checked)} />
                          Arrastrar ambientes y objetos
                        </label>
                        <div className="salon-subfiltros" role="group" aria-label="Tipo de mobiliario" data-testid="filtro-mobiliario">
                          <button type="button" className={filtroMobiliario === 'tradicion' ? 'activo' : ''}
                            onClick={() => setFiltroMobiliario('tradicion')}>Tradición</button>
                          <button type="button" className={filtroMobiliario === 'operacion' ? 'activo' : ''}
                            onClick={() => setFiltroMobiliario('operacion')}>Operación</button>
                          <button type="button" className={filtroMobiliario === 'zonas' ? 'activo' : ''}
                            onClick={() => setFiltroMobiliario('zonas')}>Zonas</button>
                        </div>
                        <GaleriaAgregar
                          onElegir={agregarDesdeGaleria}
                          disabled={ocupado}
                          categorias={categoriasMobiliario}
                          ocultarTitulos
                          compacto
                        />
                      </div>
                    )}

                    {pestanaInspector === 'mesas' && (
                      <div data-testid="panel-mesas-inspector">
                        <button type="button" onClick={agregarMesa} disabled={ocupado || !datos.plano}
                          title={datos.plano ? '' : 'Guarda el plano primero'} data-testid="agregar-mesa-panel">+ Agregar mesa</button>
                        <div className="fila">
                          <label>Agregar varias<input type="number" min={1} max={20} value={cuantas} onChange={(e) => setCuantas(e.target.value)} /></label>
                          <button type="button" onClick={agregarVarias} disabled={ocupado || !datos.plano} data-testid="agregar-varias">
                            Agregar {Math.min(Math.max(Number(cuantas) || 1, 1), 20)}
                          </button>
                        </div>
                        <GaleriaAgregar
                          onElegir={agregarDesdeGaleria}
                          disabled={ocupado}
                          categorias={['mesas']}
                          ocultarTitulos
                          compacto
                        />
                        <label className="casilla">
                          <input type="checkbox" checked={variasAlTocar} onChange={(e) => setVariasAlTocar(e.target.checked)} data-testid="elegir-varias" />
                          Elegir varias mesas al tocar (para juntarlas)
                        </label>
                        <div data-testid="mesas-sin-ubicar">
                          <h3>Mesas sin ubicar {sinUbicar.length > 0 ? `(${sinUbicar.length})` : ''}</h3>
                          {sinUbicar.length === 0 && <p className="chico">Todas las mesas activas están en el plano.</p>}
                          {sinUbicar.length > 0 && (
                            <p className="chico">Siguen existiendo con su QR e historial; solo faltan en el plano.</p>
                          )}
                          {sinUbicarEliminables.length > 1 && (
                            <button type="button" className="peligro"
                              onClick={() => eliminarMesas(sinUbicarEliminables)} disabled={ocupado}
                              data-testid="eliminar-todas-sin-ubicar">
                              Eliminar las {sinUbicarEliminables.length} sin ubicar
                            </button>
                          )}
                          {sinUbicar.length > 0 && (
                            <ul className="salon-lista-fuera">
                              {sinUbicar.map((m) => (
                                <li key={m.mesa_id}>
                                  <span>{etiquetaMesa(m)}</span>
                                  <button type="button" onClick={() => {
                                    const p = lugarLibre(puestas, elementos, plano, m.ancho_cm, m.alto_cm)
                                    cambiar(m.mesa_id, { activa: true, pos_x: p.pos_x, pos_y: p.pos_y })
                                    setSel(m.mesa_id)
                                  }}>Poner</button>
                                  <button type="button" className="peligro" onClick={() => eliminarMesas([m])}
                                    disabled={ocupado || !!m.cuenta_id} data-testid={`eliminar-sin-ubicar-${m.mesa_id}`}>Eliminar</button>
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                        {guardadas.length > 0 && (
                          <div data-testid="mesas-guardadas">
                            <h3>Mesas guardadas ({guardadas.length})</h3>
                            <p className="chico">Están fuera del salón. Conservan QR e historial; puedes volver a ponerlas.</p>
                            <ul className="salon-lista-fuera">
                              {guardadas.map((m) => (
                                <li key={m.mesa_id}>
                                  <span>{etiquetaMesa(m)}</span>
                                  <button type="button" onClick={() => {
                                    const p = lugarLibre(puestas, elementos, plano, m.ancho_cm, m.alto_cm)
                                    cambiar(m.mesa_id, { activa: true, pos_x: p.pos_x, pos_y: p.pos_y })
                                    setSel(m.mesa_id)
                                  }}>Poner</button>
                                  <button type="button" className="peligro" onClick={() => eliminarMesas([m])}
                                    disabled={ocupado || !!m.cuenta_id} data-testid={`eliminar-guardada-${m.mesa_id}`}>Eliminar</button>
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    )}

                    {pestanaInspector === 'local' && (
                      <div data-testid="panel-local">
                        <div className="fila">
                          <label>Ancho (m)<input type="number" min={2} max={50} step={0.5} value={medidas.ancho_cm / 100} onChange={(e) => setMedidas({ ...medidas, ancho_cm: Math.round(Math.min(Math.max(Number(e.target.value) || 2, 2), 50) * 100) })} /></label>
                          <label>Largo (m)<input type="number" min={2} max={50} step={0.5} value={medidas.alto_cm / 100} onChange={(e) => setMedidas({ ...medidas, alto_cm: Math.round(Math.min(Math.max(Number(e.target.value) || 2, 2), 50) * 100) })} /></label>
                        </div>
                        <button type="button" className="primario" onClick={() => ordenarSalon(PLANTILLA_OFICINA_14)} data-testid="ordenar-salon-fadwa">Ordenar salón Fadwa</button>
                        <button type="button" onClick={() => usarPlantilla(PLANTILLA_OFICINA_14)} data-testid="cargar-oficina-14">Cargar plano Oficina 14 (solo mobiliario)</button>
                        <button type="button" onClick={() => usarPlantilla(PLANTILLA_EXPANSION)} data-testid="cargar-expansion">Proyección expansión (Of. 13 + 14 / Patio)</button>
                        <p className="chico">«Ordenar salón Fadwa» coloca zonas, tradición, barra y las mesas reales sin perder sus nombres. La expansión proyecta patio con toldos y quitasoles.</p>
                        <div data-testid="distribuciones">
                          <h3>Distribuciones</h3>
                          <p className="chico">Guarda cómo está el salón hoy («Normal», «Evento»…) y vuelve a él con un clic.</p>
                          {datos.distribuciones.length === 0 && <p className="chico">Aún no hay distribuciones guardadas.</p>}
                          {datos.distribuciones.length > 0 && (
                            <div className="fila">
                              <select aria-label="Distribución" value={distElegida} onChange={(e) => setDistElegida(e.target.value)}>
                                <option value="">Elegir…</option>{datos.distribuciones.map((d) => <option key={d.id} value={d.id}>{d.nombre}</option>)}
                              </select>
                              <>
                                <button type="button" className="primario" onClick={aplicarDistribucion} disabled={ocupado || !distElegida || sucio}>Aplicar</button>
                                <button type="button" onClick={borrarDistribucion} disabled={ocupado || !distElegida}>Borrar</button>
                              </>
                            </div>
                          )}
                          <form className="fila" onSubmit={(e) => { e.preventDefault(); guardarDistribucion() }}>
                            <label>Guardar el salón actual como<input value={nombreDist} maxLength={60} placeholder="Ej.: Evento" onChange={(e) => setNombreDist(e.target.value)} /></label>
                            <button type="submit" disabled={ocupado || !nombreDist.trim() || sucio || planoCambiado}>Guardar</button>
                          </form>
                          {(sucio || planoCambiado) && <p className="chico">Guarda los cambios del plano antes de guardar o aplicar una distribución.</p>}
                        </div>
                      </div>
                    )}
                  </div>
                </section>
              ) : (
                <>
                  {sinUbicar.length > 0 && (
                    <section className="panel salon-panel-mesa-compacto" data-testid="mesas-sin-ubicar">
                      <h3>Mesas sin ubicar</h3>
                      <p className="chico">Siguen existiendo con su QR e historial; solo faltan en el plano.</p>
                      <ul className="salon-lista-fuera">
                        {sinUbicar.map((m) => (
                          <li key={m.mesa_id}><span>{etiquetaMesa(m)}</span></li>
                        ))}
                      </ul>
                    </section>
                  )}
                  {guardadas.length > 0 && (
                    <section className="panel salon-panel-mesa-compacto" data-testid="mesas-guardadas">
                      <h3>Mesas guardadas</h3>
                      <p className="chico">Están fuera del salón. Conservan QR e historial.</p>
                      <ul className="salon-lista-fuera">
                        {guardadas.map((m) => (
                          <li key={m.mesa_id}><span>{etiquetaMesa(m)}</span></li>
                        ))}
                      </ul>
                    </section>
                  )}
                  <section className="panel salon-panel-mesa-compacto" data-testid="distribuciones">
                    <h3>Distribuciones</h3>
                    <p className="chico">Guarda cómo está el salón hoy («Normal», «Evento»…) y vuelve a él con un clic.</p>
                    {datos.distribuciones.length === 0 && <p className="chico">Aún no hay distribuciones guardadas.</p>}
                    {datos.distribuciones.length > 0 && (
                      <div className="fila">
                        <select aria-label="Distribución" value={distElegida} onChange={(e) => setDistElegida(e.target.value)}>
                          <option value="">Elegir…</option>{datos.distribuciones.map((d) => <option key={d.id} value={d.id}>{d.nombre}</option>)}
                        </select>
                        {puedeEditar && <>
                          <button className="primario" onClick={aplicarDistribucion} disabled={ocupado || !distElegida || sucio}>Aplicar</button>
                          <button onClick={borrarDistribucion} disabled={ocupado || !distElegida}>Borrar</button></>}
                      </div>
                    )}
                    {puedeEditar && (
                      <form className="fila" onSubmit={(e) => { e.preventDefault(); guardarDistribucion() }}>
                        <label>Guardar el salón actual como<input value={nombreDist} maxLength={60} placeholder="Ej.: Evento" onChange={(e) => setNombreDist(e.target.value)} /></label>
                        <button disabled={ocupado || !nombreDist.trim() || sucio || planoCambiado}>Guardar</button>
                      </form>
                    )}
                    {puedeEditar && (sucio || planoCambiado) && <p className="chico">Guarda los cambios del plano antes de guardar o aplicar una distribución.</p>}
                  </section>
                </>
              )}
            </aside>
          </div>
        )}
      </main>
    </>
  )
}
