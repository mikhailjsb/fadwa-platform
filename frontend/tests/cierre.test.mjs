import { test } from 'node:test'
import assert from 'node:assert/strict'
import { aplicarSugerencias, formularioDesdeEstado, lineasCierre, medidasPapel, partidasCambiadas, textoACantidad, textoAMonto } from '../lib/cierre.js'

const pesos = (n) => `$${Number(n).toLocaleString('es-CL')}`

const conceptos = [
  { concepto_id: 'tarjeta_credito', nombre: 'Crédito', con_cantidad: true },
  { concepto_id: 'tarjeta_debito', nombre: 'Débito', con_cantidad: true },
  { concepto_id: 'propina_efectivo', nombre: 'Propinas en efectivo', con_cantidad: false },
]

test('los montos se leen en pesos enteros y lo raro se marca', () => {
  assert.equal(textoAMonto('307.604'), 307604)
  assert.equal(textoAMonto('$ 9.194'), 9194)
  assert.equal(textoAMonto(' '), null)
  assert.ok(Number.isNaN(textoAMonto('12,5')))
  assert.ok(Number.isNaN(textoAMonto('abc')))
  assert.ok(Number.isNaN(textoAMonto('-3')))
  assert.equal(textoACantidad('40'), 40)
  assert.ok(Number.isNaN(textoACantidad('4,5')))
})

test('solo se envía lo que cambió y se avisa si es una corrección', () => {
  const estado = { conceptos, partidas: { propina_efectivo: { monto_clp: 1500, cantidad: null } } }
  const v = formularioDesdeEstado(estado)
  assert.deepEqual(v.propina_efectivo, { monto: '1500', cantidad: '' })
  assert.deepEqual(partidasCambiadas(v, estado), { partidas: [], corrige: false, problemas: [] }, 'sin tocar nada no hay nada que enviar')
  v.tarjeta_credito = { monto: '37.760', cantidad: '5' }
  v.tarjeta_debito = { monto: '248.644', cantidad: '40' }
  const nuevo = partidasCambiadas(v, estado)
  assert.deepEqual(nuevo.partidas, [{ concepto_id: 'tarjeta_credito', monto_clp: 37760, cantidad: 5 }, { concepto_id: 'tarjeta_debito', monto_clp: 248644, cantidad: 40 }])
  assert.equal(nuevo.corrige, false)
  v.propina_efectivo.monto = '1800'
  const corr = partidasCambiadas(v, estado)
  assert.equal(corr.corrige, true, 'cambiar un monto ya anotado exige motivo')
  assert.deepEqual(corr.partidas.at(-1), { concepto_id: 'propina_efectivo', monto_clp: 1800 })
})

test('un monto ya anotado no se puede dejar vacío y los textos inválidos se explican', () => {
  const estado = { conceptos, partidas: { propina_efectivo: { monto_clp: 1500, cantidad: null } } }
  const v = formularioDesdeEstado(estado)
  v.propina_efectivo.monto = ''
  v.tarjeta_credito = { monto: '12,5', cantidad: '' }
  const r = partidasCambiadas(v, estado)
  assert.equal(r.problemas.length, 2)
  assert.match(r.problemas[0], /Crédito.*pesos/)
  assert.match(r.problemas[1], /no se puede dejar vacío/)
  v.tarjeta_credito = { monto: '', cantidad: '3' }
  assert.deepEqual(partidasCambiadas({ ...v, propina_efectivo: { monto: '1500', cantidad: '' } }, estado).partidas, [{ concepto_id: 'tarjeta_credito', monto_clp: 0, cantidad: 3 }])
})

test('el papel define el tamaño de página', () => {
  assert.equal(medidasPapel('termico80').pagina, '80mm auto')
  assert.equal(medidasPapel('termico58').ancho, '48mm')
  assert.equal(medidasPapel('a4').pagina, 'A4')
  assert.equal(medidasPapel('desconocido').pagina, '80mm auto')
})

const estado = {
  turno: { fecha_negocio: '2026-12-23', abierto_por: 'cajera' },
  efectivo: { fondo_inicial_clp: 114182, ventas_efectivo_clp: 94630, esperado_clp: 208812, contado_clp: 208812, diferencia_clp: 0, retiro_al_cierre_clp: 170000, queda_para_manana_clp: 38812 },
  tarjeta: { sistema_clp: 307604, voucher: { componentes: [{ concepto_id: 'tarjeta_credito', nombre: 'Crédito', monto_clp: 37760, cantidad: 5 }, { concepto_id: 'tarjeta_prepago', nombre: 'Prepago', monto_clp: null, cantidad: null }], total_declarado_clp: 307604, anulaciones_clp: null } },
  transferencia: { sistema_clp: 0, declarado_clp: null },
  terceros: [{ nombre: 'Ventas de la Fundación', monto_clp: null }],
  propinas: { tarjeta_clp: 9194, efectivo_clp: null, total_clp: 9194 },
  personas: [{ nombre: 'Ana' }, { nombre: 'Luis' }],
  planilla: { venta_segun_caja_clp: 402234 },
  validaciones: [{ nivel: 'ok', texto: 'bien' }, { nivel: 'error', texto: 'No cuadra por $20' }],
}

test('el documento sigue la plantilla: secciones, etiquetas y textos', () => {
  const completa = lineasCierre(estado, { encabezado: ['Cafetería Fadwa'], pie: ['Gracias'], secciones: {}, etiquetas: {} }, pesos)
  const textos = completa.map((l) => [l.a, l.b].filter(Boolean).join(' '))
  assert.ok(textos.includes('Cafetería Fadwa') && textos.includes('Gracias'))
  assert.ok(textos.some((t) => t.startsWith('Queda para mañana') && t.includes('38.812')))
  assert.ok(textos.some((t) => t.startsWith('Crédito (5)') && t.includes('37.760')))
  assert.ok(!textos.some((t) => t.includes('Prepago')), 'lo que no se anotó no sale en el papel')
  assert.ok(!textos.some((t) => t.includes('Fundación')), 'sin monto de terceros no hay bloque')
  assert.ok(textos.some((t) => t.includes('No cuadra por $20')) && !textos.some((t) => t === 'bien'), 'solo lo que hay que revisar')
  const corta = lineasCierre(estado, { secciones: { efectivo: false, validaciones: false, firmas: false }, etiquetas: { 'tarjeta.total': 'Total Getnet' }, encabezado: [], pie: [] }, pesos)
  const t2 = corta.map((l) => [l.a, l.b].filter(Boolean).join(' '))
  assert.ok(!t2.some((t) => t.startsWith('Fondo')) && !t2.some((t) => t.includes('No cuadra')) && !corta.some((l) => l.t === 'firma'))
  assert.ok(t2.some((t) => t.startsWith('Total Getnet')), 'la etiqueta configurada reemplaza a la de fábrica')
})

test('lo leído del voucher se propone en el formulario sin guardar nada y queda marcado', () => {
  const estado = { conceptos, partidas: {} }
  const base = formularioDesdeEstado(estado)
  const { valores, ids } = aplicarSugerencias(base, [{ concepto_id: 'tarjeta_credito', monto_clp: 37760, cantidad: 5 }, { concepto_id: 'propina_efectivo', monto_clp: 900 }])
  assert.deepEqual(ids, ['tarjeta_credito', 'propina_efectivo'])
  assert.deepEqual(valores.tarjeta_credito, { monto: '37760', cantidad: '5' })
  assert.deepEqual(valores.propina_efectivo, { monto: '900', cantidad: '' })
  assert.deepEqual(base.tarjeta_credito, { monto: '', cantidad: '' }, 'el formulario original no se modifica')
  assert.deepEqual(partidasCambiadas(valores, estado).partidas.map((p) => p.concepto_id), ['tarjeta_credito', 'propina_efectivo'], 'solo al guardar se envían')
})
