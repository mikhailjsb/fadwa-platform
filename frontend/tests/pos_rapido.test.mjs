import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  prefijoReferencia,
  referenciaCobro,
  resolverReferencia,
  requiereSelector,
  resumenTicketRapido,
  tituloTicket,
  estadoPedidoWebLegible,
} from '../lib/pos_rapido.js'

test('prefijos de referencia por medio: EF / TJ / TR', () => {
  assert.equal(prefijoReferencia('efectivo'), 'EF')
  assert.equal(prefijoReferencia('tarjeta'), 'TJ')
  assert.equal(prefijoReferencia('transferencia'), 'TR')
  assert.equal(prefijoReferencia('otro'), 'EF')
})

test('referenciaCobro autogenera TJ-/TR-/EF- con id estable', () => {
  assert.equal(referenciaCobro('tarjeta', 'abc'), 'TJ-abc')
  assert.equal(referenciaCobro('transferencia', 'xyz'), 'TR-xyz')
  assert.equal(referenciaCobro('efectivo', '1'), 'EF-1')
  const auto = referenciaCobro('tarjeta')
  assert.match(auto, /^TJ-.+/)
})

test('resolverReferencia usa voucher si hay; si no, autogenera', () => {
  assert.equal(resolverReferencia('tarjeta', '  VOUCHER-9  '), 'VOUCHER-9')
  assert.equal(resolverReferencia('tarjeta', '', 'uid-1'), 'TJ-uid-1')
  assert.equal(resolverReferencia('transferencia', null, 'uid-2'), 'TR-uid-2')
  assert.equal(resolverReferencia('efectivo', '  ', 'uid-3'), 'EF-uid-3')
})

test('requiereSelector: tamaños o extras obligan popover en Más vendidos', () => {
  assert.equal(requiereSelector(null), false)
  assert.equal(requiereSelector({ nombre: 'Agua' }), false)
  assert.equal(requiereSelector({ variantes: [], modificadores: [] }), false)
  assert.equal(requiereSelector({ variantes: [{ variante_id: 'G', nombre: 'Grande' }] }), true)
  assert.equal(requiereSelector({ modificadores: [{ modificador_id: 'avena', nombre: 'Avena' }] }), true)
  assert.equal(requiereSelector({
    variantes: [{ variante_id: 'G' }],
    modificadores: [{ modificador_id: 'avena' }],
  }), true)
})

test('resumenTicketRapido: conteo de carrito, cocina y vacío', () => {
  assert.deepEqual(resumenTicketRapido({}), {
    itemsCarrito: 0,
    pendientesCocina: 0,
    itemsCuenta: 0,
    totalItems: 0,
    totalReferenciaCarrito: 0,
    tienePendientes: false,
    vacio: true,
  })
  const r = resumenTicketRapido({
    carrito: [{ cantidad: 2, precio_clp: 1500 }, { cantidad: 1, precio_clp: 2000 }],
    unidades: [
      { estado: 'registrada', cantidad: 1 },
      { estado: 'enviada', cantidad: 2 },
      { estado: 'cancelada', cantidad: 9 },
    ],
  })
  assert.equal(r.itemsCarrito, 3)
  assert.equal(r.pendientesCocina, 1)
  assert.equal(r.itemsCuenta, 3)
  assert.equal(r.totalItems, 6)
  assert.equal(r.totalReferenciaCarrito, 5000)
  assert.equal(r.tienePendientes, true)
  assert.equal(r.vacio, false)
})

test('resumenTicketRapido respeta estado local «guardada» para cocina', () => {
  const r = resumenTicketRapido({
    local: true,
    unidades: [{ estado: 'guardada', cantidad: 2 }, { estado: 'registrada', cantidad: 1 }],
  })
  assert.equal(r.pendientesCocina, 1)
})

test('tituloTicket: Mostrador, mesa o pedido web', () => {
  assert.equal(tituloTicket({}), 'Venta rápida · Mostrador')
  assert.equal(tituloTicket({ mesaNombre: '12' }), 'Mesa 12')
  assert.equal(tituloTicket({ pedidoCodigo: 'K7QM2' }), 'Pedido web #K7QM2')
  assert.equal(tituloTicket({ responsable: 'Ana' }), 'Ana')
  assert.equal(tituloTicket({ responsable: 'Mostrador' }), 'Venta rápida · Mostrador')
})

test('estadoPedidoWebLegible: pago pendiente vs listo para cocina', () => {
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: false }), 'Pago pendiente')
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: true, estado: 'en_preparacion' }), 'Pagado · en preparación')
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: true }), 'Pagado · listo para cocina')
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: true, estado: 'listo' }), 'Pagado · listo para entregar')
})
