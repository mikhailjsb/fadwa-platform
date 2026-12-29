'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, accion, ApiCaida, subirArchivo, urlApi } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import {
  avisoVencimiento, cantidad, claseConfianza, cuerpoLinea, enUbicacion, etiquetaConfianza, etiquetaUnidad,
  factorValido, filtrarExistencias, lineaVacia, lineasDePedido, prellenarConteoDesdeFoto,
  prellenarRecepcionDesdeDocumento, problemasLinea, resumenEntrada, tieneDetalles,
} from '../../lib/bodega.js'
import { fechaChile } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { SHELL_V2 } from '../../lib/shell.js'
import { AYUDA_BODEGA, grupoDePestanaBodega, gruposBodegaVisibles, leerParamsBodega, pestanaEsSimulacion } from '../../lib/navegacion.js'
import { paginar } from '../../lib/paginar.js'
import { Paginacion } from '../../lib/Paginacion.js'
import { BodegaYTraslados, Reportes } from './inventario.js'
import { Temperaturas } from './temperaturas.js'
import { Compras } from './compras.js'
import { Correcciones } from './correcciones.js'
import { Precios } from './precios.js'
import { Pagar } from './pagar.js'
import { ListaSemanal } from './lista.js'
import { Pedir, SolicitudesPorAprobar } from './solicitudes.js'
import { ConfigReposicion, Encargos, PedidosRecibidos, Sugerencia } from './reposicion.js'
import { Descongelacion } from './descongelacion.js'
import { Recetas } from './recetas.js'
import { Insumos } from './insumos.js'
import { Plegable } from './plegable.js'
import { ImportarCsv } from './importar_csv.js'
import { VistaAbastecimiento } from './panel_abastecimiento.js'

const BASE = '/cafeteria/abastecimiento'

function sincronizarUrlBodega(grupo, pestana) {
  if (typeof window === 'undefined') return
  const q = new URLSearchParams()
  if (grupo) q.set('grupo', grupo)
  if (pestana) q.set('pestana', pestana)
  const next = q.toString() ? `?${q}` : ''
  window.history.replaceState(null, '', `/bodega${next}`)
}

// Pantalla de bodega (Incremento 2): existencias por lote, recepción de mercadería,
// conteos, temperaturas y, para administración, lo que espera aprobación.
// El front no calcula stock ni costos: muestra lo que responde el servicio.
export default function Bodega() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [pestana, setPestana] = useState('existencias')
  const [grupo, setGrupo] = useState('stock')
  const [versionReposicion, setVersionReposicion] = useState(0)
  const [existencias, setExistencias] = useState(null) // null: todavía cargando
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  const [sinRed, setSinRed] = useState(false)
  const administra = !!ambito && ambito.roles.includes('administracion')
  const defineRecetas = !!ambito && ambito.roles.includes('gerencia')   // publicar_producto y configurar_estructura son de gerencia
  // Quién puede registrar cada cosa (igual que el servicio): no se muestra una pestaña que terminaría en «tu rol no permite esta acción».
  const puedeRecibir = !!ambito && ['administracion', 'bodega'].some((r) => ambito.roles.includes(r))
  const puedeContar = !!ambito && ['administracion', 'bodega', 'caja'].some((r) => ambito.roles.includes(r))
  const compras = !!ambito && ['administracion', 'gerencia', 'finanzas'].some((r) => ambito.roles.includes(r))
  const pide = !!ambito && ['bodega', 'produccion', 'administracion'].some((r) => ambito.roles.includes(r))
  const configura = !!ambito && ['administracion', 'gerencia'].some((r) => ambito.roles.includes(r))
  const encargaCompras = !!ambito && ambito.roles.includes('compras')
  const supervisa = !!ambito && ambito.roles.includes('supervisor')
  const veCorrecciones = supervisa || compras
  const descongela = !!ambito && ['bodega', 'produccion', 'administracion', 'gerencia'].some((r) => ambito.roles.includes(r))
  const puedeCargaMasiva = !!ambito && ['bodega', 'administracion', 'gerencia', 'compras'].some((r) => ambito.roles.includes(r))
  const [cargaMasivaAbierta, setCargaMasivaAbierta] = useState(false)
  const urlLeida = useRef(false)

  // Query ?grupo= / ?pestana= (favoritos y enlaces); si no hay, rol por defecto.
  useEffect(() => {
    if (urlLeida.current || !ambito) return
    const params = leerParamsBodega(window.location.search)
    if (params.pestana || params.grupo) {
      // ?grupo= sin pestana ya resuelve la primera hoja; si el rol no la ve, el efecto de subPestanas corrige.
      setPestana(params.pestana || '')
      setGrupo(params.grupo || grupoDePestanaBodega(params.pestana))
      urlLeida.current = true
      return
    }
    if (encargaCompras && !administra) {
      setPestana('recibidos')
      setGrupo(grupoDePestanaBodega('recibidos'))
    } else if (supervisa && !administra) {
      setPestana('correcciones')
      setGrupo(grupoDePestanaBodega('correcciones'))
    }
    urlLeida.current = true
  }, [ambito, encargaCompras, administra, supervisa])

  useEffect(() => {
    if (!urlLeida.current) return
    sincronizarUrlBodega(grupo, pestana)
  }, [grupo, pestana])

  const cargar = useCallback(async () => {
    if (!sucursal) return
    try {
      const r = await api(`${BASE}/${sucursal}/existencias`)
      setSinRed(false)
      if (r.estado === 200) setExistencias(r.datos)
      else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch (e) {
      if (e instanceof ApiCaida) setSinRed(true)
    }
  }, [sucursal])

  useEffect(() => { cargar() }, [cargar])
  // Al cambiar de vista se vuelve a leer el inventario: otra persona (o administración) pudo moverlo mientras esta pantalla estaba abierta.
  useEffect(() => { if (urlLeida.current) cargar() }, [pestana, cargar])

  /** Ejecuta una acción, muestra el resultado y recarga. Devuelve los datos si el servicio la aceptó. */
  async function ejecutar(intencion, ruta, cuerpo, exito) {
    let r
    try {
      r = await accion(intencion, ruta, cuerpo)
    } catch {
      setSinRed(true)
      setAviso({ tipo: 'error', texto: 'Sin conexión: no se registró. Reintenta; no se duplicará.' })
      return false
    }
    await cargar()
    if (r.estado === 200) {
      const t = typeof exito === 'function' ? exito(r.datos) : exito
      setAviso(typeof t === 'string' ? { tipo: 'ok', texto: t } : t) // un resultado puede ser una alerta
      return r.datos || true
    }
    setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    return false
  }

  const pestanasPlanas = [
    ...(defineRecetas ? [['insumos', 'Insumos'], ['recetas', 'Recetas y extras']] : []),
    ['existencias', 'Inventario total'], ['registro', 'Bodega y traslados'],
    ...(puedeRecibir ? [['recibir', 'Recibir mercadería']] : []),
    ...(puedeContar ? [['contar', 'Contar']] : []),
    ['temperaturas', 'Temperaturas'],
    ...(descongela ? [['descongelacion', 'Descongelación']] : []),
    ['reportes', 'Reportes'],
    ...(pide || configura || compras || encargaCompras ? [['abastecimiento', 'Abastecimiento']] : []),
    ...(pide || configura ? [['pedir', 'Pedir compra']] : []),
    ...(compras ? [['compras', 'Compras y facturas'], ['pagar', 'Pagar a proveedores']] : []),
    ...(administra ? [['aprobar', 'Por aprobar']] : []),
    ...(compras || encargaCompras ? [['precios', 'Precios']] : []),
    ...(veCorrecciones ? [['correcciones', 'Correcciones']] : []),
    ...(encargaCompras ? [['recibidos', 'Pedidos recibidos']] : []),
  ]
  const grupos = gruposBodegaVisibles(pestanasPlanas)
  const grupoActivo = grupos.find((g) => g.id === grupo) || grupos[0]
  const subPestanas = grupoActivo ? grupoActivo.pestanas : []

  // Un enlace con solo ?grupo= (o una hoja que el rol no ve) entra a la primera hoja del grupo, no a «Qué tengo».
  useEffect(() => {
    if (!urlLeida.current || !grupoActivo || !subPestanas.length) return
    if (!subPestanas.some(([id]) => id === pestana)) setPestana(subPestanas[0][0])
  }, [grupoActivo, subPestanas, pestana])

  function elegirGrupo(id) {
    const g = grupos.find((x) => x.id === id)
    if (!g) return
    setGrupo(id)
    const sigue = g.pestanas.some(([pid]) => pid === pestana)
    if (!sigue && g.pestanas[0]) setPestana(g.pestanas[0][0])
    setAviso({ tipo: '', texto: '' })
  }

  function elegirPestana(id) {
    setPestana(id)
    setGrupo(grupoDePestanaBodega(id))
    setAviso({ tipo: '', texto: '' })
  }

  return (
    <>
      <Barra titulo="Bodega" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir}>
        {puedeCargaMasiva && sucursal && (
          <button
            type="button"
            className="boton"
            data-testid="abrir-carga-masiva-csv"
            onClick={() => setCargaMasivaAbierta(true)}
          >
            Carga de datos
          </button>
        )}
      </Barra>
      <main className="pagina">
        <div className="cabecera-pantalla">
          <h1 className="titulo-pantalla">Bodega y compras</h1>
        </div>
        <ImportarCsv
          abierto={cargaMasivaAbierta}
          onCerrar={() => setCargaMasivaAbierta(false)}
          sucursal={sucursal}
          existencias={existencias || []}
          onImportado={() => { setCargaMasivaAbierta(false); cargar(); setAviso({ tipo: 'ok', texto: 'Carga de datos aplicada.' }) }}
        />
        {errorAmbito && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {sinRed && <div className="aviso error" role="status">Sin conexión con el sistema. Lo que ves puede estar desactualizado.</div>}
        {aviso.texto && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {!SHELL_V2 && <div className="nav-grupos" role="tablist" aria-label="Grupos de bodega">
          {grupos.map((g) => (
            <button key={g.id} type="button" role="tab" aria-selected={grupoActivo && grupoActivo.id === g.id}
              className={grupoActivo && grupoActivo.id === g.id ? 'primario' : ''}
              onClick={() => elegirGrupo(g.id)}>{g.nombre}</button>
          ))}
        </div>}
        {subPestanas.length > 1 && (
          <div className="pestanas pestanas-sub" role="tablist" aria-label="Vistas del grupo">
            {subPestanas.map(([id, nombre, meta]) => (
              <button key={id} type="button" role="tab" aria-selected={pestana === id}
                className={pestana === id ? 'primario' : ''}
                onClick={() => elegirPestana(id)}>
                {nombre}
                {pestanaEsSimulacion(meta) && <span className="etiqueta-simulacion">Simulación</span>}
              </button>
            ))}
          </div>
        )}
        {subPestanas.length === 1 && pestanaEsSimulacion(subPestanas[0][2]) && (
          <p className="chico bloque-simulacion"><span className="etiqueta-simulacion">Simulación</span> Vista orientativa hasta protocolo sanitario aprobado.</p>
        )}
        {AYUDA_BODEGA[pestana] && <p className="chico ayuda-pestana" data-testid="ayuda-pestana">{AYUDA_BODEGA[pestana]}</p>}
        {existencias === null && !errorAmbito && <p className="chico">Cargando…</p>}
        {existencias !== null && pestana === 'existencias' && (
          <div className="bloque">
            <Existencias sucursal={sucursal} existencias={existencias} />
            <Plegable titulo="Lista semanal" ayuda="lo que se prepara esta semana" id="lista-semanal">
              <ListaSemanal sucursal={sucursal} prepara={administra} ejecutar={ejecutar} />
            </Plegable>
          </div>
        )}
        {ambito && sucursal && pestana === 'registro' && <BodegaYTraslados sucursal={sucursal} roles={ambito.roles} ejecutar={ejecutar} />}
        {ambito && sucursal && pestana === 'reportes' && <Reportes sucursal={sucursal} roles={ambito.roles} ejecutar={ejecutar} />}
        {existencias !== null && pestana === 'recibir' && puedeRecibir && <Recibir sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} />}
        {existencias !== null && pestana === 'contar' && puedeContar && <Contar sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} />}
        {pestana === 'temperaturas' && <Temperaturas sucursal={sucursal} ejecutar={ejecutar}
          nombreSucursal={ambito && (ambito.sucursales.find((x) => x.sucursal_id === sucursal) || {}).nombre}
          localidad={ambito && (ambito.sucursales.find((x) => x.sucursal_id === sucursal) || {}).localidad}
          empresa={ambito && ambito.empresa} />}
        {existencias !== null && pestana === 'insumos' && defineRecetas && <Insumos sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} />}
        {existencias !== null && pestana === 'recetas' && defineRecetas && <Recetas sucursal={sucursal} insumos={existencias} />}
        {existencias !== null && pestana === 'descongelacion' && descongela && (
          <Descongelacion sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} />
        )}
        {ambito && sucursal && pestana === 'abastecimiento' && (pide || configura || compras || encargaCompras) && (
          <VistaAbastecimiento
            sucursal={sucursal}
            puedeGestionar={compras || administra}
            onInventarioCambiado={() => { cargar(); setVersionReposicion((v) => v + 1) }}
          />
        )}
        {existencias !== null && pestana === 'pedir' && (pide || configura) && (
          <div className="bloque">
            {pide && <Pedir sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} />}
            <Sugerencia sucursal={sucursal} autoriza={administra} ejecutar={ejecutar} version={versionReposicion}
              alAutorizar={() => setVersionReposicion((v) => v + 1)} />
            {administra && <Encargos sucursal={sucursal} puedeCambiar={administra} ejecutar={ejecutar} version={versionReposicion} />}
            {configura && (
              <Plegable titulo="Mínimos y nivel ideal" ayuda="se configura una vez; después la compra sugerida se arma sola" id="minimos">
                <ConfigReposicion sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} alGuardar={() => setVersionReposicion((v) => v + 1)} />
              </Plegable>
            )}
          </div>
        )}
        {existencias !== null && pestana === 'compras' && compras && <Compras sucursal={sucursal} insumos={existencias} roles={ambito.roles} ejecutar={ejecutar} />}
        {ambito && pestana === 'pagar' && compras && <Pagar sucursal={sucursal} roles={ambito.roles} ejecutar={ejecutar} />}
        {existencias !== null && pestana === 'aprobar' && administra && <PorAprobar sucursal={sucursal} insumos={existencias} ejecutar={ejecutar} />}
        {pestana === 'recibidos' && encargaCompras && <PedidosRecibidos />}
        {ambito && sucursal && pestana === 'precios' && (compras || encargaCompras) && <Precios sucursal={sucursal} roles={ambito.roles} ejecutar={ejecutar} />}
        {ambito && sucursal && pestana === 'correcciones' && veCorrecciones && <Correcciones sucursal={sucursal} roles={ambito.roles} ejecutar={ejecutar} />}
      </main>
    </>
  )
}

function nombreInsumo(insumos, id) {
  const i = insumos.find((x) => x.insumo_id === id)
  return i ? i.nombre : id
}

function Existencias({ sucursal, existencias }) {
  const [elegido, setElegido] = useState('')
  const [lotes, setLotes] = useState([])
  const [busqueda, setBusqueda] = useState('')
  const [filtroUnidad, setFiltroUnidad] = useState('')
  const [pagina, setPagina] = useState(1)

  useEffect(() => {
    if (!elegido || !sucursal) return
    api(`${BASE}/${sucursal}/insumos/${elegido}/lotes`).then((r) => setLotes(r.estado === 200 ? r.datos : [])).catch(() => {})
  }, [elegido, sucursal])

  if (!existencias.length) return <p className="chico">No hay insumos registrados.</p>
  const filtradas = filtrarExistencias(existencias, { texto: busqueda, unidad: filtroUnidad })
  const vista = paginar(filtradas, pagina, 10)
  const visibles = vista.items
  const unidad = (existencias.find((x) => x.insumo_id === elegido) || {}).unidad
  const unidades = [...new Set(existencias.map((x) => x.unidad).filter(Boolean))].sort()
  return (
    <div className="columnas columnas-inv">
      <section className="panel">
        <h2>Todo el inventario</h2>
        <p className="chico">Todos los insumos del local: lo de la bodega más lo de la cocina.</p>
        <div className="fila filtros-carta">
          <label className="filtro-buscar">Buscar insumo
            <input value={busqueda} onChange={(e) => { setBusqueda(e.target.value); setPagina(1) }} placeholder="Nombre…" autoComplete="off"
              data-testid="buscar-insumo" />
          </label>
          <label>Unidad
            <select value={filtroUnidad} onChange={(e) => { setFiltroUnidad(e.target.value); setPagina(1) }} aria-label="Filtrar por unidad" data-testid="filtro-unidad">
              <option value="">Todas</option>
              {unidades.map((u) => <option key={u} value={u}>{etiquetaUnidad(u) || u}</option>)}
            </select>
          </label>
        </div>
        {filtradas.length === 0 && <p className="chico">Ningún insumo coincide con el filtro.</p>}
        {filtradas.length > 0 && (
          <div className="tabla-scroll">
            <table className="tabla">
              <thead><tr><th>Insumo</th><th>Bodega</th><th>Cocina</th><th>Total</th><th>Unidad</th><th>Próximo vencimiento</th></tr></thead>
              <tbody>
                {visibles.map((x) => {
                  const av = avisoVencimiento(x.proximo_vencimiento)
                  return (
                    <tr key={x.insumo_id} className={x.insumo_id === elegido ? 'elegida' : ''} onClick={() => setElegido(x.insumo_id)} style={{ cursor: 'pointer' }}>
                      <td>
                        {x.nombre}
                        {Number(x.saldo) - Number(x.no_apto) <= 0 && <div className="alerta chico">Agotado</div>}
                        {Number(enUbicacion(x, 'operativa').disponible) <= 0 && Number(enUbicacion(x, 'almacen').disponible) > 0 && <div className="alerta chico">Falta en la cocina: traer de la bodega</div>}
                        {Number(x.en_cuarentena) > 0 && <div className="chico">En cuarentena: {cantidad(x.en_cuarentena, x.unidad)}</div>}
                        {Number(x.sin_lote) > 0 && <div className="alerta chico">Usado sin lote registrado: {cantidad(x.sin_lote, x.unidad)}</div>}
                        {Number(x.no_apto) > 0 && <div className="alerta chico">Vencido o bloqueado (no se usa): {cantidad(x.no_apto, x.unidad)}</div>}
                      </td>
                      <td>{cantidad(enUbicacion(x, 'almacen').saldo, x.unidad)}</td>
                      <td>{cantidad(enUbicacion(x, 'operativa').saldo, x.unidad)}</td>
                      <td>{cantidad(x.saldo, x.unidad)}</td>
                      <td>{etiquetaUnidad(x.unidad) || '—'}</td>
                      <td>{x.proximo_vencimiento || '—'} {av && <span className="alerta">({av})</span>}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table></div>
        )}
        <Paginacion info={vista} onCambiar={setPagina} />
      </section>
      <section className="panel">
        <h2>Lotes {elegido && `de ${nombreInsumo(existencias, elegido)}`}</h2>
        {!elegido && <p className="chico">Toca un insumo para ver sus lotes (lo primero en vencer es lo primero en salir).</p>}
        {elegido && lotes.length === 0 && <p className="chico">Sin lotes.</p>}
        {elegido && lotes.length > 0 && (
          <div className="tabla-scroll">
            <table className="tabla">
              <thead><tr><th>Recibido</th><th>Fecha límite</th><th>Estado</th><th>Saldo</th><th>Dónde</th></tr></thead>
              <tbody>
                {lotes.map((l) => (
                  <tr key={l.lote_id}>
                    <td>{l.fecha_recepcion}{l.lote_proveedor && <div className="chico">Lote {l.lote_proveedor}</div>}</td>
                    <td>{l.fecha_limite || '—'}</td>
                    <td className={l.estado === 'disponible' ? '' : 'alerta'}>{l.estado}</td>
                    <td>{cantidad(l.saldo, unidad)}</td>
                    <td>{Object.entries(l.donde || {}).map(([d, q]) => `${d} ${cantidad(q, unidad)}`).join(' · ') || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

function Recibir({ sucursal, insumos, ejecutar }) {
  const [proveedores, setProveedores] = useState([])
  const [ordenes, setOrdenes] = useState([])
  const [proveedor, setProveedor] = useState('')
  const [orden, setOrden] = useState('')
  const [pedidos, setPedidos] = useState([])
  const [pedido, setPedido] = useState('')
  const [guia, setGuia] = useState('')
  const [guardados, setGuardados] = useState({})
  const [lineas, setLineas] = useState([lineaVacia()])
  const [ocupado, setOcupado] = useState(false)
  const [leyendo, setLeyendo] = useState(false)
  const [resumenDoc, setResumenDoc] = useState(null)
  const [avisoEscaneo, setAvisoEscaneo] = useState('')
  const [ultimaRecepcionId, setUltimaRecepcionId] = useState('')
  const borrador = useRef(crypto.randomUUID()) // una recepción = una intención, aunque se reintente
  const inputDoc = useRef(null)

  useEffect(() => {
    if (!sucursal) return
    api(`${BASE}/${sucursal}/proveedores`).then((r) => r.estado === 200 && setProveedores(r.datos)).catch(() => {})
    api(`${BASE}/${sucursal}/ordenes`).then((r) => r.estado === 200 && setOrdenes(r.datos)).catch(() => {})
    api(`${BASE}/${sucursal}/pedidos-por-recibir`).then((r) => r.estado === 200 && setPedidos(r.datos)).catch(() => {})
    api(`/cafeteria/inventario/${sucursal}`).then((r) => r.estado === 200 && setGuardados(Object.fromEntries(r.datos.productos.map((p) => [p.insumo_id, p.guardado])))).catch(() => {})
  }, [sucursal])

  function elegirPedido(id) {
    setPedido(id)
    const p = pedidos.find((x) => x.pedido_id === id)
    if (!p) return
    setOrden('')
    setLineas(lineasDePedido(p))
  }

  function elegirOrden(id) {
    setOrden(id)
    const o = ordenes.find((x) => x.orden_id === id)
    if (!o) return
    setPedido('')
    setProveedor(o.proveedor_id)
    setLineas(o.lineas.filter((l) => Number(l.pendiente) > 0).map((l) => ({ ...lineaVacia(), insumo_id: l.insumo_id, recibida: String(Number(l.pendiente)) })))
  }

  function cambiar(i, campo, valor) {
    setLineas((ls) => ls.map((l, j) => (j === i ? { ...l, [campo]: valor } : l)))
  }

  async function escanearDocumento(archivo) {
    if (!archivo || !sucursal) return
    setLeyendo(true)
    setAvisoEscaneo('')
    try {
      const r = await subirArchivo(`${BASE}/${sucursal}/leer-documento`, archivo)
      if (r.estado !== 200 && r.estado !== 502) {
        setAvisoEscaneo(typeof r.datos?.detail === 'string' ? r.datos.detail : 'No se pudo leer el documento.')
        return
      }
      const prep = prellenarRecepcionDesdeDocumento(r.datos)
      setResumenDoc(prep.resumen)
      if (prep.proveedor_id) setProveedor(prep.proveedor_id)
      if (prep.guia) setGuia(prep.guia)
      setOrden('')
      setPedido('')
      setLineas(prep.lineas)
      if (r.datos?.aviso || !r.datos?.vision_disponible) {
        setAvisoEscaneo(r.datos.aviso || 'Lectura por visión no configurada en este entorno; puedes subir el XML del SII o completar manualmente')
      } else if (r.datos?.error) {
        setAvisoEscaneo(r.datos.error)
      }
    } catch (e) {
      setAvisoEscaneo(e instanceof ApiCaida ? 'Sin conexión con el sistema.' : 'No se pudo leer el documento.')
    } finally {
      setLeyendo(false)
      if (inputDoc.current) inputDoc.current.value = ''
    }
  }

  const problemas = lineas.flatMap((l, i) => problemasLinea(l).map((p) => `Línea ${i + 1}: ${p}`))
  if (!proveedor) problemas.unshift('Elige el proveedor.')
  const recibibles = ordenes.filter((o) => o.estado !== 'borrador')

  async function registrar() {
    setOcupado(true)
    const datos = await ejecutar(`recepcion:${borrador.current}`, `${BASE}/${sucursal}/recepciones`,
      { proveedor_id: proveedor, orden_id: orden || null, pedido_id: pedido || null, guia: guia || null, lineas: lineas.map(cuerpoLinea) },
      'Recepción registrada. Lo conforme quedó en el lugar donde se guardó; lo rechazado no entró.')
    if (datos) {
      if (datos.recepcion_id) setUltimaRecepcionId(datos.recepcion_id)
      borrador.current = crypto.randomUUID()
      setLineas([lineaVacia()]); setOrden(''); setPedido(''); setGuia(''); setResumenDoc(null); setAvisoEscaneo('')
      api(`${BASE}/${sucursal}/pedidos-por-recibir`).then((r) => r.estado === 200 && setPedidos(r.datos)).catch(() => {})
      api(`${BASE}/${sucursal}/ordenes`).then((r) => r.estado === 200 && setOrdenes(r.datos)).catch(() => {})
    }
    setOcupado(false)
  }

  const hayOrigen = recibibles.length > 0 || pedidos.length > 0
  return (
    <section className="panel bloque">
      <h2>Recibir una compra</h2>
      {ultimaRecepcionId && (
        <p className="chico" data-testid="pdf-recepcion">
          <a className="boton" href={urlApi(`${BASE}/${sucursal}/recepciones/${ultimaRecepcionId}/pdf`)} download>
            Imprimir / PDF comprobante
          </a>
          {' '}de la última recepción registrada.
        </p>
      )}
      <div className="escanear-documento" data-testid="escanear-documento">
        <h3>Escanear factura, guía o XML</h3>
        <p className="chico">Toma una foto, sube el PDF o el XML del SII. La plataforma lee el timbre y las líneas, y te deja el formulario listo para validar.</p>
        <div className="escanear-zona">
          <input
            ref={inputDoc}
            type="file"
            accept="image/*,application/pdf,.xml,text/xml,application/xml"
            capture="environment"
            disabled={leyendo}
            data-testid="input-escanear-documento"
            onChange={(e) => escanearDocumento(e.target.files?.[0])}
          />
          <button type="button" className="primario" disabled={leyendo} onClick={() => inputDoc.current?.click()}>
            {leyendo ? 'Leyendo documento con visión…' : 'Tomar foto / Subir PDF o XML'}
          </button>
        </div>
        {leyendo && <p className="chico" role="status">Leyendo documento con visión…</p>}
        {avisoEscaneo && <p className="alerta chico" data-testid="aviso-escanear">{avisoEscaneo}</p>}
        {resumenDoc && (
          <div className="resumen-documento" data-testid="resumen-documento">
            <div className="fila-meta">
              <strong>{resumenDoc.emisor || 'Documento detectado'}</strong>
              {resumenDoc.rut && <span className="chico">{resumenDoc.rut}</span>}
              {resumenDoc.timbre_verificado && <span className="badge-timbre">Timbre SII verificado</span>}
            </div>
            <div className="fila-meta chico">
              {resumenDoc.folio && <span>Folio/guía {resumenDoc.folio}</span>}
              {resumenDoc.fecha && <span>{resumenDoc.fecha}</span>}
              {resumenDoc.total != null && <span>Total ${Number(resumenDoc.total).toLocaleString('es-CL')}</span>}
            </div>
            {resumenDoc.alertas?.length > 0 && (
              <ul className="chico alerta">{resumenDoc.alertas.map((a) => <li key={a}>{a}</li>)}</ul>
            )}
          </div>
        )}
      </div>
      <p className="chico">Ajusta a mano si hace falta. Lo que entra queda en la bodega; la factura se registra aparte y no suma inventario.</p>
      <div className="campos">
        <label>1. ¿Quién lo entregó?
          <select value={proveedor} onChange={(e) => setProveedor(e.target.value)} disabled={!!orden} style={{ minWidth: '16rem' }} data-testid="proveedor-recepcion">
            <option value="">Elegir proveedor…</option>
            {proveedores.map((p) => <option key={p.proveedor_id} value={p.proveedor_id}>{p.razon_social}</option>)}
          </select>
        </label>
        {hayOrigen && (
          <label>¿Responde a una orden o pedido? (rellena las líneas)
            <select value={orden ? `o:${orden}` : pedido ? `p:${pedido}` : ''}
              onChange={(e) => { const v = e.target.value; if (!v) { setOrden(''); setPedido('') } else if (v.startsWith('o:')) elegirOrden(v.slice(2)); else elegirPedido(v.slice(2)) }}>
              <option value="">No, es una compra suelta</option>
              {recibibles.map((o) => <option key={o.orden_id} value={`o:${o.orden_id}`}>Orden · {o.proveedor} · {o.estado}</option>)}
              {pedidos.map((p) => <option key={p.pedido_id} value={`p:${p.pedido_id}`}>Pedido · {fechaChile(p.creado_en)} · {p.lineas.map((l) => nombreInsumo(insumos, l.insumo_id)).join(', ')}</option>)}
            </select>
          </label>
        )}
        <label>N.º de guía de despacho (opcional)<input value={guia} onChange={(e) => setGuia(e.target.value)} data-testid="guia-recepcion" /></label>
      </div>
      <h3 style={{ marginTop: '1rem' }}>2. ¿Qué llegó?</h3>
      {lineas.map((l, i) => {
        const ins = insumos.find((x) => x.insumo_id === l.insumo_id)
        const u = ins ? (etiquetaUnidad(ins.unidad) || 'u') : ''
        const r = ins ? resumenEntrada(l, ins.unidad) : null
        return (
          <fieldset key={i} className="panel" style={{ border: '1px dashed var(--line)' }} data-testid={`linea-recepcion-${i}`}>
            {(l.descripcion_documento || l.confianza) && (
              <div className="fila" style={{ marginBottom: '.4rem', alignItems: 'center' }}>
                {l.descripcion_documento && <p className="texto-documento">En el documento: {l.descripcion_documento}{l.nota_manuscrita ? ` · nota: ${l.nota_manuscrita}` : ''}</p>}
                {l.confianza && (
                  <span className={`badge-confianza ${claseConfianza(l.confianza)}`} data-testid={`confianza-${i}`}>
                    {etiquetaConfianza(l.confianza)}
                  </span>
                )}
              </div>
            )}
            <div className="campos">
              <label>Producto
                <select value={l.insumo_id} onChange={(e) => cambiar(i, 'insumo_id', e.target.value)}>
                  <option value="">Elegir…</option>
                  {(l.candidatos || []).map((c) => (
                    <option key={`c-${c.insumo_id}`} value={c.insumo_id}>{c.nombre} (sugerido)</option>
                  ))}
                  {insumos.filter((x) => !(l.candidatos || []).some((c) => c.insumo_id === x.insumo_id)).map((x) => (
                    <option key={x.insumo_id} value={x.insumo_id}>{x.nombre}</option>
                  ))}
                </select>
              </label>
              <label>Cuántos llegaron (cajas, bolsas, unidades)<input inputMode="decimal" value={l.recibida} onChange={(e) => cambiar(i, 'recibida', e.target.value)} placeholder="Ej. 2" /></label>
              <label>{ins ? `Cuántos ${u} trae cada uno` : 'Cuánto trae cada uno'}<input inputMode="decimal" placeholder={ins ? `Ej. 1000 (vacío si ya lo cuentas en ${u})` : '1'} value={l.factor} onChange={(e) => cambiar(i, 'factor', e.target.value)} /></label>
              <label>Precio de cada uno $ (opcional)<input inputMode="decimal" value={l.costo_unitario_clp} onChange={(e) => cambiar(i, 'costo_unitario_clp', e.target.value)} placeholder="Neto, sin IVA" /></label>
              <label>Fecha de vencimiento (opcional)<input type="date" value={l.vencimiento} onChange={(e) => cambiar(i, 'vencimiento', e.target.value)} /></label>
            </div>
            {r && <p className="chico" role="status" data-testid={`entrada-${i}`}><strong>Entran {r.entra}</strong> a la bodega{r.costoPorUnidad ? ` · ${r.costoPorUnidad}` : ''}{r.apartadas ? ' (sin lo rechazado o apartado)' : ''}.</p>}
            <details open={tieneDetalles(l)}>
              <summary className="chico">Si algo llegó mal o quieres anotar más ({tieneDetalles(l) ? 'tiene datos' : 'rechazos, lote, dónde guardarlo'})</summary>
              <div className="campos">
                <label>De lo que llegó, cuántos se rechazan<input inputMode="decimal" value={l.rechazada} onChange={(e) => cambiar(i, 'rechazada', e.target.value)} /></label>
                <label>Cuántos quedan apartados (cuarentena)<input inputMode="decimal" value={l.cuarentena} onChange={(e) => cambiar(i, 'cuarentena', e.target.value)} /></label>
                <label>Por qué (obligatorio si hay rechazo o cuarentena)<input value={l.motivo} onChange={(e) => cambiar(i, 'motivo', e.target.value)} /></label>
                <label>Dónde se guarda
                  <select value={l.ubicacion_id} onChange={(e) => cambiar(i, 'ubicacion_id', e.target.value)}>
                    <option value="">{l.insumo_id ? `Lo de siempre (${insumos.find((x) => x.insumo_id === l.insumo_id)?.ubicaciones?.find((x) => x.tipo === (guardados[l.insumo_id] === false ? 'operativa' : 'almacen'))?.nombre || 'bodega'})` : 'Lo de siempre'}</option>
                    {(insumos[0]?.ubicaciones || []).map((x) => <option key={x.ubicacion_id} value={x.ubicacion_id}>{x.nombre}</option>)}
                  </select>
                </label>
                <label>N.º de lote del proveedor<input value={l.lote_proveedor} onChange={(e) => cambiar(i, 'lote_proveedor', e.target.value)} /></label>
              </div>
            </details>
            {lineas.length > 1 && <button type="button" className="peligro" onClick={() => setLineas((ls) => ls.filter((_, j) => j !== i))}>Quitar este producto</button>}
          </fieldset>
        )
      })}
      <div className="fila">
        <button type="button" onClick={() => setLineas((ls) => [...ls, lineaVacia()])}>+ Otro producto</button>
        <button className="primario" disabled={ocupado || problemas.length > 0} onClick={registrar}>Guardar recepción</button>
      </div>
      {problemas.length > 0 && <div className="chico"><p>Para guardar falta:</p><ul>{problemas.map((p) => <li key={p}>{p}</li>)}</ul></div>}
    </section>
  )
}

function Contar({ sucursal, insumos, ejecutar }) {
  const [insumo, setInsumo] = useState('')
  const [fisica, setFisica] = useState('')
  const [causa, setCausa] = useState('conteo de cierre')
  const lugares = (insumos[0] && insumos[0].ubicaciones) || []
  const [donde, setDonde] = useState('')
  const [leyendo, setLeyendo] = useState(false)
  const [propuestas, setPropuestas] = useState([])
  const [sinMatch, setSinMatch] = useState([])
  const [avisoEscaneo, setAvisoEscaneo] = useState('')
  const inputConteo = useRef(null)
  useEffect(() => { if (!donde && lugares.length) setDonde((lugares.find((u) => u.tipo === 'almacen' && u.principal) || lugares[0]).ubicacion_id) }, [lugares, donde])
  const elegidoInsumo = insumos.find((x) => x.insumo_id === insumo)
  const intento = useRef(crypto.randomUUID())
  const valido = donde && insumo && fisica !== '' && Number(fisica.replace(',', '.')) >= 0 && causa.trim()

  async function escanearConteo(archivo) {
    if (!archivo || !sucursal) return
    setLeyendo(true)
    setAvisoEscaneo('')
    try {
      const r = await subirArchivo(`/cafeteria/inventario/${sucursal}/leer-conteo`, archivo)
      if (r.estado !== 200 && r.estado !== 502) {
        setAvisoEscaneo(typeof r.datos?.detail === 'string' ? r.datos.detail : 'No se pudo leer la hoja de conteo.')
        return
      }
      const prep = prellenarConteoDesdeFoto(r.datos)
      setPropuestas(prep.listas)
      setSinMatch(prep.sin_coincidencia)
      if (prep.aviso || !prep.vision_disponible) {
        setAvisoEscaneo(prep.aviso || 'Lectura por visión no configurada en este entorno; puedes completar el conteo a mano')
      } else if (r.datos?.error) {
        setAvisoEscaneo(r.datos.error)
      }
      const primera = prep.listas[0]
      if (primera) {
        setInsumo(primera.insumo_id)
        setFisica(primera.cantidad)
      }
    } catch (e) {
      setAvisoEscaneo(e instanceof ApiCaida ? 'Sin conexión con el sistema.' : 'No se pudo leer la hoja de conteo.')
    } finally {
      setLeyendo(false)
      if (inputConteo.current) inputConteo.current.value = ''
    }
  }

  async function registrar() {
    const ok = await ejecutar(`conteo:${intento.current}`, `${BASE}/${sucursal}/conteos`,
      { insumo_id: insumo, ubicacion_id: donde, cantidad_fisica: Number(fisica.replace(',', '.')), causa: causa.trim() },
      (d) => (Number(d.diferencia) === 0 ? 'Conteo registrado: coincide con el sistema.'
        : `Conteo registrado con diferencia de ${Number(d.diferencia)}. Administración revisará el ajuste.`))
    if (ok) {
      intento.current = crypto.randomUUID()
      setFisica('')
      setPropuestas((ps) => ps.filter((p) => p.insumo_id !== insumo))
    }
  }

  async function registrarPropuesta(fila) {
    if (!donde || !fila.insumo_id || fila.cantidad === '') return
    const ok = await ejecutar(`conteo:${fila.insumo_id}:${intento.current}`, `${BASE}/${sucursal}/conteos`,
      { insumo_id: fila.insumo_id, ubicacion_id: donde, cantidad_fisica: Number(String(fila.cantidad).replace(',', '.')), causa: causa.trim() || 'conteo desde foto' },
      (d) => (Number(d.diferencia) === 0 ? `Conteo de ${fila.insumo_nombre || fila.insumo_id}: coincide.`
        : `Conteo de ${fila.insumo_nombre || fila.insumo_id} con diferencia ${Number(d.diferencia)}.`))
    if (ok) {
      intento.current = crypto.randomUUID()
      setPropuestas((ps) => ps.filter((p) => p.insumo_id !== fila.insumo_id))
    }
  }

  return (
    <section className="panel bloque">
      <h2>Contar stock</h2>
      <div className="escanear-documento" data-testid="escanear-conteo">
        <h3>Cargar foto de hoja de conteo</h3>
        <p className="chico">Sube la foto o el PDF de la planilla; se prellenan las cantidades con coincidencia alta o media para que las revises.</p>
        <div className="escanear-zona">
          <input
            ref={inputConteo}
            type="file"
            accept="image/*,application/pdf"
            capture="environment"
            disabled={leyendo}
            data-testid="input-escanear-conteo"
            onChange={(e) => escanearConteo(e.target.files?.[0])}
          />
          <button type="button" className="primario" disabled={leyendo} onClick={() => inputConteo.current?.click()}>
            {leyendo ? 'Leyendo hoja…' : 'Tomar foto / Subir PDF'}
          </button>
        </div>
        {avisoEscaneo && <p className="alerta chico" data-testid="aviso-conteo">{avisoEscaneo}</p>}
        {propuestas.length > 0 && (
          <ul className="lista" data-testid="propuestas-conteo">
            {propuestas.map((p) => (
              <li key={p.insumo_id}>
                <span>
                  {p.insumo_nombre || p.insumo_id}: {p.cantidad}{p.unidad ? ` ${p.unidad}` : ''}
                  <span className={`badge-confianza ${claseConfianza(p.confianza)}`} style={{ marginLeft: '.4rem' }}>{etiquetaConfianza(p.confianza)}</span>
                  {p.descripcion_documento && <div className="texto-documento">En la hoja: {p.descripcion_documento}</div>}
                </span>
                <button type="button" className="primario" disabled={!donde} onClick={() => registrarPropuesta(p)}>Guardar</button>
              </li>
            ))}
          </ul>
        )}
        {sinMatch.length > 0 && (
          <div data-testid="sin-coincidencia-conteo">
            <p className="chico">Sin coincidencia clara (elige a mano):</p>
            <ul className="chico">{sinMatch.map((s) => (
              <li key={s.descripcion_documento}>{s.descripcion_documento}{s.cantidad !== '' ? `: ${s.cantidad}` : ''}</li>
            ))}</ul>
          </div>
        )}
      </div>
      <p className="chico">Cuenta lo que hay a la vista, sin mirar el sistema. Bodega y cocina se cuentan por separado. Si no coincide, queda la diferencia para que administración la revise; nadie más ajusta el inventario.</p>
      <div className="campos">
        <label>1. ¿Dónde estás contando?
          <select value={donde} onChange={(e) => setDonde(e.target.value)}>
            <option value="">Elegir…</option>
            {lugares.map((u) => <option key={u.ubicacion_id} value={u.ubicacion_id}>{u.nombre}</option>)}
          </select>
        </label>
        <label>2. ¿Qué insumo?
          <select value={insumo} onChange={(e) => setInsumo(e.target.value)}>
            <option value="">Elegir…</option>
            {insumos.map((x) => <option key={x.insumo_id} value={x.insumo_id}>{x.nombre} ({etiquetaUnidad(x.unidad) || x.unidad})</option>)}
          </select>
        </label>
        <label>3. ¿Cuánto hay?{elegidoInsumo ? ` (en ${etiquetaUnidad(elegidoInsumo.unidad) || elegidoInsumo.unidad})` : ''}<input inputMode="decimal" value={fisica} onChange={(e) => setFisica(e.target.value)} placeholder="Lo que ves, no lo que dice el sistema" /></label>
        <label>Motivo del conteo<input value={causa} onChange={(e) => setCausa(e.target.value)} /></label>
        <button className="primario" disabled={!valido} onClick={registrar}>Guardar conteo</button>
      </div>
    </section>
  )
}

const NOMBRE_DIFERENCIA = {
  faltante: 'Facturado sin recibir', excedente: 'Recibido sin facturar', precio: 'Precio distinto al pactado',
  sin_orden: 'Fuera de la orden', sin_insumo: 'Ítem sin insumo asociado', rechazo: 'Rechazo en recepción',
}

// Asocia el ítem del proveedor a un insumo. «Trae» convierte su unidad: si factura cajas de 12 y la bodega
// recibe unidades, cada unidad facturada trae 12 (1 si factura en la misma unidad que se recibe).
function Asociar({ insumos, onAsociar }) {
  const [insumo, setInsumo] = useState('')
  const [factor, setFactor] = useState('1')
  const f = factorValido(factor)
  return (
    <div className="fila">
      <select aria-label="Insumo al que corresponde" value={insumo} onChange={(e) => setInsumo(e.target.value)} style={{ maxWidth: 200 }}>
        <option value="">¿Qué insumo es?</option>
        {insumos.map((x) => <option key={x.insumo_id} value={x.insumo_id}>{x.nombre}</option>)}
      </select>
      <label className="chico">Cada unidad facturada trae
        <input aria-label="Unidades de compra por unidad facturada" inputMode="decimal" value={factor} onChange={(e) => setFactor(e.target.value)} style={{ maxWidth: 80 }} />
      </label>
      <button className="primario" disabled={!insumo || f === null} onClick={() => onAsociar(insumo, f)}>Asociar</button>
    </div>
  )
}

function Decision({ etiqueta, opciones, onDecidir }) {
  const [motivo, setMotivo] = useState('')
  return (
    <div className="fila">
      <input aria-label={`Motivo: ${etiqueta}`} placeholder="Motivo" value={motivo} onChange={(e) => setMotivo(e.target.value)} style={{ maxWidth: 260 }} />
      {opciones.map(([valor, nombre, clase]) => (
        <button key={valor} className={clase || ''} disabled={!motivo.trim()} onClick={() => onDecidir(valor, motivo.trim())}>{nombre}</button>
      ))}
    </div>
  )
}

function PorAprobar({ sucursal, insumos, ejecutar }) {
  const [datos, setDatos] = useState({ cuarentena: [], conteos: [], ordenes: [], diferencias: [] })

  const cargar = useCallback(async () => {
    if (!sucursal) return
    const leer = (ruta) => api(ruta).then((r) => (r.estado === 200 ? r.datos : [])).catch(() => [])
    const [cuarentena, conteos, ordenes, diferencias] = await Promise.all([
      leer(`${BASE}/${sucursal}/cuarentena`), leer(`${BASE}/${sucursal}/conteos`), leer(`${BASE}/${sucursal}/ordenes`), leer(`${BASE}/diferencias`),
    ])
    setDatos({ cuarentena, conteos, ordenes: ordenes.filter((o) => o.estado === 'borrador'), diferencias })
  }, [sucursal])

  useEffect(() => { cargar() }, [cargar])

  async function decidir(intencion, ruta, cuerpo, exito) {
    await ejecutar(intencion, ruta, cuerpo, exito)
    await cargar()
  }

  const nada = Object.values(datos).every((x) => x.length === 0)
  return (
    <section className="bloque">
      {nada && <p className="chico">No hay nada esperando aprobación.</p>}
      {datos.cuarentena.length > 0 && (
        <div className="panel bloque">
          <h2>Lotes en cuarentena</h2>
          <ul className="lista">
            {datos.cuarentena.map((l) => (
              <li key={l.lote_id}>
                <span>{nombreInsumo(insumos, l.insumo_id)} · {Number(l.cantidad)} · recibido {l.fecha_recepcion}<div className="chico">{l.motivo}</div></span>
                <Decision etiqueta={l.lote_id} opciones={[['disponible', 'Liberar', 'primario'], ['bloqueado', 'Bloquear', 'peligro']]}
                  onDecidir={(d, m) => decidir(`cuarentena:${l.lote_id}`, `${BASE}/lotes/${l.lote_id}/cuarentena`, { decision: d, motivo: m },
                    d === 'disponible' ? 'Lote liberado: ya suma al inventario.' : 'Lote bloqueado: no se usará.')} />
              </li>
            ))}
          </ul>
        </div>
      )}
      {datos.conteos.length > 0 && (
        <div className="panel bloque">
          <h2>Diferencias de conteo</h2>
          <ul className="lista">
            {datos.conteos.map((c) => (
              <li key={c.conteo_id}>
                <span>{nombreInsumo(insumos, c.insumo_id)} en {(c.ubicacion || '').toLowerCase()}: contado {Number(c.contado)}, sistema {Number(c.sistema)} (diferencia {Number(c.diferencia)})<div className="chico">{c.causa}</div></span>
                <Decision etiqueta={c.conteo_id} opciones={[['aprobado', 'Ajustar', 'primario'], ['rechazado', 'No ajustar']]}
                  onDecidir={(d, m) => decidir(`conteo-resolucion:${c.conteo_id}`, `${BASE}/conteos/${c.conteo_id}/resolucion`, { decision: d, motivo: m },
                    d === 'aprobado' ? 'Ajuste aprobado y registrado en el informe.' : 'Diferencia rechazada; el inventario no cambia.')} />
              </li>
            ))}
          </ul>
        </div>
      )}
      {datos.ordenes.length > 0 && (
        <div className="panel bloque">
          <h2>Órdenes de compra por aprobar</h2>
          <ul className="lista">
            {datos.ordenes.map((o) => (
              <li key={o.orden_id}>
                <span>{o.proveedor}<div className="chico">{o.lineas.map((l) => `${nombreInsumo(insumos, l.insumo_id)} ${Number(l.pedido)}`).join(', ')}</div></span>
                <button className="primario" onClick={() => decidir(`orden:${o.orden_id}`, `${BASE}/ordenes/${o.orden_id}/aprobacion`, {}, 'Orden aprobada.')}>Aprobar</button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <SolicitudesPorAprobar sucursal={sucursal} insumos={insumos} ejecutar={ejecutar} alCambiar={cargar} />
      {datos.diferencias.length > 0 && (
        <div className="panel bloque">
          <h2>Diferencias con proveedores</h2>
          <ul className="lista">
            {datos.diferencias.map((d) => (
              <li key={d.diferencia_id}>
                <span>
                  {NOMBRE_DIFERENCIA[d.tipo] || d.tipo}
                  {d.insumo_id && ` · ${nombreInsumo(insumos, d.insumo_id)}`}
                  {d.descripcion && ` · «${d.descripcion}»`}
                  {d.esperado !== null && ` · esperado ${Number(d.esperado)}`}{d.observado !== null && `, observado ${Number(d.observado)}`}
                  {d.folio && <div className="chico">{d.proveedor} · factura {d.folio}</div>}
                </span>
                {d.tipo === 'sin_insumo'
                  ? <Asociar insumos={insumos} onAsociar={(insumo, factor) => decidir(`asociar:${d.diferencia_id}`, `${BASE}/diferencias/${d.diferencia_id}/asociacion`,
                      { insumo_id: insumo, factor }, (r) => (r.diferencias.length
                        ? { tipo: 'error', texto: `Ítem asociado y recordado para las próximas facturas. Al compararlo con lo recibido quedaron ${r.diferencias.length} diferencia(s).` }
                        : 'Ítem asociado y recordado para las próximas facturas de este proveedor.'))} />
                  : <button onClick={() => decidir(`diferencia:${d.diferencia_id}`, `${BASE}/diferencias/${d.diferencia_id}/aprobacion`, {}, 'Diferencia aprobada.')}>Aprobar</button>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
