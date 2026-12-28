import { test } from 'node:test'
import assert from 'node:assert/strict'
import { leerParametros } from '../lib/cocina.js'

test('estación y pantalla fija salen de la URL', () => {
  assert.deepEqual(leerParametros('?estacion=barra&pantalla=1'), { estacion: 'barra', pantalla: true, autoimprimir: false })
  assert.deepEqual(leerParametros('?estacion=VITRINA'), { estacion: 'vitrina', pantalla: false, autoimprimir: false })
  assert.deepEqual(leerParametros('?pantalla=si'), { estacion: null, pantalla: true, autoimprimir: false })
})

test('valores desconocidos o vacíos no rompen la pantalla', () => {
  assert.deepEqual(leerParametros('?estacion=bodega&pantalla=0'), { estacion: null, pantalla: false, autoimprimir: false })
  assert.deepEqual(leerParametros(''), { estacion: null, pantalla: false, autoimprimir: false })
  assert.deepEqual(leerParametros(), { estacion: null, pantalla: false, autoimprimir: false })
})

test('autoimprimir y comandas por imprimir (un cambio del pedido se imprime de nuevo)', async () => {
  const { claveComanda, porImprimir } = await import('../lib/cocina.js')
  assert.equal(leerParametros('?autoimprimir=1').autoimprimir, true)
  assert.equal(leerParametros('?autoimprimir=no').autoimprimir, false)
  const a = { comanda_id: 'C1', revision: 1 }, b = { comanda_id: 'C2', revision: 1 }
  const vistas = new Set([claveComanda(a)])
  assert.deepEqual(porImprimir([a, b], vistas), [b])
  assert.deepEqual(porImprimir([{ ...a, revision: 2 }, b], vistas).map(claveComanda), ['C1:2', 'C2:1'])
  assert.deepEqual(porImprimir([], vistas), [])
})
