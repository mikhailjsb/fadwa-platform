import test from 'node:test'
import assert from 'node:assert/strict'
import { codigoValido, textoAcceso, avisoSegundoFactor } from '../lib/cuenta.js'
import { pantallasPara } from '../lib/roles.js'

test('el código de dos pasos son exactamente 6 dígitos', () => {
  for (const ok of ['123456', ' 000000 ']) assert.equal(codigoValido(ok), true)
  for (const mal of ['12345', '1234567', '12a456', '', null, undefined, '123 456']) assert.equal(codigoValido(mal), false)
})

test('un acceso sin local es de todos los locales', () => {
  assert.equal(textoAcceso({ rol: 'caja', sucursal_id: null }), 'caja · Todos los locales')
  assert.equal(textoAcceso({ rol: 'caja', sucursal_id: 'A' }, [{ id: 'A', nombre: 'Local A' }]), 'caja · Local A')
  assert.equal(textoAcceso({ rol: 'caja', sucursal_id: 'Z' }, []), 'caja · Z')
})

test('avisa cuando el rol exige dos pasos y la cuenta no los tiene', () => {
  const roles = [{ rol: 'gerencia', exige_segundo_factor: true }, { rol: 'caja', exige_segundo_factor: false }]
  assert.match(avisoSegundoFactor({ nombre: 'Ana', segundo_factor_activo: false }, 'gerencia', roles), /Ana aún no la activó/)
  assert.equal(avisoSegundoFactor({ nombre: 'Ana', segundo_factor_activo: true }, 'gerencia', roles), '')
  assert.equal(avisoSegundoFactor({ nombre: 'Ana', segundo_factor_activo: false }, 'caja', roles), '')
  assert.equal(avisoSegundoFactor(undefined, 'gerencia', roles), '')
})

test('Accesos aparece solo para administración', () => {
  assert.ok(!pantallasPara(['caja']).some((p) => p.ruta === '/accesos'))
  assert.ok(pantallasPara(['administracion']).some((p) => p.ruta === '/accesos'))
})

import { destinoTrasIngreso, AVISO_2FA_REQUERIDO } from '../lib/cuenta.js'

test('quien necesita el segundo factor va directo a activarlo; el resto, a su pantalla', () => {
  assert.equal(destinoTrasIngreso({ segundo_factor_requerido: true }, '/caja'), '/cuenta?requerido=1')
  assert.equal(destinoTrasIngreso({ segundo_factor_requerido: false }, '/caja'), '/caja')
  assert.equal(destinoTrasIngreso({ mfa_pendiente: true }, '/caja'), '/cuenta?requerido=1')
  assert.equal(destinoTrasIngreso({}, '/bodega'), '/bodega')
  assert.equal(destinoTrasIngreso(undefined, '/bodega'), '/bodega')
  assert.match(AVISO_2FA_REQUERIDO, /dos pasos/)
})
