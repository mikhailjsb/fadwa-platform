'use client'

import dynamic from 'next/dynamic'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { paginar } from '../../lib/paginar.js'
import { PanelReputacion } from './valoracion.js'
import {
  ETIQUETA_NIVEL, nivelMasAlto, resumenDescubrimiento,
  resumenVigilancia, resumenAprobacion, fuentesPorAprobar, lineasEstadoVigilancia,
  textoParidad, textoTramo, textoHashtag,
  textoDisparadaPor, textoEstadoCorrida, textoEstadoFuente, textoEstadoEmpareje,
  textoTipoPrecio, textoMetodo, claveAltaFuenteWeb, lineasVistaPrevia, textoEjemploPrecio, lineasContacto,
  textoTipoDecision, textoEstadoDecision, textoImpactoDecision, textoCoberturaPanel,
  resumenSiembraPanel, resumenCaptura, evidenciaDecisionLineas,
  resolverSubCompetencia, textoSemaforo, filtrarFilasMatriz, placeholderCapturaProductos,
  textoAplicarSugerencia, textoProyeccionCategoria, textoDistanciaCompetidor,
  textoIndicePrecio, textoImpactoMatriz, textoOsintTipo, textoOsintSev, textoSentimiento,
  textoEstadoAlertaOsint, textoTemporada, textoClasificacionEstrategia,
  textoBrechaSugerida, textoImpactoSugerido, textoVariacion, ETIQUETA_OSINT_TIPO,
  ETIQUETA_OSINT_SEV, FILTROS_ALCANCE_OSINT, queryAlcanceOsint, filtrarAlertasOsint,
  resumenPulsoAudiencia, textoTemaAudiencia, textoAlcanceOsint, textoCobertura,
  chipsCompetidoresSurtido, textoPenetracionSurtido, etiquetaTendenciaIndice,
  textoBadgeStock, claseBadgeStock, textoChipProveedor, textoCantidadCompra,
  textoDesbloqueaProductos, resumenPanelAbastecimiento, textoListaCompraWhatsApp,
  chipsDondeComprar, etiquetaEstadoInsumo, etiquetaEstadoInsumoCorta,
  chipsResumenListaCompra, filtrarItemsListaCompra, textoDesbloqueaCorto,
  textoCoberturaDias, textoSyncAuto, paradasRutaCompra,
  ordenarFilasMatriz, textoTipoFuente, etiquetaUrlFuente, hrefUrlFuente, resumenEficienciaCaptura,
} from '../../lib/competencia.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import {
  BarraDistribucionSemaforo, HistogramaBrechas, PrediccionPrecioMedio, Sparkline,
  RadarGeoespacial, BarrasOsintCompetidor, COLOR,
} from './competencia_graficos.js'

const MapaCompetenciaLeaflet = dynamic(
  () => import('./mapa_competencia.js').then((m) => m.MapaCompetenciaLeaflet),
  { ssr: false, loading: () => <p className="chico">Cargando mapa…</p> },
)

const BASE = '/cafeteria/mercado'
const SUBS = [
  { id: 'resumen', label: 'Resumen y predicción' },
  { id: 'matriz', label: 'Matriz de precios' },
  { id: 'mapa', label: 'Mapa por radio' },
  { id: 'osint', label: 'Alertas OSINT' },
  { id: 'reputacion', label: 'Reputación' },
  { id: 'fuentes', label: 'Fuentes y captura' },
]
// Resumen partido en hojas (antes todo apilado ≈ 1.146 px a 1440×900).
const HOJAS_RESUMEN = [['panorama', 'Panorama'], ['graficos', 'Gráficos'], ['abastecimiento', 'Abastecimiento'], ['mas', 'Alertas y lanzamientos']]
// Fuentes y captura en hojas (antes ocho bloques apilados: 1.474 px de alto).
const HOJAS_FUENTES = [['estado', 'Vigilancia y estado'], ['captura', 'Captura y descubrimiento'], ['emparejar', 'Emparejar'], ['historial', 'Historial y actividad'], ['decisiones', 'Decisiones']]
const RADIOS_M = [300, 600, 1000, 2000]
const TAMANOS_PAGINA = [15, 30, 50]
const ESTADOS_JOB_FIN = new Set(['ok', 'parcial', 'fallida'])

function esperarMs(ms) {
  return new Promise((resolve) => { setTimeout(resolve, ms) })
}

async function esperarJobMercado(jobId, { maxIntentos = 150 } = {}) {
  for (let i = 0; i < maxIntentos; i += 1) {
    await esperarMs(800)
    const r = await api(`${BASE}/jobs/${encodeURIComponent(jobId)}`).catch(() => null)
    if (!r) return { error: 'No hay conexión con el sistema.' }
    if (r.estado !== 200) return { error: mensajeError(r.estado, r.datos) }
    if (ESTADOS_JOB_FIN.has(r.datos?.estado)) return r.datos
  }
  return { error: 'La revisión sigue en curso. Recarga en unos minutos.' }
}

function serieDesdePrediccion(prediccion) {
  const s = prediccion?.serie_ingresos
  if (!s || !Array.isArray(s.serie) || s.serie.length < 2) return null
  return {
    serie: s.serie,
    hoyClp: s.hoy_clp ?? null,
    proyeccionClp: s.proyeccion_clp ?? null,
    variacionPct: s.variacion_pct ?? null,
  }
}

function proyeccionSinUnidades(filas = []) {
  if (!filas.length) return true
  return filas.every((p) => p.unidades_proyectadas == null)
}

function PaginacionCi({ info, onCambiar, porPagina, onPorPagina, testId }) {
  if (!info || info.total === 0) return null
  return (
    <nav className="ci-paginacion" aria-label="Paginación" data-testid={testId || 'paginacion-ci'}>
      {onPorPagina && (
        <label className="chico">
          Por página
          <select value={porPagina} onChange={(e) => onPorPagina(Number(e.target.value))}>
            {TAMANOS_PAGINA.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
      )}
      <span className="ci-paginacion-ctrl">
        <button type="button" disabled={info.pagina <= 1} onClick={() => onCambiar(info.pagina - 1)}>← Anterior</button>
        <span className="chico">Página {info.pagina} de {info.paginas}</span>
        <button type="button" disabled={info.pagina >= info.paginas} onClick={() => onCambiar(info.pagina + 1)}>Siguiente →</button>
      </span>
    </nav>
  )
}

function BadgeSemaforo({ valor }) {
  const clase = valor === 'rojo' || valor === 'amarillo' || valor === 'verde' ? valor : ''
  return <span className={`ci-badge ${clase}`}>{textoSemaforo(valor)}</span>
}

/** % del competidor vs Fadwa: + = competidor más caro (ventaja Fadwa). */
function pctCompetidorVsFadwa(precioFadwa, precioComp) {
  if (precioFadwa == null || precioComp == null || Number(precioFadwa) <= 0) return null
  return Math.round(((Number(precioComp) - Number(precioFadwa)) * 1000) / Number(precioFadwa)) / 10
}

/** Semáforo de posicionamiento en la celda Fadwa (única palanca controlable). */
function claseSemaforoFadwa(semaforo) {
  if (semaforo === 'verde') return 'ci-mtx-fadwa-ok'
  if (semaforo === 'amarillo') return 'ci-mtx-fadwa-opp'
  if (semaforo === 'rojo') return 'ci-mtx-fadwa-alerta'
  return 'ci-mtx-fadwa-nd'
}

function textoPctHeatmap(pct) {
  if (pct == null) return ''
  const n = Number(pct)
  const s = Math.abs(n).toLocaleString('es-CL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${s}%`.replace('−−', '−')
}

/** Serie sintética de predicción a partir de mediana de mercado + índice. */
function seriePrediccionDesdeKpis(kpis, filas = []) {
  const medianas = (filas || []).map((f) => f.mediana_mercado_clp).filter((x) => x != null)
  const hoy = medianas.length
    ? Math.round(medianas.reduce((a, b) => a + b, 0) / medianas.length)
    : null
  if (hoy == null) return { serie: [], hoyClp: null, proyeccionClp: null, variacionPct: null }
  const idx = Number(kpis?.indice_precio_fadwa)
  const drift = Number.isFinite(idx) ? Math.max(-0.02, Math.min(0.06, (100 - idx) / 1000 + 0.02)) : 0.03
  const etiquetas = ['Jun', 'Ago', 'Oct', 'Dic', 'Feb', 'Abr', 'Jun']
  const base = hoy / (1 + drift * 3)
  const serie = etiquetas.map((etiqueta, i) => {
    const t = i / (etiquetas.length - 1)
    const valor = Math.round(base * (1 + drift * t * 3.2))
    return {
      etiqueta,
      valor,
      baja: Math.round(valor * 0.97),
      alta: Math.round(valor * 1.035),
    }
  })
  const proyeccionClp = serie[serie.length - 1].valor
  const variacionPct = Math.round(((proyeccionClp - hoy) * 1000) / hoy) / 10
  return { serie, hoyClp: hoy, proyeccionClp, variacionPct }
}

function sparkDesdeValor(seed = 1, n = 7, up = true) {
  const out = []
  let v = 10 + (Math.abs(Number(seed)) % 7)
  for (let i = 0; i < n; i += 1) {
    v += up ? (0.4 + (i % 3) * 0.35) : -(0.3 + (i % 2) * 0.25)
    out.push(Math.round(v * 10) / 10)
  }
  return out
}

function BadgeStock({ stock, onClick }) {
  const texto = textoBadgeStock(stock)
  if (!texto) return null
  const clase = claseBadgeStock(stock)
  if (onClick && stock?.tiene_alerta) {
    return (
      <button
        type="button"
        className={`ci-badge ${clase} ci-badge-stock`}
        data-testid="badge-stock"
        onClick={onClick}
        title="Ver qué comprar y mejor proveedor"
      >
        {texto}
      </button>
    )
  }
  return <span className={`ci-badge ${clase} ci-badge-stock`} data-testid="badge-stock">{texto}</span>
}

function BarraPreciosProveedor({ barra }) {
  if (!barra || !barra.length) return null
  return (
    <div className="ci-barra-proveedores" data-testid="barra-precios-proveedor">
      {barra.map((b) => (
        <div key={b.proveedor_id || b.proveedor} className="ci-barra-prov-fila">
          <span className="chico ci-barra-prov-nombre">{b.proveedor}</span>
          <div className="ci-barra-prov-track" role="presentation">
            <div
              className={`ci-barra-prov-fill${b.es_mejor ? ' mejor' : ''}`}
              style={{ width: `${Math.max(8, Math.min(100, Number(b.pct_barra) || 0))}%` }}
            />
          </div>
          <span className="chico">{pesos(Math.round(Number(b.precio_unitario_clp) || 0))}</span>
        </div>
      ))}
    </div>
  )
}

function BadgeEstadoInsumo({ item, corto = false }) {
  const estado = item?.estado_stock
  const texto = corto
    ? etiquetaEstadoInsumoCorta(estado)
    : (item?.etiqueta_estado || etiquetaEstadoInsumo(estado))
  const clase = claseBadgeStock({ estado })
  return (
    <span
      className={`ci-badge ${clase} ci-badge-stock${corto ? ' ci-badge-corta' : ''}`}
      data-testid="badge-estado-insumo"
      title={item?.etiqueta_estado || etiquetaEstadoInsumo(estado)}
    >
      {texto}
    </span>
  )
}

function ChipsDondeComprar({ item, osm, ocupado, onBuscarOsm }) {
  const donde = item.donde_comprar
  const chips = chipsDondeComprar({
    ...(donde || {}),
    tiendas_chillan_osm: osm?.[item.insumo_id] || donde?.tiendas_chillan_osm || [],
  }).filter((c) => c.clase === 'ci-chip-busqueda' || c.clase === 'ci-chip-osm' || !c.clase?.includes('mejor'))
  const comerciales = chips.filter((c) => c.clase === 'ci-chip-busqueda')
  // Tope duro: nunca volcar 24 pills OSM; máx. 4 resultados cercanos.
  const osmChips = chips.filter((c) => c.clase === 'ci-chip-osm').slice(0, 4)
  const paradaChip = item.parada?.nombre
    ? [{ id: 'parada-curada', label: item.parada.nombre, clase: 'ci-chip-mejor', href: null }]
    : []
  return (
    <div className="ci-donde-comprar" data-testid={`donde-comprar-${item.insumo_id}`}>
      <p className="chico ci-donde-titulo">Dónde comprar en Chillán</p>
      <div className="ci-chips-competidores">
        {[...paradaChip, ...(comerciales.length ? comerciales : chips.filter((c) => c.clase !== 'ci-chip-osm'))].map((c) => (
          c.href ? (
            <a
              key={c.id}
              className={`ci-chip-competidor ${c.clase || ''}`}
              href={c.href}
              target="_blank"
              rel="noopener noreferrer"
            >
              {c.label}
            </a>
          ) : (
            <span key={c.id} className={`ci-chip-competidor ${c.clase || ''}`}>{c.label}</span>
          )
        ))}
      </div>
      {osmChips.length > 0 && (
        <div className="ci-chips-competidores ci-osm-resultados" data-testid={`osm-resultados-${item.insumo_id}`}>
          {osmChips.map((c) => (
            c.href ? (
              <a key={c.id} className={`ci-chip-competidor ${c.clase}`} href={c.href} target="_blank" rel="noopener noreferrer">
                {c.label}
              </a>
            ) : (
              <span key={c.id} className={`ci-chip-competidor ${c.clase}`}>{c.label}</span>
            )
          ))}
        </div>
      )}
      <button
        type="button"
        className="ci-btn-teal"
        disabled={ocupado}
        data-testid={`buscar-osm-${item.insumo_id}`}
        onClick={() => onBuscarOsm(item)}
      >
        Buscar en Chillán (OSM)
      </button>
      {donde?.osm_error && <p className="chico ci-hint">{donde.osm_error}</p>}
    </div>
  )
}

function FormRegistrarProveedor({ item, ocupado, onRegistrar }) {
  const [rut, setRut] = useState('')
  const [razon, setRazon] = useState('')
  return (
    <form
      className="ci-alta-proveedor"
      data-testid={`alta-proveedor-${item.insumo_id}`}
      onSubmit={(ev) => {
        ev.preventDefault()
        onRegistrar(item, { rut: rut.trim(), razon_social: razon.trim() })
      }}
    >
      <p className="chico"><strong>Registrar proveedor</strong></p>
      <div className="ci-alta-prov-campos">
        <label>
          RUT
          <input value={rut} onChange={(e) => setRut(e.target.value)} placeholder="12.345.678-9" required disabled={ocupado} />
        </label>
        <label>
          Razón social
          <input value={razon} onChange={(e) => setRazon(e.target.value)} placeholder="Distribuidora…" required disabled={ocupado} />
        </label>
        <button type="submit" className="primario" disabled={ocupado || !rut.trim() || !razon.trim()}>
          Guardar y cotizar
        </button>
      </div>
    </form>
  )
}

function DetalleInsumoCompra({
  item, puedeGestionar, ocupado, onPrepararOrden, onBuscarOsm, osmPorInsumo,
  onRegistrarProveedor, onConteoRapido, mostrarAlta, setMostrarAlta,
}) {
  const [stockDraft, setStockDraft] = useState('')
  if (!item) {
    return (
      <div className="ci-compra-detalle vacio" data-testid="detalle-compra-vacio">
        <p className="chico">Selecciona un insumo de la lista.</p>
      </div>
    )
  }
  const sinProv = !item.mejor_proveedor
  const parada = item.parada
  return (
    <aside className="ci-compra-detalle" data-testid={`detalle-compra-${item.insumo_id}`}>
      <div className="ci-compra-cab">
        <strong>{item.nombre}</strong>
        <BadgeEstadoInsumo item={item} corto />
      </div>
      <p className="chico">
        Pedir <b>{textoCantidadCompra(item)}</b>
        {item.dias_cobertura != null && <> · cobertura {textoCoberturaDias(item)}</>}
        {item.ventas_14d != null && <> · ventas 14d {item.ventas_14d}</>}
        {item.stock_actual != null && (
          <> · stock {Number(item.stock_actual).toLocaleString('es-CL', { maximumFractionDigits: 2 })} {item.unidad || ''}</>
        )}
      </p>
      {item.origen_calculo && (
        <p className="chico ci-hint">
          Origen: {item.origen_calculo === 'ventas_reales_14d' ? 'ventas reales 14d × receta' : 'mínimo base'}
          {item.etiqueta_rubro ? ` · ${item.etiqueta_rubro}` : ''}
        </p>
      )}
      <p className="chico">{textoDesbloqueaProductos(item.desbloquea)}</p>
      {parada && (
        <p className="chico" data-testid={`parada-recomendada-${item.insumo_id}`}>
          Parada: <b>{parada.nombre}</b>
          {parada.distancia_m != null ? ` · ${(parada.distancia_m / 1000).toLocaleString('es-CL', { maximumFractionDigits: 1 })} km` : ''}
        </p>
      )}
      {item.estado_stock === 'sin_conteo' && (
        <div className="ci-conteo-rapido" data-testid={`conteo-rapido-${item.insumo_id}`}>
          <p className="chico ci-hint">Sin conteo inicial: ingresa el stock real sin salir de esta pantalla.</p>
          {puedeGestionar && onConteoRapido && (
            <div className="ci-conteo-rapido-fila">
              <input
                type="number"
                min="0"
                step="any"
                placeholder="Cantidad"
                value={stockDraft}
                onChange={(e) => setStockDraft(e.target.value)}
                disabled={ocupado}
                aria-label="Cantidad en stock"
              />
              <button
                type="button"
                className="primario"
                disabled={ocupado || stockDraft === ''}
                data-testid={`btn-conteo-rapido-${item.insumo_id}`}
                onClick={() => onConteoRapido(item, Number(stockDraft))}
              >
                Ingresar stock
              </button>
            </div>
          )}
        </div>
      )}

      {!sinProv && (
        <>
          <div className="ci-chips-competidores" data-testid={`chips-proveedor-${item.insumo_id}`}>
            {(item.comparativa || []).map((c) => (
              <span
                key={c.proveedor_id || c.proveedor}
                className={`ci-chip-competidor${c.es_mejor ? ' ci-chip-mejor' : ''}`}
              >
                {textoChipProveedor(c)}
              </span>
            ))}
          </div>
          <BarraPreciosProveedor barra={item.barra_precios} />
          {item.ahorro_vs_segundo_clp != null && item.ahorro_vs_segundo_clp > 0 && (
            <p className="chico">Ahorro vs 2.º proveedor: {pesos(Math.round(item.ahorro_vs_segundo_clp))} / u</p>
          )}
          {item.costo_reposicion_estimado_clp != null && (
            <p className="chico">Costo estimado al mejor precio: {pesos(item.costo_reposicion_estimado_clp)}</p>
          )}
          {puedeGestionar && item.puede_preparar_orden && (
            <button
              type="button"
              className="primario"
              disabled={ocupado}
              data-testid={`preparar-oc-${item.insumo_id}`}
              onClick={() => onPrepararOrden(item)}
            >
              Preparar orden
            </button>
          )}
        </>
      )}

      {sinProv && (
        <>
          <span className="ci-badge amarillo" data-testid={`sin-proveedor-${item.insumo_id}`}>
            Sin proveedor registrado
          </span>
          <ChipsDondeComprar
            item={item}
            osm={osmPorInsumo}
            ocupado={ocupado}
            onBuscarOsm={onBuscarOsm}
          />
          {puedeGestionar && (
            mostrarAlta === item.insumo_id ? (
              <FormRegistrarProveedor
                item={item}
                ocupado={ocupado}
                onRegistrar={(it, datos) => {
                  onRegistrarProveedor(it, datos)
                  setMostrarAlta(null)
                }}
              />
            ) : (
              <button
                type="button"
                className="ci-btn-teal"
                disabled={ocupado}
                data-testid={`registrar-proveedor-${item.insumo_id}`}
                onClick={() => setMostrarAlta(item.insumo_id)}
              >
                Registrar proveedor
              </button>
            )
          )}
        </>
      )}
    </aside>
  )
}

function ChecklistParada({
  parada, comprados, precios, puedeGestionar, ocupado,
  onToggle, onPrecio, onIngresarComprados,
}) {
  if (!parada) {
    return (
      <div className="ci-compra-detalle vacio" data-testid="checklist-parada-vacio">
        <p className="chico">Selecciona una parada.</p>
      </div>
    )
  }
  const items = parada.items || []
  const hechos = items.filter((it) => comprados[it.insumo_id]).length
  return (
    <aside className="ci-compra-detalle ci-checklist-parada" data-testid={`checklist-parada-${parada.parada_id}`}>
      <div className="ci-compra-cab">
        <strong>{parada.nombre}</strong>
        <span className="ci-chip-resumen">{hechos}/{items.length} comprados</span>
      </div>
      <div className="ci-checklist-progreso" role="progressbar" aria-valuenow={hechos} aria-valuemin={0} aria-valuemax={items.length || 1}>
        <div className="ci-checklist-progreso-fill" style={{ width: `${items.length ? (100 * hechos) / items.length : 0}%` }} />
      </div>
      <ul className="ci-checklist-lista" data-testid="checklist-items">
        {items.map((it) => (
          <li key={it.insumo_id} className={comprados[it.insumo_id] ? 'hecho' : ''}>
            <label className="ci-checklist-item">
              <input
                type="checkbox"
                checked={Boolean(comprados[it.insumo_id])}
                onChange={() => onToggle(it.insumo_id)}
                data-testid={`check-item-${it.insumo_id}`}
              />
              <span>
                <b>{it.nombre}</b>
                <span className="chico">
                  {' '}{textoCantidadCompra(it)}
                  {it.dias_cobertura != null ? ` · ${textoCoberturaDias(it)}` : ''}
                </span>
              </span>
            </label>
            <input
              type="number"
              min="0"
              className="ci-checklist-precio"
              placeholder="Precio u."
              value={precios[it.insumo_id] ?? ''}
              onChange={(e) => onPrecio(it.insumo_id, e.target.value)}
              aria-label={`Precio unitario ${it.nombre}`}
            />
          </li>
        ))}
      </ul>
      {puedeGestionar && (
        <button
          type="button"
          className="primario"
          disabled={ocupado || hechos === 0}
          data-testid="ingresar-comprados-bodega"
          onClick={() => onIngresarComprados(parada)}
        >
          Ingresar comprados a Bodega
        </button>
      )}
    </aside>
  )
}

function PanelAbastecimiento({
  panel, puedeGestionar, ocupado, onPrepararOrden, onPrepararLote,
  onBuscarOsm, osmPorInsumo, onRegistrarProveedor, onConteoRapido, onIngresarComprados,
  localNombre,
}) {
  const [mostrarAlta, setMostrarAlta] = useState(null)
  const [filtro, setFiltro] = useState('todos')
  const [busqueda, setBusqueda] = useState('')
  const [seleccionadoId, setSeleccionadoId] = useState(null)
  const [vista, setVista] = useState('checklist')
  const [paradaId, setParadaId] = useState(null)
  const [comprados, setComprados] = useState({})
  const [preciosPaid, setPreciosPaid] = useState({})

  const items = panel?.items || []
  const conProv = (panel?.resumen?.con_proveedor ?? panel?.resumen?.con_mejor_proveedor) || 0
  const sinProv = panel?.resumen?.sin_proveedor ?? Math.max(0, items.length - conProv)
  const chipsCab = chipsResumenListaCompra(panel)
  const filtrados = filtrarItemsListaCompra(items, { filtro, busqueda })
  const paradas = paradasRutaCompra(panel)
  const mapsUrl = panel?.google_maps_url || panel?.ruta_compra?.google_maps_url
  const paradasEnRuta = panel?.ruta_compra?.paradas_en_ruta
    ?? panel?.resumen?.paradas_en_ruta
    ?? paradas.filter((p) => p.en_ruta).length
  const paradasFueraRuta = panel?.ruta_compra?.paradas_fuera_ruta
    ?? panel?.resumen?.paradas_fuera_ruta
    ?? paradas.filter((p) => p.en_ruta === false).length
  const puedeAbrirMaps = Boolean(mapsUrl) && paradasEnRuta > 0

  useEffect(() => {
    if (!filtrados.length) {
      setSeleccionadoId(null)
      return
    }
    if (!filtrados.some((it) => it.insumo_id === seleccionadoId)) {
      setSeleccionadoId(filtrados[0].insumo_id)
    }
  }, [filtrados, seleccionadoId])

  useEffect(() => {
    if (!paradas.length) {
      setParadaId(null)
      return
    }
    if (!paradas.some((p) => p.parada_id === paradaId)) {
      setParadaId(paradas[0].parada_id)
    }
  }, [paradas, paradaId])

  if (!panel) return null

  const seleccionado = filtrados.find((it) => it.insumo_id === seleccionadoId) || filtrados[0] || null
  const paradaActiva = paradas.find((p) => p.parada_id === paradaId) || paradas[0] || null

  function copiarWhatsApp() {
    const txt = textoListaCompraWhatsApp(panel, { local: localNombre || 'Chillán' })
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(txt).catch(() => {})
    }
  }

  return (
    <div className="ci-abastecimiento" data-testid="panel-abastecimiento">
      <div className="ci-compra-toolbar no-imprimir">
        <div className="ci-compra-toolbar-izq">
          <h4>Qué comprar y mejor proveedor</h4>
          <div className="ci-compra-chips-resumen" data-testid="resumen-lista-compra">
            {chipsCab.map((c) => (
              <span key={c.id} className={`ci-chip-resumen${c.destacado ? ' destacado' : ''}`}>{c.label}</span>
            ))}
          </div>
          <p className="chico ci-sync-auto" data-testid="sync-auto-abastecimiento">
            {textoSyncAuto(panel.ultima_sincronizacion_auto)}
          </p>
        </div>
        {items.length > 0 && (
          <div className="ci-lista-acciones" data-testid="acciones-lista-compra">
            <div className="ci-vista-switch" role="group" aria-label="Vista de lista" data-testid="vista-lista-compra">
              <button
                type="button"
                className={vista === 'insumo' ? 'activo' : ''}
                data-testid="vista-por-insumo"
                onClick={() => setVista('insumo')}
              >
                Por insumo
              </button>
              <button
                type="button"
                className={vista === 'checklist' ? 'activo' : ''}
                data-testid="vista-checklist-parada"
                onClick={() => setVista('checklist')}
              >
                Checklist por parada
              </button>
            </div>
            <div className="ci-maps-accion" data-testid="accion-ruta-google-maps">
              {puedeAbrirMaps ? (
                <a
                  className="ci-btn-teal"
                  href={mapsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  data-testid="abrir-ruta-google-maps"
                >
                  Abrir ruta en Google Maps ({paradasEnRuta} {paradasEnRuta === 1 ? 'parada' : 'paradas'}) ↗
                </a>
              ) : (
                <button
                  type="button"
                  className="ci-btn-teal"
                  disabled
                  title="Registra la dirección de al menos un proveedor o tienda para armar la ruta"
                  data-testid="abrir-ruta-google-maps"
                >
                  Abrir ruta en Google Maps ↗
                </button>
              )}
              {!puedeAbrirMaps && (
                <p className="chico ci-maps-hint" data-testid="hint-ruta-sin-paradas">
                  Registra la dirección de al menos un proveedor o tienda para armar la ruta
                </p>
              )}
              {puedeAbrirMaps && paradasFueraRuta > 0 && (
                <p className="chico ci-maps-hint" data-testid="hint-paradas-excluidas">
                  {paradasFueraRuta === 1
                    ? '1 parada quedó fuera de la ruta por falta de dirección'
                    : `${paradasFueraRuta} paradas quedaron fuera de la ruta por falta de dirección`}
                </p>
              )}
            </div>
            <button type="button" className="ci-btn-teal" onClick={copiarWhatsApp} data-testid="copiar-lista-whatsapp">
              WhatsApp
            </button>
            <button
              type="button"
              className="ci-btn-teal"
              onClick={() => imprimirConClase('imprime-lista-compra')}
              data-testid="imprimir-lista-compra"
            >
              PDF / Imprimir
            </button>
            {puedeGestionar && conProv > 0 && (
              <button
                type="button"
                className="primario"
                disabled={ocupado}
                onClick={onPrepararLote}
                data-testid="generar-borradores-lote"
              >
                Borradores
              </button>
            )}
          </div>
        )}
      </div>

      {vista === 'insumo' && items.length > 0 && (
        <div className="ci-compra-filtros no-imprimir" data-testid="filtros-lista-compra">
          <div className="ci-compra-filtros-btns" role="group" aria-label="Filtrar insumos">
            <button
              type="button"
              className={filtro === 'todos' ? 'activo' : ''}
              data-testid="filtro-todos"
              onClick={() => setFiltro('todos')}
            >
              Todos ({items.length})
            </button>
            <button
              type="button"
              className={filtro === 'sin_proveedor' ? 'activo' : ''}
              data-testid="filtro-sin-proveedor"
              onClick={() => setFiltro('sin_proveedor')}
            >
              Sin proveedor ({sinProv})
            </button>
            <button
              type="button"
              className={filtro === 'con_proveedor' ? 'activo' : ''}
              data-testid="filtro-con-proveedor"
              onClick={() => setFiltro('con_proveedor')}
            >
              Con proveedor ({conProv})
            </button>
          </div>
          <input
            type="search"
            className="ci-compra-busqueda"
            placeholder="Buscar insumo…"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
            data-testid="busqueda-lista-compra"
            aria-label="Buscar insumo"
          />
        </div>
      )}

      {items.length === 0 && (
        <p className="chico">No hay insumos con quiebre o cobertura corta para el horizonte de {panel.dias_cobertura} días.</p>
      )}

      <div className="lista-compra-imprimible solo-imprimir" aria-hidden="true" data-testid="lista-compra-pdf">
        <header className="lista-compra-membrete">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo-fadwa.png" alt="" width={72} height={80} />
          <div>
            <p className="lista-compra-marca">Cafetería Fadwa</p>
            <p className="chico">Café Cultura · Arturo Prat 430, Loc 14, Chillán</p>
            <p className="chico">Lista de compra · {new Date().toLocaleDateString('es-CL')}</p>
          </div>
        </header>
        {(paradas.length ? paradas : [{ parada_id: 'todos', nombre: 'Lista', items, etiqueta_rubro: null }]).map((parada, idx) => {
          const lista = parada.items || []
          if (!lista.length) return null
          const todosSin = lista.every((it) => !it.mejor_proveedor)
          return (
            <section key={`print-g-${parada.parada_id}`} className="lista-compra-grupo">
              <h3>
                {idx + 1}. {parada.etiqueta_rubro || parada.nombre}
                {parada.nombre && parada.etiqueta_rubro ? ` · ${parada.nombre}` : ''}
              </h3>
              {todosSin && !parada.es_proveedor_registrado ? (
                <p className="chico lista-compra-sin-prov">Sin proveedor registrado (grupo)</p>
              ) : null}
              <ul>
                {lista.map((it) => (
                  <li key={`print-${it.insumo_id}`}>
                    <strong>{it.nombre}</strong> — {textoCantidadCompra(it)}
                    {it.mejor_proveedor?.proveedor && !todosSin
                      ? ` · ${it.mejor_proveedor.proveedor}`
                      : ''}
                    {it.mejor_precio_unitario_clp != null
                      ? ` · ${pesos(Math.round(Number(it.mejor_precio_unitario_clp)))}/u`
                      : ''}
                  </li>
                ))}
              </ul>
            </section>
          )
        })}
        {panel.costo_total_estimado_clp != null && (
          <p>Total estimado{panel.costo_parcial ? ' (parcial)' : ''}: {pesos(panel.costo_total_estimado_clp)}</p>
        )}
      </div>

      {items.length > 0 && vista === 'checklist' && (
        <div className="ci-compra-maestro no-imprimir" data-testid="maestro-checklist-paradas">
          <div className="ci-compra-tabla-wrap" data-testid="lista-paradas">
            <ol className="ci-paradas-ol">
              {paradas.map((p, idx) => {
                const activa = p.parada_id === (paradaActiva?.parada_id)
                const fueraRuta = p.en_ruta === false
                const km = !fueraRuta && p.distancia_m != null
                  ? `${(p.distancia_m / 1000).toLocaleString('es-CL', { maximumFractionDigits: 1 })} km`
                  : ''
                return (
                  <li key={p.parada_id}>
                    <button
                      type="button"
                      className={`ci-parada-btn${activa ? ' activa' : ''}${fueraRuta ? ' fuera-ruta' : ''}`}
                      data-testid={`parada-${p.parada_id}`}
                      onClick={() => setParadaId(p.parada_id)}
                    >
                      <span className="ci-parada-ord">Parada {idx + 1}</span>
                      <span className="ci-parada-nom">{p.nombre}</span>
                      {fueraRuta ? (
                        <span className="ci-badge-fuera-ruta" data-testid={`badge-sin-direccion-${p.parada_id}`}>
                          Sin dirección registrada · fuera de ruta
                        </span>
                      ) : (
                        <span className="chico">{km ? `${km} · ` : ''}{(p.items || []).length} ítems</span>
                      )}
                    </button>
                  </li>
                )
              })}
            </ol>
          </div>
          <ChecklistParada
            parada={paradaActiva}
            comprados={comprados}
            precios={preciosPaid}
            puedeGestionar={puedeGestionar}
            ocupado={ocupado}
            onToggle={(id) => setComprados((prev) => ({ ...prev, [id]: !prev[id] }))}
            onPrecio={(id, v) => setPreciosPaid((prev) => ({ ...prev, [id]: v }))}
            onIngresarComprados={(p) => onIngresarComprados?.(p, comprados, preciosPaid)}
          />
        </div>
      )}

      {items.length > 0 && vista === 'insumo' && (
        <div className="ci-compra-maestro no-imprimir" data-testid="maestro-detalle-compra">
          <div className="ci-compra-tabla-wrap">
            <table className="ci-compra-tabla" data-testid="tabla-lista-compra">
              <thead>
                <tr>
                  <th>Insumo</th>
                  <th>Pedir</th>
                  <th>Cobertura</th>
                  <th>Parada</th>
                </tr>
              </thead>
              <tbody>
                {filtrados.length === 0 && (
                  <tr>
                    <td colSpan={4} className="chico">Ningún insumo coincide con el filtro.</td>
                  </tr>
                )}
                {filtrados.map((item) => {
                  const activo = item.insumo_id === (seleccionado?.insumo_id)
                  return (
                    <tr
                      key={item.insumo_id}
                      className={activo ? 'activa' : ''}
                      data-testid={`compra-item-${item.insumo_id}`}
                      tabIndex={0}
                      onClick={() => { setSeleccionadoId(item.insumo_id); setMostrarAlta(null) }}
                      onKeyDown={(ev) => {
                        if (ev.key === 'Enter' || ev.key === ' ') {
                          ev.preventDefault()
                          setSeleccionadoId(item.insumo_id)
                          setMostrarAlta(null)
                        }
                      }}
                    >
                      <td>
                        <span className="ci-compra-insumo-nombre">{item.nombre}</span>
                        <BadgeEstadoInsumo item={item} corto />
                      </td>
                      <td>{textoCantidadCompra(item)}</td>
                      <td className="chico">{textoCoberturaDias(item)}</td>
                      <td>
                        {item.parada?.nombre ? (
                          <span className="ci-chip-competidor ci-chip-mejor">{item.parada.nombre}</span>
                        ) : item.mejor_proveedor ? (
                          <span className="ci-chip-competidor ci-chip-mejor">{item.mejor_proveedor.proveedor}</span>
                        ) : (
                          <span className="ci-chip-competidor ci-chip-sin-prov">Sin parada</span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <DetalleInsumoCompra
            item={seleccionado}
            puedeGestionar={puedeGestionar}
            ocupado={ocupado}
            onPrepararOrden={onPrepararOrden}
            onBuscarOsm={onBuscarOsm}
            osmPorInsumo={osmPorInsumo}
            onRegistrarProveedor={onRegistrarProveedor}
            onConteoRapido={onConteoRapido}
            mostrarAlta={mostrarAlta}
            setMostrarAlta={setMostrarAlta}
          />
        </div>
      )}
    </div>
  )
}

function BadgeOsint({ sev }) {
  const clase = sev === 'alta' ? 'rojo' : sev === 'oportunidad' ? 'verde' : 'amarillo'
  return <span className={`ci-badge ${clase}`}>{textoOsintSev(sev)}</span>
}

function BadgeTendencia({ indice }) {
  const t = etiquetaTendenciaIndice(indice)
  if (!t) return null
  return <span className={`ci-trend ${t.clase}`}>{t.texto}</span>
}

function BarraPenetracionSurtido({ pct }) {
  if (pct == null || Number.isNaN(Number(pct))) return null
  const n = Math.max(0, Math.min(100, Number(pct)))
  return (
    <div className="ci-penetracion" data-testid="barra-penetracion">
      <div className="ci-pen-t">
        <span>Penetración entre competidores</span>
        <b>{textoPenetracionSurtido(pct)}</b>
      </div>
      <div
        className="ci-penetracion-track"
        role="progressbar"
        aria-valuenow={n}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={textoPenetracionSurtido(pct)}
      >
        <div className="ci-penetracion-fill" style={{ width: `${n}%` }} />
      </div>
    </div>
  )
}

function ChipsCompetidoresSurtido({ lista }) {
  const chips = chipsCompetidoresSurtido(lista)
  if (!chips.length) return null
  return (
    <div className="ci-chips-competidores" data-testid="chips-competidores">
      {chips.map((c) => (
        <span
          key={c.id}
          className="ci-chip-competidor"
          title={c.distancia_m != null ? `${Number(c.distancia_m).toLocaleString('es-CL')} m` : undefined}
        >
          <span className="d" style={{ background: '#c8523f' }} aria-hidden="true" />
          {c.label}
        </span>
      ))}
    </div>
  )
}

function FilaHuecoSurtido({ hueco, puedeGestionar, ocupado, onGuardarIdea }) {
  const comps = hueco.competidores || []
  const nota = hueco.etiqueta_oportunidad
    || (hueco.mediana_mercado_clp != null
      ? `Oportunidad: mediana observada ${pesos(hueco.mediana_mercado_clp)}.`
      : 'Producto presente en competencia y ausente en carta Fadwa.')
  return (
    <li className="ci-hueco-card">
      <div className="ci-hueco-cab">
        <b className="ci-hueco-titulo">{hueco.producto}</b>
        {hueco.etiqueta_oportunidad
          ? <span className="ci-badge ci-b-gold">{hueco.etiqueta_oportunidad}</span>
          : <span className="ci-badge ci-b-teal">{hueco.categoria || 'Surtido'}</span>}
      </div>
      <ChipsCompetidoresSurtido lista={comps} />
      <BarraPenetracionSurtido pct={hueco.penetracion_pct ?? hueco.penetracion_barrio} />
      <p className="ci-hint" style={{ marginTop: 8, marginBottom: 0 }}>
        <b style={{ color: '#245f60' }}>Oportunidad:</b> {nota}
      </p>
      {puedeGestionar && onGuardarIdea && hueco.catalogo_id && (
        <button
          type="button"
          className="ci-btn-teal"
          disabled={ocupado}
          style={{ marginTop: 10, alignSelf: 'flex-start' }}
          onClick={() => onGuardarIdea({
            catalogo_id: hueco.catalogo_id,
            producto: hueco.producto,
            categoria: hueco.categoria,
            motivo: hueco.etiqueta_oportunidad || `Hueco de surtido con ${(hueco.competidores || []).length} competidores`,
            precio_objetivo: { mediana_clp: hueco.mediana_mercado_clp },
          })}
        >
          Guardar idea
        </button>
      )}
    </li>
  )
}

// Inteligencia comercial: recomendaciones no cambian precios solas.
// Aplicar una sugerencia es una acción explícita y auditada.
export function PanelCompetencia({ sucursal, puedeGestionar }) {
  const [sub, setSub] = useState(() => resolverSubCompetencia('resumen'))
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [resultado, setResultado] = useState('')
  const [matriz, setMatriz] = useState(null)
  const [prediccion, setPrediccion] = useState(null)
  const [geo, setGeo] = useState(null)
  const [osint, setOsint] = useState(null)
  const [temporada, setTemporada] = useState(null)
  const [fuentes, setFuentes] = useState(null)
  const [catalogo, setCatalogo] = useState({ competidores: [], fuentes: [] })
  const [emparejamientos, setEmparejamientos] = useState(null)
  const [vigilancia, setVigilancia] = useState(null)
  const [decisiones, setDecisiones] = useState(null)
  const [panelChillan, setPanelChillan] = useState(null)
  const [resumen, setResumen] = useState(null)
  const [radioM, setRadioM] = useState(1000)
  const [fichaId, setFichaId] = useState(null)
  const [ficha, setFicha] = useState(null)
  const [filtroCat, setFiltroCat] = useState('')
  const [filtroSem, setFiltroSem] = useState('')
  const [filtroBusqueda, setFiltroBusqueda] = useState('')
  const [filtroTramo, setFiltroTramo] = useState(null)
  const [filtroComp, setFiltroComp] = useState('')
  const [filtroCruce, setFiltroCruce] = useState('con')
  const [paginaMatriz, setPaginaMatriz] = useState(1)
  const [porPaginaMatriz, setPorPaginaMatriz] = useState(15)
  const [paginaFuentes, setPaginaFuentes] = useState(1)
  const [hojaF, setHojaF] = useState('estado')
  const [hojaR, setHojaR] = useState('panorama')
  const [fuentesSel, setFuentesSel] = useState([])
  const [ocupadoOsint, setOcupadoOsint] = useState(false)
  const [sugerencia, setSugerencia] = useState(null)
  const [precioAplicar, setPrecioAplicar] = useState('')
  const [motivoAplicar, setMotivoAplicar] = useState('Sugerencia del radar comercial (paridad de mercado)')
  const [filtroAlcanceOsint, setFiltroAlcanceOsint] = useState('todo')
  const [osintFiltro, setOsintFiltro] = useState({ competidor_id: '', tipo: '', severidad: '', estado: '' })
  const [senalNueva, setSenalNueva] = useState({
    alcance: 'competencia', competidor_id: '', texto: '', tipo: '', canal: 'manual', titulo: '', enlace: '',
  })
  const [posicion, setPosicion] = useState(null)
  const [descubiertos, setDescubiertos] = useState(null)
  const [altaLibre, setAltaLibre] = useState({
    nombre: '', zona: 'Chillán', categoria: 'cafeteria', direccion: '',
    latitud: '', longitud: '', url_publica: '', cuenta_profesional: '', fuente_url: '',
  })
  const [zona, setZona] = useState('Chillán')
  const [categoria, setCategoria] = useState('cafeteria')
  const [motivoAprobar, setMotivoAprobar] = useState('Sitios comerciales públicos revisados')
  const [csvFuente, setCsvFuente] = useState('')
  const [csvTexto, setCsvTexto] = useState('')
  const [fuenteNueva, setFuenteNueva] = useState({
    competidor_id: '', url: '', metodo: 'web_publica', responsable: 'Administración',
    licencia: 'Sitio comercial público', vigencia_hasta: '',
  })
  const [previas, setPrevias] = useState({})
  const [resVigilancia, setResVigilancia] = useState('')
  const [capturaModo, setCapturaModo] = useState('texto')
  const [capturaCompetidor, setCapturaCompetidor] = useState('')
  const [capturaTexto, setCapturaTexto] = useState('')
  const [capturaCanal, setCapturaCanal] = useState('carta_fisica')
  const [capturaPrevia, setCapturaPrevia] = useState(null)
  const [capturaArchivo, setCapturaArchivo] = useState(null)
  const [audiencia, setAudiencia] = useState(null)
  const [elegido, setElegido] = useState('')
  const [historial, setHistorial] = useState(null)
  const [actividad, setActividad] = useState(null)
  const [contacto, setContacto] = useState(null)
  const [surtido, setSurtido] = useState(null)
  const [abastecimiento, setAbastecimiento] = useState(null)
  const [focoCompra, setFocoCompra] = useState(null)
  const [osmPorInsumo, setOsmPorInsumo] = useState({})

  const cargar = useCallback(async () => {
    const s = encodeURIComponent(sucursal)
    const radioQ = radioM ? `&radio_m=${encodeURIComponent(radioM)}` : ''
    const osintQ = new URLSearchParams()
    const alcanceQ = queryAlcanceOsint(filtroAlcanceOsint)
    if (alcanceQ) osintQ.set('alcance', alcanceQ)
    if (osintFiltro.competidor_id) osintQ.set('competidor_id', osintFiltro.competidor_id)
    if (osintFiltro.tipo) osintQ.set('tipo', osintFiltro.tipo)
    if (osintFiltro.severidad) osintQ.set('severidad', osintFiltro.severidad)
    if (osintFiltro.estado) osintQ.set('estado', osintFiltro.estado)
    const osintSuf = osintQ.toString() ? `?${osintQ}` : ''
    // Cada respuesta se pinta apenas llega: la pantalla ya no espera a la más lenta (antes: 15 llamadas con Promise.all).
    const pedir = (ruta, poner) => api(`${BASE}${ruta}`).catch(() => null).then((r) => { if (r && r.estado === 200 && poner) poner(r.datos); return r })
    pedir(`/radar/matriz?sucursal_id=${s}`, setMatriz).then((m) => { if (m && m.estado === 403) setAviso('Tu rol no puede ver la inteligencia de mercado.') })
    pedir(`/radar/resumen?sucursal_id=${s}`, setResumen)
    pedir(`/posicion?sucursal_id=${s}`, setPosicion)
    pedir(`/radar/temporada?sucursal_id=${s}`, setTemporada)
    pedir(`/radar/surtido?sucursal_id=${s}`, setSurtido)
    Promise.all([
      pedir(`/radar/prediccion?sucursal_id=${s}`, setPrediccion),
      pedir(`/radar/abastecimiento?sucursal_id=${s}&dias_cobertura=7`, setAbastecimiento),
    ]).then(([pred, ab]) => { if (!(ab && ab.estado === 200) && pred && pred.estado === 200 && pred.datos?.abastecimiento) setAbastecimiento(pred.datos.abastecimiento) })
    pedir(`/radar/geo?sucursal_id=${s}${radioQ}`, setGeo)
    pedir(`/osint/alertas${osintSuf}`, setOsint)
    pedir('/fuentes/estado', setFuentes)
    pedir('/fuentes', setCatalogo)
    pedir('/vigilancia/estado', setVigilancia)
    pedir('/radar/panel-chillan', setPanelChillan)
    pedir('/radar/emparejamientos', setEmparejamientos)
    pedir(`/radar/decisiones?sucursal_id=${s}`, setDecisiones)
  }, [sucursal, radioM, osintFiltro, filtroAlcanceOsint])

  useEffect(() => { cargar() }, [cargar])
  useEffect(() => { setPaginaMatriz(1) }, [filtroCat, filtroSem, filtroBusqueda, filtroTramo, filtroComp, filtroCruce, porPaginaMatriz])
  useEffect(() => { setPaginaFuentes(1) }, [fuentes?.fuentes?.length])

  const abrirFicha = useCallback(async (id) => {
    if (!id) {
      setFichaId(null)
      setFicha(null)
      return
    }
    setFichaId(id)
    setFicha(null)
    const r = await api(`${BASE}/radar/competidores/${encodeURIComponent(id)}/analisis?sucursal_id=${encodeURIComponent(sucursal)}`).catch(() => null)
    if (r && r.estado === 200) setFicha(r.datos)
    else setAviso(r ? mensajeError(r.estado, r.datos) : 'No hay conexión con el sistema.')
  }, [sucursal])

  async function descubrir(ev) {
    ev.preventDefault()
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/descubrir`, {
        metodo: 'POST',
        cuerpo: { zona: zona.trim(), categoria: categoria.trim(), limite: 50 },
      })
      setResultado(r.estado === 200 ? resumenDescubrimiento(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function refrescarGeo() {
    const s = encodeURIComponent(sucursal)
    const radioQ = radioM ? `&radio_m=${encodeURIComponent(radioM)}` : ''
    const g = await api(`${BASE}/radar/geo?sucursal_id=${s}${radioQ}`).catch(() => null)
    if (g && g.estado === 200) setGeo(g.datos)
    return g
  }

  async function descubrirRadio() {
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/osint/descubrir-radio`, {
        metodo: 'POST',
        cuerpo: { sucursal_id: sucursal, radio_m: radioM },
      }).catch(() => null)
      if (!r) {
        setResultado('No hay conexión con el sistema.')
        return
      }
      if (r.estado === 200) {
        setDescubiertos(r.datos)
        const nYa = (r.datos.ya_en_panel || []).length
        const nNuevos = (r.datos.nuevos || []).length
        const nGuardados = (r.datos.agregados || []).filter((a) => a.guardado).length
        const nEnRadio = (r.datos.en_radio || []).length
        const nCoords = r.datos.coords_actualizadas || 0
        setResultado(r.datos.error
          ? r.datos.error
          : `OpenStreetMap: ${r.datos.encontrados} negocios en ${r.datos.radio_m} m `
            + `(${nEnRadio} en mapa · ${nYa} monitoreados · ${nGuardados || nNuevos} nuevos`
            + (nCoords ? ` · ${nCoords} coords completadas` : '') + ').')
        // Liberar el botón antes del refresco completo: cargar() puede tardar y no debe dejar «Buscando…».
        setOcupado(false)
        await refrescarGeo().catch(() => null)
        cargar().catch(() => null)
        return
      }
      setResultado(mensajeError(r.estado, r.datos))
    } catch {
      setResultado('No hay conexión con el sistema.')
    } finally {
      setOcupado(false)
    }
  }

  async function agregarDescubierto(n) {
    setOcupado(true)
    try {
      const r = await api(`${BASE}/osint/descubrir-radio/agregar`, {
        metodo: 'POST',
        cuerpo: {
          nombre: n.nombre, latitud: n.latitud, longitud: n.longitud,
          direccion: n.direccion || null, osm_id: n.osm_id || null,
          sitio_web: n.sitio_web || null, zona: 'Chillán',
        },
      }).catch(() => null)
      if (!r) {
        setResultado('No hay conexión con el sistema.')
        return
      }
      setResultado(r.estado === 200 ? `${n.nombre} quedó monitoreado en el panel.` : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        const monitoreado = {
          ...n,
          competidor_id: r.datos?.competidor_id || n.competidor_id,
          ya_registrado: true,
          guardado: true,
          estado_mapa: 'monitoreado',
        }
        setDescubiertos((d) => {
          if (!d) return d
          const mismo = (x) => (n.osm_id && x.osm_id === n.osm_id) || x.nombre === n.nombre
          return {
            ...d,
            nuevos: (d.nuevos || []).filter((x) => !mismo(x)),
            ya_en_panel: [...(d.ya_en_panel || []).filter((x) => !mismo(x)), monitoreado],
            agregados: [...(d.agregados || []).filter((x) => !mismo(x)), monitoreado],
            en_radio: [
              ...(d.en_radio || []).filter((x) => !mismo(x)),
              { ...monitoreado, semaforo: 'sin_dato' },
            ],
          }
        })
        setOcupado(false)
        await refrescarGeo().catch(() => null)
        cargar().catch(() => null)
        return
      }
    } catch {
      setResultado('No hay conexión con el sistema.')
    } finally {
      setOcupado(false)
    }
  }

  async function altaCompetidor(ev) {
    ev.preventDefault()
    if (!altaLibre.nombre.trim()) return
    setOcupado(true)
    try {
      const cuerpo = {
        nombre: altaLibre.nombre.trim(),
        zona: altaLibre.zona.trim() || 'Chillán',
        categoria: altaLibre.categoria.trim() || 'cafeteria',
        direccion: altaLibre.direccion.trim() || null,
        latitud: altaLibre.latitud === '' ? null : Number(altaLibre.latitud),
        longitud: altaLibre.longitud === '' ? null : Number(altaLibre.longitud),
        url_publica: altaLibre.url_publica.trim() || null,
        cuenta_profesional: altaLibre.cuenta_profesional.trim() || null,
        fuente_url: altaLibre.fuente_url.trim() || null,
        fuente_metodo: altaLibre.fuente_url.trim() ? 'web_publica' : 'manual',
      }
      const r = await api(`${BASE}/radar/competidores/alta`, { metodo: 'POST', cuerpo })
      setResultado(r.estado === 200 ? `${cuerpo.nombre} quedó registrado.` : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setAltaLibre((x) => ({ ...x, nombre: '', direccion: '', latitud: '', longitud: '', url_publica: '', cuenta_profesional: '', fuente_url: '' }))
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function guardarIdea(item) {
    setOcupado(true)
    try {
      const r = await api(`${BASE}/radar/lanzamientos/guardar?sucursal_id=${encodeURIComponent(sucursal)}`, {
        metodo: 'POST',
        cuerpo: {
          catalogo_id: item.catalogo_id,
          producto: item.producto,
          categoria: item.categoria || '',
          precio_objetivo_clp: item.precio_objetivo?.mediana_clp || null,
          motivo: item.motivo || '',
        },
      })
      setResultado(r.estado === 200
        ? (r.datos.creada ? `Idea guardada: ${r.datos.titulo}` : `La idea ya estaba registrada: ${r.datos.titulo}`)
        : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function prepararOrdenCompra(item) {
    if (!item?.mejor_proveedor?.proveedor_id) {
      setAviso('No hay proveedor con precio histórico para este insumo.')
      return
    }
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(
        `${BASE}/radar/abastecimiento/preparar-orden?sucursal_id=${encodeURIComponent(sucursal)}`,
        {
          metodo: 'POST',
          cuerpo: {
            proveedor_id: item.mejor_proveedor.proveedor_id,
            lineas: [{
              insumo_id: item.insumo_id,
              cantidad: Number(item.cantidad_sugerida),
              precio_unitario_clp: item.mejor_precio_unitario_clp ?? null,
            }],
          },
          clave: typeof crypto !== 'undefined' && crypto.randomUUID
            ? `oc-ci-${crypto.randomUUID()}`
            : `oc-ci-${Date.now()}`,
        },
      )
      if (r.estado === 200) {
        setResultado(r.datos.mensaje || `Borrador ${r.datos.orden_id} listo.`)
        if (r.datos.redirigir && typeof window !== 'undefined') {
          window.open(r.datos.redirigir, '_blank', 'noopener,noreferrer')
        }
        await cargar()
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  async function prepararOrdenesLote() {
    setOcupado(true)
    setResultado('')
    setAviso('')
    try {
      const r = await api(
        `${BASE}/radar/abastecimiento/preparar-ordenes-lote?sucursal_id=${encodeURIComponent(sucursal)}`,
        {
          metodo: 'POST',
          cuerpo: { dias_cobertura: 7 },
          clave: typeof crypto !== 'undefined' && crypto.randomUUID
            ? `oc-lote-${crypto.randomUUID()}`
            : `oc-lote-${Date.now()}`,
        },
      )
      if (r.estado === 200) {
        setResultado(r.datos.mensaje || `Se crearon ${r.datos.creadas} borrador(es).`)
        await cargar()
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  async function buscarOsmInsumo(item) {
    if (!item?.nombre && !item?.insumo_id) return
    setOcupado(true)
    setAviso('')
    try {
      const q = encodeURIComponent(item.insumo_id || item.nombre)
      const r = await api(
        `${BASE}/radar/abastecimiento/donde-comprar?sucursal_id=${encodeURIComponent(sucursal)}&q=${q}&incluir_osm=true`,
      )
      if (r.estado === 200) {
        setOsmPorInsumo((prev) => ({
          ...prev,
          [item.insumo_id]: r.datos.tiendas_chillan_osm || [],
        }))
        if (r.datos.osm_error) setAviso(r.datos.osm_error)
        else setResultado(`Tiendas cerca de Fadwa para «${item.nombre}»: ${(r.datos.tiendas_chillan_osm || []).length}`)
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  async function registrarProveedorRapido(item, { rut, razon_social }) {
    setOcupado(true)
    setAviso('')
    setResultado('')
    try {
      const r = await api('/cafeteria/abastecimiento/proveedores', {
        metodo: 'POST',
        cuerpo: { rut, razon_social },
      })
      if (r.estado === 200) {
        setResultado(
          `Proveedor «${razon_social}» registrado. Ya puedes cotizar «${item.nombre}» y preparar una orden.`,
        )
        await cargar()
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  async function conteoRapidoInsumo(item, cantidad) {
    if (!item?.insumo_id || cantidad == null || Number.isNaN(Number(cantidad))) return
    setOcupado(true)
    setAviso('')
    setResultado('')
    try {
      const r = await api(
        `${BASE}/radar/abastecimiento/conteo-rapido?sucursal_id=${encodeURIComponent(sucursal)}`,
        {
          metodo: 'POST',
          cuerpo: { insumo_id: item.insumo_id, cantidad: Number(cantidad) },
          clave: typeof crypto !== 'undefined' && crypto.randomUUID
            ? `cnt-rap-${crypto.randomUUID()}`
            : `cnt-rap-${Date.now()}`,
        },
      )
      if (r.estado === 200) {
        setResultado(`Stock de «${item.nombre}» registrado (${cantidad}).`)
        await cargar()
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  async function ingresarCompradosParada(parada, compradosMap, preciosMap) {
    const lineas = (parada?.items || [])
      .filter((it) => compradosMap[it.insumo_id])
      .map((it) => ({
        insumo_id: it.insumo_id,
        cantidad: Number(it.cantidad_sugerida) || 1,
        precio_unitario_clp: preciosMap[it.insumo_id] !== '' && preciosMap[it.insumo_id] != null
          ? Number(preciosMap[it.insumo_id])
          : (it.mejor_precio_unitario_clp ?? null),
      }))
    if (!lineas.length) {
      setAviso('Marca al menos un ítem comprado en la checklist.')
      return
    }
    setOcupado(true)
    setAviso('')
    setResultado('')
    try {
      const proveedorId = parada.es_proveedor_registrado
        ? (parada.items?.[0]?.mejor_proveedor?.proveedor_id || null)
        : null
      const r = await api(
        `${BASE}/radar/abastecimiento/ingresar-comprados?sucursal_id=${encodeURIComponent(sucursal)}`,
        {
          metodo: 'POST',
          cuerpo: { proveedor_id: proveedorId, lineas },
          clave: typeof crypto !== 'undefined' && crypto.randomUUID
            ? `ing-comp-${crypto.randomUUID()}`
            : `ing-comp-${Date.now()}`,
        },
      )
      if (r.estado === 200) {
        setResultado(`Ingreso a bodega: ${lineas.length} ítem(s) de «${parada.nombre}».`)
        await cargar()
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  function irACompraDesdeStock(stock) {
    setFocoCompra(stock?.producto_id || null)
    setSub('resumen')
    if (typeof document !== 'undefined') {
      requestAnimationFrame(() => {
        document.querySelector('[data-testid="panel-abastecimiento"]')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      })
    }
  }

  function abrirSugerencia(fila) {
    if (!fila?.precio_sugerido_clp) return
    setSugerencia(fila)
    setPrecioAplicar(String(fila.precio_sugerido_clp))
    setMotivoAplicar('Sugerencia del radar comercial (paridad de mercado)')
  }

  async function confirmarSugerencia(ev) {
    ev.preventDefault()
    if (!sugerencia) return
    const precio = Number(precioAplicar)
    if (!Number.isInteger(precio) || precio <= 0) {
      setResultado('El precio debe ser un entero en pesos mayor que cero.')
      return
    }
    setOcupado(true)
    try {
      const r = await api(`${BASE}/radar/aplicar-sugerencia?sucursal_id=${encodeURIComponent(sucursal)}`, {
        metodo: 'POST',
        cuerpo: { producto_id: sugerencia.producto_id, precio_sugerido_clp: precio, motivo: motivoAplicar.trim() },
        clave: `radar-aplicar-${sugerencia.producto_id}-${precio}`,
      })
      setResultado(r.estado === 200
        ? `${r.datos.producto}: ${pesos(r.datos.precio_anterior_clp)} → ${pesos(r.datos.precio_nuevo_clp)}. ${r.datos.nota || ''}`
        : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setSugerencia(null)
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function registrarSenal(ev) {
    ev.preventDefault()
    const alcance = senalNueva.alcance === 'audiencia_fadwa' ? 'audiencia_fadwa' : 'competencia'
    if (senalNueva.texto.trim().length < 3) return
    if (alcance === 'competencia' && !senalNueva.competidor_id) return
    setOcupado(true)
    try {
      const cuerpo = {
        alcance,
        competidor_id: alcance === 'audiencia_fadwa' ? null : senalNueva.competidor_id,
        texto: senalNueva.texto.trim(),
        canal: senalNueva.canal,
        titulo: senalNueva.titulo.trim(),
        enlace: senalNueva.enlace.trim() || null,
      }
      if (senalNueva.tipo) cuerpo.tipo = senalNueva.tipo
      const r = await api(`${BASE}/osint/senales`, { metodo: 'POST', cuerpo })
      setResultado(r.estado === 200 ? 'Señal registrada y clasificada.' : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setSenalNueva((x) => ({ ...x, texto: '', titulo: '', enlace: '' }))
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function marcarAlerta(id, estado) {
    setOcupado(true)
    try {
      const r = await api(`${BASE}/osint/alertas/${encodeURIComponent(id)}/estado`, {
        metodo: 'POST', cuerpo: { estado },
      })
      if (r.estado !== 200) setAviso(mensajeError(r.estado, r.datos))
      else await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function verPrevia(id) {
    setPrevias((p) => ({ ...p, [id]: { cargando: true } }))
    const r = await api(`${BASE}/fuentes/${encodeURIComponent(id)}/vista-previa`).catch(() => null)
    setPrevias((p) => ({ ...p, [id]: r && r.estado === 200 ? r.datos : { leida: false, motivo: r ? mensajeError(r.estado, r.datos) : 'no hay conexión con el sistema' } }))
  }

  async function decidirFuente(id, aprobar) {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/fuentes/${encodeURIComponent(id)}/${aprobar ? 'aprobar' : 'revocar'}`, { metodo: 'POST', cuerpo: { motivo: motivoAprobar.trim() } })
      setResVigilancia(r.estado === 200 ? (aprobar ? 'Fuente aprobada: se leerá en la próxima revisión.' : 'Fuente rechazada: no se leerá.') : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function aprobarDescubiertas(ids = null) {
    setOcupado(true)
    setResVigilancia('')
    try {
      const cuerpo = { motivo: motivoAprobar.trim() }
      if (Array.isArray(ids) && ids.length) cuerpo.fuente_ids = ids
      const r = await api(`${BASE}/fuentes/aprobar-descubiertas`, {
        metodo: 'POST', cuerpo,
      })
      setResVigilancia(r.estado === 200 ? resumenAprobacion(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setFuentesSel([])
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function ejecutarVigilancia() {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/vigilancia/ejecutar`, {
        metodo: 'POST', cuerpo: { descubrir: false, zona: zona.trim() || null },
      })
      if (r.estado === 202 && r.datos?.job_id) {
        setResVigilancia('Revisión en curso…')
        const job = await esperarJobMercado(r.datos.job_id)
        if (job.error) setResVigilancia(job.error)
        else if (job.estado === 'fallida') setResVigilancia(job.resumen?.error || 'La revisión no pudo completarse.')
        else {
          const efic = resumenEficienciaCaptura(job.resumen)
          const base = resumenVigilancia(job.resumen)
          setResVigilancia([base, efic].filter(Boolean).join(' '))
          await cargar()
        }
      } else {
        const efic = r.estado === 200 ? resumenEficienciaCaptura(r.datos) : ''
        setResVigilancia(r.estado === 200
          ? [resumenVigilancia(r.datos), efic].filter(Boolean).join(' ')
          : mensajeError(r.estado, r.datos))
        if (r.estado === 200) await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function escanearOsint() {
    setOcupadoOsint(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/osint/escanear`, { metodo: 'POST', cuerpo: {} })
      if (r.estado === 202 && r.datos?.job_id) {
        setResultado('Escaneo OSINT en curso…')
        const job = await esperarJobMercado(r.datos.job_id)
        if (job.error) setResultado(job.error)
        else if (job.estado === 'fallida') setResultado(job.resumen?.error || 'El escaneo OSINT no pudo completarse.')
        else {
          setResultado('Escaneo OSINT listo.')
          await cargar()
        }
      } else if (r.estado === 200) {
        setResultado('Escaneo OSINT listo.')
        await cargar()
      } else {
        setResultado(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupadoOsint(false)
    }
  }

  async function registrarFuenteWeb(ev) {
    ev.preventDefault()
    setOcupado(true)
    try {
      const r = await api(`${BASE}/fuentes`, {
        metodo: 'POST',
        cuerpo: {
          ...fuenteNueva,
          uso_comercial: true,
          retencion_dias: 90,
          cuota_diaria_items: 400,
          presupuesto_mensual_clp: 0,
          campos_permitidos: [],
          es_perfil_personal: false,
        },
        clave: claveAltaFuenteWeb(),
      })
      setResultado(r.estado === 200 ? 'Fuente web pública registrada (pendiente de aprobación).' : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setFuenteNueva((x) => ({ ...x, url: '', competidor_id: '' }))
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function cargarCsv(ev) {
    ev.preventDefault()
    if (!csvFuente || !csvTexto.trim()) return
    setOcupado(true)
    try {
      const r = await api(`${BASE}/radar/fuentes/${encodeURIComponent(csvFuente)}/carta-csv`, {
        metodo: 'POST', cuerpo: { csv: csvTexto },
      })
      setResultado(r.estado === 200
        ? `CSV: ${r.datos.filas_csv} filas, ${r.datos.precios_observados} precios guardados.`
        : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setCsvTexto('')
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function confirmarEmp(id, aprobar) {
    setOcupado(true)
    try {
      const r = await api(`${BASE}/radar/emparejamientos/${encodeURIComponent(id)}/confirmar`, {
        metodo: 'POST', cuerpo: { aprobar, motivo: aprobar ? 'confirmado en panel' : 'rechazado en panel' },
      })
      if (r.estado !== 200) setAviso(mensajeError(r.estado, r.datos))
      else await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function sembrarPanel() {
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/panel-chillan/sembrar`, { metodo: 'POST', cuerpo: {} })
      setResultado(r.estado === 200 ? resumenSiembraPanel(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function actualizarDecisiones() {
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/decisiones/generar?sucursal_id=${encodeURIComponent(sucursal)}`, { metodo: 'POST', cuerpo: {} })
      setResultado(r.estado === 200
        ? `Decisiones actualizadas: ${r.datos.creadas} nuevas, ${r.datos.actualizadas} refrescos.`
        : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setDecisiones(r.datos)
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function cambiarEstadoDecision(id, estado, motivo = '') {
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/decisiones/${encodeURIComponent(id)}/estado`, {
        metodo: 'POST', cuerpo: { estado, motivo },
      })
      setResultado(r.estado === 200
        ? `Decisión ${textoEstadoDecision(r.datos.estado).toLowerCase()}.`
        : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function medirDecision(id) {
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/decisiones/${encodeURIComponent(id)}/medir`, { metodo: 'POST', cuerpo: {} })
      setResultado(r.estado === 200 ? 'Resultado medido con datos reales del período.' : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function verSocios(id) {
    setAudiencia(null)
    const r = await api(`${BASE}/radar/decisiones/${encodeURIComponent(id)}/audiencia`).catch(() => null)
    if (r && r.estado === 200) setAudiencia({ decision_id: id, ...r.datos })
    else setAviso(r ? mensajeError(r.estado, r.datos) : 'No hay conexión con el sistema.')
  }

  async function capturaPorTexto(ev) {
    ev.preventDefault()
    if (!capturaCompetidor || !capturaTexto.trim()) return
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/captura/texto`, {
        metodo: 'POST',
        cuerpo: { competidor_id: capturaCompetidor, texto: capturaTexto, canal: capturaCanal },
      })
      setResultado(r.estado === 200 ? resumenCaptura(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setCapturaTexto('')
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function leerArchivoCaptura(archivo) {
    if (!archivo) return setCapturaArchivo(null)
    const buf = await archivo.arrayBuffer()
    const bytes = new Uint8Array(buf)
    let bin = ''
    for (let i = 0; i < bytes.length; i += 1) bin += String.fromCharCode(bytes[i])
    setCapturaArchivo({
      nombre: archivo.name,
      tipo_mime: archivo.type || 'image/jpeg',
      contenido_base64: btoa(bin),
    })
    setCapturaPrevia(null)
  }

  async function vistaPreviaImagen() {
    if (!capturaCompetidor || !capturaArchivo) return
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/captura/imagen`, {
        metodo: 'POST',
        cuerpo: {
          competidor_id: capturaCompetidor,
          contenido_base64: capturaArchivo.contenido_base64,
          tipo_mime: capturaArchivo.tipo_mime,
          canal: capturaCanal,
          solo_vista_previa: true,
          confirmar: false,
        },
      })
      if (r.estado === 200) {
        setCapturaPrevia(r.datos)
        setResultado(resumenCaptura(r.datos))
      } else {
        setResultado(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  async function confirmarImagen() {
    if (!capturaCompetidor || !capturaArchivo) return
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/radar/captura/imagen`, {
        metodo: 'POST',
        cuerpo: {
          competidor_id: capturaCompetidor,
          contenido_base64: capturaArchivo.contenido_base64,
          tipo_mime: capturaArchivo.tipo_mime,
          canal: capturaCanal,
          solo_vista_previa: false,
          confirmar: true,
        },
      })
      setResultado(r.estado === 200 ? resumenCaptura(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setCapturaArchivo(null)
        setCapturaPrevia(null)
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function verHistorial(id) {
    setElegido(id)
    setHistorial(null)
    setActividad(null)
    setContacto(null)
    if (!id) return
    api(`${BASE}/competidores/${encodeURIComponent(id)}/informe`).then((i) => {
      if (i && i.estado === 200) setContacto({ ...i.datos.contacto, nota: i.datos.nota_contacto, vacio: !i.datos.contacto })
    }).catch(() => {})
    api(`${BASE}/competidores/${encodeURIComponent(id)}/actividad`).then((a) => {
      if (a && a.estado === 200) setActividad(a.datos)
    }).catch(() => {})
    const r = await api(`${BASE}/radar/competidores/${encodeURIComponent(id)}/historial`).catch(() => null)
    if (r && r.estado === 200) setHistorial(r.datos)
    else setAviso(r ? mensajeError(r.estado, r.datos) : 'No hay conexión con el sistema.')
  }

  const kpis = matriz?.kpis
  const porAprobar = fuentesPorAprobar(catalogo.fuentes || [])
  const nombresCarta = (matriz?.filas || []).map((f) => f.producto).filter(Boolean)
  const placeholderCaptura = placeholderCapturaProductos(nombresCarta)
  const filasSinCruceFiltro = useMemo(() => filtrarFilasMatriz(matriz?.filas || [], {
    categoria: filtroCat, semaforo: filtroSem, busqueda: filtroBusqueda,
    tramo: filtroTramo, competidorId: filtroComp, cruce: 'todos',
  }), [matriz, filtroCat, filtroSem, filtroBusqueda, filtroTramo, filtroComp])
  const conteoCruce = useMemo(() => {
    const con = filasSinCruceFiltro.filter((f) => f.mediana_mercado_clp != null).length
    const sin = filasSinCruceFiltro.length - con
    return { con, sin, todos: filasSinCruceFiltro.length }
  }, [filasSinCruceFiltro])
  const filasFiltradas = useMemo(() => ordenarFilasMatriz(filtrarFilasMatriz(matriz?.filas || [], {
    categoria: filtroCat, semaforo: filtroSem, busqueda: filtroBusqueda,
    tramo: filtroTramo, competidorId: filtroComp, cruce: filtroCruce,
  })), [matriz, filtroCat, filtroSem, filtroBusqueda, filtroTramo, filtroComp, filtroCruce])
  const paginaMatrizInfo = useMemo(
    () => paginar(filasFiltradas, paginaMatriz, porPaginaMatriz),
    [filasFiltradas, paginaMatriz, porPaginaMatriz],
  )
  const paginaFuentesInfo = useMemo(
    () => paginar(fuentes?.fuentes || [], paginaFuentes, 15),
    [fuentes, paginaFuentes],
  )
  const descubrimientosMapa = useMemo(() => {
    const idsGeo = new Set((geo?.competidores || []).map((c) => c.competidor_id).filter(Boolean))
    const vistos = new Set()
    const out = []
    const fuentes = [
      ...(descubiertos?.en_radio || []),
      ...(descubiertos?.ya_en_panel || []),
      ...(descubiertos?.agregados || []),
      ...(descubiertos?.nuevos || []),
    ]
    for (const n of fuentes) {
      const id = n.competidor_id || n.osm_id || n.nombre
      if (!id || vistos.has(id)) continue
      if (n.latitud == null || n.longitud == null) continue
      // Si ya está en el radar geo, el pin monitoreado lo pinta geo.competidores.
      if (n.competidor_id && idsGeo.has(n.competidor_id)) continue
      vistos.add(id)
      out.push({
        ...n,
        estado_mapa: n.estado_mapa || (n.ya_registrado || n.guardado ? 'monitoreado' : 'hallazgo'),
      })
    }
    return out
  }, [descubiertos, geo])
  const competidoresMatriz = matriz?.competidores || []
  const radios = geo?.radios_disponibles_m || RADIOS_M
  const precioNum = Number(precioAplicar)
  const alertasOsint = useMemo(
    () => filtrarAlertasOsint(osint?.alertas || [], filtroAlcanceOsint),
    [osint, filtroAlcanceOsint],
  )
  const pulso = osint?.pulso_audiencia
  const predSerie = useMemo(() => {
    const real = serieDesdePrediccion(prediccion)
    if (real) return real
    return seriePrediccionDesdeKpis(kpis, matriz?.filas || [])
  }, [prediccion, kpis, matriz?.filas])
  const topAccion = (matriz?.valor_accionable?.top_perdidas || [])[0]
  const huecosCount = (surtido?.filas || prediccion?.lanzamientos_sugeridos || []).length
  const penetracionTop = (() => {
    const filas = surtido?.filas || prediccion?.lanzamientos_sugeridos || []
    if (!filas.length) return null
    const vals = filas.map((f) => Number(f.penetracion_pct ?? f.penetracion_barrio)).filter((n) => Number.isFinite(n))
    if (!vals.length) return null
    return Math.round(vals.reduce((a, b) => a + b, 0) / vals.length)
  })()

  return (
    <div className="competencia" data-testid="panel-competencia">
      {aviso && <div className="aviso error" role="alert">{aviso}</div>}
      <p className="ci-sub">Inteligencia comercial: las recomendaciones no cambian precios solas. Aplicar una sugerencia pide confirmación y queda auditado.</p>

      <nav className="ci-tabs" aria-label="Secciones de competencia">
        {SUBS.map((s) => (
          <button
            key={s.id}
            type="button"
            className={sub === s.id ? 'primario' : ''}
            data-testid={`sub-${s.id}`}
            onClick={() => setSub(resolverSubCompetencia(s.id))}
          >
            {s.label}
          </button>
        ))}
      </nav>

      {resultado && <p role="status" className="chico">{resultado}</p>}

      {sub === 'resumen' && (
        <section className="panel panel-resumen-compacto" data-testid="radar-resumen">
          <div className="ci-resumen-cab">
            <h2 className="ci-titulo-seccion">Resumen de competencia</h2>
            <p className="ci-sub">Dónde estamos y qué hacer esta semana. El resto va en hojas para caber en pantalla.</p>
          </div>
          <div className="pestanas pestanas-sub" role="tablist" aria-label="Hojas del resumen" data-testid="resumen-hojas">
            {HOJAS_RESUMEN.map(([id, nombre]) => (
              <button key={id} type="button" role="tab" aria-selected={hojaR === id} className={hojaR === id ? 'primario' : ''} onClick={() => setHojaR(id)}>{nombre}</button>
            ))}
          </div>

          {hojaR === 'panorama' && (
            <>
              {kpis && (
                <div className="ci-kpis ci-kpis-compactos" data-testid="kpis-matriz">
                  <div className="ci-kpi">
                    <div className="ci-lab">Índice de precio Fadwa</div>
                    <div className="ci-val">
                      {kpis.indice_precio_fadwa != null ? String(kpis.indice_precio_fadwa).replace('.', ',') : '—'}
                      <small>vs mercado = 100</small>
                    </div>
                    <BadgeTendencia indice={kpis.indice_precio_fadwa} />
                    <div className="ci-foot">{textoIndicePrecio(kpis.indice_precio_fadwa)}</div>
                  </div>
                  <div className="ci-kpi">
                    <div className="ci-lab">Pérdida potencial / mes</div>
                    <div className="ci-val">
                      {kpis.perdida_potencial_mensual_clp != null ? pesos(kpis.perdida_potencial_mensual_clp) : '—'}
                      <small>CLP</small>
                    </div>
                    {kpis.perdida_potencial_mensual_clp > 0
                      ? <span className="ci-trend rojo">▲ Atención</span>
                      : <span className="ci-trend neutro">Sin pérdida medible</span>}
                    <div className="ci-foot">Solo con ventas POS reales de 30 días</div>
                  </div>
                  <div className="ci-kpi">
                    <div className="ci-lab">Huecos de surtido</div>
                    <div className="ci-val">{huecosCount}<small>productos</small></div>
                    {huecosCount > 0
                      ? <span className="ci-trend rojo">▲ Oportunidad de captura</span>
                      : <span className="ci-trend neutro">Sin huecos</span>}
                    <div className="ci-foot">Productos que vende la competencia y Fadwa no</div>
                  </div>
                  <div className="ci-kpi">
                    <div className="ci-lab">Penetración / cobertura</div>
                    <div className="ci-val">
                      {penetracionTop != null ? `${penetracionTop}%` : `${kpis.productos_con_cruce}`}
                      <small>{penetracionTop != null ? 'promedio huecos' : `de ${kpis.productos_carta} con cruce`}</small>
                    </div>
                    <span className="ci-badge ci-b-teal">▲ Mercado activo</span>
                    <div className="ci-foot">{textoCobertura(posicion?.cobertura) || 'Carta vs precios observados'}</div>
                  </div>
                </div>
              )}

              {!kpis && posicion?.cobertura && (
                <p className="chico" data-testid="posicion-respaldo">{textoCobertura(posicion.cobertura)}</p>
              )}

              <div className="ci-hero-accion" data-testid="valor-accionable">
                <span className="ci-tag">Valor accionable · esta semana</span>
                {topAccion ? (
                  <>
                    <h3>
                      Ajusta {topAccion.producto}
                      {topAccion.mediana_mercado_clp != null ? ` hacia ${pesos(topAccion.mediana_mercado_clp)}` : ''}
                    </h3>
                    <p>
                      Temporada {temporada?.etiqueta_actual || prediccion?.etiqueta_temporada || textoTemporada(matriz?.valor_accionable?.temporada_actual)}.
                      {' '}{topAccion.categoria} · brecha {textoParidad(topAccion.brecha_pct)} · {textoImpactoMatriz(topAccion)}.
                      {' '}{matriz?.valor_accionable?.nota_estacional}
                    </p>
                    <div className="ci-hero-row">
                      <div>
                        <b>{topAccion.impacto_mensual_clp != null ? pesos(topAccion.impacto_mensual_clp) : '—'}</b>
                        <span>impacto mensual estimado</span>
                      </div>
                      <div>
                        <b>{textoParidad(topAccion.brecha_pct)}</b>
                        <span>brecha vs mediana</span>
                      </div>
                      <div>
                        <b>{topAccion.confianza_estadistica != null ? `${Math.round(Number(topAccion.confianza_estadistica) * 100)}%` : '—'}</b>
                        <span>confianza del cruce</span>
                      </div>
                    </div>
                    <BadgeStock stock={topAccion.stock} onClick={() => irACompraDesdeStock(topAccion.stock)} />
                  </>
                ) : (
                  <>
                    <h3>Sin pérdida medible con ventas POS</h3>
                    <p>
                      Temporada {temporada?.etiqueta_actual || prediccion?.etiqueta_temporada || textoTemporada(matriz?.valor_accionable?.temporada_actual)}.
                      {' '}Aún no hay productos bajo mercado con impacto medible en ventas de 30 días.
                      {' '}{matriz?.valor_accionable?.nota_estacional}
                    </p>
                  </>
                )}
                {puedeGestionar && topAccion && (
                  <button
                    type="button"
                    className="ci-btn-gold"
                    onClick={() => {
                      const f = (matriz?.filas || []).find((x) => x.producto_id === topAccion.producto_id)
                      if (f?.precio_sugerido_clp != null) abrirSugerencia(f)
                      else setSub('matriz')
                    }}
                  >
                    Ver plan de precios →
                  </button>
                )}
                {matriz?.valor_accionable?.nota_sin_ventas && (
                  <p style={{ marginTop: 12 }}>{matriz.valor_accionable.nota_sin_ventas}</p>
                )}
              </div>
            </>
          )}

          {hojaR === 'graficos' && (
            <>
              {kpis?.distribucion_semaforo && <BarraDistribucionSemaforo dist={kpis.distribucion_semaforo} />}
              <div className="ci-leyenda-semaforo">
                <span><i style={{ background: '#c8523f' }} /> Rojo · bajo mercado</span>
                <span><i style={{ background: '#c99a2e' }} /> Amarillo · en línea</span>
                <span><i style={{ background: '#3f8a5c' }} /> Verde · favorable</span>
              </div>
              <div className="ci-graficos-grid">
                <HistogramaBrechas
                  tramos={matriz?.graficos?.histograma_brechas || []}
                  activo={filtroTramo}
                  onSeleccionar={(t) => { setFiltroTramo(t); if (t) setSub('matriz') }}
                  marcadorFadwa={{
                    tramo: 'm5_p5',
                    etiqueta: kpis?.indice_precio_fadwa != null
                      ? `Fadwa ${String(kpis.indice_precio_fadwa).replace('.', ',')}`
                      : 'Fadwa',
                  }}
                />
                <PrediccionPrecioMedio
                  serie={predSerie.serie}
                  hoyClp={predSerie.hoyClp}
                  proyeccionClp={predSerie.proyeccionClp}
                  variacionPct={predSerie.variacionPct}
                />
              </div>
            </>
          )}

          {hojaR === 'abastecimiento' && (
            <>
              <PanelAbastecimiento
                panel={abastecimiento || prediccion?.abastecimiento}
                puedeGestionar={puedeGestionar}
                ocupado={ocupado}
                onPrepararOrden={prepararOrdenCompra}
                onPrepararLote={prepararOrdenesLote}
                onBuscarOsm={buscarOsmInsumo}
                osmPorInsumo={osmPorInsumo}
                onRegistrarProveedor={registrarProveedorRapido}
                onConteoRapido={conteoRapidoInsumo}
                onIngresarComprados={ingresarCompradosParada}
                localNombre="Arturo Prat 430, Chillán"
              />
              {focoCompra && (
                <p className="chico" data-testid="foco-compra">Filtrado desde alerta de stock del producto seleccionado.</p>
              )}
            </>
          )}

          {hojaR === 'mas' && (
            <>
              {vigilancia && (
                <ul className="lista">{lineasEstadoVigilancia(vigilancia).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>
              )}
              {resumen?.alertas?.length > 0 && (
                <div className="ci-card" style={{ marginTop: 16 }}>
                  <h3>Alertas recientes de precio</h3>
                  <ul className="lista">{resumen.alertas.map((a) => (
                    <li key={a.alerta_id}><span>{a.titulo}<br /><span className="chico">{a.detalle}</span></span></li>
                  ))}</ul>
                </div>
              )}

              {proyeccionSinUnidades(prediccion?.proyeccion_30d || []) && prediccion?.simulador_estacional && (
                <div className="ci-card" style={{ marginTop: 16 }} data-testid="simulador-estacional">
                  <h3>{prediccion.simulador_estacional.etiqueta_modelo || prediccion.simulador_estacional.modelo || 'Modelo estacional Chillán + mercado'}</h3>
                  <p className="ci-hint">{prediccion.simulador_estacional.nota || 'Sin histórico POS suficiente no se inventan unidades vendidas.'}</p>
                  {(prediccion.simulador_estacional.productos_empujar || []).length > 0 && (
                    <ul className="lista">
                      {prediccion.simulador_estacional.productos_empujar.map((p) => (
                        <li key={p.producto || p.nombre || p.categoria}>
                          <span>
                            <strong>{p.producto || p.nombre}</strong>
                            {p.categoria ? ` · ${p.categoria}` : ''}
                            {p.accion ? ` · ${p.accion}` : ''}
                            {p.precio_sugerido_clp != null ? ` · ${pesos(p.precio_sugerido_clp)}` : ''}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {(prediccion.simulador_estacional.recomendaciones || []).length > 0 && (
                    <ul className="lista">
                      {prediccion.simulador_estacional.recomendaciones.map((rec, i) => (
                        <li key={i}><span className="chico">{typeof rec === 'string' ? rec : (rec.texto || rec.recomendacion || '')}</span></li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              {(prediccion?.proyeccion_30d || []).some((p) => p.unidades_proyectadas != null) && (
                <div className="ci-card" style={{ marginTop: 16 }}>
                  <h3>Predicción a 30 días por categoría</h3>
                  <p className="ci-hint">{prediccion?.nota || 'Proyección con ventas reales. Sin histórico no se inventan unidades.'}</p>
                  <div className="tabla-scroll"><table className="tabla" data-testid="tabla-prediccion">
                    <thead><tr><th>Categoría</th><th>7 días</th><th>30 días</th><th>Prioridad</th><th>Proyección 30 días</th></tr></thead>
                    <tbody>{prediccion.proyeccion_30d.map((p) => (
                      <tr key={p.categoria}>
                        <td><strong>{p.categoria}</strong></td>
                        <td>{p.unidades_7d}</td>
                        <td>{p.unidades_30d}</td>
                        <td className="chico">{p.prioridad_estacional}</td>
                        <td className="chico">{textoProyeccionCategoria(p)}</td>
                      </tr>
                    ))}</tbody>
                  </table></div>
                </div>
              )}

              <div className="ci-card" style={{ marginTop: 16 }} data-testid="lanzamientos">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                  <div>
                    <h3>Lanzamientos sugeridos</h3>
                    <p className="ci-hint" style={{ margin: 0 }}>Huecos de surtido con al menos dos competidores</p>
                  </div>
                  {(prediccion?.lanzamientos_sugeridos || []).length > 0 && (
                    <span className="ci-badge ci-b-down">{(prediccion.lanzamientos_sugeridos || []).length} huecos</span>
                  )}
                </div>
                {(prediccion?.lanzamientos_sugeridos || []).length === 0 && (
                  <p className="chico">No hay huecos de surtido con al menos dos competidores.</p>
                )}
                <ul className="ci-lanzamientos">
                  {(prediccion?.lanzamientos_sugeridos || []).map((l) => (
                    <li key={l.catalogo_id || l.producto} className="ci-hueco-card">
                      <div className="ci-hueco-cab">
                        <b className="ci-hueco-titulo">{l.producto}</b>
                        {l.etiqueta_oportunidad
                          ? <span className="ci-badge ci-b-gold">{l.etiqueta_oportunidad}</span>
                          : <span className="ci-badge ci-b-teal">{l.categoria}</span>}
                      </div>
                      <p className="ci-hint" style={{ marginBottom: 6 }}>{l.motivo}</p>
                      <ChipsCompetidoresSurtido lista={l.competidores} />
                      <BarraPenetracionSurtido pct={l.penetracion_pct} />
                      {l.precio_objetivo?.mediana_clp != null && (
                        <p className="ci-hint" style={{ marginTop: 8, marginBottom: 0 }}>
                          <b style={{ color: '#245f60' }}>Oportunidad:</b> precio objetivo (mediana) {pesos(l.precio_objetivo.mediana_clp)}.
                        </p>
                      )}
                      {puedeGestionar && (
                        <button type="button" className="ci-btn-teal" disabled={ocupado} onClick={() => guardarIdea(l)} data-testid={`guardar-idea-${l.catalogo_id}`} style={{ marginTop: 10, alignSelf: 'flex-start' }}>
                          Guardar idea
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </section>
      )}

      {sub === 'matriz' && (
        <section className="panel" data-testid="radar-matriz">
          <h2 className="ci-titulo-seccion">Matriz de precios y huecos</h2>
          <p className="ci-sub">{matriz?.nota || 'Dónde Fadwa gana, dónde está en riesgo y qué productos faltan en el surtido frente a cada competidor.'}</p>
          <div className="ci-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 6 }}>
              <div>
                <h3>Matriz de precios vs. competencia</h3>
                <p className="ci-hint" style={{ margin: 0 }}>Semáforo en Fadwa · competencia como referencia de mercado</p>
              </div>
              <div className="ci-leg" data-testid="leyenda-semaforo-fadwa">
                <span><i style={{ background: '#e6f4ee', border: '1px solid #b7dccb' }} />Fadwa en rango óptimo</span>
                <span><i style={{ background: '#fdf3dc', border: '1px solid #e8d4a0' }} />Oportunidad de margen</span>
                <span><i style={{ background: '#fce8e6', border: '1px solid #efc4bf' }} />Alerta de precio</span>
              </div>
            </div>
            <div className="ci-filtros">
              <label>Buscar producto<input value={filtroBusqueda} onChange={(e) => setFiltroBusqueda(e.target.value)} /></label>
              <label>Categoría
                <select value={filtroCat} onChange={(e) => setFiltroCat(e.target.value)}>
                  <option value="">Todas</option>
                  {(matriz?.filtros?.categorias || []).map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </label>
              <label>Semáforo
                <select value={filtroSem} onChange={(e) => setFiltroSem(e.target.value)}>
                  <option value="">Todos</option>
                  <option value="rojo">Rojo · bajo mercado</option>
                  <option value="amarillo">Amarillo · en línea</option>
                  <option value="verde">Verde · favorable</option>
                  <option value="sin_dato">Sin cruce</option>
                </select>
              </label>
              <label>Competidor
                <select value={filtroComp} onChange={(e) => setFiltroComp(e.target.value)}>
                  <option value="">Todos</option>
                  {(matriz?.competidores_disponibles || competidoresMatriz).map((c) => (
                    <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>
                  ))}
                </select>
              </label>
              {filtroTramo && (
                <button type="button" onClick={() => setFiltroTramo(null)}>Quitar filtro de brecha</button>
              )}
            </div>
            <div className="ci-pills-cruce ci-seg" role="group" aria-label="Cruce de mercado" data-testid="pills-cruce">
              <button type="button" className={filtroCruce === 'con' ? 'on' : ''} onClick={() => setFiltroCruce('con')}>
                Con cruce ({conteoCruce.con})
              </button>
              <button type="button" className={filtroCruce === 'todos' ? 'on' : ''} onClick={() => setFiltroCruce('todos')}>
                Todos ({conteoCruce.todos})
              </button>
              <button type="button" className={filtroCruce === 'sin' ? 'on' : ''} onClick={() => setFiltroCruce('sin')}>
                Sin cruce ({conteoCruce.sin})
              </button>
            </div>
            {filasFiltradas.length === 0 && <p className="chico">No hay filas con estos filtros. Captura cartas o confirma emparejamientos.</p>}
            {filasFiltradas.length > 0 && (
              <div className="ci-mtx-wrap" data-testid="matriz-precios-tabla">
                <table className="ci-mtx">
                  <thead>
                    <tr>
                      <th className="ci-mtx-th-prod">Producto</th>
                      <th className="ci-mtx-div ci-mtx-th-fadwa">Fadwa</th>
                      {competidoresMatriz.map((c, i) => (
                        <th key={c.competidor_id} className={i === 0 ? 'ci-mtx-div' : undefined}>
                          <button type="button" className="ci-link-comp" onClick={() => abrirFicha(c.competidor_id)}>{c.nombre}</button>
                        </th>
                      ))}
                      <th className="ci-mtx-div">Mediana</th>
                      <th className="ci-mtx-div">Impacto</th>
                      <th className="ci-mtx-div ci-mtx-th-accion" aria-label="Acciones" />
                    </tr>
                  </thead>
                  <tbody>{paginaMatrizInfo.items.map((f) => (
                    <tr key={f.producto_id}>
                      <td className="ci-mtx-prod">
                        <div className="ci-mtx-prod-l1">
                          <strong>{f.producto}</strong>
                          {f.categoria ? <span className="ci-mtx-cat">{f.categoria}</span> : null}
                        </div>
                        <div className="ci-mtx-prod-l2">
                          <BadgeSemaforo valor={f.semaforo} />
                          <BadgeStock stock={f.stock} onClick={() => irACompraDesdeStock(f.stock)} />
                        </div>
                      </td>
                      <td className={`ci-mtx-div ci-mtx-fadwa ${claseSemaforoFadwa(f.semaforo)}`}>
                        <b>{pesos(f.precio_fadwa_clp)}</b>
                        {f.precio_sugerido_clp != null && (
                          <span className="ci-mtx-sug">Sug. {pesos(f.precio_sugerido_clp)}</span>
                        )}
                      </td>
                      {competidoresMatriz.map((c, i) => {
                        const col = (f.competidores || []).find((x) => x.competidor_id === c.competidor_id)
                        const pct = pctCompetidorVsFadwa(f.precio_fadwa_clp, col?.precio_clp)
                        return (
                          <td key={c.competidor_id} className={`ci-mtx-comp${i === 0 ? ' ci-mtx-div' : ''}`}>
                            {col?.precio_clp != null ? (
                              <div className="ci-mtx-ref">
                                <b>{pesos(col.precio_clp)}</b>
                                <span>{textoPctHeatmap(pct)}</span>
                              </div>
                            ) : (
                              <span className="ci-mtx-empty">—</span>
                            )}
                          </td>
                        )
                      })}
                      <td className="ci-mtx-div ci-mtx-mediana">
                        {f.mediana_mercado_clp != null ? pesos(f.mediana_mercado_clp) : <span className="ci-mtx-empty">—</span>}
                      </td>
                      <td className="ci-mtx-div ci-mtx-impacto">{textoImpactoMatriz(f)}</td>
                      <td className="ci-mtx-div ci-mtx-accion">
                        {puedeGestionar && f.precio_sugerido_clp != null && (
                          <button type="button" className="ci-btn-teal" disabled={ocupado} onClick={() => abrirSugerencia(f)} data-testid={`aplicar-${f.producto_id}`}>
                            Aplicar
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
            <PaginacionCi
              info={paginaMatrizInfo}
              onCambiar={setPaginaMatriz}
              porPagina={porPaginaMatriz}
              onPorPagina={setPorPaginaMatriz}
              testId="paginacion-matriz"
            />
          </div>

          <div className="ci-card ci-huecos-surtido" data-testid="huecos-surtido-matriz" style={{ marginTop: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 12 }}>
              <div>
                <h3>Huecos de surtido</h3>
                <p className="ci-hint" style={{ margin: 0 }}>{surtido?.nota || 'Productos que la competencia vende y Fadwa aún no ofrece'}</p>
              </div>
              {(surtido?.filas || []).length > 0 && (
                <span className="ci-badge ci-b-down">{(surtido.filas || []).length} huecos{(surtido?.etiqueta_temporada) ? ` · ${surtido.etiqueta_temporada}` : ''}</span>
              )}
            </div>
            {(surtido?.filas || []).length === 0 && (
              <p className="chico">No hay huecos con precios observados en competencia.</p>
            )}
            <ul className="ci-huecos-grid">
              {(surtido?.filas || []).slice(0, 12).map((h) => (
                <FilaHuecoSurtido
                  key={h.catalogo_id || h.producto}
                  hueco={h}
                  puedeGestionar={puedeGestionar}
                  ocupado={ocupado}
                  onGuardarIdea={guardarIdea}
                />
              ))}
            </ul>
          </div>
        </section>
      )}

      {sub === 'mapa' && (
        <section className="panel" data-testid="radar-mapa">
          <h2 className="ci-titulo-seccion">Mapa por radio</h2>
          <p className="ci-sub">{geo?.nota || 'Competidores alrededor de Fadwa en anillos de 300 m, 600 m, 1 km y 2 km. Color del pin = nivel de amenaza.'}</p>
          {geo && (
            <p className="chico" style={{ marginBottom: 12 }}>
              Presión competitiva ponderada: {String(geo.presion_competitiva).replace('.', ',')} · {(geo.competidores || []).length} negocios en el radio.
            </p>
          )}
          <MapaCompetenciaLeaflet
            ancla={geo?.ancla}
            competidores={geo?.competidores || []}
            descubrimientos={descubrimientosMapa}
            radioMax={radioM}
            seleccionado={fichaId}
            activo={sub === 'mapa'}
            onSeleccionar={(id) => abrirFicha(id || null)}
            onTilesFallo={() => { /* el mapa permanece; el radar SVG sigue opcional */ }}
            onCambiarRadio={(r) => setRadioM(Number(r))}
            radios={radios}
            puedeDescubrir={!!puedeGestionar}
            ocupado={ocupado}
            onDescubrir={descubrirRadio}
          />
          <details className="ci-radar-respaldo">
            <summary>Radar SVG (opcional)</summary>
            <div className="ci-filtros">
              <label>Radio
                <select value={radioM} onChange={(e) => setRadioM(Number(e.target.value))} data-testid="selector-radio-svg">
                  {radios.map((r) => <option key={r} value={r}>{r >= 1000 ? `${r / 1000} km` : `${r} m`}</option>)}
                </select>
              </label>
            </div>
            <RadarGeoespacial
              ancla={geo?.ancla}
              competidores={geo?.competidores || []}
              radioMax={radioM}
              seleccionado={fichaId}
              onSeleccionar={(id) => { if (!id) abrirFicha(null); else abrirFicha(id) }}
            />
          </details>
          {(geo?.sin_coordenadas || []).length > 0 && (
            <p className="chico">{geo.sin_coordenadas.length} competidores sin coordenadas: no aparecen en el radar.</p>
          )}

          {descubiertos && (
            <div className="ci-card" data-testid="descubiertos-osm" style={{ marginTop: 16 }}>
              <h3>Hallazgos de OpenStreetMap</h3>
              <p className="ci-hint">{descubiertos.nota}</p>
              {(descubiertos.en_radio || []).length === 0
                && (descubiertos.ya_en_panel || []).length === 0
                && (descubiertos.nuevos || []).length === 0 && (
                <p className="chico">No hay negocios con coordenadas en este radio.</p>
              )}
              {(descubiertos.ya_en_panel || []).length > 0 && (
                <>
                  <h4 style={{ margin: '12px 0 6px', fontSize: '0.95rem' }}>Ya monitoreados en este radio</h4>
                  <ul className="lista">
                    {(descubiertos.ya_en_panel || []).map((n) => (
                      <li key={`ya-${n.competidor_id || n.osm_id || n.nombre}`}>
                        <span>
                          {n.nombre}
                          {' '}
                          <span className="ci-badge ci-b-up">Monitoreado</span>
                          <br />
                          <span className="chico">{n.direccion || 'Sin dirección'} · {textoDistanciaCompetidor(n)}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {((descubiertos.nuevos || []).length > 0 || (descubiertos.agregados || []).some((a) => a.guardado)) && (
                <>
                  <h4 style={{ margin: '12px 0 6px', fontSize: '0.95rem' }}>Nuevos / por monitorear</h4>
                  <ul className="lista">
                    {[
                      ...(descubiertos.agregados || []).filter((a) => a.guardado),
                      ...(descubiertos.nuevos || []),
                    ].map((n) => {
                      const id = n.competidor_id || n.osm_id || n.nombre
                      const monitoreado = n.guardado || n.estado_mapa === 'monitoreado'
                      return (
                        <li key={`nuevo-${id}`}>
                          <span>
                            {n.nombre}
                            {' '}
                            <span className={`ci-badge ${monitoreado ? 'ci-b-up' : 'ci-b-flat'}`}>
                              {monitoreado ? 'Monitoreado' : 'Hallazgo OSM'}
                            </span>
                            <br />
                            <span className="chico">{n.direccion || 'Sin dirección'} · {textoDistanciaCompetidor(n)}</span>
                          </span>
                          {puedeGestionar && !monitoreado && (
                            <button type="button" className="ci-btn-teal" disabled={ocupado} onClick={() => agregarDescubierto(n)}>
                              Monitorear
                            </button>
                          )}
                        </li>
                      )
                    })}
                  </ul>
                </>
              )}
              {(descubiertos.ya_en_panel || []).length > 0
                && (descubiertos.nuevos || []).length === 0
                && !(descubiertos.agregados || []).some((a) => a.guardado) && (
                <p className="chico" style={{ marginTop: 8 }}>
                  No hay negocios nuevos: los {(descubiertos.ya_en_panel || []).length} del radio ya están en el panel.
                </p>
              )}
            </div>
          )}

          {puedeGestionar && (
            <form className="campos ci-card" onSubmit={altaCompetidor} data-testid="alta-competidor" style={{ marginTop: 16 }}>
              <h3 style={{ gridColumn: '1 / -1' }}>Sumar competidor</h3>
              <label>Nombre<input required value={altaLibre.nombre} onChange={(e) => setAltaLibre((x) => ({ ...x, nombre: e.target.value }))} maxLength={120} /></label>
              <label>Zona<input value={altaLibre.zona} onChange={(e) => setAltaLibre((x) => ({ ...x, zona: e.target.value }))} /></label>
              <label>Dirección<input value={altaLibre.direccion} onChange={(e) => setAltaLibre((x) => ({ ...x, direccion: e.target.value }))} /></label>
              <label>Latitud<input value={altaLibre.latitud} onChange={(e) => setAltaLibre((x) => ({ ...x, latitud: e.target.value }))} inputMode="decimal" /></label>
              <label>Longitud<input value={altaLibre.longitud} onChange={(e) => setAltaLibre((x) => ({ ...x, longitud: e.target.value }))} inputMode="decimal" /></label>
              <label>Sitio web<input value={altaLibre.url_publica} onChange={(e) => setAltaLibre((x) => ({ ...x, url_publica: e.target.value }))} placeholder="https://…" /></label>
              <label>Cuenta profesional<input value={altaLibre.cuenta_profesional} onChange={(e) => setAltaLibre((x) => ({ ...x, cuenta_profesional: e.target.value }))} /></label>
              <label>Fuente pública<input value={altaLibre.fuente_url} onChange={(e) => setAltaLibre((x) => ({ ...x, fuente_url: e.target.value }))} placeholder="https://…" /></label>
              <button className="ci-btn-teal" disabled={ocupado} type="submit">Sumar competidor</button>
            </form>
          )}
        </section>
      )}

      {sub === 'osint' && (
        <section className="panel" data-testid="radar-osint">
          <h2 className="ci-titulo-seccion">Alertas OSINT</h2>
          <p className="ci-sub">{osint?.nota || 'Qué dicen los clientes de Fadwa y qué hace la competencia, filtrado por alcance. Solo fuentes públicas.'}</p>
          {puedeGestionar && (
            <div className="fila" style={{ marginBottom: 12 }}>
              <button
                type="button"
                className="ci-btn-teal"
                disabled={ocupadoOsint}
                onClick={escanearOsint}
                data-testid="escanear-osint"
              >
                {ocupadoOsint ? 'Escaneando…' : 'Escanear OSINT'}
              </button>
            </div>
          )}

          <div className="ci-osint-grid">
            <aside className="ci-card ci-pulso-audiencia" data-testid="pulso-audiencia">
              <h3>Pulso de audiencia</h3>
              <p className="ci-hint">Sentimiento de menciones de Fadwa · últimos 30 días</p>
              {(pulso?.total_senales || 0) > 0 ? (
                <>
                  <div className="ci-pulse" aria-label="Sentimiento agregado">
                    <div className="ci-pulse-pos"><b>+ {pulso.sentimiento?.positivo || 0}</b><span>Positivas</span></div>
                    <div className="ci-pulse-neu"><b>≈ {pulso.sentimiento?.neutro || 0}</b><span>Neutras</span></div>
                    <div className="ci-pulse-neg"><b>− {pulso.sentimiento?.negativo || 0}</b><span>Negativas</span></div>
                  </div>
                  <div className="ci-stack" aria-hidden="true">
                    <i style={{ flex: Math.max(1, pulso.sentimiento?.positivo || 0), background: '#3f8a5c' }} />
                    <i style={{ flex: Math.max(1, pulso.sentimiento?.neutro || 0), background: '#c99a2e' }} />
                    <i style={{ flex: Math.max(1, pulso.sentimiento?.negativo || 0), background: '#c8523f' }} />
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--ci-muted)', fontWeight: 600, letterSpacing: '.04em', textTransform: 'uppercase', marginBottom: 8 }}>
                    Temas frecuentes
                  </div>
                  {(pulso.temas_frecuentes || []).length > 0 ? (
                    <div className="ci-pulso-temas">
                      {pulso.temas_frecuentes.slice(0, 6).map((t) => (
                        <span key={t.tema} className="ci-chip">
                          <span className="d" style={{ background: (t.sentimiento === 'negativo' || t.polaridad === 'neg') ? '#c8523f' : (t.sentimiento === 'neutro' ? '#c99a2e' : '#3f8a5c') }} />
                          {t.etiqueta || textoTemaAudiencia(t.tema)} <b>{t.conteo}</b>
                        </span>
                      ))}
                    </div>
                  ) : null}
                  <div className="ci-lectura"><b>Lectura:</b> {resumenPulsoAudiencia(pulso)}</div>
                </>
              ) : (
                <p className="chico">{resumenPulsoAudiencia(pulso)}</p>
              )}
            </aside>

            <section className="ci-card ci-osint-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 6 }}>
                <div>
                  <h3>Alertas OSINT</h3>
                  <p className="ci-hint" style={{ margin: 0 }}>Señales públicas de redes, reseñas y prensa local</p>
                </div>
                <div className="ci-seg" data-testid="filtro-alcance-osint" role="group" aria-label="Filtrar alertas por alcance">
                  {FILTROS_ALCANCE_OSINT.map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      className={filtroAlcanceOsint === f.id ? 'on' : ''}
                      onClick={() => setFiltroAlcanceOsint(f.id)}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>
              </div>

              {osint?.contadores && (
                <div className="ci-kpis" data-testid="osint-contadores" style={{ marginBottom: 12 }}>
                  <div className="ci-kpi"><div className="ci-lab">Altas nuevas</div><div className="ci-val" style={{ fontSize: '1.4rem' }}>{osint.contadores.alta_nuevas}</div></div>
                  <div className="ci-kpi"><div className="ci-lab">Seguimiento</div><div className="ci-val" style={{ fontSize: '1.4rem' }}>{osint.contadores.seguimiento_nuevas}</div></div>
                  <div className="ci-kpi"><div className="ci-lab">Oportunidades</div><div className="ci-val" style={{ fontSize: '1.4rem' }}>{osint.contadores.oportunidad_nuevas}</div></div>
                  <div className="ci-kpi"><div className="ci-lab">Nuevas / período</div><div className="ci-val" style={{ fontSize: '1.4rem' }}>{osint.contadores.nuevas}/{osint.contadores.total_periodo}</div></div>
                </div>
              )}
              <BarrasOsintCompetidor barras={osint?.graficos?.barras_por_competidor || []} />
              <div className="ci-filtros">
                <label>Competidor
                  <select value={osintFiltro.competidor_id} onChange={(e) => setOsintFiltro((x) => ({ ...x, competidor_id: e.target.value }))}>
                    <option value="">Todos</option>
                    {(catalogo.competidores || []).map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
                  </select>
                </label>
                <label>Tipo
                  <select value={osintFiltro.tipo} onChange={(e) => setOsintFiltro((x) => ({ ...x, tipo: e.target.value }))}>
                    <option value="">Todos</option>
                    {Object.entries(ETIQUETA_OSINT_TIPO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </select>
                </label>
                <label>Severidad
                  <select value={osintFiltro.severidad} onChange={(e) => setOsintFiltro((x) => ({ ...x, severidad: e.target.value }))}>
                    <option value="">Todas</option>
                    {Object.entries(ETIQUETA_OSINT_SEV).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </select>
                </label>
                <label>Estado
                  <select value={osintFiltro.estado} onChange={(e) => setOsintFiltro((x) => ({ ...x, estado: e.target.value }))}>
                    <option value="">Todos</option>
                    <option value="nueva">Nueva</option>
                    <option value="revisada">Revisada</option>
                    <option value="descartada">Descartada</option>
                  </select>
                </label>
              </div>
              {alertasOsint.length === 0 && <p className="chico">Aún no hay alertas OSINT con estos filtros ({textoAlcanceOsint(filtroAlcanceOsint)}).</p>}
              <ul className="ci-osint-lista">
                {alertasOsint.map((a) => {
                  const esAudiencia = (a.alcance || (a.competidor_id ? 'competencia' : 'audiencia_fadwa')) === 'audiencia_fadwa'
                  const sent = a.sentimiento
                  const icBg = sent === 'positivo' ? '#dff0e4' : sent === 'negativo' ? '#f8e3de' : '#faefcf'
                  const icFg = sent === 'positivo' ? '#2c6c45' : sent === 'negativo' ? '#a63e2d' : '#8a6a14'
                  const icTxt = sent === 'positivo' ? '+' : sent === 'negativo' ? '−' : '≈'
                  const prio = a.severidad === 'alta' ? 'Prioridad alta' : a.severidad === 'oportunidad' ? 'Prioridad baja' : 'Prioridad media'
                  return (
                    <li key={a.alerta_id} className="ci-al">
                      <div className="ci-al-ic" style={{ background: icBg, color: icFg }}>{icTxt}</div>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <h4>
                          {esAudiencia || !a.competidor_id ? (
                            a.titulo
                          ) : (
                            <button type="button" className="ci-link-comp" onClick={() => abrirFicha(a.competidor_id)}>{a.titulo}</button>
                          )}
                        </h4>
                        <div className="ci-al-meta">
                          <span className={`ci-badge ${esAudiencia ? 'ci-b-teal' : 'ci-b-gold'}`}>
                            {esAudiencia ? 'Audiencia Fadwa' : 'Competencia'}
                          </span>
                          <span>{esAudiencia ? 'Audiencia Fadwa' : a.competidor} · {textoOsintTipo(a.tipo)}</span>
                          <span>·</span>
                          <span>{textoEstadoAlertaOsint(a.estado)}</span>
                        </div>
                        {a.detalle && <p className="chico" style={{ margin: '6px 0 0' }}>{a.detalle}</p>}
                        {puedeGestionar && a.estado === 'nueva' && (
                          <div className="fila" style={{ flexWrap: 'wrap', gap: '.35rem', marginTop: 8 }}>
                            <button type="button" disabled={ocupado} onClick={() => marcarAlerta(a.alerta_id, 'revisada')}>Marcar revisada</button>
                            <button type="button" disabled={ocupado} onClick={() => marcarAlerta(a.alerta_id, 'descartada')}>Descartar</button>
                          </div>
                        )}
                      </div>
                      <span className={`ci-badge ${a.severidad === 'alta' ? 'ci-b-down' : a.severidad === 'oportunidad' ? 'ci-b-up' : 'ci-b-flat'}`} style={{ alignSelf: 'flex-start' }}>
                        {prio}
                      </span>
                    </li>
                  )
                })}
              </ul>
            </section>
          </div>

          {puedeGestionar && (
            <form className="campos ci-card" onSubmit={registrarSenal} data-testid="form-senal-osint" style={{ marginTop: 16 }}>
              <h3 style={{ gridColumn: '1 / -1' }}>Captura rápida de señal</h3>
              <label>Alcance
                <select value={senalNueva.alcance} onChange={(e) => setSenalNueva((x) => ({
                  ...x,
                  alcance: e.target.value,
                  competidor_id: e.target.value === 'audiencia_fadwa' ? '' : x.competidor_id,
                }))}
                >
                  <option value="competencia">Competencia (elegir negocio)</option>
                  <option value="audiencia_fadwa">Audiencia Fadwa (sin competidor)</option>
                </select>
              </label>
              {senalNueva.alcance !== 'audiencia_fadwa' && (
                <label>Competidor
                  <select required value={senalNueva.competidor_id} onChange={(e) => setSenalNueva((x) => ({ ...x, competidor_id: e.target.value }))}>
                    <option value="">Elegir…</option>
                    {(catalogo.competidores || []).map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
                  </select>
                </label>
              )}
              <label>Tipo
                <select value={senalNueva.tipo} onChange={(e) => setSenalNueva((x) => ({ ...x, tipo: e.target.value }))}>
                  <option value="">Detectar solo</option>
                  {Object.entries(ETIQUETA_OSINT_TIPO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <label>Canal
                <select value={senalNueva.canal} onChange={(e) => setSenalNueva((x) => ({ ...x, canal: e.target.value }))}>
                  <option value="manual">Manual</option>
                  <option value="web_publica">Web pública</option>
                  <option value="instagram">Instagram</option>
                  <option value="facebook">Facebook</option>
                  <option value="google_maps">Google Maps</option>
                  <option value="x">X (Twitter)</option>
                  <option value="observacion">Observación</option>
                </select>
              </label>
              <label>Título<input value={senalNueva.titulo} onChange={(e) => setSenalNueva((x) => ({ ...x, titulo: e.target.value }))} maxLength={150} /></label>
              <label>Enlace<input value={senalNueva.enlace} onChange={(e) => setSenalNueva((x) => ({ ...x, enlace: e.target.value }))} placeholder="https://…" /></label>
              <label style={{ gridColumn: '1 / -1' }}>Texto
                <textarea required minLength={3} value={senalNueva.texto} onChange={(e) => setSenalNueva((x) => ({ ...x, texto: e.target.value }))} rows={4} style={{ width: '100%', fontFamily: 'inherit' }} />
              </label>
              <button className="primario" disabled={ocupado} type="submit">Guardar señal</button>
            </form>
          )}
        </section>
      )}

      {sub === 'reputacion' && (
        <PanelReputacion competidores={catalogo.competidores || []} puedeGestionar={puedeGestionar} />
      )}

      {sub === 'fuentes' && (
        <section className="panel" data-testid="radar-fuentes">
          <h3>Fuentes y captura</h3>
          <div className="pestanas pestanas-sub" role="tablist" aria-label="Hojas de fuentes" data-testid="fuentes-hojas">
            {HOJAS_FUENTES.map(([id, nombre]) => <button key={id} type="button" role="tab" aria-selected={hojaF === id} className={hojaF === id ? 'primario' : ''} onClick={() => setHojaF(id)}>{nombre}</button>)}
          </div>
          {hojaF === 'estado' && (<>
          {puedeGestionar && (
            <div className="panel" data-testid="vigilancia" style={{ marginBottom: '.75rem' }}>
              <h4>Vigilancia automática de la competencia</h4>
              <p className="chico">El sistema busca cafeterías de la zona y lee sus cartas públicas dos veces al día (mañana y tarde). «Revisar ahora» lee de inmediato las fuentes aprobadas. Tú apruebas las fuentes nuevas.</p>
              {vigilancia && <ul className="lista" data-testid="estado-vigilancia">{lineasEstadoVigilancia(vigilancia).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>}
              <div className="fila" style={{ flexWrap: 'wrap' }}>
                <button type="button" className="primario" disabled={ocupado} onClick={ejecutarVigilancia} data-testid="ejecutar-vigilancia">{ocupado ? 'Trabajando…' : 'Revisar ahora'}</button>
              </div>
              {porAprobar.length > 0 && (
                <div data-testid="aprobar-fuentes">
                  <p><strong>{porAprobar.length}</strong> {porAprobar.length === 1 ? 'fuente descubierta espera' : 'fuentes descubiertas esperan'} tu aprobación:</p>
                  <ul className="lista" data-testid="fuentes-por-aprobar">{porAprobar.slice(0, 12).map((f) => {
                    const nom = f.competidor || (catalogo.competidores || []).find((c) => c.competidor_id === f.competidor_id)?.nombre || 'Competidor'
                    const marcada = fuentesSel.includes(f.fuente_id)
                    return (
                    <li key={f.fuente_id} style={{ display: 'block' }}>
                      <div className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
                        <label className="chico" style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                          <input
                            type="checkbox"
                            checked={marcada}
                            onChange={() => setFuentesSel((xs) => (marcada ? xs.filter((id) => id !== f.fuente_id) : [...xs, f.fuente_id]))}
                          />
                          <span>
                            <strong>{nom}</strong>
                            {' '}
                            <span className="ci-badge ci-b-teal">{textoTipoFuente(f)}</span>
                            <br />
                            {hrefUrlFuente(f)
                              ? <a className="enlace" href={hrefUrlFuente(f)} target="_blank" rel="noopener noreferrer">{etiquetaUrlFuente(f)}</a>
                              : etiquetaUrlFuente(f)}
                          </span>
                        </label>
                        <span className="fila" style={{ flexWrap: 'wrap' }}>
                          <button type="button" disabled={ocupado || previas[f.fuente_id]?.cargando} onClick={() => verPrevia(f.fuente_id)} data-testid={`previa-${f.fuente_id}`}>Ver qué leería</button>
                          <button type="button" className="primario" disabled={ocupado || motivoAprobar.trim().length < 5} onClick={() => decidirFuente(f.fuente_id, true)}>Aprobar</button>
                          <button type="button" className="peligro" disabled={ocupado || motivoAprobar.trim().length < 5} onClick={() => decidirFuente(f.fuente_id, false)}>Rechazar</button>
                        </span>
                      </div>
                      {previas[f.fuente_id] && (previas[f.fuente_id].cargando
                        ? <p className="chico">Leyendo el sitio…</p>
                        : (
                          <div data-testid="vista-previa">
                            {lineasVistaPrevia(previas[f.fuente_id]).map((l, i) => <p key={i} className="chico">{l}</p>)}
                            {previas[f.fuente_id].ejemplos?.length > 0 && <ul className="lista">{previas[f.fuente_id].ejemplos.map((e, i) => <li key={i}><span className="chico">{textoEjemploPrecio(e)}</span></li>)}</ul>}
                            <p className="chico">Solo es una lectura de prueba: no se guarda nada.</p>
                          </div>))}
                    </li>
                    )
                  })}</ul>
                  {porAprobar.length > 12 && <p className="chico">y {porAprobar.length - 12} más…</p>}
                  <div className="fila">
                    <label>Motivo (de la aprobación o del rechazo)<input value={motivoAprobar} onChange={(e) => setMotivoAprobar(e.target.value)} minLength={5} maxLength={300} /></label>
                    <button
                      type="button"
                      className="primario"
                      disabled={ocupado || motivoAprobar.trim().length < 5 || fuentesSel.length === 0}
                      onClick={() => aprobarDescubiertas(fuentesSel)}
                      data-testid="aprobar-seleccionadas"
                    >
                      Aprobar seleccionadas
                    </button>
                    <button type="button" className="primario" disabled={ocupado || motivoAprobar.trim().length < 5} onClick={() => aprobarDescubiertas()}>Aprobar todas</button>
                  </div>
                </div>
              )}
              {resVigilancia && <p role="status">{resVigilancia}</p>}
            </div>
          )}
          {vigilancia?.ultima_corrida && (
            <p className="chico">
              Última corrida: {textoEstadoCorrida(vigilancia.ultima_corrida.estado)} · {textoDisparadaPor(vigilancia.ultima_corrida.disparada_por)} · {new Date(vigilancia.ultima_corrida.iniciada_en).toLocaleString('es-CL')}
            </p>
          )}

          <h4>Estado de las fuentes {fuentes && <span className="chico">({fuentes.resumen.total} · {fuentes.resumen.con_alertas} con avisos)</span>}</h4>
          {fuentes && fuentes.fuentes.length === 0 && <p className="chico">Aún no hay fuentes. Descubre competidores o registra una web pública.</p>}
          {fuentes && fuentes.fuentes.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Competidor y fuente</th><th>Estado</th><th>Hoy</th><th>Avisos</th></tr></thead>
              <tbody>
                {paginaFuentesInfo.items.map((f) => {
                  const nivel = nivelMasAlto(f.alertas)
                  return (
                    <tr key={f.fuente_id}>
                      <td>
                        <strong>{f.competidor}</strong>
                        {' '}
                        <span className="ci-badge ci-b-teal">{textoTipoFuente(f)}</span>
                        <br />
                        <span className="chico">
                          {hrefUrlFuente(f)
                            ? <a className="enlace" href={hrefUrlFuente(f)} target="_blank" rel="noopener noreferrer">{etiquetaUrlFuente(f)}</a>
                            : etiquetaUrlFuente(f)}
                        </span>
                      </td>
                      <td><span className={`insignia ${nivel === 'ok' ? 'ok' : 'pendiente'}`}>{ETIQUETA_NIVEL[nivel]}</span><br /><span className="chico">{textoEstadoFuente(f.estado)}</span></td>
                      <td>{f.items_hoy} de {f.cuota_diaria_items}</td>
                      <td>{f.alertas.length === 0 ? <span className="chico">Sin avisos</span> : <ul className="lista">{f.alertas.map((a, i) => <li key={i}>{a.texto}</li>)}</ul>}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table></div>
          )}
          {fuentes && fuentes.fuentes.length > 0 && (
            <PaginacionCi info={paginaFuentesInfo} onCambiar={setPaginaFuentes} testId="paginacion-fuentes" />
          )}

          </>)}
          {hojaF === 'captura' && (<>
          {puedeGestionar && (
            <>
              <div className="panel" data-testid="panel-chillan" style={{ marginBottom: '.75rem' }}>
                <h4>Panel de cafeterías de Chillán</h4>
                <p className="chico">Nueve competidores directos verificados. La siembra es idempotente: no duplica si ya existen.</p>
                <button type="button" className="primario" disabled={ocupado} onClick={sembrarPanel} data-testid="sembrar-panel-chillan">
                  {ocupado ? 'Cargando…' : 'Cargar 9 cafeterías de Chillán'}
                </button>
                {panelChillan?.competidores?.length > 0 && (
                  <div className="tabla-scroll" style={{ marginTop: '.5rem' }}>
                    <table className="tabla">
                      <thead><tr><th>Cafetería</th><th>Dirección</th><th>Precios</th><th>Última captura</th></tr></thead>
                      <tbody>{panelChillan.competidores.map((c) => (
                        <tr key={c.clave || c.competidor_id}>
                          <td>
                            <button type="button" className="ci-link-comp" onClick={() => c.competidor_id && abrirFicha(c.competidor_id)}>{c.nombre}</button>
                            {c.cuenta_instagram ? <><br /><span className="chico">{c.cuenta_instagram}</span></> : null}
                          </td>
                          <td className="chico">{c.direccion}</td>
                          <td>{c.precios_capturados}</td>
                          <td className="chico">{c.ultimo_precio_en ? new Date(c.ultimo_precio_en).toLocaleString('es-CL') : 'Sin precios aún'}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="panel" data-testid="captura-rapida" style={{ marginBottom: '.75rem' }}>
                <h4>Captura rápida de carta o promoción</h4>
                <p className="chico">Pega texto, sube foto/PDF o usa URL/CSV. Revisa antes de guardar cuando uses imagen.</p>
                <div className="fila" style={{ gap: '.35rem', flexWrap: 'wrap', marginBottom: '.5rem' }}>
                  <button type="button" className={capturaModo === 'texto' ? 'primario' : ''} onClick={() => setCapturaModo('texto')}>Pegar texto</button>
                  <button type="button" className={capturaModo === 'imagen' ? 'primario' : ''} onClick={() => setCapturaModo('imagen')}>Subir foto o PDF</button>
                  <button type="button" className={capturaModo === 'url_csv' ? 'primario' : ''} onClick={() => setCapturaModo('url_csv')}>URL pública / CSV</button>
                </div>
                <label>Competidor
                  <select value={capturaCompetidor} onChange={(e) => setCapturaCompetidor(e.target.value)}>
                    <option value="">Elegir…</option>
                    {(panelChillan?.competidores || catalogo.competidores || []).map((c) => (
                      <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>
                    ))}
                  </select>
                </label>
                {(capturaModo === 'texto' || capturaModo === 'imagen') && (
                  <label>Canal
                    <select value={capturaCanal} onChange={(e) => setCapturaCanal(e.target.value)}>
                      <option value="carta_fisica">Carta física</option>
                      <option value="instagram">Instagram / story</option>
                      <option value="delivery">Delivery</option>
                      <option value="web">Web</option>
                    </select>
                  </label>
                )}
                {capturaModo === 'texto' && (
                  <form className="campos" onSubmit={capturaPorTexto}>
                    <label>Texto de carta o promoción
                      <textarea value={capturaTexto} onChange={(e) => setCapturaTexto(e.target.value)} rows={5}
                        placeholder={placeholderCaptura}
                        style={{ width: '100%', fontFamily: 'inherit' }} />
                    </label>
                    <button className="primario" disabled={ocupado || !capturaCompetidor || !capturaTexto.trim()} type="submit">Guardar precios del texto</button>
                  </form>
                )}
                {capturaModo === 'imagen' && (
                  <div className="campos">
                    <label>Foto o PDF de la carta
                      <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf"
                        onChange={(e) => leerArchivoCaptura(e.target.files?.[0] || null)} />
                    </label>
                    <div className="fila" style={{ flexWrap: 'wrap' }}>
                      <button type="button" disabled={ocupado || !capturaCompetidor || !capturaArchivo} onClick={vistaPreviaImagen}>Leer y previsualizar</button>
                      <button type="button" className="primario" disabled={ocupado || !capturaCompetidor || !capturaArchivo || !capturaPrevia?.items_con_precio}
                        onClick={confirmarImagen} data-testid="confirmar-captura-imagen">Confirmar y guardar</button>
                    </div>
                    {capturaPrevia?.vista_previa?.length > 0 && (
                      <ul className="lista" data-testid="previa-imagen">
                        {capturaPrevia.vista_previa.map((it, i) => (
                          <li key={i}><span className="chico">{textoEjemploPrecio({ producto: it.producto, variante: it.variante, precio_clp: it.precio_clp || 0, tipo_precio: it.tipo_precio })}{it.precio_clp == null ? ' · sin precio legible' : ''}</span></li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
                {capturaModo === 'url_csv' && (
                  <>
                    <h5>Alta de fuente web pública</h5>
                    <form className="campos" onSubmit={registrarFuenteWeb}>
                      <label>Competidor
                        <select required value={fuenteNueva.competidor_id} onChange={(e) => setFuenteNueva((x) => ({ ...x, competidor_id: e.target.value }))}>
                          <option value="">Elegir…</option>
                          {catalogo.competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
                        </select>
                      </label>
                      <label>URL HTTPS<input required value={fuenteNueva.url} placeholder="https://…" onChange={(e) => setFuenteNueva((x) => ({ ...x, url: e.target.value }))} /></label>
                      <label>Vigencia<input required type="date" value={fuenteNueva.vigencia_hasta} onChange={(e) => setFuenteNueva((x) => ({ ...x, vigencia_hasta: e.target.value }))} /></label>
                      <button className="primario" disabled={ocupado} type="submit">Registrar web pública</button>
                    </form>
                    <h5>Carga CSV de carta competidora</h5>
                    <p className="chico">Columnas: producto, precio; opcionales: tamaño, tipo, categoría, enlace. La fuente debe estar aprobada.</p>
                    <form className="campos" onSubmit={cargarCsv}>
                      <label>Fuente aprobada
                        <select required value={csvFuente} onChange={(e) => setCsvFuente(e.target.value)}>
                          <option value="">Elegir…</option>
                          {(catalogo.fuentes || []).filter((f) => f.estado === 'aprobada').map((f) => (
                            <option key={f.fuente_id} value={f.fuente_id}>{etiquetaUrlFuente(f)} ({textoTipoFuente(f)})</option>
                          ))}
                        </select>
                      </label>
                      <label>CSV<textarea value={csvTexto} onChange={(e) => setCsvTexto(e.target.value)} rows={5} placeholder={'producto,precio,tamaño\nProducto de la carta,3500,grande'} style={{ width: '100%', fontFamily: 'inherit' }} /></label>
                      <button className="primario" disabled={ocupado || !csvFuente || !csvTexto.trim()} type="submit">Cargar carta</button>
                    </form>
                  </>
                )}
              </div>

              <h4>Encontrar competidores por zona</h4>
              <form className="fila" onSubmit={descubrir}>
                <label>Zona<input value={zona} onChange={(e) => setZona(e.target.value)} maxLength={80} required /></label>
                <label>Categoría<input value={categoria} onChange={(e) => setCategoria(e.target.value)} maxLength={80} required list="cats-mercado" /></label>
                <datalist id="cats-mercado">
                  <option value="cafeteria" /><option value="panaderia" /><option value="pasteleria" /><option value="tienda_cafe" />
                </datalist>
                <button className="primario" disabled={ocupado}>{ocupado ? 'Buscando…' : 'Buscar'}</button>
              </form>
              <p className="chico">Usa datos abiertos. Las fuentes quedan pendientes hasta que otra persona las apruebe.</p>
            </>
          )}

          </>)}
          {hojaF === 'emparejar' && (<>
          <h4>Emparejar carta Fadwa y mercado</h4>
          <p className="chico">Sugerencias automáticas por similitud; la confirmación es humana y deja trazabilidad.</p>
          {emparejamientos && emparejamientos.emparejamientos.length === 0 && <p className="chico">Sin emparejamientos. Se generan al abrir esta vista si hay catálogo y carta.</p>}
          {emparejamientos && emparejamientos.emparejamientos.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Canónico</th><th>Producto Fadwa</th><th>Estado</th><th>Confianza</th><th /></tr></thead>
              <tbody>{emparejamientos.emparejamientos.map((e) => (
                <tr key={e.emparejamiento_id}>
                  <td><strong>{e.catalogo}</strong><div className="chico">{e.categoria}</div></td>
                  <td>{e.producto}{e.variante ? ` · ${e.variante}` : ''}</td>
                  <td><span className={`insignia ${e.estado === 'confirmado' ? 'ok' : 'pendiente'}`}>{textoEstadoEmpareje(e.estado)}</span></td>
                  <td className="chico">{Math.round(e.confianza * 100)} % · {e.origen}</td>
                  <td className="fila">
                    {puedeGestionar && e.estado === 'sugerido' && (
                      <>
                        <button type="button" className="primario" disabled={ocupado} onClick={() => confirmarEmp(e.emparejamiento_id, true)}>Confirmar</button>
                        <button type="button" disabled={ocupado} onClick={() => confirmarEmp(e.emparejamiento_id, false)}>Rechazar</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}</tbody>
            </table></div>
          )}

          </>)}
          {hojaF === 'historial' && (<>
          <h4>Historial de precios por competidor</h4>
          <div className="fila">
            <select aria-label="Competidor historial" value={elegido} onChange={(e) => verHistorial(e.target.value)}>
              <option value="">Elegir competidor…</option>
              {catalogo.competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
            </select>
            {elegido && <a className="boton" href={urlApi(`${BASE}/competidores/${encodeURIComponent(elegido)}/informe?formato=csv`)} data-testid="exportar-informe">Descargar para planilla</a>}
            {elegido && <button type="button" onClick={() => abrirFicha(elegido)}>Ver ficha</button>}
          </div>
          {historial && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Producto</th><th>Precio</th><th>Tipo</th><th>Fecha</th><th>Confianza</th></tr></thead>
              <tbody>{historial.serie.map((p) => (
                <tr key={p.precio_id}>
                  <td>{p.nombre_original || p.producto}{p.variante ? ` · ${p.variante}` : ''}</td>
                  <td>{pesos(p.precio_clp)}</td>
                  <td>{textoTipoPrecio(p.tipo_precio)}</td>
                  <td className="chico">{new Date(p.observado_en).toLocaleString('es-CL')}</td>
                  <td className="chico">{Math.round(p.confianza * 100)} %</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
          {contacto && (
            <div data-testid="contacto-competidor" style={{ marginTop: '1rem' }}>
              <h4>Contacto del negocio</h4>
              {contacto.vacio
                ? <p className="chico">Aún no se capturó contacto de este negocio: se completa cuando se lee su sitio aprobado.</p>
                : <ul className="lista">{lineasContacto(contacto).map((l, i) => <li key={i}><span>{l}</span></li>)}</ul>}
              <p className="chico">{contacto.nota}</p>
            </div>
          )}
          {actividad && (
            <div data-testid="actividad-competidor" style={{ marginTop: '1rem' }}>
              <h4>Actividad en redes (últimos 30 días)</h4>
              {actividad.frecuencia.muestra_insuficiente
                ? <p className="chico">Muestra insuficiente: {actividad.frecuencia.publicaciones} de {actividad.frecuencia.minimo} publicaciones necesarias. Se completa a medida que el sistema revisa sus cuentas aprobadas.</p>
                : <><p><strong>Cuándo publica:</strong></p><ul className="lista">{actividad.frecuencia.mejores_tramos.map((t, i) => <li key={i}><span>{textoTramo(t)}</span></li>)}</ul></>}
              {actividad.hashtags.length > 0 && <><p><strong>Hashtags más usados:</strong></p><ul className="lista">{actividad.hashtags.map((h) => <li key={h.hashtag}><span>{textoHashtag(h)}</span></li>)}</ul></>}
              {actividad.interaccion.publicaciones_con_dato > 0 && <p className="chico">Interacción pública total: {actividad.interaccion.total} en {actividad.interaccion.publicaciones_con_dato} publicaciones (indicador, no ventas). {actividad.interaccion.nota_temas}</p>}
              <p className="chico">{actividad.nota}</p>
            </div>
          )}

          </>)}
          {hojaF === 'decisiones' && (<>
          <details className="ci-decisiones-compact" data-testid="radar-decisiones">
            <summary>Decisiones comerciales</summary>
            <p className="chico">Propuestas listas para aprobar, ejecutar y medir. No cambian precios solas.</p>
            {decisiones?.kpis && (
              <ul className="lista" data-testid="kpis-ciclo">
                <li><span>Margen neto estimado / mes (sin IVA)</span><strong>{decisiones.kpis.impacto_estimado_mensual_clp ? pesos(decisiones.kpis.impacto_estimado_mensual_clp) : '—'}</strong></li>
                <li><span>RevPASH en horas valle</span><strong>{decisiones.kpis.revpash_horas_valle_clp != null ? pesos(decisiones.kpis.revpash_horas_valle_clp) : '—'}</strong></li>
                <li><span>Socios recuperables</span><strong>{decisiones.kpis.socios_recuperables_count ?? 0}</strong></li>
                <li><span>Panel Chillán cubierto</span><strong>{textoCoberturaPanel(decisiones.kpis.cobertura_panel_chillan)}</strong></li>
              </ul>
            )}
            {puedeGestionar && (
              <div className="fila" style={{ flexWrap: 'wrap', marginBottom: '.75rem' }}>
                <button type="button" className="primario" disabled={ocupado} onClick={actualizarDecisiones} data-testid="actualizar-decisiones">
                  {ocupado ? 'Actualizando…' : 'Actualizar decisiones'}
                </button>
              </div>
            )}
            {(!decisiones || decisiones.decisiones.length === 0) && (
              <p className="chico">Aún no hay decisiones. Carga el panel de Chillán, captura una carta y pulsa «Actualizar decisiones».</p>
            )}
            {(decisiones?.decisiones || []).map((d) => (
              <article key={d.decision_id} className="panel" data-testid={`decision-${d.decision_id}`} style={{ marginBottom: '.75rem' }}>
                <div className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
                  <h4 style={{ margin: 0 }}>{d.titulo}</h4>
                  <span className="fila" style={{ gap: '.35rem' }}>
                    <span className="insignia pendiente">{textoTipoDecision(d.tipo)}</span>
                    <span className={`insignia ${d.estado === 'medida' || d.estado === 'aprobada' || d.estado === 'en_ejecucion' ? 'ok' : 'pendiente'}`}>{textoEstadoDecision(d.estado)}</span>
                  </span>
                </div>
                <p className="chico">{d.resumen}</p>
                <p><strong>Acción:</strong> {d.accion_sugerida}</p>
                <p><strong>Margen estimado:</strong> {textoImpactoDecision(d)}</p>
                {evidenciaDecisionLineas(d).length > 0 && (
                  <ul className="lista">{evidenciaDecisionLineas(d).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>
                )}
                {d.resultado_real && (
                  <p className="chico" data-testid="resultado-real">
                    Resultado: {d.resultado_real.socios_que_volvieron_30d != null
                      ? `${d.resultado_real.socios_que_volvieron_30d} socios volvieron en 30 días`
                      : d.resultado_real.delta_venta_franja_clp != null
                        ? `Variación de venta en franja ${pesos(d.resultado_real.delta_venta_franja_clp)}`
                        : d.resultado_real.unidades_post != null
                          ? `${d.resultado_real.unidades_post} unidades posteriores`
                          : 'medido'}
                  </p>
                )}
                {puedeGestionar && (
                  <div className="fila" style={{ flexWrap: 'wrap' }}>
                    {d.estado === 'propuesta' && (
                      <>
                        <button type="button" className="primario" disabled={ocupado} onClick={() => cambiarEstadoDecision(d.decision_id, 'aprobada')} data-testid={`aprobar-${d.decision_id}`}>Aprobar</button>
                        <button type="button" className="peligro" disabled={ocupado} onClick={() => cambiarEstadoDecision(d.decision_id, 'descartada', 'Descartada desde el panel')}>Descartar</button>
                      </>
                    )}
                    {d.estado === 'aprobada' && (
                      <>
                        <button type="button" className="primario" disabled={ocupado} onClick={() => cambiarEstadoDecision(d.decision_id, 'en_ejecucion')} data-testid={`ejecutar-${d.decision_id}`}>Pasar a ejecución</button>
                        <button type="button" className="peligro" disabled={ocupado} onClick={() => cambiarEstadoDecision(d.decision_id, 'descartada', 'Descartada desde el panel')}>Descartar</button>
                      </>
                    )}
                    {d.estado === 'en_ejecucion' && (
                      <>
                        <button type="button" className="primario" disabled={ocupado} onClick={() => medirDecision(d.decision_id)} data-testid={`medir-${d.decision_id}`}>Medir resultado</button>
                        <button type="button" className="peligro" disabled={ocupado} onClick={() => cambiarEstadoDecision(d.decision_id, 'descartada', 'Descartada desde el panel')}>Descartar</button>
                      </>
                    )}
                    {d.tipo === 'reactivacion_club' && (
                      <>
                        <button type="button" disabled={ocupado} onClick={() => verSocios(d.decision_id)} data-testid={`audiencia-${d.decision_id}`}>Ver socios</button>
                        <a className="boton" href={urlApi(`${BASE}/radar/decisiones/${encodeURIComponent(d.decision_id)}/audiencia?formato=csv`)} data-testid={`csv-${d.decision_id}`}>Exportar CSV</a>
                      </>
                    )}
                  </div>
                )}
              </article>
            ))}
            {audiencia && (
              <div className="panel" data-testid="audiencia-club">
                <h4>Socios elegibles ({audiencia.total})</h4>
                <p className="chico">Se respetó la exclusión de campañas. Listos para contactar o exportar.</p>
                <div className="tabla-scroll"><table className="tabla">
                  <thead><tr><th>Nombre</th><th>Nivel</th><th>Días sin visita</th><th>Puntos</th><th>Canal</th></tr></thead>
                  <tbody>{(audiencia.socios || []).map((s) => (
                    <tr key={s.socio_id}>
                      <td>{s.nombre}</td><td>{s.nivel}</td><td>{s.dias_sin_visita ?? '—'}</td>
                      <td>{s.saldo_puntos}</td>
                      <td>{s.canal_habilitado === 'whatsapp' ? 'WhatsApp' : s.canal_habilitado === 'correo' ? 'Correo' : 'Otro'}</td>
                    </tr>
                  ))}</tbody>
                </table></div>
              </div>
            )}
          </details>
          </>)}
        </section>
      )}

      {sugerencia && (
        <div className="ci-modal-fondo" role="dialog" aria-modal="true" aria-labelledby="titulo-aplicar" data-testid="modal-aplicar">
          <form className="ci-modal" onSubmit={confirmarSugerencia} data-testid="aplicar-sugerencia">
            <h3 id="titulo-aplicar">Aplicar sugerencia</h3>
            <p>{textoAplicarSugerencia(sugerencia, Number.isInteger(precioNum) ? precioNum : sugerencia.precio_sugerido_clp)}</p>
            <p className="chico">{textoBrechaSugerida(Number.isInteger(precioNum) ? precioNum : sugerencia.precio_sugerido_clp, sugerencia.mediana_mercado_clp)}</p>
            <p className="chico">{textoImpactoSugerido(Number.isInteger(precioNum) ? precioNum : sugerencia.precio_sugerido_clp, sugerencia.mediana_mercado_clp, sugerencia.unidades_vendidas_30d)}</p>
            <label>Precio a aplicar (CLP)
              <input type="number" min="1" step="1" required value={precioAplicar} onChange={(e) => setPrecioAplicar(e.target.value)} />
            </label>
            <label>Motivo
              <input value={motivoAplicar} onChange={(e) => setMotivoAplicar(e.target.value)} maxLength={300} />
            </label>
            <p className="chico">Esta acción cambia el precio en la carta operativa de la sucursal.</p>
            <div className="fila" style={{ flexWrap: 'wrap' }}>
              <button type="submit" className="primario" disabled={ocupado}>Confirmar y aplicar</button>
              <button type="button" disabled={ocupado} onClick={() => setSugerencia(null)}>Cancelar</button>
            </div>
          </form>
        </div>
      )}

      {ficha && (
        <div className="ci-ficha-fondo" data-testid="ficha-competidor">
          <aside className="ci-ficha" role="dialog" aria-modal="true" aria-labelledby="titulo-ficha">
            <div className="fila" style={{ justifyContent: 'space-between' }}>
              <h3 id="titulo-ficha">Ficha · {ficha?.competidor?.nombre || 'Competidor'}</h3>
              <button type="button" onClick={() => abrirFicha(null)} data-testid="cerrar-ficha">Cerrar</button>
            </div>
            <>
                <p className="chico">{ficha.competidor?.direccion || 'Sin dirección'} · {textoDistanciaCompetidor(ficha.competidor)}</p>
                {ficha.competidor?.url_publica && <p className="chico"><a href={ficha.competidor.url_publica} target="_blank" rel="noopener noreferrer">Sitio público</a></p>}
                <h4>Estrategia de precios</h4>
                <p><strong>{textoClasificacionEstrategia(ficha.estrategia_precios?.clasificacion)}</strong></p>
                <p className="chico">Índice vs Fadwa: {ficha.estrategia_precios?.indice_vs_fadwa != null ? String(ficha.estrategia_precios.indice_vs_fadwa).replace('.', ',') : '—'} · {ficha.estrategia_precios?.productos_comparados || 0} productos comparados</p>
                <p className="chico">Promos 45 días: {ficha.estrategia_precios?.promos_45d ?? 0} · precios regulares: {ficha.estrategia_precios?.precios_regulares_45d ?? 0}</p>
                {(ficha.estrategia_precios?.comparaciones || []).slice(0, 8).map((c) => (
                  <p key={c.producto_id} className="chico">{c.producto}: Fadwa {pesos(c.precio_fadwa_clp)} · ellos {pesos(c.precio_competidor_clp)} · {textoParidad(c.brecha_pct)}</p>
                ))}
                <h4>Movimientos de precio</h4>
                <p className="chico">Variación promedio: {textoVariacion(ficha.movimientos_precio?.variacion_promedio_pct)}</p>
                {(ficha.movimientos_precio?.subidas || []).length === 0 && (ficha.movimientos_precio?.bajadas || []).length === 0 && (
                  <p className="chico">Sin alzas ni bajas reales en 90 días.</p>
                )}
                <ul className="lista">
                  {(ficha.movimientos_precio?.subidas || []).map((c, i) => (
                    <li key={`s${i}`}><span className="chico">{c.producto}: {pesos(c.precio_anterior_clp)} → {pesos(c.precio_nuevo_clp)} ({textoVariacion(c.variacion_pct)})</span></li>
                  ))}
                  {(ficha.movimientos_precio?.bajadas || []).map((c, i) => (
                    <li key={`b${i}`}><span className="chico">{c.producto}: {pesos(c.precio_anterior_clp)} → {pesos(c.precio_nuevo_clp)} ({textoVariacion(c.variacion_pct)})</span></li>
                  ))}
                </ul>
                <p className="chico">{ficha.movimientos_precio?.nota}</p>
                <h4>Qué aprender</h4>
                {(ficha.aprender?.categorias_fuertes || []).length > 0 && (
                  <p className="chico">Categorías fuertes: {ficha.aprender.categorias_fuertes.map((c) => `${c.categoria} (${c.productos})`).join(', ')}</p>
                )}
                {(ficha.aprender?.productos_que_fadwa_no_tiene || []).length > 0 && (
                  <>
                    <p className="chico">Productos que Fadwa no tiene:</p>
                    <ul className="lista">{ficha.aprender.productos_que_fadwa_no_tiene.slice(0, 8).map((p, i) => (
                      <li key={i}><span className="chico">{p.producto} · {p.categoria} · {pesos(p.precio_clp)}</span></li>
                    ))}</ul>
                  </>
                )}
                <p className="chico">OSINT 60 días: {ficha.aprender?.frecuencia_osint?.posts || 0} posts, {ficha.aprender?.frecuencia_osint?.comentarios || 0} comentarios, {ficha.aprender?.frecuencia_osint?.promos || 0} promos.</p>
                {(ficha.aprender?.temas_positivos || []).length > 0 && (
                  <p className="chico">Temas positivos: {ficha.aprender.temas_positivos.map((t) => t.tema).join(', ')}</p>
                )}
                {(ficha.aprender?.temas_negativos_oportunidad || []).length > 0 && (
                  <p className="chico">Quejas útiles: {ficha.aprender.temas_negativos_oportunidad.map((t) => t.tema).join(', ')}</p>
                )}
                <p className="chico">{ficha.nota}</p>
            </>
          </aside>
        </div>
      )}
    </div>
  )
}
