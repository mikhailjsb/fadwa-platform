import { test } from 'node:test'
import assert from 'node:assert/strict'
import { normalizarTelefonoCl, telefonoParaWa } from '../lib/telefono_cl.js'

test('normaliza celulares chilenos +56 9 a E.164', () => {
  assert.equal(normalizarTelefonoCl('912345678'), '+56912345678')
  assert.equal(normalizarTelefonoCl('56912345678'), '+56912345678')
  assert.equal(normalizarTelefonoCl('+56 9 1234 5678'), '+56912345678')
  assert.equal(normalizarTelefonoCl('+56912345678'), '+56912345678')
  assert.equal(normalizarTelefonoCl('812345678'), null)
  assert.equal(normalizarTelefonoCl(''), null)
  assert.equal(telefonoParaWa('+56912345678'), '56912345678')
})
