import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { accionDeCuenta, etiquetaDeCuenta, hayCuentasPorCerrar } from '../lib/cuentas_por_cerrar.js'

const conSaldo = { cuenta_id: 'C1', mesa_id: 'M3', saldo_clp: 4000, unidades: 2, vacia: false }
const vacia = { cuenta_id: 'C2', mesa_id: null, saldo_clp: 0, unidades: 0, vacia: true }

test('sin cuentas por cerrar no se bloquea nada', () => {
  assert.equal(hayCuentasPorCerrar([]), false)
  assert.equal(hayCuentasPorCerrar(undefined), false)
  assert.equal(hayCuentasPorCerrar([conSaldo]), true)
})

test('una cuenta con consumo se cobra y una vacía se anula', () => {
  assert.equal(accionDeCuenta(conSaldo), 'cobrar')
  assert.equal(accionDeCuenta(vacia), 'anular')
  assert.match(etiquetaDeCuenta(conSaldo), /Mesa 3/)
  assert.match(etiquetaDeCuenta(vacia), /Mostrador · vacía/)
})

test('la pantalla de cierre del turno y del día lista las cuentas, lleva a ellas y bloquea el botón', () => {
  const turno = readFileSync(new URL('../app/caja/turno.js', import.meta.url), 'utf8')
  assert.match(turno, /<CuentasPorCerrar lista=\{cuentas\}/)
  assert.match(turno, /disabled=\{hayCuentasPorCerrar\(cuentas\)\}>Cerrar turno/)
  assert.match(turno, /hayCuentasPorCerrar\(dia\.cuentas_por_cerrar\)/)
  const page = readFileSync(new URL('../app/caja/page.js', import.meta.url), 'utf8')
  assert.match(page, /onIrACuenta=\{\(id\) => \{ setCuentaId\(id\); setPestana\('mesas'\) \}\}/)
})
