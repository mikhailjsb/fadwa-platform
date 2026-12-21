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
