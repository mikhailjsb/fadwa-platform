/**
 * Exporta el atril activo a PNG de alta resolución sin dependencias CDN.
 * Usa el DOM del preview (`.atril-hoja-preview`) clonado a un canvas offscreen.
 */

function cargarImagen(src) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('no se pudo cargar la imagen'))
    img.src = src
  })
}

function serializarNodo(nodo) {
  const clone = nodo.cloneNode(true)
  clone.classList.remove('atril-hoja-preview')
  clone.querySelectorAll('.atril-editando, .atril-bloque-activo').forEach((el) => {
    el.classList.remove('atril-editando', 'atril-bloque-activo')
  })
  clone.querySelectorAll('[contenteditable]').forEach((el) => {
    el.removeAttribute('contenteditable')
  })
  const w = nodo.scrollWidth || nodo.offsetWidth || 800
  const h = nodo.scrollHeight || nodo.offsetHeight || 560
  const svg = `<?xml version="1.0" encoding="UTF-8"?>`
    + `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">`
    + `<foreignObject width="100%" height="100%">`
    + `<div xmlns="http://www.w3.org/1999/xhtml" style="width:${w}px;height:${h}px;background:#fff">`
    + new XMLSerializer().serializeToString(clone)
    + `</div></foreignObject></svg>`
  return {
    dataUrl: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`,
    width: w,
    height: h,
  }
}

/**
 * @param {HTMLElement|null} hojaEl  nodo `.atril-hoja` (preview)
 * @param {{ escala?: number, nombre?: string }} opts
 */
export async function exportarAtrilPng(hojaEl, opts = {}) {
  if (!hojaEl || typeof document === 'undefined') {
    throw new Error('No hay vista del atril para exportar')
  }
  const escala = Math.max(1, Math.min(4, Number(opts.escala) || 2.5))
  const nombre = opts.nombre || 'atril-fadwa-mesa-1.png'
  const { dataUrl, width, height } = serializarNodo(hojaEl)
  const img = await cargarImagen(dataUrl)
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * escala)
  canvas.height = Math.round(height * escala)
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
  if (!blob) throw new Error('No se pudo generar el PNG')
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
