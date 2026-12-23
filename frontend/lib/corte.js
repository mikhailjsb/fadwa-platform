// Helpers del Corte X / Corte Z: etiquetas y texto de diferencia de arqueo (sin códigos internos).

import { pesos } from './formato.js'

export const MEDIOS_CORTE = [
  ['efectivo', 'Efectivo'],
  ['credito_tarjeta', 'Tarjeta'],
  ['debito', 'Débito'],
  ['transferencia', 'Transferencia'],
  ['fiado', 'Fiado / crédito'],
]

export function etiquetaDiferencia(diferencia) {
  if (diferencia === null || diferencia === undefined) return 'Sin arqueo aún'
  if (diferencia === 0) return 'Cuadra'
  if (diferencia > 0) return `Sobrante ${pesos(diferencia)}`
  return `Faltante ${pesos(-diferencia)}`
}

export function imprimirCorte(formato = 'ticket') {
  const quitar = () => {
    document.body.classList.remove('imprime-corte', 'imprime-corte-a4', 'imprime-corte-ticket')
    window.removeEventListener('afterprint', quitar)
  }
  window.addEventListener('afterprint', quitar)
  document.body.classList.add('imprime-corte', formato === 'a4' ? 'imprime-corte-a4' : 'imprime-corte-ticket')
  window.print()
}
