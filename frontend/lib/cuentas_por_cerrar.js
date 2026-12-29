// #384 (primer corte): el turno y el día no cierran con cuentas abiertas. La pantalla las lista y lleva a cobrarlas, o a anularlas si están vacías.

/** Lo que dice el servicio en `cuentas_por_cerrar`: {cuenta_id, mesa_id, saldo_clp, unidades, vacia}. */
export function hayCuentasPorCerrar(lista) {
  return Array.isArray(lista) && lista.length > 0
}

/** Qué hay que hacer con la cuenta: anular si está vacía, cobrar si no. */
export function accionDeCuenta(cuenta) {
  return cuenta && cuenta.vacia ? 'anular' : 'cobrar'
}

export function etiquetaDeCuenta(cuenta) {
  const donde = cuenta.mesa_id ? `Mesa ${String(cuenta.mesa_id).replace(/^M/i, '')}` : 'Mostrador'
  return cuenta.vacia ? `${donde} · vacía` : `${donde} · ${cuenta.unidades} producto(s)`
}
