import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { MOTIVO_ANULAR_MINIMO, anularUnaVez, puedeAnularCuenta } from '../lib/anular_cuenta.js'
import { motivoValido } from '../lib/motivo.js'

const vacia = { estado: 'abierta', total_clp: 0, pagado_clp: 0, unidades: [], pagos: [] }

test('aparece en una cuenta abierta, en 0, sin pagos y sin consumo pendiente', () => {
  assert.equal(puedeAnularCuenta(vacia), true)
  // el caso del issue: se agregó un café y se canceló → la cuenta quedó en 0 con una unidad cancelada
  assert.equal(puedeAnularCuenta({ ...vacia, unidades: [{ estado: 'cancelada' }, { estado: 'baja' }] }), true)
  // un pago ya revertido no cuenta como pago vigente
  assert.equal(puedeAnularCuenta({ ...vacia, pagos: [{ estado: 'confirmado', revertido: true }] }), true)
})

test('no aparece si hay saldo, consumo pendiente, pagos o la cuenta no está abierta', () => {
  assert.equal(puedeAnularCuenta({ ...vacia, total_clp: 4000 }), false, 'con total')
  assert.equal(puedeAnularCuenta({ ...vacia, pagado_clp: 1000 }), false, 'con lo pagado')
  for (const estado of ['registrada', 'enviada', 'preparada', 'entregada']) {
    assert.equal(puedeAnularCuenta({ ...vacia, unidades: [{ estado }] }), false, `con una unidad ${estado}`)
  }
  assert.equal(puedeAnularCuenta({ ...vacia, pagos: [{ estado: 'confirmado', revertido: false }] }), false, 'con un pago vigente')
  assert.equal(puedeAnularCuenta({ ...vacia, pagos: [{ estado: 'pendiente' }] }), false, 'con un pago pendiente')
  assert.equal(puedeAnularCuenta({ ...vacia, estado: 'liquidada' }), false)
  assert.equal(puedeAnularCuenta({ ...vacia, estado: 'anulada' }), false)
})

test('no aparece sin cuenta, ni en una cuenta que solo existe en este equipo (sin conexión)', () => {
  assert.equal(puedeAnularCuenta(null), false)
  assert.equal(puedeAnularCuenta(undefined), false)
  assert.equal(puedeAnularCuenta({ ...vacia, local: true }), false)
  assert.equal(puedeAnularCuenta({ ...vacia, total_clp: null }), false, 'un total desconocido no se asume 0')
})

test('el motivo de anular una cuenta pide al menos 5 caracteres; el mínimo general no cambia', () => {
  assert.equal(MOTIVO_ANULAR_MINIMO, 5)
  assert.equal(motivoValido('abcd', MOTIVO_ANULAR_MINIMO), false)
  assert.equal(motivoValido('  abcd  ', MOTIVO_ANULAR_MINIMO), false, 'los espacios no cuentan')
  assert.equal(motivoValido('abcde', MOTIVO_ANULAR_MINIMO), true)
  assert.equal(motivoValido('abc'), true, 'anular un producto sigue pidiendo 3')
})

test('un doble clic envía UNA sola anulación', async () => {
  let envios = 0
  let liberar
  const enviar = (motivo) => { envios += 1; return new Promise((r) => { liberar = () => r({ motivo }) }) }
  const anular = anularUnaVez(enviar)
  const a = anular('Cliente se fue sin consumir')
  const b = anular('Cliente se fue sin consumir')   // segundo clic antes de que responda el servidor
  assert.equal(envios, 1)
  liberar()
  assert.deepEqual(await a, { motivo: 'Cliente se fue sin consumir' })
  assert.equal(await b, undefined)
  assert.equal(envios, 1)
  // terminada la primera, otra anulación (otra cuenta) sí se puede enviar
  const c = anular('Otra cuenta vacía')
  liberar()
  await c
  assert.equal(envios, 2)
})

test('la pantalla de caja muestra «Anular cuenta» solo cuando puedeAnularCuenta lo permite y llama a la ruta nueva', () => {
  const ticket = readFileSync(new URL('../app/caja/ticket_pos.js', import.meta.url), 'utf8')
  assert.match(ticket, /puedeAnularCuenta\(detalle\)/)
  assert.match(ticket, /Anular cuenta/)
  assert.match(ticket, /data-testid="anular-cuenta"/)
  const page = readFileSync(new URL('../app/caja/page.js', import.meta.url), 'utf8')
  assert.match(page, /\/cafeteria\/cuentas\/\$\{id\}\/anular/)
  assert.match(page, /minimo: MOTIVO_ANULAR_MINIMO/)
})
