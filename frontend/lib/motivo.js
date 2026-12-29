// Motivo obligatorio de una operación sensible (anular un producto, revertir un pago): mínimo 3 letras, sin espacios sobrantes.
export const MOTIVO_MINIMO = 3
export const MOTIVO_MAXIMO = 200

export function motivoLimpio(texto) {
  return String(texto ?? '').replace(/\s+/g, ' ').trim().slice(0, MOTIVO_MAXIMO)
}

export function motivoValido(texto, minimo = MOTIVO_MINIMO) {
  return motivoLimpio(texto).length >= minimo
}
