'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import 'leaflet/dist/leaflet.css'
import {
  textoSemaforo, textoDistanciaCompetidor, textoIndicePrecio,
} from '../../lib/competencia.js'

const DEFAULT_LAT = -36.612842
const DEFAULT_LNG = -72.097311
const ANILLOS_M = [300, 600, 1000, 2000]

/** Capas base verificadas (sin watermark ni API key). */
const CAPAS_BASE = {
  osm: {
    id: 'osm',
    label: 'Calles OSM',
    url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: '© OpenStreetMap',
    maxZoom: 19,
  },
  esri_calles: {
    id: 'esri_calles',
    label: 'Esri Calles',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
    attribution: '© Esri',
    maxZoom: 19,
  },
  esri_sat: {
    id: 'esri_sat',
    label: 'Satélite Esri',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: '© Esri',
    maxZoom: 19,
  },
}

const COLOR_SEMAFORO = {
  rojo: '#c8523f',
  amarillo: '#c99a2e',
  verde: '#3f8a5c',
  sin_dato: '#8a7d72',
}

function colorPin(semaforo) {
  return COLOR_SEMAFORO[semaforo] || COLOR_SEMAFORO.sin_dato
}

function etiquetaRadio(m) {
  return m >= 1000 ? `${m / 1000} km` : `${m} m`
}

function claseAmenaza(semaforo) {
  if (semaforo === 'rojo') return 'ci-b-down'
  if (semaforo === 'amarillo') return 'ci-b-flat'
  if (semaforo === 'verde') return 'ci-b-up'
  return 'ci-b-flat'
}

function textoAmenaza(semaforo) {
  if (semaforo === 'rojo') return 'Amenaza alta'
  if (semaforo === 'amarillo') return 'Amenaza media'
  if (semaforo === 'verde') return 'Amenaza baja'
  return textoSemaforo(semaforo)
}

function coordsValidas(lat, lng) {
  const la = Number(lat)
  const lo = Number(lng)
  if (!Number.isFinite(la) || !Number.isFinite(lo)) return null
  if (la < -90 || la > 90 || lo < -180 || lo > 180) return null
  return [la, lo]
}

function htmlPinCompetidor({ color, seleccionado, osm }) {
  const clases = [
    'ci-pin',
    'ci-pin-dot',
    seleccionado ? 'ci-pin-sel' : '',
    osm ? 'ci-pin-osm' : '',
  ].filter(Boolean).join(' ')
  const bg = osm && !color ? '' : `background:${color || '#9bb4d0'};`
  return `<div class="${clases}" style="${bg}" aria-hidden="true"></div>`
}

export function MapaCompetenciaLeaflet({
  ancla,
  competidores = [],
  descubrimientos = [],
  radioMax = 2000,
  seleccionado = null,
  onSeleccionar,
  onTilesFallo,
  onCambiarRadio,
  radios = ANILLOS_M,
  puedeDescubrir = false,
  ocupado = false,
  onDescubrir,
  activo = true,
}) {
  const hostRef = useRef(null)
  const mapRef = useRef(null)
  const layerRef = useRef(null)
  const leafletRef = useRef(null)
  const marcadoresRef = useRef(new Map())
  const hallazgosRef = useRef(new Map())
  const anillosRef = useRef([])
  const fadwaRef = useRef(null)
  const onTilesFalloRef = useRef(onTilesFallo)
  const onSeleccionarRef = useRef(onSeleccionar)
  const [avisoTiles, setAvisoTiles] = useState(false)
  const [mapaListo, setMapaListo] = useState(false)
  const [capaId, setCapaId] = useState('osm')

  onTilesFalloRef.current = onTilesFallo
  onSeleccionarRef.current = onSeleccionar

  const centro = useMemo(() => ({
    lat: ancla?.latitud ?? DEFAULT_LAT,
    lng: ancla?.longitud ?? DEFAULT_LNG,
  }), [ancla?.latitud, ancla?.longitud])

  const visibles = useMemo(() => {
    const list = (competidores || []).filter((c) => {
      const coords = coordsValidas(c.latitud ?? c.lat, c.longitud ?? c.lng)
      if (!coords) return false
      if (radioMax == null || c.distancia_m == null) return true
      return c.distancia_m <= radioMax
    }).map((c) => {
      const [lat, lng] = coordsValidas(c.latitud ?? c.lat, c.longitud ?? c.lng)
      return { ...c, latitud: lat, longitud: lng }
    })
    return [...list].sort((a, b) => (a.distancia_m ?? 1e9) - (b.distancia_m ?? 1e9))
  }, [competidores, radioMax])

  const hallazgos = useMemo(() => {
    const idsPanel = new Set((competidores || []).map((c) => c.competidor_id).filter(Boolean))
    const vistos = new Set()
    const list = []
    for (const d of descubrimientos || []) {
      const coords = coordsValidas(d.latitud ?? d.lat, d.longitud ?? d.lng)
      if (!coords) continue
      if (d.competidor_id && idsPanel.has(d.competidor_id)) continue
      if (radioMax != null && d.distancia_m != null && d.distancia_m > radioMax) continue
      const id = d.competidor_id || d.osm_id || d.nombre
      if (!id || vistos.has(id)) continue
      vistos.add(id)
      list.push({ ...d, latitud: coords[0], longitud: coords[1], _pinId: String(id) })
    }
    return list
  }, [descubrimientos, competidores, radioMax])

  const ficha = useMemo(() => (
    (competidores || []).find((c) => c.competidor_id === seleccionado)
    || visibles[0]
    || null
  ), [competidores, seleccionado, visibles])

  useEffect(() => {
    if (!hostRef.current) return undefined
    let cancelado = false
    let erroresTiles = 0

    ;(async () => {
      const L = (await import('leaflet')).default
      if (cancelado || !hostRef.current) return
      leafletRef.current = L

      if (mapRef.current) {
        mapRef.current.remove()
        mapRef.current = null
      }

      const map = L.map(hostRef.current, {
        center: [centro.lat, centro.lng],
        zoom: 14,
        zoomControl: true,
        scrollWheelZoom: false,
      })
      mapRef.current = map

      requestAnimationFrame(() => {
        try { map.invalidateSize(true) } catch { /* noop */ }
      })
      setTimeout(() => {
        try { map.invalidateSize(true) } catch { /* noop */ }
      }, 120)

      const montarCapa = (def, { esFallback = false } = {}) => {
        const capa = L.tileLayer(def.url, {
          attribution: def.attribution,
          maxZoom: def.maxZoom,
          crossOrigin: true,
        })
        capa.on('tileerror', () => {
          erroresTiles += 1
          if (!esFallback && layerRef.current === capa && erroresTiles >= 6) {
            try { map.removeLayer(capa) } catch { /* noop */ }
            const fb = CAPAS_BASE.esri_calles
            const esri = montarCapa(fb, { esFallback: true })
            esri.addTo(map)
            layerRef.current = esri
            setCapaId(fb.id)
          } else if (esFallback && erroresTiles >= 12) {
            setAvisoTiles(true)
            onTilesFalloRef.current?.()
          }
        })
        return capa
      }

      const primaria = CAPAS_BASE.osm
      const capa = montarCapa(primaria)
      capa.addTo(map)
      layerRef.current = capa
      setCapaId(primaria.id)

      const fadwaIcon = L.divIcon({
        className: 'ci-pin-wrap leaflet-div-icon',
        html: '<div class="ci-pin ci-pin-fad" aria-hidden="true"></div>',
        iconSize: [40, 40],
        iconAnchor: [20, 40],
      })
      fadwaRef.current = L.marker([centro.lat, centro.lng], {
        icon: fadwaIcon,
        zIndexOffset: 1200,
        interactive: false,
      }).addTo(map).bindTooltip(ancla?.nombre || 'Cafetería Fadwa', {
        direction: 'right',
        offset: [18, -18],
      })

      setMapaListo(true)
    })()

    return () => {
      cancelado = true
      setMapaListo(false)
      for (const m of marcadoresRef.current.values()) {
        try { m.remove() } catch { /* noop */ }
      }
      for (const m of hallazgosRef.current.values()) {
        try { m.remove() } catch { /* noop */ }
      }
      marcadoresRef.current.clear()
      hallazgosRef.current.clear()
      anillosRef.current.forEach((x) => { try { x.remove() } catch { /* noop */ } })
      anillosRef.current = []
      fadwaRef.current = null
      layerRef.current = null
      leafletRef.current = null
      if (mapRef.current) {
        mapRef.current.remove()
        mapRef.current = null
      }
    }
    // Callbacks van por ref: no remontan el mapa en cada render del padre.
  }, [centro.lat, centro.lng, ancla?.nombre])

  useEffect(() => {
    if (!activo) return undefined
    const map = mapRef.current
    if (!map) return undefined
    const invalidar = () => {
      try { map.invalidateSize(true) } catch { /* noop */ }
    }
    const t1 = window.setTimeout(invalidar, 80)
    const t2 = window.setTimeout(invalidar, 320)
    return () => {
      window.clearTimeout(t1)
      window.clearTimeout(t2)
    }
  }, [activo, mapaListo, radioMax])

  useEffect(() => {
    const map = mapRef.current
    const L = leafletRef.current
    if (!map || !L || !mapaListo) return

    const def = CAPAS_BASE[capaId] || CAPAS_BASE.osm
    const actualUrl = layerRef.current?.getAttribution
      && layerRef.current?._url
    if (actualUrl === def.url) return

    if (layerRef.current) {
      try { map.removeLayer(layerRef.current) } catch { /* noop */ }
    }
    let errores = 0
    const capa = L.tileLayer(def.url, {
      attribution: def.attribution,
      maxZoom: def.maxZoom,
      crossOrigin: true,
    })
    if (def.id === 'osm') {
      capa.on('tileerror', () => {
        errores += 1
        if (errores >= 6 && layerRef.current === capa) {
          try { map.removeLayer(capa) } catch { /* noop */ }
          setCapaId('esri_calles')
        }
      })
    }
    capa.addTo(map)
    layerRef.current = capa
  }, [capaId, mapaListo])

  useEffect(() => {
    const map = mapRef.current
    const L = leafletRef.current
    if (!map || !L || !mapaListo) return undefined

    anillosRef.current.forEach((x) => { try { x.remove() } catch { /* noop */ } })
    anillosRef.current = []
    ANILLOS_M.forEach((r, i) => {
      const activoAnillo = r <= (radioMax || 2000)
      const circle = L.circle([centro.lat, centro.lng], {
        radius: r,
        color: '#b69143',
        weight: activoAnillo ? 2 : 1,
        opacity: activoAnillo ? 0.85 : 0.35,
        dashArray: i % 2 ? '2 6' : '8 6',
        fillColor: '#307f80',
        fillOpacity: activoAnillo ? (0.04 + (i === 0 ? 0.04 : 0)) : 0.01,
        interactive: false,
        pane: 'overlayPane',
      }).addTo(map)
      const sur = L.latLng(centro.lat, centro.lng).toBounds(r * 2).getSouth()
      const label = L.marker([sur, centro.lng], {
        icon: L.divIcon({
          className: 'ci-ringlab-wrap leaflet-div-icon',
          html: `<span class="ci-ringlab">${etiquetaRadio(r)}</span>`,
          iconSize: [48, 18],
          iconAnchor: [24, 9],
        }),
        interactive: false,
        zIndexOffset: 50,
      }).addTo(map)
      anillosRef.current.push(circle, label)
    })

    const vivos = new Set()
    visibles.forEach((c) => {
      const id = c.competidor_id
      if (id == null) return
      vivos.add(id)
      const sel = seleccionado === id
        || (!seleccionado && ficha?.competidor_id === id)
      const html = htmlPinCompetidor({
        color: colorPin(c.semaforo),
        seleccionado: sel,
      })
      const icon = L.divIcon({
        className: 'ci-pin-wrap leaflet-div-icon',
        html,
        iconSize: [28, 28],
        iconAnchor: [14, 14],
      })
      let m = marcadoresRef.current.get(id)
      if (!m) {
        m = L.marker([c.latitud, c.longitud], {
          icon,
          zIndexOffset: sel ? 900 : 400,
          riseOnHover: true,
        })
        m.on('click', () => onSeleccionarRef.current?.(id))
        m.addTo(map)
        marcadoresRef.current.set(id, m)
      } else {
        m.setLatLng([c.latitud, c.longitud])
        m.setIcon(icon)
        m.setZIndexOffset(sel ? 900 : 400)
        if (!map.hasLayer(m)) m.addTo(map)
      }
      const dist = c.distancia_m != null
        ? `${Number(c.distancia_m).toLocaleString('es-CL')} m`
        : 'sin distancia'
      m.bindTooltip(`${c.nombre} · ${dist}`, { direction: 'top', opacity: 0.95 })
    })
    for (const [id, m] of [...marcadoresRef.current.entries()]) {
      if (!vivos.has(id)) {
        m.remove()
        marcadoresRef.current.delete(id)
      }
    }

    const vivosHallazgo = new Set()
    hallazgos.forEach((d) => {
      vivosHallazgo.add(d._pinId)
      const monitoreado = d.estado_mapa === 'monitoreado' || d.ya_registrado
      const html = monitoreado
        ? htmlPinCompetidor({ color: colorPin(d.semaforo), seleccionado: false })
        : htmlPinCompetidor({ color: '#9bb4d0', seleccionado: false, osm: true })
      const icon = L.divIcon({
        className: 'ci-pin-wrap leaflet-div-icon',
        html,
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      })
      let m = hallazgosRef.current.get(d._pinId)
      if (!m) {
        m = L.marker([d.latitud, d.longitud], {
          icon,
          zIndexOffset: 300,
          riseOnHover: true,
        })
        m.on('click', () => onSeleccionarRef.current?.(d.competidor_id || d._pinId))
        m.addTo(map)
        hallazgosRef.current.set(d._pinId, m)
      } else {
        m.setLatLng([d.latitud, d.longitud])
        m.setIcon(icon)
        if (!map.hasLayer(m)) m.addTo(map)
      }
      const dist = d.distancia_m != null
        ? `${Number(d.distancia_m).toLocaleString('es-CL')} m`
        : 'OSM'
      const estado = monitoreado ? 'Monitoreado' : 'Hallazgo OSM'
      m.bindTooltip(`${d.nombre} · ${dist} · ${estado}`, { direction: 'top', opacity: 0.95 })
    })
    for (const [id, m] of [...hallazgosRef.current.entries()]) {
      if (!vivosHallazgo.has(id)) {
        m.remove()
        hallazgosRef.current.delete(id)
      }
    }

    const radioActivo = radioMax || 2000
    try {
      const bounds = L.latLng(centro.lat, centro.lng).toBounds(radioActivo * 2)
      map.fitBounds(bounds, { padding: [28, 28], maxZoom: 16, animate: false })
      map.invalidateSize(true)
    } catch { /* noop */ }

    return undefined
  }, [
    centro.lat, centro.lng, mapaListo, visibles, seleccionado,
    radioMax, ficha?.competidor_id, hallazgos,
  ])

  return (
    <div className="ci-mapa-layout" data-testid="mapa-leaflet-chillan">
      <div className="ci-mapa-host">
        {avisoTiles && (
          <p className="ci-mapa-aviso-tiles chico" role="status">
            Algunas capas del mapa tardan en cargar. El mapa sigue disponible; puedes cambiar de capa o usar el radar SVG opcional.
          </p>
        )}
        <div className="ci-mapa-capas" role="group" aria-label="Capa del mapa" data-testid="selector-capa-mapa">
          {Object.values(CAPAS_BASE).map((c) => (
            <button
              key={c.id}
              type="button"
              className={capaId === c.id ? 'on' : ''}
              onClick={() => setCapaId(c.id)}
            >
              {c.label}
            </button>
          ))}
        </div>
        <div ref={hostRef} className="ci-mapa-leaflet" aria-label="Mapa de competencia Chillán" />
      </div>
      <aside className="ci-mapa-side" aria-live="polite">
        <div className="ci-card ci-mapa-card">
          <div className="ci-seg" role="group" aria-label="Radio del mapa" data-testid="selector-radio">
            {(radios.length ? radios : ANILLOS_M).map((r) => (
              <button
                key={r}
                type="button"
                className={radioMax === r ? 'on' : ''}
                onClick={() => onCambiarRadio?.(r)}
              >
                {etiquetaRadio(r)}
              </button>
            ))}
          </div>
          <h3>Competidores por radio</h3>
          <p className="ci-hint">Haz clic en un pin o en la lista para ver el detalle</p>
          {puedeDescubrir && (
            <button
              type="button"
              className="ci-btn-teal"
              disabled={ocupado}
              onClick={onDescubrir}
              data-testid="descubrir-osm"
              style={{ width: '100%', marginBottom: 12 }}
            >
              {ocupado ? 'Buscando…' : 'Descubrir en OpenStreetMap'}
            </button>
          )}
          <div className="ci-mapa-lista" data-testid="lista-competidores-radio">
            {visibles.length === 0 && hallazgos.length === 0 && (
              <p className="chico">No hay competidores geolocalizados en este radio.</p>
            )}
            {visibles.map((c) => {
              const on = (seleccionado || ficha?.competidor_id) === c.competidor_id
              return (
                <button
                  key={c.competidor_id}
                  type="button"
                  className={`ci-li${on ? ' on' : ''}`}
                  onClick={() => onSeleccionar?.(c.competidor_id)}
                >
                  <i style={{ background: colorPin(c.semaforo) }} aria-hidden="true" />
                  <span className="ci-li-txt">
                    <b>{c.nombre}</b>
                    <span className="ci-badge ci-b-up ci-li-badge">Monitoreado</span>
                  </span>
                  <em>
                    {c.distancia_m != null
                      ? `${Number(c.distancia_m).toLocaleString('es-CL')} m`
                      : '—'}
                  </em>
                </button>
              )
            })}
            {hallazgos.map((d) => {
              const monitoreado = d.estado_mapa === 'monitoreado' || d.ya_registrado
              return (
                <button
                  key={`osm-${d._pinId}`}
                  type="button"
                  className={`ci-li${monitoreado ? '' : ' ci-li-osm'}`}
                  onClick={() => onSeleccionar?.(d.competidor_id || d._pinId)}
                >
                  {monitoreado
                    ? <i style={{ background: colorPin(d.semaforo) }} aria-hidden="true" />
                    : <i className="ci-li-osm-pin" aria-hidden="true" />}
                  <span className="ci-li-txt">
                    <b>{d.nombre}</b>
                    <span className={`ci-badge ${monitoreado ? 'ci-b-up' : 'ci-b-flat'} ci-li-badge`}>
                      {monitoreado ? 'Monitoreado' : 'Hallazgo OSM'}
                    </span>
                  </span>
                  <em>
                    {d.distancia_m != null
                      ? `${Number(d.distancia_m).toLocaleString('es-CL')} m`
                      : 'OSM'}
                  </em>
                </button>
              )
            })}
          </div>
        </div>

        <div className="ci-card ci-mapa-card" data-testid="mapa-detalle">
          {ficha ? (
            <DetalleCompetidor
              competidor={ficha}
              ancla={ancla}
              onCerrar={() => onSeleccionar?.(null)}
            />
          ) : (
            <>
              <h3>{ancla?.nombre || 'Cafetería Fadwa'}</h3>
              <p className="ci-hint" style={{ margin: 0 }}>
                {ancla?.direccion || 'Arturo Prat 430, Loc 14, Chillán'}
              </p>
              <p className="chico" style={{ marginTop: 10 }}>
                Centro del radar · anillos {ANILLOS_M.map(etiquetaRadio).join(' · ')}
              </p>
            </>
          )}
        </div>
      </aside>
    </div>
  )
}

function DetalleCompetidor({ competidor: c, ancla, onCerrar }) {
  return (
    <>
      <div className="ci-mapa-detalle-cab">
        <div>
          <h3>{c.nombre}</h3>
          <p className="ci-hint" style={{ margin: 0 }}>
            {c.direccion ? `${c.direccion}, Chillán` : 'Chillán'}
          </p>
        </div>
        <span className={`ci-badge ${claseAmenaza(c.semaforo)}`}>{textoAmenaza(c.semaforo)}</span>
      </div>
      <div className="ci-mapa-rows">
        <div className="ci-rowk">
          <span>Distancia a Fadwa</span>
          <b>{textoDistanciaCompetidor(c)}</b>
        </div>
        {c.rating != null && (
          <div className="ci-rowk">
            <span>Valoración</span>
            <b>{String(c.rating).replace('.', ',')}</b>
          </div>
        )}
        <div className="ci-rowk">
          <span>Índice vs Fadwa</span>
          <b>{textoIndicePrecio(c.indice_vs_fadwa)}</b>
        </div>
        {(c.estrategia || c.clasificacion_estrategia) && (
          <div className="ci-rowk">
            <span>Estrategia</span>
            <b>{c.estrategia || c.clasificacion_estrategia}</b>
          </div>
        )}
        {c.alertas_osint_nuevas > 0 && (
          <div className="ci-rowk">
            <span>Alertas OSINT nuevas</span>
            <b>{c.alertas_osint_nuevas}</b>
          </div>
        )}
      </div>
      <div className="ci-lectura">
        <b>Lectura:</b>{' '}
        {c.semaforo === 'rojo'
          ? 'Presión alta de precios o surtido frente a Fadwa.'
          : c.semaforo === 'amarillo'
            ? 'Paridad cercana: vigilar cambios de carta y promos.'
            : c.semaforo === 'verde'
              ? 'Amenaza baja relativa al índice de precios actual.'
              : 'Sin cruce de precios suficiente para clasificar.'}
        {ancla?.nombre ? ` Centro: ${ancla.nombre}.` : ''}
      </div>
      <button type="button" className="ci-link-comp" onClick={onCerrar} style={{ marginTop: 10 }}>
        Quitar selección
      </button>
    </>
  )
}
