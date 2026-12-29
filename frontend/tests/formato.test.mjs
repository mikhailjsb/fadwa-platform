import test from 'node:test'
import assert from 'node:assert/strict'
import { configurarFormato, FORMATO_CHILE, leerNumero, numero, pesos } from '../lib/formato.js'

test.afterEach(() => configurarFormato(null))

test('por defecto, el formato chileno: $4.500 y 1.234,5', () => {
  assert.equal(pesos(4500), '$4.500')
  assert.equal(pesos(-1234567), '-$1.234.567')
  assert.equal(pesos(0), '$0')
  assert.equal(pesos(null), 'sin dato')
  assert.equal(numero(1234.5, 2), '1.234,50')
  assert.equal(numero(7), '7')
  assert.equal(numero(999), '999')
  assert.equal(numero(1000), '1.000')
})

test('se puede cambiar a punto decimal, coma de miles y símbolo después', () => {
  configurarFormato({ decimal_pantalla: '.', miles_pantalla: ',', moneda_decimales: 2, simbolo_antes: false, moneda_simbolo: 'US$' })
  assert.equal(pesos(1234567.891), '1,234,567.89 US$')
  assert.equal(pesos(-5), '-5.00 US$')
  assert.equal(numero(1234.5, 1), '1,234.5')
  configurarFormato({ miles_pantalla: '' })
  assert.equal(pesos(1234567), '$1234567')
})

test('un formato incompleto o nulo cae al chileno', () => {
  configurarFormato(undefined)
  assert.equal(pesos(1500), '$1.500')
  configurarFormato({ moneda_simbolo: 'CLP' })
  assert.equal(pesos(1500), 'CLP1.500')
})

test('leerNumero: lo que escribe una persona en Chile', () => {
  const casos = [
    ['1.500', 1500], ['1.234.567', 1234567], ['1.234,56', 1234.56], ['1234,56', 1234.56], ['1,5', 1.5], ['1.5', 1.5],
    ['0,25', 0.25], ['0.250', 0.25], ['$ 20.000', 20000], ['$20.000', 20000], ['  42  ', 42], ['-3,5', -3.5], ['+7', 7], ['1.500,5', 1500.5],
    ['12.34', 12.34], ['1.2345', 1.2345], ['100', 100], ['0', 0],
  ]
  for (const [texto, esperado] of casos) assert.equal(leerNumero(texto), esperado, texto)
})

test('leerNumero: lo ambiguo o inválido es NaN, nunca 0', () => {
  for (const malo of ['', '   ', 'abc', '1..5', '1,,5', '1.2.3,4,5', ',5', '5,', '1.23.456', '--1', '1e3', null, undefined, '1,5,5']) {
    assert.ok(Number.isNaN(leerNumero(malo)), JSON.stringify(malo))
  }
})

test('leerNumero respeta la configuración: con punto decimal, «1,500» son miles', () => {
  configurarFormato({ decimal_pantalla: '.', miles_pantalla: ',' })
  assert.equal(leerNumero('1,500'), 1500)
  assert.equal(leerNumero('1.5'), 1.5)
  assert.equal(leerNumero('1,234.56'), 1234.56)
})

test('el formato por defecto no se puede mutar por accidente', () => {
  assert.throws(() => { 'use strict'; FORMATO_CHILE.moneda_simbolo = 'X' })
})

test('el panel de formato es una pestaña de Sistema, abierta a quien ve Gestión y editable solo por administración y gerencia', async () => {
  const { readFileSync } = await import('node:fs')
  const page = readFileSync(new URL('../app/gestion/page.js', import.meta.url), 'utf8')
  assert.match(page, /\['formato', 'Formato y moneda'\]/)
  assert.match(page, /<PanelFormato puedeEditar=\{\['administracion', 'gerencia'\]/)
  const panel = readFileSync(new URL('../app/gestion/formato.js', import.meta.url), 'utf8')
  assert.match(panel, /no modifica ningún monto guardado/)
})
