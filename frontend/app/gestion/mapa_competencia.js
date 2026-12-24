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
  rojo: '#b9382c',
  amarillo: '#c48a1c',
  verde: '#2b7a5b',
  sin_dato: '#8a7d72',
}

function colorPin(semaforo) {
  return COLOR_SEMAFORO[semaforo] || COLOR_SEMAFORO.sin_dato
}

export function MapaCompetenciaLeaflet({
  ancla,
  competidores = [],
  radioMax = 2000,
  seleccionado = null,
  onSeleccionar,
  onTilesFallo,
}) {
  const hostRef = useRef(null)
  const mapRef = useRef(null)
  const marcadoresRef = useRef([])
  const anillosRef = useRef([])
  const [tilesOk, setTilesOk] = useState(true)
  const [mapaListo, setMapaListo] = useState(false)

  const centro = useMemo(() => ({
    lat: ancla?.latitud ?? DEFAULT_LAT,
    lng: ancla?.longitud ?? DEFAULT_LNG,
  }), [ancla?.latitud, ancla?.longitud])

  const visibles = useMemo(() => (
    (competidores || []).filter((c) => (
      c.latitud != null && c.longitud != null
      && (radioMax == null || c.distancia_m == null || c.distancia_m <= radioMax)
    ))
  ), [competidores, radioMax])

  const ficha = useMemo(() => (
    (competidores || []).find((c) => c.competidor_id === seleccionado) || null
  ), [competidores, seleccionado])

  useEffect(() => {
    if (!tilesOk || !hostRef.current) return undefined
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
        zoom: 15,
        zoomControl: true,
        scrollWheelZoom: true,
      })
      mapRef.current = map

      const capa = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        maxZoom: 19,
      })
      capa.on('tileerror', () => {
        erroresTiles += 1
        if (erroresTiles >= 4) {
          setTilesOk(false)
          onTilesFallo?.()
        }
      })
      capa.addTo(map)

      L.circleMarker([centro.lat, centro.lng], {
        radius: 11,
        color: '#fffdf7',
        weight: 2.5,
        fillColor: '#307f80',
        fillOpacity: 1,
      }).addTo(map).bindTooltip(ancla?.nombre || 'Cafetería Fadwa', { direction: 'top' })

      setMapaListo(true)
    })()

    return () => {
      cancelado = true
      setMapaListo(false)
      if (mapRef.current) {
        mapRef.current.remove()
        mapRef.current = null
      }
    }
  }, [centro.lat, centro.lng, tilesOk, onTilesFallo])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapaListo || !tilesOk) return undefined

    let cancelado = false
    ;(async () => {
      const L = (await import('leaflet')).default
      if (cancelado) return

      anillosRef.current.forEach((x) => x.remove())
      anillosRef.current = []
      ANILLOS_M.filter((r) => r <= (radioMax || 2000)).forEach((r, i) => {
        const c = L.circle([centro.lat, centro.lng], {
          radius: r,
          color: '#b69143',
          opacity: 0.55,
          weight: 1,
          fillColor: '#307f80',
          fillOpacity: i === 0 ? 0.06 : 0.03,
          interactive: false,
        }).addTo(map)
        anillosRef.current.push(c)
      })

      marcadoresRef.current.forEach((m) => m.remove())
      marcadoresRef.current = []
      visibles.forEach((c) => {
        const sel = seleccionado === c.competidor_id
        const m = L.circleMarker([c.latitud, c.longitud], {
          radius: sel ? 12 : 9,
          color: sel ? '#362114' : '#fffdf7',
          weight: sel ? 3 : 2,
          fillColor: colorPin(c.semaforo),
          fillOpacity: 0.93,
        })
        const dist = c.distancia_m != null ? `${Number(c.distancia_m).toLocaleString('es-CL')} m` : 'sin distancia'
        m.bindTooltip(`${c.nombre} · ${dist}`, { direction: 'top', opacity: 0.95 })
        m.on('click', () => onSeleccionar?.(sel ? null : c.competidor_id))
        m.on('mouseover', () => m.openTooltip())
        m.addTo(map)
        marcadoresRef.current.push(m)
      })
    })()

    return () => { cancelado = true }
  }, [centro.lat, centro.lng, mapaListo, tilesOk, visibles, seleccionado, radioMax, onSeleccionar])

  if (!tilesOk) {
    return (
      <div className="ci-mapa-fallback" data-testid="mapa-leaflet-chillan">
        <p className="chico" role="status">
          No se pudieron cargar las capas del mapa (OpenStreetMap). Usa el radar SVG de respaldo más abajo.
        </p>
      </div>
    )
  }

  return (
    <div className="ci-mapa-layout" data-testid="mapa-leaflet-chillan">
      <div ref={hostRef} className="ci-mapa-leaflet" aria-label="Mapa de competencia Chillán" />
      <aside className="ci-mapa-panel" aria-live="polite">
        <h4 className="ci-mapa-panel-titulo">
          {ficha ? ficha.nombre : (ancla?.nombre || 'Cafetería Fadwa')}
        </h4>
        {!ficha && (
          <p className="chico">
            {ancla?.direccion || 'Arturo Prat 430 Loc 14, Chillán'}
            <br />Centro del radar · anillos {ANILLOS_M.filter((r) => r <= radioMax).map((r) => (r >= 1000 ? `${r / 1000} km` : `${r} m`)).join(' · ')}
          </p>
        )}
        {ficha && (
          <SuggestionCard competidor={ficha} onCerrar={() => onSeleccionar?.(null)} />
        )}
        {!ficha && (
          <p className="chico ci-mapa-ayuda">Haz clic en un pin para ver distancia, índice de precios y semáforo.</p>
        )}
      </aside>
    </div>
  )
}

function SuggestionCard({ competidor: c, onCerrar }) {
  return (
    <div className="ci-mapa-tarjeta">
      {c.direccion && <p className="chico">{c.direccion}</p>}
      <p className="chico">{textoDistanciaCompetidor(c)}</p>
      {c.rating != null && (
        <p className="chico">Valoración: {String(c.rating).replace('.', ',')}</p>
      )}
      <p className="chico">
        Índice precios: {textoIndicePrecio(c.indice_vs_fadwa)}
      </p>
      <p><span className={`ci-badge ${c.semaforo === 'rojo' || c.semaforo === 'amarillo' || c.semaforo === 'verde' ? c.semaforo : ''}`}>{textoSemaforo(c.semaforo)}</span></p>
      {(c.estrategia || c.clasificacion_estrategia) && (
        <p className="chico">Estrategia: {c.estrategia || c.clasificacion_estrategia}</p>
      )}
      {c.alertas_osint_nuevas > 0 && (
        <p className="chico">{c.alertas_osint_nuevas} alertas OSINT nuevas</p>
      )}
      <button type="button" className="ci-link-comp" onClick={onCerrar}>Quitar selección</button>
    </div>
  )
}