/**
 * Exporta el atril / tríptico a PNG de alta resolución.
 * Inlinea estilos computados + assets (img/svg) antes de rasterizar vía foreignObject,
 * para que el PNG sea pixel-perfect (no HTML crudo sin CSS).
 */

const PROPS_ESTILO = [
  'align-content', 'align-items', 'align-self', 'background', 'background-color',
  'background-image', 'background-position', 'background-repeat', 'background-size',
  'border', 'border-radius', 'border-collapse', 'border-color', 'border-style',
  'border-width', 'border-top', 'border-right', 'border-bottom', 'border-left',
  'bottom', 'box-shadow', 'box-sizing', 'color', 'column-gap', 'cursor',
  'display', 'flex', 'flex-basis', 'flex-direction', 'flex-grow', 'flex-shrink',
  'flex-wrap', 'font', 'font-family', 'font-size', 'font-style', 'font-weight',
  'gap', 'grid-template-columns', 'grid-template-rows', 'height', 'justify-content',
  'justify-items', 'left', 'letter-spacing', 'line-height', 'list-style',
  'margin', 'margin-top', 'margin-right', 'margin-bottom', 'margin-left',
  'max-height', 'max-width', 'min-height', 'min-width', 'object-fit', 'opacity',
  'order', 'outline', 'overflow', 'overflow-x', 'overflow-y', 'padding',
  'padding-top', 'padding-right', 'padding-bottom', 'padding-left',
  'position', 'right', 'row-gap', 'text-align', 'text-decoration', 'text-transform',
  'top', 'transform', 'transform-origin', 'vertical-align', 'visibility',
  'white-space', 'width', 'word-break', 'z-index', 'print-color-adjust',
  '-webkit-print-color-adjust', 'direction', 'unicode-bidi', 'filter',
]

function cargarImagen(src) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('no se pudo cargar la imagen'))
    img.crossOrigin = 'anonymous'
    img.src = src
  })
}

function canvasADataUrl(img) {
  const c = document.createElement('canvas')
  c.width = img.naturalWidth || img.width || 1
  c.height = img.naturalHeight || img.height || 1
  const ctx = c.getContext('2d')
  ctx.drawImage(img, 0, 0)
  try {
    return c.toDataURL('image/png')
  } catch {
    return img.src
  }
}

async function inlineImagenes(raiz) {
  const imgs = [...raiz.querySelectorAll('img')]
  await Promise.all(imgs.map(async (img) => {
    const src = img.getAttribute('src') || ''
    if (!src || src.startsWith('data:')) return
    try {
      const loaded = await cargarImagen(src)
      img.setAttribute('src', canvasADataUrl(loaded))
    } catch {
      /* deja el src original */
    }
  }))

  // SVG externos / background-image url(...) no-data → se dejan; arabescos ya son data-URL.
  const conBg = [raiz, ...raiz.querySelectorAll('*')]
  for (const el of conBg) {
    const bg = el.style?.backgroundImage || ''
    if (bg.includes('url(') && !bg.includes('data:')) {
      // Sin red: mejor vaciar para no romper foreignObject.
      el.style.backgroundImage = 'none'
    }
  }
}

function inlineEstilosComputados(origen, destino) {
  if (!origen || !destino || origen.nodeType !== 1 || destino.nodeType !== 1) return
  const computed = window.getComputedStyle(origen)
  const partes = []
  for (const prop of PROPS_ESTILO) {
    try {
      const val = computed.getPropertyValue(prop)
      if (val && val !== 'initial' && val !== '') partes.push(`${prop}:${val}`)
    } catch {
      /* ignore */
    }
  }
  // Variables CSS usadas por arabescos / brackets.
  for (const custom of ['--atril-arabesco-gold', '--atril-bracket', '--triptico-gold', '--triptico-teal', '--triptico-accent']) {
    const v = computed.getPropertyValue(custom)
    if (v) partes.push(`${custom}:${v}`)
  }
  const prev = destino.getAttribute('style') || ''
  destino.setAttribute('style', `${partes.join(';')};${prev}`)

  const kidsO = [...origen.children]
  const kidsD = [...destino.children]
  const n = Math.min(kidsO.length, kidsD.length)
  for (let i = 0; i < n; i += 1) inlineEstilosComputados(kidsO[i], kidsD[i])
}

function limpiarClone(clone) {
  clone.classList.remove('atril-hoja-preview', 'triptico-cuaderno-preview')
  clone.style.transform = 'none'
  clone.style.filter = 'none'
  clone.style.marginBottom = '0'
  clone.style.position = 'relative'
  clone.querySelectorAll('.atril-editando, .atril-bloque-activo').forEach((el) => {
    el.classList.remove('atril-editando', 'atril-bloque-activo')
  })
  clone.querySelectorAll('.triptico-panel-etiqueta, .triptico-item-x, .triptico-add, .no-imprimir, .atril-bloque-editor').forEach((el) => {
    el.remove()
  })
  clone.querySelectorAll('[contenteditable]').forEach((el) => {
    el.removeAttribute('contenteditable')
  })
  clone.querySelectorAll('input, textarea').forEach((el) => {
    const span = document.createElement('span')
    span.textContent = el.value || ''
    span.setAttribute('style', el.getAttribute('style') || '')
    el.replaceWith(span)
  })
  // Nunca exportar outlines/cursors de edición.
  clone.querySelectorAll('.atril-bloque, [data-bloque]').forEach((el) => {
    el.style.outline = 'none'
    el.style.boxShadow = 'none'
    el.style.background = 'transparent'
    el.style.cursor = 'default'
  })
}

function cssCriticoDesdeDocumento() {
  const chunks = []
  try {
    for (const sheet of document.styleSheets) {
      let rules
      try {
        rules = sheet.cssRules
      } catch {
        continue
      }
      if (!rules) continue
      for (const rule of rules) {
        const txt = rule.cssText || ''
        if (/atril-|triptico-|@font-face/.test(txt)) chunks.push(txt)
      }
    }
  } catch {
    /* ignore */
  }
  return chunks.join('\n')
}

async function serializarNodoConEstilos(nodo) {
  const rect = nodo.getBoundingClientRect()
  // Usar tamaño layout real (sin scale del preview).
  const scaleX = rect.width && nodo.offsetWidth ? rect.width / nodo.offsetWidth : 1
  const scaleY = rect.height && nodo.offsetHeight ? rect.height / nodo.offsetHeight : 1
  const w = Math.max(1, Math.round((nodo.scrollWidth || nodo.offsetWidth || rect.width) * (scaleX < 0.99 || scaleX > 1.01 ? 1 : 1)))
  const h = Math.max(1, Math.round((nodo.scrollHeight || nodo.offsetHeight || rect.height)))

  // Medir dimensiones “lógicas” quitando el transform scale del preview.
  const logicalW = Math.max(1, Math.round(nodo.offsetWidth || (rect.width / (scaleX || 1)) || 800))
  const logicalH = Math.max(1, Math.round(nodo.offsetHeight || (rect.height / (scaleY || 1)) || 560))

  const clone = nodo.cloneNode(true)
  limpiarClone(clone)
  inlineEstilosComputados(nodo, clone)
  await inlineImagenes(clone)
  // Re-aplica limpieza visual tras inlined computed styles (outline hover/activo).
  clone.querySelectorAll('.atril-bloque, [data-bloque], .atril-bloque-activo').forEach((el) => {
    el.classList.remove('atril-bloque-activo', 'atril-editando')
    el.style.outline = 'none'
    el.style.outlineColor = 'transparent'
    el.style.boxShadow = 'none'
    el.style.cursor = 'default'
  })

  // Forzar tamaño lógico sin scale.
  clone.style.transform = 'none'
  clone.style.filter = 'none'
  clone.style.width = `${logicalW}px`
  clone.style.height = `${logicalH}px`
  clone.style.maxWidth = 'none'
  clone.style.margin = '0'

  const estiloExtra = cssCriticoDesdeDocumento()
  const xhtml = new XMLSerializer().serializeToString(clone)
  const svg = `<?xml version="1.0" encoding="UTF-8"?>`
    + `<svg xmlns="http://www.w3.org/2000/svg" width="${logicalW}" height="${logicalH}">`
    + `<foreignObject width="100%" height="100%">`
    + `<div xmlns="http://www.w3.org/1999/xhtml" style="width:${logicalW}px;height:${logicalH}px;background:#fff;margin:0;padding:0">`
    + `<style>${estiloExtra}</style>`
    + xhtml
    + `</div></foreignObject></svg>`
  return {
    dataUrl: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`,
    width: logicalW,
    height: logicalH,
    rawW: w,
    rawH: h,
  }
}

/**
 * Alternativa robusta: captura vía canvas 2D dibujando el nodo renderizado
 * con un clone offscreen a escala natural (sin transform) + html→canvas.
 * Preferimos foreignObject con estilos inlined; si falla, dibuja placeholder.
 */
async function rasterizar(dataUrl, width, height, escala) {
  const img = await cargarImagen(dataUrl)
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * escala)
  canvas.height = Math.round(height * escala)
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.imageSmoothingEnabled = true
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
  return canvas
}

/**
 * @param {HTMLElement|null} hojaEl  nodo `.atril-hoja` o `.triptico-cuaderno` (preview)
 * @param {{ escala?: number, nombre?: string, anchoObjetivo?: number, altoObjetivo?: number, returnBlob?: boolean }} opts
 */
export async function exportarAtrilPng(hojaEl, opts = {}) {
  if (!hojaEl || typeof document === 'undefined') {
    throw new Error('No hay vista del atril para exportar')
  }
  const escala = Math.max(1, Math.min(4, Number(opts.escala) || 2.5))
  const nombre = opts.nombre || 'atril-fadwa-mesa-1.png'

  // Quitar temporalmente el scale del preview para medir/clonar 1:1.
  const prevTransform = hojaEl.style.transform
  const prevFilter = hojaEl.style.filter
  const prevMargin = hojaEl.style.marginBottom
  const habiaPreview = hojaEl.classList.contains('atril-hoja-preview')
    || hojaEl.classList.contains('triptico-cuaderno-preview')
  const editRestore = []
  hojaEl.style.transform = 'none'
  hojaEl.style.filter = 'none'
  hojaEl.style.marginBottom = '0'
  hojaEl.classList.remove('atril-hoja-preview', 'triptico-cuaderno-preview')
  hojaEl.querySelectorAll('.atril-bloque, .atril-bloque-activo, [data-bloque]').forEach((el) => {
    editRestore.push({
      el,
      outline: el.style.outline,
      boxShadow: el.style.boxShadow,
      activo: el.classList.contains('atril-bloque-activo'),
    })
    el.classList.remove('atril-bloque-activo', 'atril-editando')
    el.style.outline = 'none'
    el.style.boxShadow = 'none'
  })

  let serial
  try {
    // Forzar reflow
    void hojaEl.offsetWidth
    serial = await serializarNodoConEstilos(hojaEl)
  } finally {
    if (habiaPreview) {
      if (hojaEl.classList.contains('triptico-cuaderno') || hojaEl.querySelector?.('.triptico-hoja')) {
        hojaEl.classList.add('triptico-cuaderno-preview')
      } else {
        hojaEl.classList.add('atril-hoja-preview')
      }
    }
    hojaEl.style.transform = prevTransform
    hojaEl.style.filter = prevFilter
    hojaEl.style.marginBottom = prevMargin
    editRestore.forEach(({ el, outline, boxShadow, activo }) => {
      el.style.outline = outline
      el.style.boxShadow = boxShadow
      if (activo) el.classList.add('atril-bloque-activo')
    })
  }

  let targetW = Math.round(serial.width * escala)
  let targetH = Math.round(serial.height * escala)
  if (opts.anchoObjetivo && opts.altoObjetivo) {
    targetW = opts.anchoObjetivo
    targetH = opts.altoObjetivo
  } else if (!opts.escala) {
    // Default atril A4 landscape ~2480×1754
    const ratio = serial.width / serial.height
    if (Math.abs(ratio - (297 / 210)) < 0.15 || Math.abs(ratio - (279.4 / 215.9)) < 0.15) {
      targetW = 2480
      targetH = Math.round(2480 / ratio)
    }
  }

  const canvas = await rasterizar(serial.dataUrl, serial.width, serial.height, targetW / serial.width)
  // Ajuste exacto si el ratio de escala no calzó enteros.
  if (canvas.width !== targetW || canvas.height !== targetH) {
    const final = document.createElement('canvas')
    final.width = targetW
    final.height = targetH
    const fctx = final.getContext('2d')
    fctx.fillStyle = '#ffffff'
    fctx.fillRect(0, 0, targetW, targetH)
    fctx.imageSmoothingEnabled = true
    fctx.imageSmoothingQuality = 'high'
    fctx.drawImage(canvas, 0, 0, targetW, targetH)
    const blob = await new Promise((resolve) => final.toBlob(resolve, 'image/png'))
    if (!blob) throw new Error('No se pudo generar el PNG')
    if (opts.returnBlob) return { blob, width: targetW, height: targetH, nombre }
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = nombre
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1500)
    return { width: targetW, height: targetH, nombre }
  }

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
  if (!blob) throw new Error('No se pudo generar el PNG')
  if (opts.returnBlob) return { blob, width: canvas.width, height: canvas.height, nombre }
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nombre
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1500)
  return { width: canvas.width, height: canvas.height, nombre }
}

/**
 * Comprime un File de imagen a data URL ≤ maxBytes (por defecto 350 KB).
 * Acepta PNG/JPG/WebP; SVG se pasa saneado si es pequeño.
 */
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
