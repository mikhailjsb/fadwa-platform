/** Normaliza celular chileno a E.164 `+569XXXXXXXX`. */

export function normalizarTelefonoCl(valor) {
  const digitos = String(valor || '').replace(/\D/g, '')
  let e164 = ''
  if (digitos.startsWith('569') && digitos.length === 11) e164 = `+${digitos}`
  else if (digitos.startsWith('9') && digitos.length === 9) e164 = `+56${digitos}`
  else if (digitos.startsWith('56') && digitos.length === 11 && digitos[2] === '9') e164 = `+${digitos}`
  else return null
  return /^\+569\d{8}$/.test(e164) ? e164 : null
}

export function telefonoParaWa(e164) {
  return String(e164 || '').replace(/\D/g, '')
}
