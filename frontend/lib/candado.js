// Candado de un solo vuelo: mientras una acción asíncrona está en curso, cualquier otra llamada se ignora.
// Sirve para el cobro: el bloqueo por estado de React (`ocupado`) se aplica después del siguiente re-render, y dos toques (o F8 más un clic)
// llegan antes. Esto se toma de forma síncrona, en el mismo instante de la primera llamada. El servidor sigue exigiendo `Idempotency-Key`.

export function crearCandado() {
  let tomado = false
  return {
    get tomado() { return tomado },
    /** Ejecuta `accion` si el candado está libre y devuelve su resultado; si ya hay una en curso, no hace nada y devuelve `undefined`. */
    async correr(accion) {
      if (tomado) return undefined
      tomado = true
      try {
        return await accion()
      } finally {
        tomado = false
      }
    },
  }
}
