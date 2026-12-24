// Helpers compartidos para vouchers e impresión corporativa Fadwa (pantalla).
// Sin códigos internos en textos visibles; el PDF usa el mismo filtrado en backend.

/** Dispara impresión con clase de cuerpo y limpia afterprint (+ fallback 5 s). */
export function imprimirConClase(claseCuerpo) {
  if (typeof document === 'undefined' || typeof window === 'undefined') return
  const cleanup = () => {
    document.body.classList.remove(claseCuerpo)
    window.removeEventListener('afterprint', cleanup)
  }
  document.body.classList.add(claseCuerpo)
  window.addEventListener('afterprint', cleanup, { once: true })
  window.print()
  setTimeout(cleanup, 5000)
}

/** Abre la URL del PDF corporativo en una pestaña (descarga / vista). */
export function abrirPdf(url) {
  if (typeof window === 'undefined' || !url) return
  window.open(url, '_blank', 'noopener,noreferrer')
}
