'use client'

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { formatearRut, normalizarRazonSocial, repararTextoEmpresa } from '../../lib/pos_rapido.js'
import { fusionarPlantilla, temaAtril } from '../../lib/plantilla_atril.js'

function Arabesco({ color = '#3b8b87', gold = '#c5a255' }) {
  const tile = encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="14" viewBox="0 0 28 14">`
    + `<g fill="none" stroke="${color}" stroke-width="1.1">`
    + `<path d="M7 7 L10 3.5 L14 7 L10 10.5 Z"/><circle cx="10" cy="7" r="1.1" fill="${color}" stroke="none"/>`
    + `<path d="M21 7 L24 3.5 L28 7 L24 10.5 Z"/><circle cx="24" cy="7" r="1.1" fill="${color}" stroke="none"/>`
    + `</g></svg>`,
  )
  return (
    <div className="atril-arabesco" aria-hidden="true" style={{
      backgroundImage: `url("data:image/svg+xml,${tile}")`,
      borderColor: color,
      ['--atril-arabesco-gold']: gold,
    }} />
  )
}

function FlorOcho({ color = '#c5a255', size = 14 }) {
  return (
    <svg className="atril-flor" width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <g fill={color}>
        {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => (
          <ellipse key={deg} cx="12" cy="5.2" rx="2.1" ry="4.2" transform={`rotate(${deg} 12 12)`} />
        ))}
        <circle cx="12" cy="12" r="2.2" fill={color} />
      </g>
    </svg>
  )
}

function OrnamentoCafe({ color = '#c5a255' }) {
  return (
    <div className="atril-cafe-fila" aria-hidden="true">
      <FlorOcho color={color} size={11} />
      <svg width="28" height="22" viewBox="0 0 28 22" aria-hidden="true">
        <g fill="none" stroke={color} strokeWidth="1.3" strokeLinecap="round">
          <path d="M6 4.5c1.2-1.6 2.2-1.6 3.2 0M11 3.8c1-1.4 1.9-1.3 2.8.2" />
          <path d="M5 9.5h12c0 5.2-2.4 8.5-6 8.5s-6-3.3-6-8.5z" fill={color} fillOpacity=".12" />
          <path d="M17 11.2c2.2.2 3.6 1.4 3.6 3.2S19.2 17.4 17 17.5" />
        </g>
      </svg>
      <FlorOcho color={color} size={11} />
    </div>
  )
}

function EsquinasDoradas({ color = '#b89b4d' }) {
  const corner = (pos) => (
    <svg key={pos} className={`atril-esquina atril-esquina-${pos}`} width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M1 15 V3.5 A2.5 2.5 0 0 1 3.5 1 H15" fill="none" stroke={color} strokeWidth="2" strokeLinecap="square" />
    </svg>
  )
  return <>{['tl', 'tr', 'bl', 'br'].map(corner)}</>
}

function PinGoogle() {
  return (
    <svg width="18" height="22" viewBox="0 0 18 22" aria-hidden="true">
      <path d="M9 0C4.6 0 1 3.5 1 7.8c0 5.2 7 13.4 7.3 13.7a.9.9 0 0 0 1.4 0C10 21.2 17 13 17 7.8 17 3.5 13.4 0 9 0z" fill="#EA4335" />
      <circle cx="9" cy="7.8" r="3.1" fill="#fff" />
      <circle cx="9" cy="7.8" r="1.7" fill="#4285F4" />
    </svg>
  )
}

function Estrellas({ color = '#ea9b4c' }) {
  return (
    <div className="atril-estrellas" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((i) => (
        <svg key={i} width="18" height="18" viewBox="0 0 24 24">
          <path fill={color} d="M12 2.4l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.3 6.6 19.2l1-6.1L3.2 8.8l6.1-.9L12 2.4z" />
        </svg>
      ))}
    </div>
  )
}

function PasoCirculo({ n, texto, bg, ring, color = '#fff' }) {
  return (
    <div className="atril-paso">
      <span className="atril-paso-n" style={{ background: bg, color, boxShadow: `0 0 0 1.5px ${ring}` }}>{n}</span>
      <span className="atril-paso-t">{texto}</span>
    </div>
  )
}

function subtituloConNegrita(texto, palabra) {
  const t = String(texto || '')
  const p = String(palabra || '')
  if (!p || !t.includes(p)) return t
  const [antes, ...resto] = t.split(p)
  return <>{antes}<strong>{p}</strong>{resto.join(p)}</>
}

function CaraFrente({ plantilla, tema, mesa, pin, qrSvg, pieMarca }) {
  const msg = String(plantilla.frente_mensaje_especial || '').trim()
  return (
    <article className="atril-cara atril-frente" data-testid="atril-cara-frente" style={{ background: tema.frenteBg, color: tema.charcoal }}>
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <div className="atril-ornamento-oro" style={{ color: tema.gold }}>
        <span className="atril-linea-oro" style={{ background: tema.gold }} />
        <FlorOcho color={tema.gold} size={13} />
        <span className="atril-linea-oro" style={{ background: tema.gold }} />
      </div>
      <h2 className="atril-titulo" style={{ color: tema.teal }}>{plantilla.frente_titulo || '¿Qué pido?'}</h2>
      <p className="atril-subtitulo">{subtituloConNegrita(plantilla.frente_subtitulo, 'carta')}</p>
      <OrnamentoCafe color={tema.gold} />
      {msg ? (
        <p className="atril-promo" style={{ borderColor: tema.gold, color: tema.tealDeep }} data-testid="atril-promo-frente">{msg}</p>
      ) : null}
      <div className="atril-mesa-pin" style={{ borderColor: tema.gold, background: '#fffdf6' }} data-testid="atril-mesa-pin">
        <span>{mesa}</span>
        <span className="atril-sep" style={{ background: tema.gold }} />
        <span>PIN <strong>{pin || '····'}</strong></span>
      </div>
      <div className="atril-qr-marco" style={{ ['--atril-bracket']: tema.goldBracket }}>
        <EsquinasDoradas color={tema.goldBracket} />
        <div className="atril-qr-caja">
          {qrSvg ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="atril-qr" src={qrSvg} alt={`Código QR de ${mesa}`} width={180} height={180} />
          ) : (
            <p className="atril-qr-faltante">No se pudo dibujar el código QR.</p>
          )}
        </div>
      </div>
      <div className="atril-pasos">
        {(plantilla.frente_pasos || []).map((t, i) => (
          <PasoCirculo key={i} n={i + 1} texto={t} bg={tema.teal} ring={tema.gold} />
        ))}
      </div>
      <footer className="atril-pie">
        {plantilla.frente_mostrar_arabe ? (
          <p className="atril-arabe" dir="rtl" lang="ar" style={{ color: tema.teal }}>
            <FlorOcho color={tema.gold} size={10} />
            <span>{plantilla.frente_arabe || 'أهلاً وسهلاً'}</span>
            <FlorOcho color={tema.gold} size={10} />
          </p>
        ) : null}
        <p className="atril-bienvenida">{plantilla.frente_bienvenida || 'Bienvenido a Fadwa'}</p>
        {plantilla.frente_pie_url ? <p className="atril-url-pie">{plantilla.frente_pie_url}</p> : null}
        {pieMarca ? <p className="atril-micro">{pieMarca}</p> : null}
      </footer>
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </article>
  )
}

function CaraReverso({ plantilla, tema, qrSvg }) {
  const msg = String(plantilla.reverso_mensaje_especial || '').trim()
  return (
    <article className="atril-cara atril-reverso" data-testid="atril-cara-reverso" style={{ background: tema.reversoBg, color: tema.cream }}>
      <Arabesco color={tema.arabescoReverso} gold={tema.gold} />
      <h2 className="atril-titulo atril-titulo-claro">{plantilla.reverso_titulo || '¿Te gustó?'}</h2>
      <Estrellas color={tema.star} />
      <p className="atril-subtitulo atril-subtitulo-claro">
        {(() => {
          const t = String(plantilla.reverso_subtitulo || '')
          const i = t.indexOf('Google Maps')
          if (i < 0) return t
          return <>{t.slice(0, i)}<strong style={{ color: tema.star }}>Google Maps</strong>{t.slice(i + 11)}</>
        })()}
      </p>
      <div className="atril-qr-marco atril-qr-marco-reverso" style={{ borderColor: tema.gold }}>
        <div className="atril-maps-label">
          <PinGoogle />
          <span>{plantilla.reverso_etiqueta || 'Google Maps'}</span>
        </div>
        <div className="atril-qr-caja">
          {qrSvg ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="atril-qr" src={qrSvg} alt="Código QR de reseñas en Google Maps" width={180} height={180} />
          ) : (
            <p className="atril-qr-faltante">No se pudo dibujar el QR de reseñas.</p>
          )}
        </div>
      </div>
      <div className="atril-pasos atril-pasos-claro">
        {(plantilla.reverso_pasos || []).map((t, i) => (
          <PasoCirculo key={i} n={i + 1} texto={t} bg={tema.star} ring={tema.gold} color="#2c2a26" />
        ))}
      </div>
      {msg ? <p className="atril-promo atril-promo-reverso" style={{ borderColor: tema.gold }} data-testid="atril-promo-reverso">{msg}</p> : null}
      <Arabesco color={tema.arabescoReverso} gold={tema.gold} />
    </article>
  )
}

/**
 * Atril acrílico doble cara imprimible (A6 × 2 en A4 landscape).
 * Porta a `document.body` para que @media print oculte el resto sin páginas fantasma.
 */
export function CartelMesaQr({
  nombreMesa,
  pin,
  qrSvg,
  qrResenasSvg,
  token,
  empresa,
  sucursal,
  plantilla: plantillaProp,
  modoVista = 'ambas', // ambas | frente | reverso
  lote = false,
  portal = true,
  preview = false,
}) {
  const [montado, setMontado] = useState(false)
  useEffect(() => { setMontado(true) }, [])

  const plantilla = fusionarPlantilla(plantillaProp)
  const tema = temaAtril(plantilla.tema)
  const razon = normalizarRazonSocial(empresa?.razon_social)
  const rut = plantilla.mostrar_rut ? formatearRut(empresa?.rut) : ''
  const localNombre = plantilla.mostrar_sucursal ? repararTextoEmpresa(sucursal?.nombre || '') : ''
  const localidad = plantilla.mostrar_sucursal ? repararTextoEmpresa(sucursal?.localidad || '') : ''
  const localLinea = [localNombre, localidad].filter(Boolean).join(' · ')
  const mesa = repararTextoEmpresa(nombreMesa || 'Mesa')
  const pieMarca = [
    razon,
    rut ? `RUT ${rut}` : '',
    localLinea || '',
  ].filter(Boolean).join(' · ')

  const verFrente = modoVista !== 'reverso'
  const verReverso = plantilla.incluir_reverso && modoVista !== 'frente'

  const tarjetas = (
    <div
      className={`atril-hoja${lote ? ' atril-hoja-lote' : ''}${preview ? ' atril-hoja-preview' : ''}${!verReverso ? ' atril-solo-frente' : ''}${!verFrente ? ' atril-solo-reverso' : ''}`}
      data-testid="cartel-mesa-qr"
      data-modo={modoVista}
      aria-hidden={preview ? undefined : 'true'}
    >
      {verFrente ? (
        <CaraFrente plantilla={plantilla} tema={tema} mesa={mesa} pin={pin} qrSvg={qrSvg} pieMarca={pieMarca} />
      ) : null}
      {verFrente && verReverso ? <div className="atril-guia-corte" aria-hidden="true" /> : null}
      {verReverso ? (
        <CaraReverso plantilla={plantilla} tema={tema} qrSvg={qrResenasSvg} />
      ) : null}
      {token && !preview ? <span className="atril-ref-oculta" data-ref={String(token).slice(0, 10)} /> : null}
    </div>
  )

  if (preview) return tarjetas

  const zona = (
    <div className="zona-impresion-qr solo-imprimir" data-testid="zona-impresion-qr">
      {tarjetas}
    </div>
  )

  if (portal && montado) return createPortal(zona, document.body)
  if (portal) return null
  return zona
}
