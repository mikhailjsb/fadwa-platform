// Retorno del login con Google: la API redirige a /login?error=… o /login?paso=totp_google. Solo traduce; no decide nada de seguridad.

const AVISOS = {
  cuenta_sin_vinculo: 'Esa cuenta de Google no está vinculada a un usuario de Fadwa. Pide a Administración que registre tu correo.',
  acceso_denegado: 'Google no autorizó el ingreso.',
  google_vencido: 'El intento de ingreso con Google venció. Vuelve a intentarlo.',
  google_fallo: 'No se pudo completar el ingreso con Google. Intenta de nuevo o usa tu usuario y clave.',
  mfa_requerido: 'Tu rol exige verificación en dos pasos y tu cuenta aún no la tiene activa. Actívala con tu usuario y clave.',
}

/** search: la parte «?a=b» de la URL. Devuelve { aviso, pideTotp }. Un código desconocido no se muestra tal cual (no se refleja texto de la URL). */
export function leerRetornoGoogle(search) {
  const p = new URLSearchParams(search || '')
  const error = p.get('error')
  return {
    pideTotp: p.get('paso') === 'totp_google',
    aviso: error ? AVISOS[error] || 'No se pudo completar el ingreso con Google.' : '',
  }
}
