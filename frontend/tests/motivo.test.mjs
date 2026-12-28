import test from 'node:test'
import assert from 'node:assert/strict'
import { motivoLimpio, motivoValido } from '../lib/motivo.js'

test('el motivo se limpia y exige al menos 3 caracteres', () => {
  assert.equal(motivoLimpio('  error   de   digitación  '), 'error de digitación')
  assert.equal(motivoLimpio(null), '')
  assert.equal(motivoLimpio('x'.repeat(500)).length, 200)
  assert.equal(motivoValido('  a  '), false)
  assert.equal(motivoValido('  no  '), false)
  assert.equal(motivoValido('cliente se arrepintió'), true)
})
