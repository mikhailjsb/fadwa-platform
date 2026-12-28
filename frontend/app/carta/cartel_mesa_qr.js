'use client'

import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { formatearRut, normalizarRazonSocial, repararTextoEmpresa } from '../../lib/pos_rapido.js'
import { resolverFormatoPapel } from '../../lib/exportar_atril_png.js'
import { fusionarPlantilla, temaAtril } from '../../lib/plantilla_atril.js'

export function Arabesco({ color = '#3b8b87', gold = '#c5a255' }) {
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

export function FlorOcho({ color = '#c5a255', size = 14 }) {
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

/** Taza minimalista dorada (línea fina) + 3 vapores — sin emoji. */
export function TazaArabe({ color = '#c5a255' }) {
  return (
    <svg width="34" height="28" viewBox="0 0 34 28" aria-hidden="true">
      <g fill="none" stroke={color} strokeWidth="1.35" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 3.2c.9-1.3 1.7-1.4 2.5.1" />
        <path d="M16.2 2.6c.85-1.2 1.55-1.15 2.35.25" />
        <path d="M20.4 3.4c.7-1.05 1.35-1 2.05.2" />
        <path d="M7.5 11.2h13.5c0 6.1-2.7 9.8-6.75 9.8S7.5 17.3 7.5 11.2z" fill={color} fillOpacity=".1" />
        <path d="M21 13.2c2.5.25 4.1 1.55 4.1 3.55S23.5 20.1 21 20.3" />
        <path d="M9.2 21.6h10.2" opacity=".7" />
      </g>
    </svg>
  )
}

function FarolOriental({ color = '#c5a255' }) {
  return (
    <svg width="22" height="28" viewBox="0 0 22 28" aria-hidden="true">
      <g fill="none" stroke={color} strokeWidth="1.3" strokeLinecap="round">
        <path d="M11 2v3" />
        <path d="M6 6h10l1.5 3H4.5L6 6z" fill={color} fillOpacity=".12" />
        <path d="M5 9h12v10c0 2.5-2.5 4-6 4s-6-1.5-6-4V9z" fill={color} fillOpacity=".08" />
        <path d="M7.5 12.5h7M7.5 16h7" opacity=".7" />
        <path d="M11 23v3" />
      </g>
    </svg>
  )
}

function EstrellaGeometrica({ color = '#c5a255' }) {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
      <g fill="none" stroke={color} strokeWidth="1.2">
        <path d="M13 2 L15.5 10.5 L24 13 L15.5 15.5 L13 24 L10.5 15.5 L2 13 L10.5 10.5 Z" fill={color} fillOpacity=".1" />
        <circle cx="13" cy="13" r="3.2" />
      </g>
    </svg>
  )
}

function RamaCafe({ color = '#c5a255' }) {
  return (
    <svg width="36" height="22" viewBox="0 0 36 22" aria-hidden="true">
      <g fill="none" stroke={color} strokeWidth="1.25" strokeLinecap="round">
        <path d="M2 16 C12 12, 22 8, 34 5" />
        <ellipse cx="12" cy="10" rx="5" ry="2.2" transform="rotate(-28 12 10)" fill={color} fillOpacity=".15" />
        <ellipse cx="22" cy="7.5" rx="4.5" ry="2" transform="rotate(-22 22 7.5)" fill={color} fillOpacity=".12" />
        <circle cx="28" cy="5.5" r="1.6" fill={color} fillOpacity=".35" stroke="none" />
      </g>
    </svg>
  )
}

function LogoFadwa({ color = '#c5a255' }) {
  return (
    <svg width="40" height="22" viewBox="0 0 40 22" aria-hidden="true">
      <text x="20" y="15" textAnchor="middle" fill={color} fontFamily="Georgia, serif" fontSize="13" fontWeight="700">
        Fadwa
      </text>
    </svg>
  )
}

export function OrnamentoSuperior({ tipo = 'taza', color = '#c5a255', selloUrl }) {
  if (selloUrl) {
    return (
      <div className="atril-cafe-fila atril-sello-img" aria-hidden="true">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={selloUrl} alt="" className="atril-sello" />
      </div>
    )
  }
  const Icono = {
    taza: TazaArabe,
    farol: FarolOriental,
    estrella: EstrellaGeometrica,
    rama: RamaCafe,
    logo: LogoFadwa,
  }[tipo] || TazaArabe
  return (
    <div className="atril-cafe-fila" aria-hidden="true">
      <FlorOcho color={color} size={11} />
      <Icono color={color} />
      <FlorOcho color={color} size={11} />
    </div>
  )
}

export function EsquinasDoradas({ color = '#b89b4d' }) {
  const corner = (pos) => (
    <svg key={pos} className={`atril-esquina atril-esquina-${pos}`} width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M1 15 V3.5 A2.5 2.5 0 0 1 3.5 1 H15" fill="none" stroke={color} strokeWidth="2" strokeLinecap="square" />
    </svg>
  )
  return <>{['tl', 'tr', 'bl', 'br'].map(corner)}</>
}

/** Pin Google Maps 4 colores (rojo/azul/amarillo/verde) — sin emoji. */
function PinGoogle() {
  return (
    <svg width="18" height="22" viewBox="0 0 18 22" aria-hidden="true">
      <path d="M9 0C4.6 0 1 3.5 1 7.8c0 5.2 7 13.4 7.3 13.7a.9.9 0 0 0 1.4 0C10 21.2 17 13 17 7.8 17 3.5 13.4 0 9 0z" fill="#EA4335" />
      <circle cx="9" cy="7.8" r="3.4" fill="#fff" />
      <path d="M9 5.2 A2.6 2.6 0 0 1 11.4 7.2 L9 7.8 Z" fill="#4285F4" />
      <path d="M11.4 7.2 A2.6 2.6 0 0 1 9 10.4 L9 7.8 Z" fill="#34A853" />
      <path d="M9 10.4 A2.6 2.6 0 0 1 6.6 7.2 L9 7.8 Z" fill="#FBBC05" />
      <path d="M6.6 7.2 A2.6 2.6 0 0 1 9 5.2 L9 7.8 Z" fill="#EA4335" />
    </svg>
  )
}

export function Estrellas({ color = '#ea9b4c' }) {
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

function PasoCirculo({ n, texto, bg, ring, color = '#fff', bloqueId, editable, onEditar }) {
  return (
    <div className="atril-paso">
      <span className="atril-paso-n" style={{ background: bg, color, boxShadow: `0 0 0 1.5px ${ring}` }}>{n}</span>
      <BloqueTexto
        className="atril-paso-t"
        bloqueId={bloqueId}
        editable={editable}
        onEditar={onEditar}
        value={texto}
      />
    </div>
  )
}

export function BloqueTexto({
  as: Tag = 'span',
  className = '',
  style,
  bloqueId,
  value,
  editable,
  onEditar,
  dir,
  lang,
  multiline = false,
  children,
  ...rest
}) {
  const activo = editable && editable.bloqueId === bloqueId
  const inputRef = useRef(null)
  const texto = value ?? ''

  useEffect(() => {
    if (!activo || !inputRef.current) return
    const el = inputRef.current
    el.focus()
    try {
      const len = String(el.value || '').length
      el.setSelectionRange(0, len)
    } catch {
      /* input type may not support selection */
    }
  }, [activo])

  if (!onEditar) {
    return <Tag className={className} style={style} dir={dir} lang={lang} {...rest}>{children ?? value}</Tag>
  }

  function live(v) {
    onEditar(bloqueId, v, { commit: false, live: true })
  }

  function commit(v) {
    onEditar(bloqueId, String(v ?? '').replace(/\n+/g, ' ').trim(), { commit: true })
  }

  if (activo) {
    const Editor = multiline || String(texto).length > 72 ? 'textarea' : 'input'
    return (
      <Tag
        className={`${className} atril-bloque atril-bloque-activo`}
        style={{ ...style, position: 'relative' }}
        dir={dir}
        lang={lang}
        data-bloque={bloqueId}
        data-testid={`bloque-${bloqueId}`}
        {...rest}
      >
        <Editor
          ref={inputRef}
          className="atril-bloque-editor"
          data-testid={`editor-inline-${bloqueId}`}
          value={texto}
          dir={dir}
          lang={lang}
          rows={Editor === 'textarea' ? 3 : undefined}
          onChange={(e) => live(e.target.value)}
          onBlur={(e) => commit(e.target.value)}
          onClick={(e) => e.stopPropagation()}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && Editor !== 'textarea') {
              e.preventDefault()
              commit(e.currentTarget.value)
            } else if (e.key === 'Enter' && e.metaKey) {
              e.preventDefault()
              commit(e.currentTarget.value)
            } else if (e.key === 'Escape') {
              e.preventDefault()
              onEditar(null, null, { commit: true, cancel: true })
            }
          }}
        />
      </Tag>
    )
  }

  return (
    <Tag
      className={`${className} atril-bloque`}
      style={style}
      dir={dir}
      lang={lang}
      data-bloque={bloqueId}
      data-testid={`bloque-${bloqueId}`}
      role="textbox"
      tabIndex={0}
      onClick={(e) => {
        e.stopPropagation()
        onEditar(bloqueId, value, { commit: false })
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          onEditar(bloqueId, value, { commit: false })
        }
      }}
      {...rest}
    >
      {children ?? value}
    </Tag>
  )
}

function subtituloConNegrita(texto, palabra) {
  const t = String(texto || '')
  const p = String(palabra || '')
  if (!p || !t.includes(p)) return t
  const [antes, ...resto] = t.split(p)
  return <>{antes}<strong>{p}</strong>{resto.join(p)}</>
}

export function FondoArte({ url, opacidad }) {
  if (!url) return null
  return (
    <div
      className="atril-fondo-arte"
      aria-hidden="true"
      style={{
        backgroundImage: `url("${url}")`,
        opacity: opacidad,
      }}
    />
  )
}

function escalaTituloCss(escala) {
  if (escala === 'pequeno') return '1.45rem'
  if (escala === 'normal') return '1.7rem'
  return '2.05rem'
}

function CaraFrente({ plantilla, tema, mesa, pin, qrSvg, pieMarca, editable, onEditar }) {
  const msg = String(plantilla.frente_mensaje_especial || '').trim()
  const qrGrande = plantilla.tamano_qr === 'grande'
  const sello = plantilla.imagen_frente_modo === 'sello' ? plantilla.imagen_frente_url : ''
  const fondo = plantilla.imagen_frente_modo === 'fondo' ? plantilla.imagen_frente_url : ''
  return (
    <article
      className="atril-cara atril-frente"
      data-testid="atril-cara-frente"
      style={{ background: tema.frenteBg, color: tema.charcoal }}
    >
      <FondoArte url={fondo} opacidad={plantilla.imagen_frente_opacidad} />
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <div className="atril-ornamento-oro" style={{ color: tema.gold }}>
        <span className="atril-linea-oro" style={{ background: tema.gold }} />
        <FlorOcho color={tema.gold} size={13} />
        <span className="atril-linea-oro" style={{ background: tema.gold }} />
      </div>
      <BloqueTexto
        as="h2"
        className="atril-titulo"
        style={{ color: tema.teal, fontSize: escalaTituloCss(plantilla.escala_titulo) }}
        bloqueId="frente_titulo"
        value={plantilla.frente_titulo || '¿Qué pido?'}
        editable={editable}
        onEditar={onEditar}
      />
      <BloqueTexto
        as="p"
        className="atril-subtitulo"
        bloqueId="frente_subtitulo"
        value={plantilla.frente_subtitulo}
        editable={editable}
        onEditar={onEditar}
        multiline
      >
        {subtituloConNegrita(plantilla.frente_subtitulo, 'carta')}
      </BloqueTexto>
      <OrnamentoSuperior tipo={plantilla.ornamento} color={tema.gold} selloUrl={sello} />
      {msg || (onEditar && editable?.bloqueId === 'frente_mensaje_especial') ? (
        <BloqueTexto
          as="p"
          className="atril-promo"
          style={{ borderColor: tema.gold, color: tema.tealDeep }}
          bloqueId="frente_mensaje_especial"
          value={plantilla.frente_mensaje_especial}
          editable={editable}
          onEditar={onEditar}
          data-testid="atril-promo-frente"
        />
      ) : null}
      <div className="atril-mesa-pin" style={{ borderColor: tema.gold, background: '#fffdf6' }} data-testid="atril-mesa-pin">
        <span>{mesa}</span>
        <span className="atril-sep" style={{ background: tema.gold }} />
        <span>PIN <strong>{pin || '····'}</strong></span>
      </div>
      <div className={`atril-qr-marco${qrGrande ? ' atril-qr-grande' : ''}`} style={{ ['--atril-bracket']: tema.goldBracket }}>
        <EsquinasDoradas color={tema.goldBracket} />
        <div className="atril-qr-caja">
          {qrSvg ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="atril-qr" src={qrSvg} alt={`Código QR de ${mesa}`} width={qrGrande ? 200 : 180} height={qrGrande ? 200 : 180} />
          ) : (
            <p className="atril-qr-faltante">No se pudo dibujar el código QR.</p>
          )}
        </div>
      </div>
      <div className="atril-pasos">
        {(plantilla.frente_pasos || []).map((t, i) => (
          <PasoCirculo
            key={i}
            n={i + 1}
            texto={t}
            bg={tema.teal}
            ring={tema.gold}
            bloqueId={`frente_paso_${i}`}
            editable={editable}
            onEditar={onEditar}
          />
        ))}
      </div>
      <footer className="atril-pie">
        {plantilla.frente_mostrar_arabe ? (
          <p className="atril-arabe" dir="rtl" lang="ar" style={{ color: tema.teal }}>
            <FlorOcho color={tema.gold} size={10} />
            <BloqueTexto
              as="span"
              bloqueId="frente_arabe"
              value={plantilla.frente_arabe || 'أهلاً وسهلاً'}
              editable={editable}
              onEditar={onEditar}
              dir="rtl"
              lang="ar"
            />
            <FlorOcho color={tema.gold} size={10} />
          </p>
        ) : null}
        <BloqueTexto
          as="p"
          className="atril-bienvenida"
          bloqueId="frente_bienvenida"
          value={plantilla.frente_bienvenida || 'Bienvenido a Fadwa'}
          editable={editable}
          onEditar={onEditar}
        />
        {plantilla.frente_pie_url || onEditar ? (
          <BloqueTexto
            as="p"
            className="atril-url-pie"
            bloqueId="frente_pie_url"
            value={plantilla.frente_pie_url}
            editable={editable}
            onEditar={onEditar}
          />
        ) : null}
        {pieMarca ? <p className="atril-micro">{pieMarca}</p> : null}
      </footer>
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </article>
  )
}

function CaraReverso({ plantilla, tema, qrSvg, editable, onEditar }) {
  const msg = String(plantilla.reverso_mensaje_especial || '').trim()
  const qrGrande = plantilla.tamano_qr === 'grande'
  return (
    <article
      className="atril-cara atril-reverso"
      data-testid="atril-cara-reverso"
      style={{ background: tema.reversoBg, color: tema.cream }}
    >
      <FondoArte url={plantilla.imagen_reverso_url} opacidad={plantilla.imagen_reverso_opacidad} />
      <Arabesco color={tema.arabescoReverso} gold={tema.gold} />
      <BloqueTexto
        as="h2"
        className="atril-titulo atril-titulo-claro"
        style={{ fontSize: escalaTituloCss(plantilla.escala_titulo) }}
        bloqueId="reverso_titulo"
        value={plantilla.reverso_titulo || '¿Te gustó?'}
        editable={editable}
        onEditar={onEditar}
      />
      <Estrellas color={tema.star} />
      <BloqueTexto
        as="p"
        className="atril-subtitulo atril-subtitulo-claro"
        bloqueId="reverso_subtitulo"
        value={plantilla.reverso_subtitulo}
        editable={editable}
        onEditar={onEditar}
        multiline
      >
        {(() => {
          const t = String(plantilla.reverso_subtitulo || '')
          const i = t.indexOf('Google Maps')
          if (i < 0) return t
          return <>{t.slice(0, i)}<strong style={{ color: tema.star }}>Google Maps</strong>{t.slice(i + 11)}</>
        })()}
      </BloqueTexto>
      <div className={`atril-qr-marco atril-qr-marco-reverso${qrGrande ? ' atril-qr-grande' : ''}`} style={{ borderColor: tema.gold }}>
        <div className="atril-maps-label">
          <PinGoogle />
          <span>{plantilla.reverso_etiqueta || 'Google Maps'}</span>
        </div>
        <div className="atril-qr-caja">
          {qrSvg ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="atril-qr" src={qrSvg} alt="Código QR de reseñas en Google Maps" width={qrGrande ? 200 : 180} height={qrGrande ? 200 : 180} />
          ) : (
            <p className="atril-qr-faltante">No se pudo dibujar el QR de reseñas.</p>
          )}
        </div>
      </div>
      <div className="atril-pasos atril-pasos-claro">
        {(plantilla.reverso_pasos || []).map((t, i) => (
          <PasoCirculo
            key={i}
            n={i + 1}
            texto={t}
            bg={tema.star}
            ring={tema.gold}
            color="#2c2a26"
            bloqueId={`reverso_paso_${i}`}
            editable={editable}
            onEditar={onEditar}
          />
        ))}
      </div>
      {(msg || onEditar) ? (
        <BloqueTexto
          as="p"
          className="atril-promo atril-promo-reverso"
          style={{ borderColor: tema.gold, display: msg || editable?.bloqueId === 'reverso_mensaje_especial' ? undefined : 'none' }}
          bloqueId="reverso_mensaje_especial"
          value={plantilla.reverso_mensaje_especial}
          editable={editable}
          onEditar={onEditar}
          data-testid="atril-promo-reverso"
        />
      ) : null}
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
  editable = null,
  onEditarBloque = null,
  hojaRef = null,
}) {
  const [montado, setMontado] = useState(false)
  useEffect(() => { setMontado(true) }, [])

  const plantilla = fusionarPlantilla(plantillaProp)
  const tema = temaAtril(plantilla)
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

  const formato = resolverFormatoPapel(plantilla.formato_papel)
  const vistaEfectiva = formato.id === 'a6_frente' ? 'frente' : modoVista
  const verFrente = vistaEfectiva !== 'reverso'
  const verReverso = plantilla.incluir_reverso && vistaEfectiva !== 'frente' && formato.id !== 'a6_frente'
  const editar = preview ? onEditarBloque : null

  const tarjetas = (
    <div
      ref={hojaRef}
      className={`atril-hoja ${formato.claseHoja}${lote ? ' atril-hoja-lote' : ''}${preview ? ' atril-hoja-preview' : ''}${!verReverso ? ' atril-solo-frente' : ''}${!verFrente ? ' atril-solo-reverso' : ''}`}
      data-testid="cartel-mesa-qr"
      data-modo={vistaEfectiva}
      data-papel={formato.id}
      aria-hidden={preview ? undefined : 'true'}
    >
      {verFrente ? (
        <CaraFrente
          plantilla={plantilla}
          tema={tema}
          mesa={mesa}
          pin={pin}
          qrSvg={qrSvg}
          pieMarca={pieMarca}
          editable={editable}
          onEditar={editar}
        />
      ) : null}
      {verFrente && verReverso ? <div className="atril-guia-corte" aria-hidden="true" /> : null}
      {verReverso ? (
        <CaraReverso
          plantilla={plantilla}
          tema={tema}
          qrSvg={qrResenasSvg}
          editable={editable}
          onEditar={editar}
        />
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
