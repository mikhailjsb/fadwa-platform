// Helpers compartidos para vouchers e impresión corporativa Fadwa (pantalla).
// Sin códigos internos en textos visibles; el PDF usa el mismo filtrado en backend.

/** Dispara impresión con clase(s) de cuerpo y limpia afterprint (+ fallback 5 s). */
export function imprimirConClase(claseCuerpo) {
  if (typeof document === 'undefined' || typeof window === 'undefined') return
  const clases = String(claseCuerpo || '').split(/\s+/).filter(Boolean)
  if (!clases.length) return
  const cleanup = () => {
    document.body.classList.remove(...clases)
    window.removeEventListener('afterprint', cleanup)
  }
  document.body.classList.add(...clases)
  window.addEventListener('afterprint', cleanup, { once: true })
  window.print()
  setTimeout(cleanup, 5000)
}

/**
 * Imprime un documento HTML aislado en un iframe oculto.
 * Evita filtrar chrome de /gestion u otras pantallas al PDF.
 */
export function imprimirHtmlAislado(htmlDocumento) {
  if (typeof document === 'undefined' || typeof window === 'undefined') return
  const html = String(htmlDocumento || '').trim()
  if (!html) return

  const prev = document.getElementById('fadwa-print-frame')
  if (prev) prev.remove()

  const iframe = document.createElement('iframe')
  iframe.id = 'fadwa-print-frame'
  iframe.setAttribute('aria-hidden', 'true')
  iframe.setAttribute('title', 'Documento para imprimir')
  Object.assign(iframe.style, {
    position: 'fixed',
    right: '0',
    bottom: '0',
    width: '0',
    height: '0',
    border: '0',
    opacity: '0',
    pointerEvents: 'none',
  })
  document.body.appendChild(iframe)

  const doc = iframe.contentDocument || iframe.contentWindow?.document
  if (!doc) {
    iframe.remove()
    return
  }
  doc.open()
  doc.write(html)
  doc.close()
  // El <title> del documento (p. ej. Lista-de-compra-Fadwa-YYYY-MM-DD) define
  // el nombre del PDF al guardar; sincronizar también el title del iframe.
  const docTitle = String(doc.title || '').trim()
  if (docTitle) iframe.setAttribute('title', docTitle)

  const win = iframe.contentWindow
  const cleanup = () => {
    try { win?.removeEventListener('afterprint', cleanup) } catch { /* ignore */ }
    setTimeout(() => { try { iframe.remove() } catch { /* ignore */ } }, 400)
  }

  const disparar = () => {
    try {
      win?.addEventListener('afterprint', cleanup, { once: true })
      win?.focus()
      win?.print()
    } catch {
      cleanup()
      return
    }
    setTimeout(cleanup, 8000)
  }

  // Esperar imágenes (logo) antes de print para que salgan en el PDF.
  const imgs = Array.from(doc.images || [])
  if (!imgs.length) {
    setTimeout(disparar, 50)
    return
  }
  let pending = imgs.length
  const done = () => {
    pending -= 1
    if (pending <= 0) setTimeout(disparar, 40)
  }
  imgs.forEach((img) => {
    if (img.complete) done()
    else {
      img.addEventListener('load', done, { once: true })
      img.addEventListener('error', done, { once: true })
    }
  })
  setTimeout(() => { if (pending > 0) disparar() }, 1500)
}

/** Abre la URL del PDF corporativo en una pestaña (descarga / vista). */
export function abrirPdf(url) {
  if (typeof window === 'undefined' || !url) return
  window.open(url, '_blank', 'noopener,noreferrer')
}
