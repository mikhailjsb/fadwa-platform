// Anular una cuenta vacía desde la caja (#385). Una cuenta a la que se le canceló todo queda abierta en 0 y bloquea la mesa: sin esto el
// personal no podía abrir otra cuenta ahí. El servidor vuelve a validar todo (cuenta abierta, total 0, sin consumo ni pagos, motivo).
import { crearCandado } from './candado.js'

export const MOTIVO_ANULAR_MINIMO = 5

const UNIDAD_CERRADA = ['cancelada', 'baja']

/** ¿La cuenta se puede anular? Abierta, en 0, sin pagos vigentes ni pendientes y sin consumo pendiente. Una cuenta que solo existe en este equipo no. */
export function puedeAnularCuenta(detalle) {
  if (!detalle || detalle.local) return false
  if (detalle.estado !== 'abierta') return false
  if (detalle.total_clp !== 0 || Number(detalle.pagado_clp ?? 0) !== 0) return false
  if ((detalle.unidades || []).some((u) => !UNIDAD_CERRADA.includes(u.estado))) return false
  if ((detalle.pagos || []).some((p) => p.estado === 'pendiente' || (p.estado === 'confirmado' && !p.revertido))) return false
  return true
}

/** Envuelve el envío para que un doble clic mande UNA sola anulación (el candado se toma al instante, antes del siguiente re-render). */
export function anularUnaVez(enviar) {
  const candado = crearCandado()
  return (motivo) => candado.correr(() => enviar(motivo))
}
