/**
 * Exportador de impresión determinista (Canvas 2D).
 * Dibuja atril y tríptico pixel-perfect a tamaños de papel exactos
 * (sin clonar DOM ni estilos computados del navegador).
 */

import {
  DEFAULTS_PLANTILLA,
  fusionarPlantilla,
  fusionarTriptico,
  temaAtril,
  TRIPTICO_ORDEN_EXTERIOR,
  TRIPTICO_ORDEN_INTERIOR,
} from './plantilla_atril.js'

export const FORMATOS_PAPEL_ATRIL = Object.freeze({
  a4_doble: {
    id: 'a4_doble',
    label: 'A4 doble cara (297×210 mm)',
    anchoPx: 2480,
    altoPx: 1754,
    mmW: 297,
    mmH: 210,
    modoVista: 'ambas',
    claseHoja: 'atril-papel-a4-doble',
    clasePrint: 'imprime-qr-mesa imprime-qr-a4',
  },
  carta_doble: {
    id: 'carta_doble',
    label: 'Carta doble cara (279×216 mm)',
    anchoPx: 2550,
    altoPx: 1970,
    mmW: 279.4,
    mmH: 215.9,
    modoVista: 'ambas',
    claseHoja: 'atril-papel-carta-doble',
    clasePrint: 'imprime-qr-mesa imprime-qr-carta',
  },
  a6_frente: {
    id: 'a6_frente',
    label: 'A6 solo frente (105×148 mm)',
    anchoPx: 1240,
    altoPx: 1754,
    mmW: 105,
    mmH: 148,
    modoVista: 'frente',
    claseHoja: 'atril-papel-a6-frente',
    clasePrint: 'imprime-qr-mesa imprime-qr-a6',
  },
})

export const FORMATO_TRIPTICO = Object.freeze({
  id: 'triptico_carta',
  label: 'Tríptico Carta (2 páginas)',
  anchoPx: 2550,
  altoPx: 1970,
  mmW: 279.4,
  mmH: 215.9,
})

export function resolverFormatoPapel(id) {
  return FORMATOS_PAPEL_ATRIL[id] || FORMATOS_PAPEL_ATRIL.a4_doble
}

function cargarImagen(src) {
  return new Promise((resolve, reject) => {
    if (!src) {
      reject(new Error('sin imagen'))
      return
    }
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('no se pudo cargar la imagen'))
    img.crossOrigin = 'anonymous'
    img.src = src
  })
}

async function cargarImagenOpcional(src) {
  if (!src) return null
  try {
    return await cargarImagen(src)
  } catch {
    return null
  }
}

function roundRect(ctx, x, y, w, h, r) {
  const rr = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + rr, y)
  ctx.arcTo(x + w, y, x + w, y + h, rr)
  ctx.arcTo(x + w, y + h, x, y + h, rr)
  ctx.arcTo(x, y + h, x, y, rr)
  ctx.arcTo(x, y, x + w, y, rr)
  ctx.closePath()
}

/** Ajusta fontSize para que el texto quepa en maxW (una sola línea). */
function fitFontSize(ctx, text, maxW, maxSize, minSize = 14, fontFamily = 'serif', weight = '700') {
  let size = maxSize
  while (size > minSize) {
    ctx.font = `${weight} ${size}px ${fontFamily}`
    if (ctx.measureText(text).width <= maxW) return size
    size -= 1
  }
  ctx.font = `${weight} ${minSize}px ${fontFamily}`
  return minSize
}

function wrapText(ctx, text, maxW, maxLines = 4) {
  const words = String(text || '').split(/\s+/).filter(Boolean)
  if (!words.length) return []
  const lines = []
  let cur = words[0]
  for (let i = 1; i < words.length; i += 1) {
    const trial = `${cur} ${words[i]}`
    if (ctx.measureText(trial).width <= maxW) cur = trial
    else {
      lines.push(cur)
      cur = words[i]
      if (lines.length >= maxLines - 1) break
    }
  }
  lines.push(cur)
  if (lines.length > maxLines) {
    const last = lines.slice(0, maxLines)
    last[maxLines - 1] = `${last[maxLines - 1].replace(/\s+\S*$/, '')}…`
    return last
  }
  // Si quedaron palabras sin meter
  if (lines.length === maxLines && words.indexOf(cur) < words.length - 1) {
    lines[maxLines - 1] = `${lines[maxLines - 1].replace(/\s+\S*$/, '')}…`
  }
  return lines
}

function drawCenteredText(ctx, text, x, y, {
  maxW, maxSize = 42, minSize = 16, color = '#2c2a26',
  fontFamily = 'Georgia, "Times New Roman", serif', weight = '700',
  lineHeight = 1.15,
} = {}) {
  const size = fitFontSize(ctx, text, maxW, maxSize, minSize, fontFamily, weight)
  ctx.fillStyle = color
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.font = `${weight} ${size}px ${fontFamily}`
  ctx.fillText(text, x, y)
  return size * lineHeight
}

function drawWrappedCentered(ctx, text, x, y, {
  maxW, fontSize = 18, color = '#2c2a26', maxLines = 3,
  fontFamily = 'Georgia, "Times New Roman", serif', weight = '400',
  lineHeight = 1.3,
} = {}) {
  ctx.font = `${weight} ${fontSize}px ${fontFamily}`
  ctx.fillStyle = color
  ctx.textAlign = 'center'
  ctx.textBaseline = 'top'
  const lines = wrapText(ctx, text, maxW, maxLines)
  const lh = fontSize * lineHeight
  lines.forEach((ln, i) => ctx.fillText(ln, x, y + i * lh))
  return lines.length * lh
}

/** Una sola fila de diamantes entre dos líneas doradas — NUNCA un muro de tiles. */
function drawArabesco(ctx, x, y, w, h, color, gold) {
  const midY = y + h / 2
  ctx.save()
  // Bandas superior/inferior
  ctx.strokeStyle = color
  ctx.lineWidth = Math.max(1.5, h * 0.08)
  ctx.beginPath()
  ctx.moveTo(x, y + 1)
  ctx.lineTo(x + w, y + 1)
  ctx.moveTo(x, y + h - 1)
  ctx.lineTo(x + w, y + h - 1)
  ctx.stroke()
  // Hilos dorados
  ctx.strokeStyle = gold
  ctx.globalAlpha = 0.55
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.moveTo(x, y + h * 0.28)
  ctx.lineTo(x + w, y + h * 0.28)
  ctx.moveTo(x, y + h * 0.72)
  ctx.lineTo(x + w, y + h * 0.72)
  ctx.stroke()
  ctx.globalAlpha = 1

  // Diamantes en UNA fila
  const step = Math.max(28, Math.min(40, w / 10))
  const rhomb = Math.min(h * 0.32, 9)
  ctx.strokeStyle = color
  ctx.lineWidth = 1.4
  const count = Math.floor((w - 20) / step)
  const startX = x + (w - count * step) / 2 + step / 2
  for (let i = 0; i < count; i += 1) {
    const cx = startX + i * step
    ctx.beginPath()
    ctx.moveTo(cx, midY - rhomb)
    ctx.lineTo(cx + rhomb * 0.85, midY)
    ctx.lineTo(cx, midY + rhomb)
    ctx.lineTo(cx - rhomb * 0.85, midY)
    ctx.closePath()
    ctx.stroke()
    ctx.beginPath()
    ctx.fillStyle = color
    ctx.arc(cx, midY, 1.6, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.restore()
}

function drawFlor(ctx, cx, cy, size, color) {
  ctx.save()
  ctx.fillStyle = color
  for (let deg = 0; deg < 360; deg += 45) {
    const rad = (deg * Math.PI) / 180
    ctx.beginPath()
    ctx.ellipse(
      cx + Math.sin(rad) * size * 0.35,
      cy - Math.cos(rad) * size * 0.35,
      size * 0.18, size * 0.32, rad, 0, Math.PI * 2,
    )
    ctx.fill()
  }
  ctx.beginPath()
  ctx.arc(cx, cy, size * 0.18, 0, Math.PI * 2)
  ctx.fill()
  ctx.restore()
}

function drawTaza(ctx, cx, cy, color) {
  ctx.save()
  ctx.strokeStyle = color
  ctx.fillStyle = color
  ctx.lineWidth = 2
  ctx.lineCap = 'round'
  // Vapores
  for (const [dx, dy] of [[-10, -18], [-2, -22], [8, -18]]) {
    ctx.beginPath()
    ctx.moveTo(cx + dx, cy + dy)
    ctx.quadraticCurveTo(cx + dx + 4, cy + dy - 8, cx + dx + 2, cy + dy - 14)
    ctx.stroke()
  }
  // Cuerpo
  ctx.beginPath()
  ctx.moveTo(cx - 16, cy - 4)
  ctx.lineTo(cx + 16, cy - 4)
  ctx.quadraticCurveTo(cx + 18, cy + 22, cx, cy + 26)
  ctx.quadraticCurveTo(cx - 18, cy + 22, cx - 16, cy - 4)
  ctx.closePath()
  ctx.globalAlpha = 0.12
  ctx.fill()
  ctx.globalAlpha = 1
  ctx.stroke()
  // Asa
  ctx.beginPath()
  ctx.arc(cx + 20, cy + 8, 10, -0.6, 1.2)
  ctx.stroke()
  ctx.restore()
}

function drawStars(ctx, cx, cy, color, count = 5, size = 14, gap = 10) {
  const total = count * size + (count - 1) * gap
  let x = cx - total / 2 + size / 2
  ctx.fillStyle = color
  for (let i = 0; i < count; i += 1) {
    drawStar(ctx, x, cy, size / 2)
    x += size + gap
  }
}

function drawStar(ctx, cx, cy, r) {
  ctx.beginPath()
  for (let i = 0; i < 5; i += 1) {
    const a = (-Math.PI / 2) + (i * 2 * Math.PI) / 5
    const b = a + Math.PI / 5
    const x1 = cx + Math.cos(a) * r
    const y1 = cy + Math.sin(a) * r
    const x2 = cx + Math.cos(b) * (r * 0.4)
    const y2 = cy + Math.sin(b) * (r * 0.4)
    if (i === 0) ctx.moveTo(x1, y1)
    else ctx.lineTo(x1, y1)
    ctx.lineTo(x2, y2)
  }
  ctx.closePath()
  ctx.fill()
}

function drawQrBox(ctx, img, cx, cy, size, { dark = false, gold = '#c5a255' } = {}) {
  const pad = size * 0.08
  const box = size + pad * 2
  const x = cx - box / 2
  const y = cy - box / 2
  ctx.save()
  if (dark) {
    ctx.fillStyle = '#ffffff'
    ctx.strokeStyle = gold
    ctx.lineWidth = 2
    roundRect(ctx, x, y, box, box, 12)
    ctx.fill()
    ctx.stroke()
  } else {
    ctx.fillStyle = '#ffffff'
    ctx.shadowColor = 'rgba(44,42,38,0.12)'
    ctx.shadowBlur = 6
    ctx.shadowOffsetY = 2
    roundRect(ctx, x, y, box, box, 12)
    ctx.fill()
    ctx.shadowColor = 'transparent'
    ctx.strokeStyle = 'rgba(44,42,38,0.1)'
    ctx.lineWidth = 1
    ctx.stroke()
  }
  if (img) {
    ctx.drawImage(img, cx - size / 2, cy - size / 2, size, size)
  } else {
    ctx.fillStyle = '#8a3a2a'
    ctx.font = '14px sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText('QR', cx, cy)
  }
  ctx.restore()
  return box
}

function drawPasoCirculos(ctx, pasos, x, y, w, tema, { invert = false } = {}) {
  const n = Math.min(3, (pasos || []).length || 3)
  const colW = w / n
  const defaults = [
    'Escanea el código con tu cámara',
    'Revisa nuestra carta',
    'Ingresa el PIN y pide desde tu mesa',
  ]
  for (let i = 0; i < n; i += 1) {
    const cx = x + colW * i + colW / 2
    const r = 11
    ctx.beginPath()
    ctx.fillStyle = invert ? tema.star : tema.teal
    ctx.arc(cx, y, r, 0, Math.PI * 2)
    ctx.fill()
    ctx.beginPath()
    ctx.strokeStyle = tema.gold
    ctx.lineWidth = 2
    ctx.arc(cx, y, r + 2, 0, Math.PI * 2)
    ctx.stroke()
    ctx.fillStyle = invert ? '#2c2a26' : '#fff'
    ctx.font = '700 12px sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(String(i + 1), cx, y + 0.5)

    ctx.fillStyle = invert ? '#f3efe4' : tema.charcoal
    ctx.font = '400 11px Georgia, serif'
    const texto = String(pasos[i] || defaults[i] || '')
    const lines = wrapText(ctx, texto, colW - 12, 3)
    lines.forEach((ln, li) => {
      ctx.fillText(ln, cx, y + 22 + li * 13)
    })
  }
  return 22 + 13 * 3 + 4
}

/** Cara A6 del atril (frente). */
function renderAtrilFrente(ctx, box, {
  plantilla, tema, mesa, pin, qrImg, pieMarca,
}) {
  const { x, y, w, h } = box
  const pad = w * 0.055
  const innerX = x + pad
  const innerW = w - pad * 2
  const cx = x + w / 2

  ctx.fillStyle = tema.frenteBg
  ctx.fillRect(x, y, w, h)

  let cy = y + pad * 0.6
  const arabH = Math.max(18, h * 0.045)
  drawArabesco(ctx, innerX, cy, innerW, arabH, tema.arabescoFrente, tema.gold)
  cy += arabH + h * 0.018

  // Ornamento oro + flor
  ctx.strokeStyle = tema.gold
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.moveTo(cx - innerW * 0.28, cy + 6)
  ctx.lineTo(cx - 18, cy + 6)
  ctx.moveTo(cx + 18, cy + 6)
  ctx.lineTo(cx + innerW * 0.28, cy + 6)
  ctx.stroke()
  drawFlor(ctx, cx, cy + 6, 9, tema.gold)
  cy += 22

  const titulo = plantilla.frente_titulo || '¿Qué pido?'
  const th = drawCenteredText(ctx, titulo, cx, cy + 18, {
    maxW: innerW * 0.95, maxSize: Math.min(52, w * 0.12), minSize: 22,
    color: tema.teal,
  })
  cy += th + 10

  const subH = drawWrappedCentered(ctx, plantilla.frente_subtitulo || '', cx, cy, {
    maxW: innerW * 0.92, fontSize: Math.max(12, w * 0.032), color: tema.charcoal, maxLines: 2,
  })
  cy += subH + 12

  if (plantilla.frente_mensaje_especial) {
    const pw = Math.min(innerW * 0.9, ctx.measureText(plantilla.frente_mensaje_especial).width + 40)
    // measure with proper font
    ctx.font = '600 12px sans-serif'
    const tw = Math.min(innerW * 0.92, ctx.measureText(plantilla.frente_mensaje_especial).width + 36)
    roundRect(ctx, cx - tw / 2, cy, tw, 22, 11)
    ctx.strokeStyle = tema.gold
    ctx.fillStyle = 'rgba(197,162,85,0.12)'
    ctx.fill()
    ctx.stroke()
    ctx.fillStyle = tema.tealDeep
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(plantilla.frente_mensaje_especial, cx, cy + 11)
    cy += 30
  }

  // Mesa / PIN pill
  const mesaTxt = `${mesa || 'Mesa'}  ·  PIN ${pin || '····'}`
  ctx.font = '600 14px ui-monospace, monospace'
  const mw = Math.min(innerW * 0.85, ctx.measureText(mesaTxt).width + 36)
  roundRect(ctx, cx - mw / 2, cy, mw, 28, 14)
  ctx.fillStyle = '#fffdf6'
  ctx.strokeStyle = tema.gold
  ctx.lineWidth = 1.5
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = tema.charcoal
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(mesaTxt, cx, cy + 14)
  cy += 40

  // QR
  const qrSize = Math.min(w * 0.42, h * 0.28, 220)
  drawQrBox(ctx, qrImg, cx, cy + qrSize / 2 + 8, qrSize, { gold: tema.goldBracket })
  cy += qrSize + 28

  // Pasos
  const pasosH = drawPasoCirculos(ctx, plantilla.frente_pasos, innerX, cy + 12, innerW, tema)
  cy += pasosH + 8

  // Footer: árabe + bienvenida (con espacio garantizado)
  const footerTop = Math.max(cy, y + h - pad - arabH - 90)
  cy = footerTop
  if (plantilla.frente_mostrar_arabe !== false) {
    const arabe = plantilla.frente_arabe || 'أهلاً وسهلاً'
    drawFlor(ctx, cx - 70, cy + 10, 7, tema.gold)
    drawFlor(ctx, cx + 70, cy + 10, 7, tema.gold)
    drawCenteredText(ctx, arabe, cx, cy + 10, {
      maxW: innerW * 0.7, maxSize: 26, minSize: 16, color: tema.teal,
      fontFamily: '"Noto Naskh Arabic", "Amiri", "Traditional Arabic", serif',
    })
    cy += 28
  }
  drawCenteredText(ctx, plantilla.frente_bienvenida || 'Bienvenido a Fadwa', cx, cy + 10, {
    maxW: innerW * 0.9, maxSize: 22, minSize: 14, color: tema.charcoal,
  })
  cy += 26
  if (plantilla.frente_pie_url) {
    ctx.fillStyle = '#6a6458'
    ctx.font = '400 11px sans-serif'
    ctx.textAlign = 'center'
    ctx.fillText(plantilla.frente_pie_url, cx, cy)
    cy += 16
  }
  if (pieMarca) {
    ctx.fillStyle = '#7a7468'
    ctx.font = '400 10px sans-serif'
    ctx.fillText(pieMarca, cx, cy)
  }

  drawArabesco(ctx, innerX, y + h - pad * 0.6 - arabH, innerW, arabH, tema.arabescoFrente, tema.gold)
}

/** Cara A6 del atril (reverso). */
function renderAtrilReverso(ctx, box, { plantilla, tema, qrImg }) {
  const { x, y, w, h } = box
  const pad = w * 0.055
  const innerX = x + pad
  const innerW = w - pad * 2
  const cx = x + w / 2

  ctx.fillStyle = tema.reversoBg
  ctx.fillRect(x, y, w, h)

  let cy = y + pad * 0.6
  const arabH = Math.max(18, h * 0.045)
  drawArabesco(ctx, innerX, cy, innerW, arabH, tema.arabescoReverso, tema.gold)
  cy += arabH + h * 0.03

  const titulo = plantilla.reverso_titulo || '¿Te gustó?'
  const th = drawCenteredText(ctx, titulo, cx, cy + 20, {
    maxW: innerW * 0.95, maxSize: Math.min(52, w * 0.12), minSize: 22, color: tema.cream,
  })
  cy += th + 14

  drawStars(ctx, cx, cy + 8, tema.star, 5, 16, 8)
  cy += 28

  const subH = drawWrappedCentered(ctx, plantilla.reverso_subtitulo || '', cx, cy, {
    maxW: innerW * 0.9, fontSize: Math.max(12, w * 0.032), color: '#f3efe4', maxLines: 3,
  })
  cy += subH + 16

  // Label Maps
  ctx.fillStyle = '#3c4043'
  ctx.font = '600 13px sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText(plantilla.reverso_etiqueta || 'Google Maps', cx, cy)
  cy += 10

  const qrSize = Math.min(w * 0.42, h * 0.28, 220)
  drawQrBox(ctx, qrImg, cx, cy + qrSize / 2 + 14, qrSize, { dark: true, gold: tema.gold })
  cy += qrSize + 36

  if ((plantilla.reverso_pasos || []).length) {
    drawPasoCirculos(ctx, plantilla.reverso_pasos, innerX, cy + 12, innerW, tema, { invert: true })
  }

  drawArabesco(ctx, innerX, y + h - pad * 0.6 - arabH, innerW, arabH, tema.arabescoReverso, tema.gold)
}

function panelBox(sheetW, sheetH, index /* 0..2 */) {
  const margin = sheetW * 0.018
  const foldGap = 2
  const usable = sheetW - margin * 2 - foldGap * 2
  const pw = usable / 3
  const ph = sheetH - margin * 2
  return {
    x: margin + index * (pw + foldGap),
    y: margin,
    w: pw,
    h: ph,
  }
}

function drawFoldGuides(ctx, sheetW, sheetH) {
  ctx.save()
  ctx.setLineDash([6, 6])
  ctx.strokeStyle = 'rgba(184,155,77,0.55)'
  ctx.lineWidth = 1.5
  for (const pct of [1 / 3, 2 / 3]) {
    const x = sheetW * pct
    ctx.beginPath()
    ctx.moveTo(x, sheetH * 0.04)
    ctx.lineTo(x, sheetH * 0.96)
    ctx.stroke()
  }
  ctx.restore()
}

function renderPanelTriptico(ctx, box, panelN, {
  plantilla, tema, t, qrCartaImg, qrResenasImg,
}) {
  const { x, y, w, h } = box
  const pad = w * 0.08
  const innerX = x + pad
  const innerW = w - pad * 2
  const cx = x + w / 2
  const arabH = Math.max(16, h * 0.035)

  ctx.fillStyle = tema.frenteBg
  ctx.fillRect(x, y, w, h)

  let cy = y + pad * 0.7
  drawArabesco(ctx, innerX, cy, innerW, arabH, tema.arabescoFrente, tema.gold)
  cy += arabH + h * 0.02

  const serif = 'Georgia, "Times New Roman", serif'

  if (panelN === 1) {
    // Portada
    drawFlor(ctx, cx - 28, cy + 10, 8, tema.gold)
    drawTaza(ctx, cx, cy + 14, tema.gold)
    drawFlor(ctx, cx + 28, cy + 10, 8, tema.gold)
    cy += 40
    cy += drawCenteredText(ctx, t.portada_titulo || 'Evento Fadwa', cx, cy + 16, {
      maxW: innerW * 0.95, maxSize: 28, minSize: 14, color: tema.teal, fontFamily: serif,
    }) + 8
    cy += drawWrappedCentered(ctx, t.portada_subtitulo || '', cx, cy, {
      maxW: innerW * 0.92, fontSize: 14, color: tema.charcoal, maxLines: 2, fontFamily: serif,
    }) + 10
    if (t.portada_fecha) {
      ctx.font = '600 13px sans-serif'
      const tw = Math.min(innerW * 0.9, ctx.measureText(t.portada_fecha).width + 28)
      roundRect(ctx, cx - tw / 2, cy, tw, 24, 12)
      ctx.strokeStyle = tema.gold
      ctx.stroke()
      ctx.fillStyle = tema.tealDeep
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(t.portada_fecha, cx, cy + 12)
      cy += 36
    }
    const arabe = t.portada_arabe || 'أهلاً وسهلاً'
    drawCenteredText(ctx, arabe, cx, cy + 12, {
      maxW: innerW * 0.8, maxSize: 22, minSize: 14, color: tema.teal,
      fontFamily: '"Noto Naskh Arabic", Amiri, serif',
    })
  } else if (panelN === 5) {
    // Solapa historia
    cy += drawCenteredText(ctx, t.solapa_titulo || 'Historia & Cultura Fadwa', cx, cy + 14, {
      maxW: innerW * 0.95, maxSize: 22, minSize: 13, color: tema.teal, fontFamily: serif,
    }) + 14
    cy += drawWrappedCentered(ctx, t.solapa_texto || '', cx, cy, {
      maxW: innerW * 0.92, fontSize: 13, color: tema.charcoal, maxLines: 6, fontFamily: serif, lineHeight: 1.35,
    }) + 14
    if (t.solapa_promo) {
      ctx.font = '600 12px sans-serif'
      const lines = wrapText(ctx, t.solapa_promo, innerW * 0.85, 3)
      const boxH = lines.length * 16 + 16
      roundRect(ctx, innerX + 4, cy, innerW - 8, boxH, 10)
      ctx.strokeStyle = tema.gold
      ctx.fillStyle = 'rgba(197,162,85,0.1)'
      ctx.fill()
      ctx.stroke()
      ctx.fillStyle = tema.tealDeep
      ctx.textAlign = 'center'
      ctx.textBaseline = 'top'
      lines.forEach((ln, i) => ctx.fillText(ln, cx, cy + 8 + i * 16))
      cy += boxH + 12
    }
    if (t.solapa_wifi) {
      ctx.fillStyle = tema.charcoal
      ctx.font = '400 12px sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(t.solapa_wifi, cx, cy)
      cy += 18
    }
    if (t.solapa_nota) {
      ctx.fillStyle = '#6a6458'
      ctx.font = 'italic 11px Georgia, serif'
      ctx.fillText(t.solapa_nota, cx, cy)
    }
  } else if (panelN === 6) {
    // Contraportada reseñas
    cy += drawCenteredText(ctx, t.contraportada_titulo || '¿Te gustó?', cx, cy + 14, {
      maxW: innerW * 0.95, maxSize: 26, minSize: 14, color: tema.teal, fontFamily: serif,
    }) + 12
    drawStars(ctx, cx, cy + 6, tema.star, 5, 14, 7)
    cy += 28
    const qrSize = Math.min(innerW * 0.55, 160)
    drawQrBox(ctx, qrResenasImg, cx, cy + qrSize / 2 + 4, qrSize, { gold: tema.gold })
    cy += qrSize + 20
    for (const txt of [t.contraportada_direccion, t.contraportada_horario, t.contraportada_instagram]) {
      if (!txt) continue
      ctx.fillStyle = tema.charcoal
      ctx.font = '400 12px sans-serif'
      ctx.textAlign = 'center'
      const lines = wrapText(ctx, txt, innerW * 0.9, 2)
      lines.forEach((ln) => { ctx.fillText(ln, cx, cy); cy += 15 })
      cy += 4
    }
    if (t.contraportada_pie) {
      ctx.fillStyle = '#7a7468'
      ctx.font = '400 10px sans-serif'
      ctx.fillText(t.contraportada_pie, cx, Math.min(cy + 8, y + h - pad - arabH - 16))
    }
  } else if (panelN === 2) {
    // Menú destacados
    cy += drawCenteredText(ctx, t.menu_titulo || 'Destacados del día', cx, cy + 12, {
      maxW: innerW * 0.95, maxSize: 22, minSize: 13, color: tema.teal, fontFamily: serif,
    }) + 16
    const items = t.menu_items || []
    const rowH = Math.min(36, (h - (cy - y) - arabH - pad) / Math.max(items.length, 1) - 4)
    items.forEach((it) => {
      ctx.fillStyle = tema.charcoal
      ctx.font = '600 13px Georgia, serif'
      ctx.textAlign = 'left'
      ctx.textBaseline = 'middle'
      const nombre = String(it.nombre || '')
      const precio = String(it.precio || '')
      ctx.font = '600 12px sans-serif'
      const precioW = ctx.measureText(precio).width
      ctx.font = '600 13px Georgia, serif'
      const maxNombre = innerW - precioW - 24
      let nom = nombre
      while (nom.length > 3 && ctx.measureText(nom).width > maxNombre) {
        nom = `${nom.slice(0, -2)}…`
      }
      ctx.fillText(nom, innerX, cy + rowH / 2)
      // dots
      ctx.strokeStyle = 'rgba(44,42,38,0.25)'
      ctx.setLineDash([2, 3])
      ctx.beginPath()
      const nx = innerX + ctx.measureText(nom).width + 6
      ctx.moveTo(nx, cy + rowH / 2)
      ctx.lineTo(innerX + innerW - precioW - 8, cy + rowH / 2)
      ctx.stroke()
      ctx.setLineDash([])
      ctx.font = '600 12px sans-serif'
      ctx.textAlign = 'right'
      ctx.fillText(precio, innerX + innerW, cy + rowH / 2)
      cy += rowH + 4
    })
  } else if (panelN === 3) {
    // Combos
    cy += drawCenteredText(ctx, t.combos_titulo || 'Combos para compartir', cx, cy + 12, {
      maxW: innerW * 0.95, maxSize: 20, minSize: 12, color: tema.teal, fontFamily: serif,
    }) + 14
    const combos = t.combos || []
    const avail = y + h - pad - arabH - cy - 40
    const cardH = Math.min(78, avail / Math.max(combos.length, 1) - 8)
    combos.forEach((c) => {
      roundRect(ctx, innerX, cy, innerW, cardH, 10)
      ctx.strokeStyle = tema.gold
      ctx.lineWidth = 1.4
      ctx.stroke()
      ctx.fillStyle = tema.teal
      ctx.font = '700 14px Georgia, serif'
      ctx.textAlign = 'left'
      ctx.textBaseline = 'top'
      ctx.fillText(String(c.titulo || ''), innerX + 10, cy + 10)
      ctx.fillStyle = tema.charcoal
      ctx.font = '600 13px sans-serif'
      ctx.textAlign = 'right'
      ctx.fillText(String(c.precio || ''), innerX + innerW - 10, cy + 10)
      ctx.fillStyle = '#5a5246'
      ctx.font = '400 12px Georgia, serif'
      ctx.textAlign = 'left'
      const descLines = wrapText(ctx, c.descripcion || '', innerW - 20, 2)
      descLines.forEach((ln, i) => ctx.fillText(ln, innerX + 10, cy + 32 + i * 15))
      cy += cardH + 8
    })
    if (t.combos_nota) {
      cy += 4
      ctx.fillStyle = tema.tealDeep
      ctx.font = 'italic 11px Georgia, serif'
      ctx.textAlign = 'center'
      const lines = wrapText(ctx, t.combos_nota, innerW * 0.9, 2)
      lines.forEach((ln, i) => ctx.fillText(ln, cx, cy + i * 14))
    }
  } else if (panelN === 4) {
    // Pedido QR
    drawFlor(ctx, cx - 28, cy + 8, 7, tema.gold)
    drawTaza(ctx, cx, cy + 12, tema.gold)
    drawFlor(ctx, cx + 28, cy + 8, 7, tema.gold)
    cy += 36
    cy += drawCenteredText(ctx, t.pedido_titulo || '¿Qué pido?', cx, cy + 12, {
      maxW: innerW * 0.95, maxSize: 26, minSize: 14, color: tema.teal, fontFamily: serif,
    }) + 10
    const qrSize = Math.min(innerW * 0.55, 160)
    drawQrBox(ctx, qrCartaImg, cx, cy + qrSize / 2 + 4, qrSize, { gold: tema.gold })
    cy += qrSize + 22
    drawPasoCirculos(ctx, t.pedido_pasos, innerX, cy + 10, innerW, tema)
    cy += 70
    drawCenteredText(ctx, t.pedido_bienvenida || 'Bienvenido a Fadwa', cx, Math.min(cy + 8, y + h - pad - arabH - 24), {
      maxW: innerW * 0.9, maxSize: 18, minSize: 12, color: tema.charcoal, fontFamily: serif,
    })
  }

  drawArabesco(ctx, innerX, y + h - pad * 0.55 - arabH, innerW, arabH, tema.arabescoFrente, tema.gold)
}

/**
 * Exporta atril o tríptico a PNG vía Canvas 2D (sin foreignObject).
 *
 * @param {{
 *   tipo?: 'atril'|'triptico',
 *   formatoPapel?: string,
 *   plantilla?: object,
 *   mesa?: string,
 *   pin?: string,
 *   pieMarca?: string,
 *   qrFrente?: string,
 *   qrReverso?: string,
 *   qrCarta?: string,
 *   qrResenas?: string,
 *   nombre?: string,
 *   returnBlob?: boolean,
 *   modoVista?: string,
 * }} opts
 */
export async function exportarImpresionPng(opts = {}) {
  const tipo = opts.tipo || 'atril'
  const plantilla = fusionarPlantilla(opts.plantilla || DEFAULTS_PLANTILLA)
  const tema = temaAtril(plantilla)
  const t = fusionarTriptico(plantilla.triptico)

  if (tipo === 'triptico') {
    return exportarTripticoCanvas({
      plantilla, tema, t,
      qrCarta: opts.qrCarta || opts.qrFrente,
      qrResenas: opts.qrResenas || opts.qrReverso,
      nombre: opts.nombre || 'triptico-fadwa.png',
      returnBlob: opts.returnBlob,
      modoVista: opts.modoVista || 'ambas',
    })
  }

  const fmt = resolverFormatoPapel(opts.formatoPapel || plantilla.formato_papel)
  const [qrFrenteImg, qrReversoImg] = await Promise.all([
    cargarImagenOpcional(opts.qrFrente),
    cargarImagenOpcional(opts.qrReverso),
  ])

  const canvas = document.createElement('canvas')
  canvas.width = fmt.anchoPx
  canvas.height = fmt.altoPx
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)

  const marginX = fmt.id === 'a6_frente' ? canvas.width * 0.02 : canvas.width * 0.035
  const marginY = fmt.id === 'a6_frente' ? canvas.height * 0.02 : canvas.height * 0.04
  const a6Aspect = 105 / 148

  if (fmt.id === 'a6_frente') {
    // Full-bleed A6 centered with small margin
    let cardW = canvas.width - marginX * 2
    let cardH = cardW / a6Aspect
    if (cardH > canvas.height - marginY * 2) {
      cardH = canvas.height - marginY * 2
      cardW = cardH * a6Aspect
    }
    const box = {
      x: (canvas.width - cardW) / 2,
      y: (canvas.height - cardH) / 2,
      w: cardW,
      h: cardH,
    }
    renderAtrilFrente(ctx, box, {
      plantilla, tema,
      mesa: opts.mesa || 'Mesa 1',
      pin: opts.pin || '····',
      qrImg: qrFrenteImg,
      pieMarca: opts.pieMarca || 'Cafetería Fadwa · RUT 76.000.009-7',
    })
  } else {
    // Dos caras A6 centradas con pliegue
    const usableW = canvas.width - marginX * 2
    const usableH = canvas.height - marginY * 2
    const fold = Math.max(8, canvas.width * 0.008)
    let cardW = (usableW - fold) / 2
    let cardH = cardW / a6Aspect
    if (cardH > usableH) {
      cardH = usableH
      cardW = cardH * a6Aspect
    }
    const totalW = cardW * 2 + fold
    const startX = (canvas.width - totalW) / 2
    const startY = (canvas.height - cardH) / 2
    renderAtrilFrente(ctx, { x: startX, y: startY, w: cardW, h: cardH }, {
      plantilla, tema,
      mesa: opts.mesa || 'Mesa 1',
      pin: opts.pin || '····',
      qrImg: qrFrenteImg,
      pieMarca: opts.pieMarca || 'Cafetería Fadwa · RUT 76.000.009-7',
    })
    // Dashed fold
    ctx.save()
    ctx.setLineDash([8, 8])
    ctx.strokeStyle = 'rgba(184,155,77,0.75)'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(startX + cardW + fold / 2, startY)
    ctx.lineTo(startX + cardW + fold / 2, startY + cardH)
    ctx.stroke()
    ctx.restore()
    if (plantilla.incluir_reverso !== false) {
      renderAtrilReverso(ctx, {
        x: startX + cardW + fold, y: startY, w: cardW, h: cardH,
      }, { plantilla, tema, qrImg: qrReversoImg })
    }
  }

  return finalizarCanvas(canvas, opts.nombre || `atril-fadwa-${fmt.id}.png`, opts.returnBlob, fmt.id)
}

async function exportarTripticoCanvas({
  plantilla, tema, t, qrCarta, qrResenas, nombre, returnBlob, modoVista,
}) {
  const fmt = FORMATO_TRIPTICO
  const [qrCartaImg, qrResenasImg] = await Promise.all([
    cargarImagenOpcional(qrCarta),
    cargarImagenOpcional(qrResenas),
  ])

  const caras = []
  if (modoVista !== 'interior') caras.push({ orden: [...TRIPTICO_ORDEN_EXTERIOR], id: 'exterior' })
  if (modoVista !== 'exterior') caras.push({ orden: [...TRIPTICO_ORDEN_INTERIOR], id: 'interior' })

  // Apilar páginas verticalmente en un solo PNG (2 × letter landscape)
  const canvas = document.createElement('canvas')
  canvas.width = fmt.anchoPx
  canvas.height = fmt.altoPx * caras.length
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)

  caras.forEach((cara, pageIdx) => {
    const oy = pageIdx * fmt.altoPx
    ctx.save()
    ctx.translate(0, oy)
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, fmt.anchoPx, fmt.altoPx)
    drawFoldGuides(ctx, fmt.anchoPx, fmt.altoPx)
    cara.orden.forEach((panelN, i) => {
      const box = panelBox(fmt.anchoPx, fmt.altoPx, i)
      renderPanelTriptico(ctx, box, panelN, {
        plantilla, tema, t, qrCartaImg, qrResenasImg,
      })
    })
    ctx.restore()
  })

  return finalizarCanvas(canvas, nombre || 'triptico-fadwa.png', returnBlob, 'triptico')
}

async function finalizarCanvas(canvas, nombre, returnBlob, formato) {
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
  if (!blob) throw new Error('No se pudo generar el PNG')
  if (returnBlob) {
    return { blob, width: canvas.width, height: canvas.height, nombre, formato }
  }
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nombre
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1500)
  return { width: canvas.width, height: canvas.height, nombre, formato }
}

/** API de compatibilidad: si reciben plantilla+qr, usa canvas; si no, error claro. */
export async function exportarAtrilPng(hojaElOrNull, opts = {}) {
  if (opts.plantilla || opts.tipo === 'triptico') {
    return exportarImpresionPng(opts)
  }
  // Legacy: sin plantilla no hay foreignObject — exigir datos estructurados.
  throw new Error(
    'Exportación PNG requiere plantilla (Canvas). Pasa { plantilla, qrFrente, qrReverso }.',
  )
}

export async function comprimirImagenAtril(file, { maxBytes = 350_000, maxLado = 1200 } = {}) {
  if (!file || !file.type) throw new Error('Archivo inválido')
  const tipo = String(file.type).toLowerCase()
  const ok = ['image/png', 'image/jpeg', 'image/jpg', 'image/webp', 'image/svg+xml'].includes(tipo)
  if (!ok) throw new Error('Solo PNG, JPG, WebP o SVG')
  if (file.size > 2 * 1024 * 1024) throw new Error('La imagen no puede superar 2 MB')

  if (tipo === 'image/svg+xml') {
    const texto = await file.text()
    if (/<script|javascript:/i.test(texto)) throw new Error('SVG rechazado: contenido no permitido')
    const data = `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(texto)))}`
    if (data.length > maxBytes * 1.4) throw new Error('SVG demasiado grande')
    return data
  }

  const bitmap = await createImageBitmap(file)
  const ratio = Math.min(1, maxLado / Math.max(bitmap.width, bitmap.height))
  const w = Math.max(1, Math.round(bitmap.width * ratio))
  const h = Math.max(1, Math.round(bitmap.height * ratio))
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d')
  ctx.drawImage(bitmap, 0, 0, w, h)
  bitmap.close?.()

  let calidad = 0.88
  let dataUrl = canvas.toDataURL('image/jpeg', calidad)
  while (dataUrl.length > maxBytes * 1.37 && calidad > 0.45) {
    calidad -= 0.08
    dataUrl = canvas.toDataURL('image/jpeg', calidad)
  }
  if (dataUrl.length > maxBytes * 1.37) {
    throw new Error('No se pudo comprimir la imagen lo suficiente')
  }
  return dataUrl
}
