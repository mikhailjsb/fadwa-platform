import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  categoriasDeProductos,
  contadorCarta,
  filtrarProductosCarta,
  paginarLista,
  precioDeTexto,
  problemaPrecio,
  resumenImportacion,
  resumenPendiente,
  textoCanalQr,
} from '../lib/carta.js'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')

test('precio: enteros en pesos con o sin puntos de miles; nada de decimales, cero ni letras', () => {
  assert.equal(precioDeTexto('2500'), 2500)
  assert.equal(precioDeTexto('$ 2.500'), 2500)
  for (const malo of ['', '0', '-100', '12,5', '12.5x', 'abc', '1e3', null, undefined, '1234567890']) assert.equal(precioDeTexto(malo), null, String(malo))
})

test('un precio vacío no muestra error todavía; uno mal escrito sí', () => {
  assert.equal(problemaPrecio(''), '')
  assert.equal(problemaPrecio('2500'), '')
  assert.match(problemaPrecio('dos mil'), /pesos/)
})

test('resumen de lo pendiente de publicar', () => {
  assert.match(resumenPendiente({ revision: null, pendientes: 3 }), /Todavía no hay/)
  assert.match(resumenPendiente({ revision: { numero: 2 }, pendientes: 0 }), /al día/)
  assert.equal(resumenPendiente({ revision: { numero: 2 }, pendientes: 1 }), '1 producto con cambios sin publicar.')
  assert.equal(resumenPendiente({ revision: { numero: 2 }, pendientes: 2 }), '2 productos con cambios sin publicar.')
})

test('canal QR: sin emitir, abierto, cerrado o bloqueado', () => {
  assert.equal(textoCanalQr({ emitido: false }), 'Sin QR emitido')
  assert.equal(textoCanalQr({ emitido: true, canal: 'abierto', bloqueada: false }), 'Abierto')
  assert.equal(textoCanalQr({ emitido: true, canal: 'cerrado', bloqueada: false }), 'Cerrado')
  assert.match(textoCanalQr({ emitido: true, canal: 'abierto', bloqueada: true }), /Bloqueada/)
})

test('el resumen de importar carta distingue carta nueva, con cambios y ya al día', () => {
  const nueva = { items_activos: 95, creados: { productos: 95, variantes: 12, categorias: 6 }, actualizados: { productos: 0, variantes: 0, categorias: 0 } }
  assert.match(resumenImportacion(nueva), /95 productos nuevos.*12 variantes.*6 categorías.*borrador/)
  const cambios = { items_activos: 95, creados: { productos: 0, variantes: 0, categorias: 0 }, actualizados: { productos: 3, variantes: 0, categorias: 0 } }
  assert.match(resumenImportacion(cambios), /0 productos nuevos, 3 actualizados/)
  const alDia = { items_activos: 95, creados: { productos: 0, variantes: 0, categorias: 0 }, actualizados: { productos: 0, variantes: 0, categorias: 0 } }
  assert.match(resumenImportacion(alDia), /ya estaba al día: 95/)
  assert.equal(resumenImportacion(undefined), '')
})

test('filtra por menú, categoría y búsqueda; pagina de a 12', () => {
  const productos = [
    { producto_id: 'a', nombre: 'Sahlep frío', menu: 'carta', categoria_id: 'frios', categoria: 'Fríos', activo: true, disponible: true },
    { producto_id: 'b', nombre: 'Sahlep caliente', menu: 'carta', categoria_id: 'calientes', categoria: 'Calientes', activo: true, disponible: true },
    { producto_id: 'c', nombre: 'Falafel', menu: 'carta', categoria_id: 'salado', categoria: 'Salado', activo: false, disponible: false },
    { producto_id: 'd', nombre: 'Latte interludio', menu: 'interludio', categoria_id: 'interludio-cafe', categoria: 'Café', activo: true, disponible: true },
  ]
  assert.equal(filtrarProductosCarta(productos, { menu: 'carta' }).length, 3)
  assert.equal(filtrarProductosCarta(productos, { menu: 'interludio' }).length, 1)
  assert.equal(filtrarProductosCarta(productos, { menu: 'carta', categoriaId: 'frios' }).length, 1)
  assert.equal(filtrarProductosCarta(productos, { menu: 'carta', busqueda: 'sahlep' }).length, 2)
  const page = paginarLista(Array.from({ length: 30 }, (_, i) => ({ id: i })), 2, 8)
  assert.equal(page.filas.length, 8)
  assert.equal(page.pagina, 2)
  assert.equal(page.paginas, 4)
  assert.deepEqual(contadorCarta(filtrarProductosCarta(productos, { menu: 'carta' })), { total: 3, activos: 2 })
  assert.equal(categoriasDeProductos(productos, 'carta').length, 3)
})

test('página /carta tiene 6 hojas hermanas (estado en la URL), toolbar, paginación y no toca el estudio QR en la pestaña de precios', () => {
  const page = readFileSync(join(root, 'app/carta/page.js'), 'utf8')
  assert.match(page, /Carta principal/)
  assert.match(page, /\?tab=\$\{id\}/)
  assert.match(page, /q\.get\('tab'\) \|\| q\.get\('hoja'\)/)
  assert.match(page, /QR de mesas/)
  assert.match(page, /Estudio de diseño/)
  assert.match(page, /Ciclo de vida/)
  assert.match(page, /Promociones/)
  assert.match(page, /Menú Interludio/)
  assert.match(page, /paginacion-carta/)
  assert.match(page, /Nota del producto/)
  assert.match(page, /EditorAtrilQr/)
  assert.match(page, /siempreAbierto/)
  assert.match(page, /pestana === 'estudio'/)
  assert.doesNotMatch(page, /tabla-scroll/)
})
