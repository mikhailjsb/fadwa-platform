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

import { claveLinea, sumarLinea, cantidadEnCarritoVariante, precioDesde } from '../lib/carrito.js'

const latte = { producto_id: 'p-latte', nombre: 'Latte', precio_clp: 2800, variantes: [
  { variante_id: 'chico', nombre: 'Chico', precio_clp: 2800 }, { variante_id: 'grande', nombre: 'Grande', precio_clp: 3600 }] }

test('un mismo producto en dos tamaños son dos líneas, cada una a su precio', () => {
  let c = agregar([], latte, latte.variantes[1])
  c = agregar(c, latte, latte.variantes[0])
  c = agregar(c, latte, latte.variantes[0])
  assert.equal(c.length, 2)
  assert.deepEqual(c.map((x) => [x.clave, x.nombre, x.precio_clp, x.cantidad]),
    [['p-latte|grande', 'Latte · Grande', 3600, 1], ['p-latte|chico', 'Latte · Chico', 2800, 2]])
  assert.equal(totalReferencia(c), 3600 + 2 * 2800)
  assert.equal(cantidadEnCarrito(c, 'p-latte'), 3, 'el distintivo de la tarjeta suma todos los tamaños')
  assert.equal(cantidadEnCarritoVariante(c, 'p-latte', 'chico'), 2)
  assert.equal(cantidadEnCarritoVariante(c, 'p-latte', 'grande'), 1)
  assert.equal(cantidadEnCarritoVariante(c, 'p-latte', 'gigante'), 0)
})

test('quitar y sumar actúan sobre la línea del tamaño elegido, no sobre todo el producto', () => {
  let c = agregar(agregar([], latte, latte.variantes[0]), latte, latte.variantes[1])
  c = sumarLinea(c, claveLinea('p-latte', 'grande'))
  assert.equal(cantidadEnCarritoVariante(c, 'p-latte', 'grande'), 2)
  c = quitar(c, claveLinea('p-latte', 'chico'))
  assert.deepEqual(c.map((x) => x.clave), ['p-latte|grande'], 'al llegar a cero la línea desaparece')
  assert.equal(cantidadEnCarrito(c, 'p-latte'), 2)
})

test('el cuerpo que se envía lleva la variante solo cuando hay tamaño', () => {
  const croissant = { producto_id: 'p-croi', nombre: 'Croissant', precio_clp: 2500 }
  const c = agregar(agregar(agregar([], croissant), latte, latte.variantes[1]), croissant)
  assert.deepEqual(aItems(c), [{ producto_id: 'p-croi', cantidad: 2 }, { producto_id: 'p-latte', variante_id: 'grande', cantidad: 1 }])
  assert.deepEqual(aItems([{ producto_id: 'x', cantidad: 3, precio_clp: 100 }]), [{ producto_id: 'x', cantidad: 3 }], 'compatible con carritos sin clave')
})

test('un producto sin tamaños se maneja como siempre, y «desde» es el menor precio', () => {
  const croissant = { producto_id: 'p-croi', nombre: 'Croissant', precio_clp: 2500 }
  const c = agregar(agregar([], croissant), croissant)
  assert.deepEqual(c.map((x) => [x.clave, x.nombre, x.precio_clp, x.cantidad]), [['p-croi', 'Croissant', 2500, 2]])
  assert.equal(quitar(c, 'p-croi')[0].cantidad, 1)
  assert.equal(precioDesde(latte), 2800)
  assert.equal(precioDesde(croissant), null)
  assert.equal(claveLinea('a'), 'a')
})


test('los extras forman parte de la línea: precio, nombre, clave y cuerpo enviado', () => {
  const avena = { modificador_id: 'avena', nombre: 'Leche de avena', precio_extra_clp: 500 }
  const shot = { modificador_id: 'shot', nombre: 'Shot extra', precio_extra_clp: 800 }
  const grande = latte.variantes[1]
  let c = agregar([], latte, grande)
  c = agregar(c, latte, grande, [shot, avena])
  c = agregar(c, latte, grande, [avena, shot])   // mismo pedido en otro orden: misma línea
  assert.equal(c.length, 2, 'con y sin extras son líneas distintas')
  assert.equal(c[1].cantidad, 2)
  assert.equal(c[1].precio_clp, grande.precio_clp + 1300)
  assert.equal(c[1].nombre, `${latte.nombre} · ${grande.nombre} + Leche de avena + Shot extra`)
  assert.deepEqual(aItems(c), [
    { producto_id: 'p-latte', variante_id: 'grande', cantidad: 1 },
    { producto_id: 'p-latte', variante_id: 'grande', modificadores: ['avena', 'shot'], cantidad: 2 },
  ])
  assert.equal(cantidadEnCarritoVariante(c, 'p-latte', 'grande', [avena, shot]), 2)
  assert.equal(cantidadEnCarritoVariante(c, 'p-latte', 'grande'), 1)
  assert.equal(quitar(c, claveLinea('p-latte', 'grande', [shot, avena]))[1].cantidad, 1)
  assert.equal(claveLinea('p-latte', 'grande'), 'p-latte|grande', 'sin extras la clave no cambia')
})
