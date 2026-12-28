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

function drawTaza(ctx, cx, cy, color, size = 32) {
  const s = size / 32
  ctx.save()
  ctx.translate(cx, cy)
  ctx.scale(s, s)
  ctx.strokeStyle = color
  ctx.fillStyle = color
  ctx.lineWidth = Math.max(1.5, 2 / s)
  ctx.lineCap = 'round'
  for (const [dx, dy] of [[-10, -18], [-2, -22], [8, -18]]) {
    ctx.beginPath()
    ctx.moveTo(dx, dy)
    ctx.quadraticCurveTo(dx + 4, dy - 8, dx + 2, dy - 14)
    ctx.stroke()
  }
  ctx.beginPath()
  ctx.moveTo(-16, -4)
  ctx.lineTo(16, -4)
  ctx.quadraticCurveTo(18, 22, 0, 26)
  ctx.quadraticCurveTo(-18, 22, -16, -4)
  ctx.closePath()
  ctx.globalAlpha = 0.12
  ctx.fill()
  ctx.globalAlpha = 1
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(20, 8, 10, -0.6, 1.2)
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

function drawLCorners(ctx, x, y, w, h, gold, arm = 18) {
  ctx.save()
  ctx.strokeStyle = gold
  ctx.lineWidth = Math.max(3.5, arm * 0.18)
  ctx.lineCap = 'square'
  const corners = [
    [x, y, 1, 1],
    [x + w, y, -1, 1],
    [x, y + h, 1, -1],
    [x + w, y + h, -1, -1],
  ]
  for (const [cx, cy, sx, sy] of corners) {
    ctx.beginPath()
    ctx.moveTo(cx + sx * arm, cy)
    ctx.lineTo(cx, cy)
    ctx.lineTo(cx, cy + sy * arm)
    ctx.stroke()
  }
  ctx.restore()
}

function drawMapsPin(ctx, cx, cy, size = 22) {
  const s = size / 22
  ctx.save()
  ctx.translate(cx - 9 * s, cy - 11 * s)
  ctx.scale(s, s)
  ctx.beginPath()
  ctx.moveTo(9, 0)
  ctx.bezierCurveTo(4.6, 0, 1, 3.5, 1, 7.8)
  ctx.bezierCurveTo(1, 13, 8, 21.2, 8.3, 21.5)
  ctx.bezierCurveTo(8.5, 21.8, 9.5, 21.8, 9.7, 21.5)
  ctx.bezierCurveTo(10, 21.2, 17, 13, 17, 7.8)
  ctx.bezierCurveTo(17, 3.5, 13.4, 0, 9, 0)
  ctx.closePath()
  ctx.fillStyle = '#EA4335'
  ctx.fill()
  ctx.beginPath()
  ctx.arc(9, 7.8, 3.4, 0, Math.PI * 2)
  ctx.fillStyle = '#fff'
  ctx.fill()
  ctx.restore()
}

/**
 * Caja QR. `cy` = centro vertical del QR (no de la tarjeta completa).
 * Con `brackets` dibuja esquinas L doradas. Con `label` reserva espacio arriba.
 */
function drawQrBox(ctx, img, cx, cy, size, {
  dark = false, gold = '#c5a255', brackets = false, label = null, labelColor = '#3c4043',
} = {}) {
  const pad = size * 0.07
  const labelH = label ? Math.max(28, size * 0.1) : 0
  const boxW = size + pad * 2
  const boxH = size + pad * 2 + labelH
  const boxX = cx - boxW / 2
  const boxY = cy - size / 2 - pad - labelH
  ctx.save()
  ctx.fillStyle = '#ffffff'
  if (!dark) {
    ctx.shadowColor = 'rgba(44,42,38,0.14)'
    ctx.shadowBlur = 10
    ctx.shadowOffsetY = 3
  }
  roundRect(ctx, boxX, boxY, boxW, boxH, Math.max(12, size * 0.06))
  ctx.fill()
  ctx.shadowColor = 'transparent'
  ctx.strokeStyle = dark ? gold : 'rgba(44,42,38,0.1)'
  ctx.lineWidth = dark ? 2.5 : 1.2
  ctx.stroke()

  if (label) {
    const fs = Math.max(18, size * 0.07)
    ctx.font = `600 ${fs}px sans-serif`
    const tw = ctx.measureText(label).width
    const pinSize = fs * 1.2
    const groupW = pinSize + 8 + tw
    const gx = cx - groupW / 2
    drawMapsPin(ctx, gx + pinSize / 2, boxY + labelH * 0.55, pinSize)
    ctx.fillStyle = labelColor
    ctx.textAlign = 'left'
    ctx.textBaseline = 'middle'
    ctx.fillText(label, gx + pinSize + 8, boxY + labelH * 0.55)
  }

  const qrY = boxY + labelH + pad
  if (img) {
    ctx.drawImage(img, cx - size / 2, qrY, size, size)
  } else {
    ctx.fillStyle = '#8a3a2a'
    ctx.font = `${Math.max(14, size * 0.08)}px sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText('QR', cx, qrY + size / 2)
  }
  ctx.restore()

  if (brackets) {
    const inset = Math.max(6, pad * 0.25)
    drawLCorners(ctx, boxX - inset, boxY - inset, boxW + inset * 2, boxH + inset * 2, gold, Math.max(28, size * 0.10))
  }
  return { boxW, boxH, boxX, boxY }
}

function drawPasoCirculos(ctx, pasos, x, y, w, tema, {
  invert = false, circleR = 26, captionSize = 24, captionGap = 14,
} = {}) {
  const n = Math.min(3, (pasos || []).length || 3)
  const colW = w / n
  const defaults = [
    'Escanea el código con tu cámara',
    'Revisa nuestra carta',
    'Ingresa el PIN y pide desde tu mesa',
  ]
  const numSize = Math.max(14, circleR * 0.85)
  for (let i = 0; i < n; i += 1) {
    const cx = x + colW * i + colW / 2
    ctx.beginPath()
    ctx.fillStyle = invert ? tema.star : tema.teal
    ctx.arc(cx, y, circleR, 0, Math.PI * 2)
    ctx.fill()
    ctx.beginPath()
    ctx.strokeStyle = tema.gold
    ctx.lineWidth = Math.max(2, circleR * 0.1)
    ctx.arc(cx, y, circleR + 3, 0, Math.PI * 2)
    ctx.stroke()
    ctx.fillStyle = invert ? '#2c2a26' : '#fff'
    ctx.font = `700 ${numSize}px sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(String(i + 1), cx, y + 1)

    ctx.fillStyle = invert ? '#f3efe4' : tema.charcoal
    ctx.font = `400 ${captionSize}px Georgia, serif`
    const texto = String(pasos[i] || defaults[i] || '')
    const lines = wrapText(ctx, texto, colW - 10, 2)
    lines.forEach((ln, li) => {
      ctx.fillText(ln, cx, y + circleR + captionGap + li * (captionSize * 1.25))
    })
  }
  return circleR + captionGap + captionSize * 1.25 * 2
}

/** Ancla Y proporcional al alto de la cara. */
function ay(y0, h, pct) {
  return y0 + h * pct
}

/** Cara A6 del atril (frente) — layout proporcional a H completa. */
function renderAtrilFrente(ctx, box, {
  plantilla, tema, mesa, pin, qrImg, pieMarca,
}) {
  const { x, y, w, h } = box
  const padX = w * 0.06
  const innerX = x + padX
  const innerW = w - padX * 2
  const cx = x + w / 2
  const serif = 'Georgia, "Times New Roman", serif'
  const arabH = Math.max(22, h * 0.038)

  ctx.fillStyle = tema.frenteBg
  ctx.fillRect(x, y, w, h)

  // y≈6%: borde superior
  drawArabesco(ctx, innerX, ay(y, h, 0.045), innerW, arabH, tema.arabescoFrente, tema.gold)

  // y≈11%: hairline + flor
  const ornY = ay(y, h, 0.11)
  ctx.strokeStyle = tema.gold
  ctx.lineWidth = Math.max(1.2, w * 0.002)
  ctx.beginPath()
  ctx.moveTo(cx - innerW * 0.32, ornY)
  ctx.lineTo(cx - 22, ornY)
  ctx.moveTo(cx + 22, ornY)
  ctx.lineTo(cx + innerW * 0.32, ornY)
  ctx.stroke()
  drawFlor(ctx, cx, ornY, Math.max(10, w * 0.018), tema.gold)

  // y≈17%: título grande
  const titulo = plantilla.frente_titulo || '¿Qué pido?'
  const titleSize = Math.min(86, w * 0.07)
  drawCenteredText(ctx, titulo, cx, ay(y, h, 0.17), {
    maxW: innerW * 0.96, maxSize: titleSize, minSize: titleSize * 0.7, color: tema.teal, fontFamily: serif,
  })

  // y≈24%: subtítulo
  const subSize = Math.min(32, w * 0.026)
  drawWrappedCentered(ctx, plantilla.frente_subtitulo || '', cx, ay(y, h, 0.225), {
    maxW: innerW * 0.92, fontSize: subSize, color: tema.charcoal, maxLines: 2, fontFamily: serif, lineHeight: 1.3,
  })

  // y≈29%: taza
  const tazaSize = Math.min(44, w * 0.036)
  drawFlor(ctx, cx - 48, ay(y, h, 0.295), 10, tema.gold)
  drawTaza(ctx, cx, ay(y, h, 0.295), tema.gold, tazaSize)
  drawFlor(ctx, cx + 48, ay(y, h, 0.295), 10, tema.gold)

  if (plantilla.frente_mensaje_especial) {
    ctx.font = `600 ${Math.max(16, w * 0.02)}px sans-serif`
    const tw = Math.min(innerW * 0.9, ctx.measureText(plantilla.frente_mensaje_especial).width + 40)
    const py = ay(y, h, 0.325)
    roundRect(ctx, cx - tw / 2, py, tw, 32, 16)
    ctx.strokeStyle = tema.gold
    ctx.fillStyle = 'rgba(197,162,85,0.12)'
    ctx.fill()
    ctx.stroke()
    ctx.fillStyle = tema.tealDeep
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(plantilla.frente_mensaje_especial, cx, py + 16)
  }

  // y≈35%: pill Mesa | PIN
  const mesaTxt = `${mesa || 'Mesa'}  |  PIN ${pin || '····'}`
  const pillFs = Math.min(30, w * 0.024)
  const pillH = Math.min(64, h * 0.042)
  ctx.font = `700 ${pillFs}px ui-monospace, "Cascadia Mono", monospace`
  const mw = Math.min(innerW * 0.88, ctx.measureText(mesaTxt).width + 48)
  const pillY = ay(y, h, 0.345)
  roundRect(ctx, cx - mw / 2, pillY, mw, pillH, pillH / 2)
  ctx.fillStyle = '#fffdf6'
  ctx.strokeStyle = tema.gold
  ctx.lineWidth = 2.5
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = tema.charcoal
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(mesaTxt, cx, pillY + pillH / 2)

  // y≈40–71%: QR grande (~500px) con brackets L dorados
  const qrSize = Math.min(500, w * 0.42, h * 0.32)
  const qrCy = ay(y, h, 0.555)
  drawQrBox(ctx, qrImg, cx, qrCy, qrSize, {
    gold: tema.goldBracket || tema.gold, brackets: true,
  })

  // y≈77%: pasos 1-2-3 con círculos ~52px + captions ~24px
  const circleR = Math.min(26, w * 0.042) // radio 26 → diámetro ~52
  const captionSize = Math.min(24, w * 0.02)
  drawPasoCirculos(ctx, plantilla.frente_pasos, innerX, ay(y, h, 0.775), innerW, tema, {
    circleR, captionSize, captionGap: Math.max(14, h * 0.01),
  })

  // y≈87%: árabe
  if (plantilla.frente_mostrar_arabe !== false) {
    const arabe = plantilla.frente_arabe || 'أهلاً وسهلاً'
    const arSize = Math.min(38, w * 0.031)
    drawFlor(ctx, cx - innerW * 0.30, ay(y, h, 0.875), 10, tema.gold)
    drawFlor(ctx, cx + innerW * 0.30, ay(y, h, 0.875), 10, tema.gold)
    drawCenteredText(ctx, `✦  ${arabe}  ✦`, cx, ay(y, h, 0.875), {
      maxW: innerW * 0.78, maxSize: arSize, minSize: arSize * 0.65, color: tema.teal,
      fontFamily: '"Noto Naskh Arabic", "Amiri", "Traditional Arabic", serif',
    })
  }

  // y≈91%: bienvenida + url
  drawCenteredText(ctx, plantilla.frente_bienvenida || 'Bienvenido a Fadwa', cx, ay(y, h, 0.915), {
    maxW: innerW * 0.92, maxSize: Math.min(34, w * 0.028), minSize: 20, color: tema.charcoal, fontFamily: serif,
  })
  if (plantilla.frente_pie_url) {
    ctx.fillStyle = '#6a6458'
    ctx.font = `400 ${Math.min(20, w * 0.016)}px sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(plantilla.frente_pie_url, cx, ay(y, h, 0.945))
  }
  if (pieMarca) {
    ctx.fillStyle = '#7a7468'
    ctx.font = `400 ${Math.min(16, w * 0.013)}px sans-serif`
    ctx.fillText(pieMarca, cx, ay(y, h, 0.965))
  }

  // y≈96%: borde inferior
  drawArabesco(ctx, innerX, ay(y, h, 0.975) - arabH / 2, innerW, arabH, tema.arabescoFrente, tema.gold)
}

/** Cara A6 del atril (reverso) — layout proporcional a H completa. */
function renderAtrilReverso(ctx, box, { plantilla, tema, qrImg }) {
  const { x, y, w, h } = box
  const padX = w * 0.06
  const innerX = x + padX
  const innerW = w - padX * 2
  const cx = x + w / 2
  const serif = 'Georgia, "Times New Roman", serif'
  const arabH = Math.max(22, h * 0.038)

  ctx.fillStyle = tema.reversoBg
  ctx.fillRect(x, y, w, h)

  drawArabesco(ctx, innerX, ay(y, h, 0.045), innerW, arabH, tema.arabescoReverso, tema.gold)

  const titulo = plantilla.reverso_titulo || '¿Te gustó?'
  drawCenteredText(ctx, titulo, cx, ay(y, h, 0.155), {
    maxW: innerW * 0.96, maxSize: Math.min(86, w * 0.07), minSize: 36, color: tema.cream, fontFamily: serif,
  })

  const starSize = Math.min(42, w * 0.034)
  drawStars(ctx, cx, ay(y, h, 0.22), tema.star, 5, starSize, Math.max(10, w * 0.012))

  const subSize = Math.min(30, w * 0.024)
  // Resaltar "Google Maps" en dorado: dibujar en 2 pasadas si aparece
  const sub = String(plantilla.reverso_subtitulo || '')
  const gm = 'Google Maps'
  const gi = sub.indexOf(gm)
  if (gi >= 0) {
    ctx.font = `400 ${subSize}px ${serif}`
    const lines = wrapText(ctx, sub, innerW * 0.9, 2)
    let ly = ay(y, h, 0.265)
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    lines.forEach((ln) => {
      const idx = ln.indexOf(gm)
      if (idx < 0) {
        ctx.fillStyle = '#f3efe4'
        ctx.fillText(ln, cx, ly)
      } else {
        const before = ln.slice(0, idx)
        const after = ln.slice(idx + gm.length)
        const bw = ctx.measureText(before).width
        const gw = ctx.measureText(gm).width
        const aw = ctx.measureText(after).width
        const total = bw + gw + aw
        let tx = cx - total / 2
        ctx.fillStyle = '#f3efe4'
        ctx.textAlign = 'left'
        ctx.fillText(before, tx, ly)
        tx += bw
        ctx.fillStyle = tema.star
        ctx.font = `700 ${subSize}px ${serif}`
        ctx.fillText(gm, tx, ly)
        tx += gw
        ctx.fillStyle = '#f3efe4'
        ctx.font = `400 ${subSize}px ${serif}`
        ctx.fillText(after, tx, ly)
        ctx.textAlign = 'center'
      }
      ly += subSize * 1.35
    })
  } else {
    drawWrappedCentered(ctx, sub, cx, ay(y, h, 0.265), {
      maxW: innerW * 0.9, fontSize: subSize, color: '#f3efe4', maxLines: 2, fontFamily: serif,
    })
  }

  // Tarjeta blanca grande (~540×620) con pin Maps ARRIBA del QR (~460)
  const qrSize = Math.min(460, w * 0.38, h * 0.28)
  const qrCy = ay(y, h, 0.545)
  drawQrBox(ctx, qrImg, cx, qrCy, qrSize, {
    dark: true, gold: tema.gold, brackets: false,
    label: plantilla.reverso_etiqueta || 'Google Maps',
    labelColor: '#3c4043',
  })

  const circleR = Math.min(26, w * 0.042) // diámetro ~52
  const captionSize = Math.min(24, w * 0.02)
  drawPasoCirculos(ctx, plantilla.reverso_pasos, innerX, ay(y, h, 0.81), innerW, tema, {
    invert: true, circleR, captionSize, captionGap: Math.max(14, h * 0.01),
  })

  drawArabesco(ctx, innerX, ay(y, h, 0.975) - arabH / 2, innerW, arabH, tema.arabescoReverso, tema.gold)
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
  const pad = w * 0.085
  const innerX = x + pad
  const innerW = w - pad * 2
  const cx = x + w / 2
  const arabH = Math.max(26, h * 0.03)
  const serif = 'Georgia, "Times New Roman", serif'
  // Tipografía ~2.5× más grande para paneles 850×1970
  const titleSize = Math.min(46, w * 0.055)
  const bodySize = Math.min(32, w * 0.038)
  const heroSize = Math.min(68, w * 0.08)

  ctx.fillStyle = tema.frenteBg
  ctx.fillRect(x, y, w, h)

  drawArabesco(ctx, innerX, ay(y, h, 0.03), innerW, arabH, tema.arabescoFrente, tema.gold)

  if (panelN === 1) {
    // Portada: teacup → eyebrow → hero → fecha → ornamento → pill árabe
    const tazaSize = Math.min(64, w * 0.075)
    drawFlor(ctx, cx - 56, ay(y, h, 0.14), 14, tema.gold)
    drawTaza(ctx, cx, ay(y, h, 0.145), tema.gold, tazaSize)
    drawFlor(ctx, cx + 56, ay(y, h, 0.14), 14, tema.gold)

    // Eyebrow evento
    drawCenteredText(ctx, t.portada_titulo || 'Especial Día de la Madre', cx, ay(y, h, 0.28), {
      maxW: innerW * 0.94, maxSize: Math.min(34, w * 0.04), minSize: 20, color: tema.gold, fontFamily: serif, weight: '600',
    })
    // Hero: Cafetería Fadwa · Eventos
    drawCenteredText(ctx, t.portada_subtitulo || 'Cafetería Fadwa · Eventos', cx, ay(y, h, 0.40), {
      maxW: innerW * 0.94, maxSize: heroSize, minSize: 28, color: tema.teal, fontFamily: serif,
    })

    if (t.portada_fecha) {
      const fechaFs = Math.min(28, w * 0.034)
      ctx.font = `600 ${fechaFs}px sans-serif`
      const tw = Math.min(innerW * 0.9, ctx.measureText(t.portada_fecha).width + 48)
      const fy = ay(y, h, 0.52)
      const fh = 48
      roundRect(ctx, cx - tw / 2, fy, tw, fh, fh / 2)
      ctx.strokeStyle = tema.gold
      ctx.lineWidth = 2.2
      ctx.stroke()
      ctx.fillStyle = tema.tealDeep
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(t.portada_fecha, cx, fy + fh / 2)
    }

    // Divisor ornamental
    const divY = ay(y, h, 0.66)
    ctx.strokeStyle = tema.gold
    ctx.lineWidth = 1.4
    ctx.beginPath()
    ctx.moveTo(cx - innerW * 0.28, divY)
    ctx.lineTo(cx - 22, divY)
    ctx.moveTo(cx + 22, divY)
    ctx.lineTo(cx + innerW * 0.28, divY)
    ctx.stroke()
    drawFlor(ctx, cx, divY, 12, tema.gold)

    const arabe = t.portada_arabe || 'أهلاً وسهلاً'
    const pillFs = Math.min(34, w * 0.04)
    ctx.font = `600 ${pillFs}px "Noto Naskh Arabic", Amiri, serif`
    const apw = Math.min(innerW * 0.88, ctx.measureText(`✦  ${arabe}  ✦`).width + 44)
    const apy = ay(y, h, 0.78)
    const aph = 56
    roundRect(ctx, cx - apw / 2, apy, apw, aph, aph / 2)
    ctx.fillStyle = 'rgba(197,162,85,0.14)'
    ctx.strokeStyle = tema.gold
    ctx.lineWidth = 2
    ctx.fill()
    ctx.stroke()
    drawCenteredText(ctx, `✦  ${arabe}  ✦`, cx, apy + aph / 2, {
      maxW: apw - 20, maxSize: pillFs, minSize: 18, color: tema.teal,
      fontFamily: '"Noto Naskh Arabic", Amiri, serif',
    })
    // Ornamento inferior para cerrar la portada
    const div2 = ay(y, h, 0.90)
    ctx.strokeStyle = 'rgba(197,162,85,0.65)'
    ctx.lineWidth = 1.2
    ctx.beginPath()
    ctx.moveTo(cx - innerW * 0.22, div2)
    ctx.lineTo(cx - 16, div2)
    ctx.moveTo(cx + 16, div2)
    ctx.lineTo(cx + innerW * 0.22, div2)
    ctx.stroke()
    drawFlor(ctx, cx, div2, 9, tema.gold)
  } else if (panelN === 5) {
    // Historia: título + bloque editorial generoso + promo + Wi-Fi gold + nota (8%→92%)
    drawCenteredText(ctx, t.solapa_titulo || 'Historia & Cultura Fadwa', cx, ay(y, h, 0.10), {
      maxW: innerW * 0.94, maxSize: titleSize, minSize: 24, color: tema.teal, fontFamily: serif,
    })

    // Bloque editorial con marco — rellena el tercio superior aunque el texto sea corto
    const editTop = ay(y, h, 0.17)
    const editH = h * 0.26
    roundRect(ctx, innerX + 2, editTop, innerW - 4, editH, 14)
    ctx.strokeStyle = 'rgba(197,162,85,0.55)'
    ctx.lineWidth = 1.6
    ctx.stroke()
    ctx.font = `400 ${bodySize}px ${serif}`
    const editLines = wrapText(ctx, t.solapa_texto || '', innerW * 0.86, 8)
    const editBlockH = editLines.length * bodySize * 1.5
    ctx.fillStyle = tema.charcoal
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    editLines.forEach((ln, i) => {
      ctx.fillText(ln, cx, editTop + editH / 2 - editBlockH / 2 + bodySize * 0.75 + i * bodySize * 1.5)
    })

    if (t.solapa_promo) {
      const promoFs = Math.min(28, w * 0.034)
      ctx.font = `600 ${promoFs}px sans-serif`
      const lines = wrapText(ctx, t.solapa_promo, innerW * 0.82, 4)
      const boxH = Math.max(130, lines.length * (promoFs * 1.45) + 56)
      const by = ay(y, h, 0.48)
      roundRect(ctx, innerX + 4, by, innerW - 8, boxH, 16)
      ctx.strokeStyle = tema.gold
      ctx.fillStyle = 'rgba(197,162,85,0.14)'
      ctx.lineWidth = 2.4
      ctx.fill()
      ctx.stroke()
      ctx.fillStyle = tema.tealDeep
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      const textBlockH = lines.length * promoFs * 1.45
      lines.forEach((ln, i) => {
        ctx.fillText(ln, cx, by + boxH / 2 - textBlockH / 2 + promoFs * 0.7 + i * promoFs * 1.45)
      })
    }

    if (t.solapa_wifi) {
      const wifiFs = Math.min(28, w * 0.034)
      ctx.font = `700 ${wifiFs}px sans-serif`
      const ww = Math.min(innerW * 0.92, ctx.measureText(t.solapa_wifi).width + 56)
      const wy = ay(y, h, 0.64)
      const wh = 64
      roundRect(ctx, cx - ww / 2, wy, ww, wh, 14)
      ctx.fillStyle = 'rgba(197,162,85,0.20)'
      ctx.strokeStyle = tema.gold
      ctx.lineWidth = 2.4
      ctx.fill()
      ctx.stroke()
      ctx.fillStyle = tema.charcoal
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(t.solapa_wifi, cx, wy + wh / 2)
    }
    if (t.solapa_nota) {
      ctx.fillStyle = '#6a6458'
      ctx.font = `italic ${Math.min(26, w * 0.032)}px ${serif}`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      const notaLines = wrapText(ctx, t.solapa_nota, innerW * 0.9, 3)
      notaLines.forEach((ln, i) => ctx.fillText(ln, cx, ay(y, h, 0.78) + i * 34))
    }
    // Divisor ornamental inferior
    const divH = ay(y, h, 0.88)
    ctx.strokeStyle = 'rgba(197,162,85,0.55)'
    ctx.lineWidth = 1.2
    ctx.beginPath()
    ctx.moveTo(cx - innerW * 0.2, divH)
    ctx.lineTo(cx - 14, divH)
    ctx.moveTo(cx + 14, divH)
    ctx.lineTo(cx + innerW * 0.2, divH)
    ctx.stroke()
    drawFlor(ctx, cx, divH, 9, tema.gold)
  } else if (panelN === 6) {
    drawCenteredText(ctx, t.contraportada_titulo || '¿Te gustó?', cx, ay(y, h, 0.09), {
      maxW: innerW * 0.94, maxSize: Math.min(52, w * 0.062), minSize: 26, color: tema.teal, fontFamily: serif,
    })
    drawStars(ctx, cx, ay(y, h, 0.16), tema.star, 5, Math.min(42, w * 0.05), 14)
    const qrSize = Math.min(400, innerW * 0.78, h * 0.32)
    drawQrBox(ctx, qrResenasImg, cx, ay(y, h, 0.40), qrSize, { gold: tema.gold, brackets: true })

    const metas = [t.contraportada_direccion, t.contraportada_horario, t.contraportada_instagram].filter(Boolean)
    const metaStart = ay(y, h, 0.64)
    const metaEnd = ay(y, h, 0.88)
    const metaSlot = (metaEnd - metaStart) / Math.max(metas.length, 1)
    metas.forEach((txt, mi) => {
      const my = metaStart + mi * metaSlot + metaSlot * 0.4
      ctx.fillStyle = tema.charcoal
      ctx.font = `500 ${bodySize}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      const lines = wrapText(ctx, txt, innerW * 0.9, 2)
      lines.forEach((ln, li) => ctx.fillText(ln, cx, my + (li - (lines.length - 1) / 2) * bodySize * 1.25))
    })
    if (t.contraportada_pie) {
      ctx.fillStyle = '#7a7468'
      ctx.font = `400 ${Math.min(22, w * 0.026)}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(t.contraportada_pie, cx, ay(y, h, 0.92))
    }
  } else if (panelN === 2) {
    drawCenteredText(ctx, t.menu_titulo || 'Destacados del día', cx, ay(y, h, 0.10), {
      maxW: innerW * 0.94, maxSize: titleSize, minSize: 24, color: tema.teal, fontFamily: serif,
    })
    const items = t.menu_items || []
    const startY = ay(y, h, 0.20)
    const endY = ay(y, h, 0.90)
    const rowH = Math.max(95, (endY - startY) / Math.max(items.length, 1))
    const itemFs = Math.min(32, w * 0.038)
    const priceFs = Math.min(30, w * 0.036)
    items.forEach((it, idx) => {
      const ry = startY + idx * rowH + rowH / 2
      const nombre = String(it.nombre || '')
      const precio = String(it.precio || '')
      ctx.font = `700 ${priceFs}px sans-serif`
      const precioW = ctx.measureText(precio).width
      ctx.fillStyle = tema.charcoal
      ctx.font = `600 ${itemFs}px ${serif}`
      ctx.textAlign = 'left'
      ctx.textBaseline = 'middle'
      let nom = nombre
      const maxNombre = innerW - precioW - 36
      while (nom.length > 3 && ctx.measureText(nom).width > maxNombre) nom = `${nom.slice(0, -2)}…`
      ctx.fillText(nom, innerX, ry)
      ctx.strokeStyle = 'rgba(44,42,38,0.30)'
      ctx.setLineDash([3, 5])
      ctx.lineWidth = 1.6
      ctx.beginPath()
      ctx.moveTo(innerX + ctx.measureText(nom).width + 10, ry)
      ctx.lineTo(innerX + innerW - precioW - 12, ry)
      ctx.stroke()
      ctx.setLineDash([])
      ctx.font = `700 ${priceFs}px sans-serif`
      ctx.textAlign = 'right'
      ctx.fillText(precio, innerX + innerW, ry)
    })
  } else if (panelN === 3) {
    drawCenteredText(ctx, t.combos_titulo || 'Combos para compartir', cx, ay(y, h, 0.09), {
      maxW: innerW * 0.94, maxSize: titleSize, minSize: 22, color: tema.teal, fontFamily: serif,
    })
    const combos = t.combos || []
    const startY = ay(y, h, 0.16)
    const endY = ay(y, h, 0.84)
    const n = Math.max(combos.length, 1)
    const gap = 22
    // Rellenar todo el bloque disponible (~240px+ cada tarjeta)
    const cardH = Math.max(240, (endY - startY - gap * (n - 1)) / n)
    combos.forEach((c, idx) => {
      const cyCard = startY + idx * (cardH + gap)
      roundRect(ctx, innerX, cyCard, innerW, cardH, 16)
      ctx.strokeStyle = tema.gold
      ctx.lineWidth = 2.4
      ctx.stroke()
      const titleFs = Math.min(30, w * 0.036)
      const priceFs = Math.min(28, w * 0.034)
      ctx.fillStyle = tema.teal
      ctx.font = `700 ${titleFs}px ${serif}`
      ctx.textAlign = 'left'
      ctx.textBaseline = 'top'
      ctx.fillText(String(c.titulo || ''), innerX + 20, cyCard + cardH * 0.18)
      ctx.fillStyle = tema.charcoal
      ctx.font = `700 ${priceFs}px sans-serif`
      ctx.textAlign = 'right'
      ctx.fillText(String(c.precio || ''), innerX + innerW - 20, cyCard + cardH * 0.18)
      ctx.fillStyle = '#5a5246'
      ctx.font = `400 ${bodySize}px ${serif}`
      ctx.textAlign = 'left'
      const descLines = wrapText(ctx, c.descripcion || '', innerW - 40, 4)
      descLines.forEach((ln, i) => {
        ctx.fillText(ln, innerX + 20, cyCard + cardH * 0.48 + i * bodySize * 1.35)
      })
    })
    if (t.combos_nota) {
      ctx.fillStyle = tema.tealDeep
      ctx.font = `italic ${Math.min(26, w * 0.032)}px ${serif}`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      const lines = wrapText(ctx, t.combos_nota, innerW * 0.9, 2)
      lines.forEach((ln, i) => ctx.fillText(ln, cx, ay(y, h, 0.90) + i * 32))
    }
  } else if (panelN === 4) {
    const tazaSize = Math.min(56, w * 0.066)
    drawFlor(ctx, cx - 50, ay(y, h, 0.10), 13, tema.gold)
    drawTaza(ctx, cx, ay(y, h, 0.105), tema.gold, tazaSize)
    drawFlor(ctx, cx + 50, ay(y, h, 0.10), 13, tema.gold)
    drawCenteredText(ctx, t.pedido_titulo || '¿Qué pido?', cx, ay(y, h, 0.20), {
      maxW: innerW * 0.94, maxSize: Math.min(52, w * 0.062), minSize: 26, color: tema.teal, fontFamily: serif,
    })
    const qrSize = Math.min(400, innerW * 0.78, h * 0.32)
    drawQrBox(ctx, qrCartaImg, cx, ay(y, h, 0.42), qrSize, { gold: tema.gold, brackets: true })
    drawPasoCirculos(ctx, t.pedido_pasos, innerX, ay(y, h, 0.72), innerW, tema, {
      circleR: Math.min(26, w * 0.032),
      captionSize: Math.min(24, w * 0.028),
      captionGap: 14,
    })
    drawCenteredText(ctx, t.pedido_bienvenida || 'Bienvenido a Fadwa', cx, ay(y, h, 0.90), {
      maxW: innerW * 0.9, maxSize: Math.min(34, w * 0.04), minSize: 20, color: tema.charcoal, fontFamily: serif,
    })
  }

  drawArabesco(ctx, innerX, ay(y, h, 0.965) - arabH / 2, innerW, arabH, tema.arabescoFrente, tema.gold)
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
