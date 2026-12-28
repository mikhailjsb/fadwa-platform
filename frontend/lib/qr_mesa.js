// QR de mesa: URL de pedido y SVG vectorial para pantalla e impresión.
// Pureo para node --test; el dibujo usa la librería `qrcode`.

import QRCode from 'qrcode'
import { REVERSO_URL_DEFAULT, urlResenasGoogle } from './plantilla_atril.js'

export { REVERSO_URL_DEFAULT, urlResenasGoogle }

/** Origen de landing (sin barra final). Acepta lista separada por comas. */
export function origenLandingBase(origen) {
  const raw = String(origen || '').split(',')[0].trim().replace(/\/+$/, '')
  return raw || ''
}

/**
 * URL que debe codificar el QR de una mesa: `{landing}/carta.html?m={token}`.
 * Prefiere el `enlace` del API; si falta, lo arma con token + origen de landing.
 */
export function enlaceMesaQr(token, { enlace = '', origenLanding = '' } = {}) {
  const desdeApi = String(enlace || '').trim()
  if (desdeApi) return desdeApi
  const tok = String(token || '').trim()
  const base = origenLandingBase(origenLanding)
  if (!tok || !base) return ''
  return `${base}/carta.html?m=${encodeURIComponent(tok)}`
}

/**
 * SVG del QR como data-URL (`data:image/svg+xml;base64,…`), nítido para impresión.
 * @param {string} texto URL o payload a codificar
 * @param {{ width?: number, margin?: number, errorCorrectionLevel?: string }} [opts]
 */
export async function svgQrDataUrl(texto, opts = {}) {
  const payload = String(texto || '').trim()
  if (!payload) return ''
  const width = Math.max(120, Number(opts.width) || 220)
  const margin = opts.margin == null ? 2 : Number(opts.margin)
  const errorCorrectionLevel = opts.errorCorrectionLevel || 'M'
  const svg = await QRCode.toString(payload, {
    type: 'svg',
    margin,
    errorCorrectionLevel,
    width,
    color: { dark: '#000000', light: '#FFFFFF' },
  })
  return svgADataUrl(svg)
}

/** Data-URL base64 del SVG (Node y navegador). */
export function svgADataUrl(svg) {
  const texto = String(svg || '')
  if (typeof Buffer !== 'undefined') {
    return `data:image/svg+xml;base64,${Buffer.from(texto, 'utf8').toString('base64')}`
  }
  const bin = unescape(encodeURIComponent(texto))
  return `data:image/svg+xml;base64,${btoa(bin)}`
}

/**
 * Resuelve la mejor imagen QR disponible: genera SVG en cliente si hay URL;
 * si no, reutiliza el data-URL del API cuando exista.
 */
export async function resolverQrSvg({ token, enlace, origenLanding, qrSvgApi } = {}) {
  const url = enlaceMesaQr(token, { enlace, origenLanding })
  if (url) {
    try {
      return { enlace: url, qr_svg: await svgQrDataUrl(url, { width: 220 }) }
    } catch {
      /* cae al SVG del API si falla la librería */
    }
  }
  const api = String(qrSvgApi || '').trim()
  if (api.startsWith('data:image/')) return { enlace: url, qr_svg: api }
  return { enlace: url, qr_svg: '' }
}

/** SVG data-URL del QR de reseñas Google Maps (reverso del atril). */
export async function resolverQrResenasSvg(overrideUrl) {
  const url = urlResenasGoogle(overrideUrl)
  try {
    return { enlace: url, qr_svg: await svgQrDataUrl(url, { width: 220 }) }
  } catch {
    return { enlace: url, qr_svg: '' }
  }
}
