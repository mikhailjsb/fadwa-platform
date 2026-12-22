import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  agregar, quitar, totalReferencia, aItems, cantidadEnCarrito, filtrarCarta, porEstacion,
  categoriasCarta, cantidadCarritoEnCategoria,
} from '../lib/carrito.js'

const cafe = { producto_id: 'P1', nombre: 'Café', precio_clp: 2500, estacion: 'barra', disponible: true, categoria_id: 'calientes', categoria: 'Calientes', categoria_orden: 5 }
const sand = { producto_id: 'P2', nombre: 'Sándwich', precio_clp: 5900, estacion: 'cocina', disponible: true, categoria_id: 'sandwiches', categoria: 'Sándwiches', categoria_orden: 1 }
const sopa = { producto_id: 'P3', nombre: 'Sopa del día', precio_clp: 1500, estacion: 'cocina', disponible: true, categoria_id: 'salado', categoria: 'Salado', categoria_orden: 0 }

test('agregar suma cantidad del mismo producto', () => {
  let c = agregar([], cafe)
  c = agregar(c, cafe)
  c = agregar(c, sand)
  assert.deepEqual(aItems(c), [{ producto_id: 'P1', cantidad: 2 }, { producto_id: 'P2', cantidad: 1 }])
  assert.equal(totalReferencia(c), 2 * 2500 + 5900)
})

test('quitar hasta cero elimina la línea', () => {
  const c = quitar(agregar([], cafe), 'P1')
  assert.deepEqual(c, [])
})

test('la carta se agrupa por estación y oculta lo no disponible', () => {
  const g = porEstacion([cafe, sand, { ...cafe, producto_id: 'P9', disponible: false }])
  assert.deepEqual(g.map((x) => x.estacion), ['cocina', 'barra'])
  assert.equal(g[1].productos.length, 1)
})

test('categoriasCarta usa las categorías comerciales en orden', () => {
  const cats = categoriasCarta([cafe, sand, sopa, { ...sand, producto_id: 'P4', disponible: false }])
  assert.deepEqual(cats.map((c) => c.id), ['salado', 'sandwiches', 'calientes'])
  assert.deepEqual(cats.map((c) => c.n), [1, 1, 1])
  assert.equal(cats[0].titulo, 'Salado')
})

test('filtrarCarta busca por nombre y categoría', () => {
  const carta = [cafe, sand, sopa, { ...cafe, producto_id: 'P4', nombre: 'Café con leche' }]
  assert.equal(filtrarCarta(carta, { texto: 'café' }).length, 2)
  assert.equal(filtrarCarta(carta, { categoria: 'sandwiches' }).length, 1)
  assert.equal(filtrarCarta(carta, { texto: 'sand', categoria: 'calientes' }).length, 0)
  assert.equal(filtrarCarta(carta, { texto: '  SAND  ' })[0].producto_id, 'P2')
})

test('cantidadEnCarrito y por categoría reflejan lo elegido', () => {
  const c = agregar(agregar(agregar([], cafe), cafe), sand)
  assert.equal(cantidadEnCarrito(c, 'P1'), 2)
  assert.equal(cantidadEnCarrito(c, 'P2'), 1)
  assert.equal(cantidadCarritoEnCategoria(c, [cafe, sand, sopa], 'calientes'), 2)
  assert.equal(cantidadCarritoEnCategoria(c, [cafe, sand, sopa], 'salado'), 0)
})
