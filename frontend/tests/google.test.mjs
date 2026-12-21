import test from 'node:test'
import assert from 'node:assert/strict'
import { leerRetornoGoogle } from '../lib/google.js'

test('sin parámetros no hay aviso ni paso de código', () => {
  assert.deepEqual(leerRetornoGoogle(''), { pideTotp: false, aviso: '' })
  assert.deepEqual(leerRetornoGoogle(undefined), { pideTotp: false, aviso: '' })
})

test('cada error conocido de la API tiene su frase', () => {
  for (const e of ['cuenta_sin_vinculo', 'acceso_denegado', 'google_vencido', 'google_fallo', 'mfa_requerido']) {
    const r = leerRetornoGoogle(`?error=${e}`)
    assert.ok(r.aviso.length > 10, e)
  }
  assert.match(leerRetornoGoogle('?error=cuenta_sin_vinculo').aviso, /vinculada/)
})

test('un código desconocido no se refleja en pantalla', () => {
  const r = leerRetornoGoogle('?error=<script>alert(1)</script>')
  assert.equal(r.aviso, 'No se pudo completar el ingreso con Google.')
  assert.ok(!r.aviso.includes('<'))
})

test('paso=totp_google pide el código', () => {
  assert.equal(leerRetornoGoogle('?paso=totp_google').pideTotp, true)
  assert.equal(leerRetornoGoogle('?paso=otro').pideTotp, false)
})
