// Reglas de pantalla de «Mi cuenta» y «Accesos». El servicio decide y valida igual; esto solo evita enviar datos obviamente malos.

export function codigoValido(texto) {
  return /^[0-9]{6}$/.test(String(texto || '').trim())
}

export function textoAcceso(a, locales = []) {
  const local = a.sucursal_id ? (locales.find((l) => l.id === a.sucursal_id) || { nombre: a.sucursal_id }).nombre : 'Todos los locales'
  return `${a.rol} · ${local}`
}

/** Aviso que se muestra al dar un rol que exige verificación en dos pasos a una cuenta que aún no la tiene. */
export function avisoSegundoFactor(cuenta, rol, roles = []) {
  const exige = roles.some((r) => r.rol === rol && r.exige_segundo_factor)
  if (exige && cuenta && !cuenta.segundo_factor_activo) {
    return `«${rol}» exige verificación en dos pasos y ${cuenta.nombre} aún no la activó: no podrá operar hasta hacerlo en «Mi cuenta».`
  }
  return ''
}

/** A dónde va la persona tras ingresar. Si su rol exige verificación en dos pasos y aún no la tiene, directo a activarla:
 *  sin ella el servicio solo le deja ver su cuenta, y mandarla a una pantalla que responde «no permitido» no explica nada. */
export function destinoTrasIngreso(sesion, pantallaDelRol) {
  return sesion && (sesion.segundo_factor_requerido === true || sesion.mfa_pendiente === true) ? '/cuenta?requerido=1' : pantallaDelRol
}

export const AVISO_2FA_REQUERIDO = 'Tu rol exige verificación en dos pasos. Actívala aquí para poder usar el sistema.'
