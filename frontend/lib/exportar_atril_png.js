/**
 * Exportación PNG del atril / tríptico.
 *
 * Implementación: Canvas 2D determinista (sin foreignObject ni getComputedStyle).
 * Ver `render_impresion_canvas.js`.
 */

export {
  FORMATOS_PAPEL_ATRIL,
  FORMATO_TRIPTICO,
  resolverFormatoPapel,
  exportarImpresionPng,
  exportarAtrilPng,
  comprimirImagenAtril,
} from './render_impresion_canvas.js'
