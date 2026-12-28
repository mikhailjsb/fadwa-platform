'use client'

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { fechaHoraDocumento, formatearRut, normalizarRazonSocial, repararTextoEmpresa } from '../../lib/pos_rapido.js'

/**
 * Tarjetón corporativo imprimible de QR de mesa (A6).
 * Una sola plantilla compartida: /carta (y cualquier vista que imprima QR de mesa).
 * Se porta a `document.body` para que @media print oculte el resto del DOM
 * sin dejar páginas fantasma por tablas/paneles anidados.
 */
export function CartelMesaQr({
  nombreMesa,
  pin,
  qrSvg,
  token,
  empresa,
  sucursal,
  emitidoEn,
  lote = false,
  portal = true,
}) {
  const [montado, setMontado] = useState(false)
  useEffect(() => { setMontado(true) }, [])

  const razon = normalizarRazonSocial(empresa?.razon_social)
  const rut = formatearRut(empresa?.rut)
  const localNombre = repararTextoEmpresa(sucursal?.nombre || '')
  const localidad = repararTextoEmpresa(sucursal?.localidad || '')
  const localLinea = [localNombre, localidad].filter(Boolean).join(' · ')
  const mesa = repararTextoEmpresa(nombreMesa || 'Mesa')
  const refCorta = token ? String(token).slice(0, 10) : ''

  const tarjeta = (
    <article className={`cartel-mesa-qr${lote ? ' cartel-mesa-qr-lote' : ''}`} aria-hidden="true" data-testid="cartel-mesa-qr">
      <div className="cartel-marco">
        <header className="cartel-cabecera">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img className="cartel-logo" src="/logo-fadwa.png" alt="" width={88} height={98} />
          <p className="cartel-marca">Cafetería Fadwa</p>
          <p className="cartel-submarca">CAFÉ CULTURA</p>
          <p className="cartel-razon">{razon}{rut ? ` · RUT ${rut}` : ''}</p>
          {localLinea ? <p className="cartel-local">{localLinea}</p> : null}
        </header>

        <h2 className="cartel-mesa">{mesa}</h2>

        <div className="cartel-qr-caja">
          {qrSvg ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="cartel-qr" src={qrSvg} alt={`Código QR de ${mesa}`} width={200} height={200} />
          ) : (
            <p className="cartel-qr-faltante">No se pudo dibujar el código QR. Revisa la dirección de la web pública.</p>
          )}
        </div>

        <div className="cartel-pin-caja">
          <span className="cartel-pin-etiqueta">PIN</span>
          <strong className="cartel-pin-valor">{pin}</strong>
        </div>

        <p className="cartel-bienvenida">Escanea el código, ingresa el PIN y pide desde tu mesa. Bienvenido.</p>
        {refCorta ? <p className="cartel-ref">Ref. {refCorta}…</p> : null}
        <p className="cartel-emision">Emitido {fechaHoraDocumento(emitidoEn)}</p>
      </div>
      <div className="cartel-corte" aria-hidden="true" />
    </article>
  )

  const zona = (
    <div className="zona-impresion-qr solo-imprimir" data-testid="zona-impresion-qr">
      {tarjeta}
    </div>
  )

  // Solo tras montar: evita mismatch SSR/hidratación al portar a body.
  if (portal && montado) return createPortal(zona, document.body)
  if (portal) return null
  return zona
}
