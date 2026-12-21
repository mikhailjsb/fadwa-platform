import test from 'node:test'
import assert from 'node:assert/strict'
import { limpiarCodigoRetiro, mensajeRetiro, resumenPedidoWeb } from '../lib/retiro.js'

test('acepta el código como lo escribe una persona o lo entrega un lector de QR', () => {
  for (const ok of ['K7QM2', 'k7qm2', ' k7 qm2 ', 'K7-QM2', 'FADWA:K7QM2', 'fadwa k7qm2', 'K7QM2\n']) assert.equal(limpiarCodigoRetiro(ok), 'K7QM2', ok)
})

test('rechaza lo que no puede ser un código (largo, letras ambiguas, otros tipos)', () => {
  for (const mal of ['', 'K7QM', 'K7QM22', 'K7QMO', 'K7QM1', 'K7QML', 'K7QMI', 'K7QM!', null, undefined, 12345, {}]) assert.equal(limpiarCodigoRetiro(mal), null, String(mal))
})

test('los mensajes dicen qué hacer', () => {
  assert.match(mensajeRetiro(404), /este local/)
  assert.match(mensajeRetiro(422), /5 letras o números/)
  assert.match(mensajeRetiro(500), /Intenta de nuevo/)
})

test('el resumen de la caja muestra código, nombre, estado y cobro', () => {
  const p = { codigo: 'K7QM2', nombre: 'Pedido web Ana', estado: 'listo', por_cobrar_clp: 4400 }
  assert.equal(resumenPedidoWeb(p, (n) => `$${n}`), 'Pedido K7QM2 · Ana · listo para entregar · por cobrar $4400')
  assert.equal(resumenPedidoWeb({ ...p, nombre: 'Pedido web', por_cobrar_clp: 0 }), 'Pedido K7QM2 · listo para entregar · pagado')
  assert.equal(resumenPedidoWeb(null), '')
})
