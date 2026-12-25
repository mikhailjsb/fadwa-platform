'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import 'leaflet/dist/leaflet.css'
import {
  textoSemaforo, textoDistanciaCompetidor, textoIndicePrecio,
} from '../../lib/competencia.js'

const DEFAULT_LAT = -36.612842
const DEFAULT_LNG = -72.097311
const ANILLOS_M = [300, 600, 1000, 2000]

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
  const marcadoresRef = useRef(new Map())
  const hallazgosRef = useRef(new Map())
  const anillosRef = useRef([])
  const fadwaRef = useRef(null)
  const [avisoTiles, setAvisoTiles] = useState(false)
  const [mapaListo, setMapaListo] = useState(false)

  const centro = useMemo(() => ({
    lat: ancla?.latitud ?? DEFAULT_LAT,
    lng: ancla?.longitud ?? DEFAULT_LNG,
  }), [ancla?.latitud, ancla?.longitud])

  const visibles = useMemo(() => {
    const list = (competidores || []).filter((c) => (
      c.latitud != null && c.longitud != null
      && (radioMax == null || c.distancia_m == null || c.distancia_m <= radioMax)
    ))
    return [...list].sort((a, b) => (a.distancia_m ?? 1e9) - (b.distancia_m ?? 1e9))
  }, [competidores, radioMax])

  const hallazgos = useMemo(() => {
    const idsPanel = new Set((competidores || []).map((c) => c.competidor_id).filter(Boolean))
    const vistos = new Set()
    const list = []
    for (const d of descubrimientos || []) {
      if (d.latitud == null || d.longitud == null) continue
      if (d.competidor_id && idsPanel.has(d.competidor_id)) continue
      const id = d.competidor_id || d.osm_id || d.nombre
      if (!id || vistos.has(id)) continue
      vistos.add(id)
      list.push({ ...d, _pinId: String(id) })
    }
    return list
  }, [descubrimientos, competidores])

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

      // Invalidar tamaño tras pintar para evitar tiles partidos en contenedores con border-radius
      requestAnimationFrame(() => {
        try { map.invalidateSize(true) } catch { /* noop */ }
      })
      setTimeout(() => {
        try { map.invalidateSize(true) } catch { /* noop */ }
      }, 120)

      // CartoDB Voyager: limpio, acorde al diseño Fadwa; no bloquea con 403 por Referer.
      const capa = L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', {
        attribution: '© OpenStreetMap · © CARTO',
        subdomains: 'abcd',
        maxZoom: 20,
      })
      capa.on('tileerror', () => {
        erroresTiles += 1
        if (erroresTiles >= 8 && layerRef.current === capa) {
          // Fallback OSM (con Referrer-Policy correcta ya no debería 403).
          try { map.removeLayer(capa) } catch { /* noop */ }
          const osm = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '© OpenStreetMap',
            maxZoom: 19,
          })
          osm.on('tileerror', () => {
            setAvisoTiles(true)
            onTilesFallo?.()
          })
          osm.addTo(map)
          layerRef.current = osm
        }
      })
      capa.addTo(map)
      layerRef.current = capa

      const fadwaIcon = L.divIcon({
        className: 'ci-pin-wrap',
        html: '<div class="ci-pin ci-pin-fad" aria-hidden="true"></div>',
        iconSize: [40, 40],
        iconAnchor: [20, 40],
      })
      fadwaRef.current = L.marker([centro.lat, centro.lng], {
        icon: fadwaIcon,
        zIndexOffset: 1000,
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
      marcadoresRef.current.clear()
      hallazgosRef.current.clear()
      anillosRef.current = []
      fadwaRef.current = null
      if (mapRef.current) {
        mapRef.current.remove()
        mapRef.current = null
      }
    }
  }, [centro.lat, centro.lng, onTilesFallo, ancla?.nombre])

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
    if (!map || !mapaListo) return undefined

    let cancelado = false
    ;(async () => {
      const L = (await import('leaflet')).default
      if (cancelado || !mapRef.current) return

      anillosRef.current.forEach((x) => x.remove())
      anillosRef.current = []
      ANILLOS_M.forEach((r, i) => {
        const activo = r <= (radioMax || 2000)
        const circle = L.circle([centro.lat, centro.lng], {
          radius: r,
          color: '#b69143',
          weight: activo ? 2 : 1,
          opacity: activo ? 0.85 : 0.35,
          dashArray: i % 2 ? '2 6' : '8 6',
          fillColor: '#307f80',
          fillOpacity: activo ? (0.045 + (i === 0 ? 0.05 : 0)) : 0.01,
          interactive: false,
        }).addTo(map)
        const sur = L.latLng(centro.lat, centro.lng).toBounds(r * 2).getSouth()
        const label = L.marker([sur, centro.lng], {
          icon: L.divIcon({
            className: '',
            html: `<span class="ci-ringlab">${etiquetaRadio(r)}</span>`,
            iconSize: [0, 0],
            iconAnchor: [22, 6],
          }),
          interactive: false,
        }).addTo(map)
        anillosRef.current.push(circle, label)
      })

      const vivos = new Set()
      visibles.forEach((c) => {
        vivos.add(c.competidor_id)
        const sel = seleccionado === c.competidor_id
          || (!seleccionado && ficha?.competidor_id === c.competidor_id)
        const html = `<div class="ci-pin${sel ? ' ci-pin-sel' : ''}" style="background:${colorPin(c.semaforo)}"></div>`
        const icon = L.divIcon({
          className: 'ci-pin-wrap',
          html,
          iconSize: [30, 30],
          iconAnchor: [15, 30],
        })
        let m = marcadoresRef.current.get(c.competidor_id)
        if (!m) {
          m = L.marker([c.latitud, c.longitud], { icon })
          m.on('click', () => onSeleccionar?.(c.competidor_id))
          m.addTo(map)
          marcadoresRef.current.set(c.competidor_id, m)
        } else {
          m.setLatLng([c.latitud, c.longitud])
          m.setIcon(icon)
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
          ? `<div class="ci-pin ci-pin-mon" style="background:${colorPin(d.semaforo)}" aria-hidden="true"></div>`
          : '<div class="ci-pin ci-pin-osm" aria-hidden="true"></div>'
        const icon = L.divIcon({
          className: 'ci-pin-wrap',
          html,
          iconSize: [28, 28],
          iconAnchor: [14, 28],
        })
        let m = hallazgosRef.current.get(d._pinId)
        if (!m) {
          m = L.marker([d.latitud, d.longitud], { icon, zIndexOffset: 200 })
          m.on('click', () => onSeleccionar?.(d.competidor_id || d._pinId))
          m.addTo(map)
          hallazgosRef.current.set(d._pinId, m)
        } else {
          m.setLatLng([d.latitud, d.longitud])
          m.setIcon(icon)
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

      try { map.invalidateSize(true) } catch { /* noop */ }
    })()

    return () => { cancelado = true }
  }, [
    centro.lat, centro.lng, mapaListo, visibles, seleccionado,
    radioMax, onSeleccionar, ficha?.competidor_id, hallazgos,
  ])

  return (
    <div className="ci-mapa-layout" data-testid="mapa-leaflet-chillan">
      <div className="ci-mapa-host">
        {avisoTiles && (
          <p className="ci-mapa-aviso-tiles chico" role="status">
            Algunas capas de OpenStreetMap tardan en cargar. El mapa sigue disponible; puedes reintentar o usar el radar SVG opcional.
          </p>
        )}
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
          <div className="ci-mapa-lista">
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
              onAnalisis={() => onSeleccionar?.(ficha.competidor_id)}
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
