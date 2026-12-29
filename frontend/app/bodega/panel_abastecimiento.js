'use client'

import { useEffect, useState, useCallback } from 'react'
import { api } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { paginar } from '../../lib/paginar.js'
import { Paginacion } from '../../lib/Paginacion.js'
import {
  claseBadgeStock, textoChipProveedor, textoCantidadCompra,
  cantidadCompraParaPayload,
  textoDesbloqueaProductos, textoListaCompraWhatsApp,
  chipsDondeComprar, etiquetaEstadoInsumo, etiquetaEstadoInsumoCorta,
  chipsResumenListaCompra, filtrarItemsListaCompra,
  textoCoberturaDias, textoSyncAuto, paradasRutaCompra, documentoListaCompraHtml,
} from '../../lib/competencia.js'
import { imprimirHtmlAislado } from '../../lib/voucher_imprimible.js'

const BASE_MERCADO = '/cafeteria/mercado'
const POR_PAGINA_INSUMO = 10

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

export function PanelAbastecimiento({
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
  const [paginaInsumo, setPaginaInsumo] = useState(1)

  const items = panel?.items || []
  const conProv = (panel?.resumen?.con_proveedor ?? panel?.resumen?.con_mejor_proveedor) || 0
  const sinProv = panel?.resumen?.sin_proveedor ?? Math.max(0, items.length - conProv)
  const chipsCab = chipsResumenListaCompra(panel)
  const filtrados = filtrarItemsListaCompra(items, { filtro, busqueda })
  const paginaInfo = paginar(filtrados, paginaInsumo, POR_PAGINA_INSUMO)
  const visibles = paginaInfo.items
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
    setPaginaInsumo(1)
  }, [filtro, busqueda])

  useEffect(() => {
    if (!visibles.length) {
      if (!filtrados.length) setSeleccionadoId(null)
      return
    }
    if (!visibles.some((it) => it.insumo_id === seleccionadoId)) {
      setSeleccionadoId(visibles[0].insumo_id)
    }
  }, [visibles, filtrados.length, seleccionadoId])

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

  const seleccionado = filtrados.find((it) => it.insumo_id === seleccionadoId)
    || visibles[0]
    || filtrados[0]
    || null
  const paradaActiva = paradas.find((p) => p.parada_id === paradaId) || paradas[0] || null

  function copiarWhatsApp() {
    const txt = textoListaCompraWhatsApp(panel, { local: localNombre || 'Chillán' })
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(txt).catch(() => {})
    }
  }

  function imprimirListaCompra() {
    const logoAbs = typeof window !== 'undefined'
      ? new URL('/logo-fadwa.png', window.location.origin).href
      : '/logo-fadwa.png'
    // documentoListaCompraHtml pone <title>Lista-de-compra-Fadwa-YYYY-MM-DD</title>
    // (hora Chile) para que el PDF se guarde con fecha; Emitido va en cabecera/pie.
    const html = documentoListaCompraHtml(panel, {
      local: localNombre || 'Chillán',
      logoUrl: logoAbs,
    })
    imprimirHtmlAislado(html)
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
              onClick={imprimirListaCompra}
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
                {visibles.map((item) => {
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
            <div data-testid="paginacion-lista-compra-insumo">
              <Paginacion info={paginaInfo} onCambiar={setPaginaInsumo} />
            </div>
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

/** Contenedor operativo: carga el radar de compra y monta el panel en Bodega › Compras. */
export function VistaAbastecimiento({ sucursal, puedeGestionar = false, onInventarioCambiado }) {
  const [panel, setPanel] = useState(null)
  const [aviso, setAviso] = useState('')
  const [resultado, setResultado] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [osmPorInsumo, setOsmPorInsumo] = useState({})
  const [sinRed, setSinRed] = useState(false)

  const cargar = useCallback(async () => {
    if (!sucursal) return
    try {
      const r = await api(`${BASE_MERCADO}/radar/abastecimiento?sucursal_id=${encodeURIComponent(sucursal)}&dias_cobertura=7`)
      setSinRed(false)
      if (r.estado === 200) setPanel(r.datos)
      else setAviso(mensajeError(r.estado, r.datos))
    } catch {
      setSinRed(true)
    }
  }, [sucursal])

  useEffect(() => { cargar() }, [cargar])

  async function prepararOrdenCompra(item) {
    if (!item?.mejor_proveedor?.proveedor_id) {
      setAviso('No hay proveedor con precio histórico para este insumo.')
      return
    }
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(
        `${BASE_MERCADO}/radar/abastecimiento/preparar-orden?sucursal_id=${encodeURIComponent(sucursal)}`,
        {
          metodo: 'POST',
          cuerpo: {
            proveedor_id: item.mejor_proveedor.proveedor_id,
            lineas: [{
              insumo_id: item.insumo_id,
              cantidad: cantidadCompraParaPayload(item),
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
        `${BASE_MERCADO}/radar/abastecimiento/preparar-ordenes-lote?sucursal_id=${encodeURIComponent(sucursal)}`,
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
        `${BASE_MERCADO}/radar/abastecimiento/donde-comprar?sucursal_id=${encodeURIComponent(sucursal)}&q=${q}&incluir_osm=true`,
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
        `${BASE_MERCADO}/radar/abastecimiento/conteo-rapido?sucursal_id=${encodeURIComponent(sucursal)}`,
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
        onInventarioCambiado?.()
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
        cantidad: cantidadCompraParaPayload(it),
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
        `${BASE_MERCADO}/radar/abastecimiento/ingresar-comprados?sucursal_id=${encodeURIComponent(sucursal)}`,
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
        onInventarioCambiado?.()
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } finally {
      setOcupado(false)
    }
  }

  return (
    <div className="bloque ci-abastecimiento-host" data-testid="vista-abastecimiento-bodega">
      {sinRed && <div className="aviso error" role="status">Sin conexión con el sistema. Lo que ves puede estar desactualizado.</div>}
      {aviso && <div className="aviso error" role="alert">{aviso}</div>}
      {resultado && <p role="status" className="chico">{resultado}</p>}
      {!panel && !aviso && !sinRed && <p className="chico">Cargando lista de compra…</p>}
      <PanelAbastecimiento
        panel={panel}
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
    </div>
  )
}
