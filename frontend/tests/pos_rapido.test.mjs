import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  prefijoReferencia,
  referenciaCobro,
  resolverReferencia,
  crearPoolReferencias,
  requiereSelector,
  resumenTicketRapido,
  tituloTicket,
  estadoPedidoWebLegible,
  cuentaSaldada,
  esPagoParcial,
  decisionTicketTrasCobroOffline,
  desgloseIva,
  formatearRut,
  normalizarRazonSocial,
  timestampComprobante,
  origenDocumento,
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

test('pool de referencias: estable en reintentos y rota tras cobro', () => {
  let n = 0
  const pool = crearPoolReferencias(() => `id-${++n}`)
  const a = pool.obtener('tarjeta')
  const b = pool.obtener('tarjeta')
  assert.equal(a, b)
  assert.equal(a, 'TJ-id-1')
  assert.equal(pool.obtener('tarjeta', '  VOUCHER  '), 'VOUCHER')
  // Sin voucher tipado sigue la misma auto-ref
  assert.equal(pool.obtener('tarjeta'), 'TJ-id-1')
  pool.rotar('tarjeta')
  assert.equal(pool.obtener('tarjeta'), 'TJ-id-2')
  const ef = pool.obtener('efectivo')
  assert.equal(pool.obtener('efectivo'), ef)
  pool.rotarTodas()
  assert.equal(pool._peek('tarjeta'), null)
  assert.equal(pool._peek('efectivo'), null)
})

test('requiereSelector: tamaños o extras obligan popover en Más vendidos', () => {
  assert.equal(requiereSelector(null), false)
  assert.equal(requiereSelector({ nombre: 'Agua' }), false)
  assert.equal(requiereSelector({ variantes: [], modificadores: [] }), false)
  assert.equal(requiereSelector({ variantes: [{ variante_id: 'G', nombre: 'Grande' }] }), true)
  assert.equal(requiereSelector({ modificadores: [{ modificador_id: 'avena', nombre: 'Avena' }] }), true)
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

test('tituloTicket: Mostrador, mesa, pedido web y para llevar', () => {
  assert.equal(tituloTicket({}), 'Venta rápida · Mostrador')
  assert.equal(tituloTicket({ mesaNombre: '12' }), 'Mesa 12')
  assert.equal(tituloTicket({ pedidoCodigo: 'K7QM2' }), 'Pedido web #K7QM2')
  assert.equal(tituloTicket({ responsable: 'Ana' }), 'Ana')
  assert.equal(tituloTicket({ paraLlevar: true }), 'Venta rápida · Para llevar')
  assert.equal(tituloTicket({ paraLlevar: false }), 'Venta rápida · En local')
})

test('estadoPedidoWebLegible: pago pendiente vs listo para cocina', () => {
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: false }), 'Pago pendiente')
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: true, estado: 'en_preparacion' }), 'Pagado · en preparación')
  assert.equal(estadoPedidoWebLegible({ pago_confirmado: true }), 'Pagado · listo para cocina')
})

test('cuentaSaldada y esPagoParcial: no resetear ticket si queda saldo', () => {
  assert.equal(cuentaSaldada(null), false)
  assert.equal(cuentaSaldada({ estado: 'abierta', saldo_clp: 5000 }), false)
  assert.equal(cuentaSaldada({ estado: 'abierta', saldo_clp: 0 }), true)
  assert.equal(cuentaSaldada({ estado: 'liquidada', saldo_clp: 0 }), true)
  assert.equal(esPagoParcial(2000, 5000), true)
  assert.equal(esPagoParcial(5000, 5000), false)
  assert.equal(esPagoParcial(6000, 5000), false)
  assert.equal(esPagoParcial(1000, null), false)
})

test('decisionTicketTrasCobroOffline: parcial no resetea; total sí', () => {
  assert.deepEqual(
    decisionTicketTrasCobroOffline({ monto: 2000, saldoAntes: 5000, vuelto: 0 }),
    { resetear: false, parcial: true, saldoRestante: 3000, vuelto: 0 },
  )
  assert.deepEqual(
    decisionTicketTrasCobroOffline({ monto: 5000, saldoAntes: 5000, vuelto: 0 }),
    { resetear: true, parcial: false, saldoRestante: 0, vuelto: 0 },
  )
  assert.deepEqual(
    decisionTicketTrasCobroOffline({ monto: 6000, saldoAntes: 5000, vuelto: 1000 }),
    { resetear: true, parcial: false, saldoRestante: 0, vuelto: 1000 },
  )
  // Sin saldo conocido (p. ej. detalle incompleto): no tratar como parcial.
  assert.equal(decisionTicketTrasCobroOffline({ monto: 2000, saldoAntes: null }).resetear, true)
})

test('desgloseIva: neto + IVA 19 % incluido = total', () => {
  assert.deepEqual(desgloseIva(1190), { total_clp: 1190, neto_clp: 1000, iva_clp: 190 })
  assert.deepEqual(desgloseIva(0), { total_clp: 0, neto_clp: 0, iva_clp: 0 })
  const d = desgloseIva(4500)
  assert.equal(d.neto_clp + d.iva_clp, d.total_clp)
})

test('formatearRut omite relleno e inválidos; formatea RUT chileno', () => {
  assert.equal(formatearRut('76000009-7'), '76.000.009-7')
  assert.equal(formatearRut('76.000.009-7'), '76.000.009-7')
  assert.equal(formatearRut('1234567-K'), '1.234.567-K')
  assert.equal(formatearRut('pendiente-local-1'), '')
  assert.equal(formatearRut('sintetico-empresa-x'), '')
  assert.equal(formatearRut('sintético-empresa-x'), '')
  assert.equal(formatearRut('no-es-rut'), '')
  assert.equal(formatearRut('123'), '')
  assert.equal(formatearRut(''), '')
  assert.equal(formatearRut(null), '')
})

test('normalizarRazonSocial omite relleno Empresa pendiente', () => {
  assert.equal(normalizarRazonSocial('Empresa pendiente de RUT'), 'Cafetería Fadwa')
  assert.equal(normalizarRazonSocial('Cafetería Fadwa SpA'), 'Cafetería Fadwa SpA')
  assert.equal(normalizarRazonSocial(''), 'Cafetería Fadwa')
})

test('normalizarRazonSocial repara Cafeter?a / mojibake sin romper acentos válidos', () => {
  assert.equal(normalizarRazonSocial('Cafeter?a Fadwa'), 'Cafetería Fadwa')
  assert.equal(normalizarRazonSocial('CafeterÃ­a Fadwa'), 'Cafetería Fadwa')
  assert.equal(normalizarRazonSocial('Cafetería Fadwa'), 'Cafetería Fadwa')
})

test('timestampComprobante usa pago confirmado o apertura', () => {
  assert.equal(timestampComprobante({
    pagos: [
      { estado: 'confirmado', revertido: false, confirmado_en: '2026-12-24T10:00:00-03:00' },
      { estado: 'confirmado', revertido: false, confirmado_en: '2026-12-24T11:00:00-03:00' },
    ],
  }), '2026-12-24T11:00:00-03:00')
  assert.equal(timestampComprobante({ abierta_en: '2026-12-24T09:00:00-03:00', pagos: [] }), '2026-12-24T09:00:00-03:00')
  assert.equal(timestampComprobante(null), undefined)
})

test('origenDocumento', () => {
  assert.equal(origenDocumento({ mesaNombre: '3' }), 'Mesa 3')
  assert.equal(origenDocumento({ pedidoCodigo: 'AB12C' }), 'Pedido web #AB12C')
  assert.equal(origenDocumento({ paraLlevar: true }), 'Para llevar')
  assert.equal(origenDocumento({ paraLlevar: false }), 'En local')
  assert.equal(origenDocumento({}), 'Mostrador')
})
