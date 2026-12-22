import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  ESTACIONES,
  contarPendientes,
  contadoresVacios,
  etiquetaContador,
  leerParametros,
} from '../lib/cocina.js'

test('estación y pantalla fija salen de la URL', () => {
  assert.deepEqual(leerParametros('?estacion=barra&pantalla=1'), { estacion: 'barra', pantalla: true })
  assert.deepEqual(leerParametros('?estacion=VITRINA'), { estacion: 'vitrina', pantalla: false })
  assert.deepEqual(leerParametros('?pantalla=si'), { estacion: null, pantalla: true })
})

test('valores desconocidos o vacíos no rompen la pantalla', () => {
  assert.deepEqual(leerParametros('?estacion=bodega&pantalla=0'), { estacion: null, pantalla: false })
  assert.deepEqual(leerParametros(''), { estacion: null, pantalla: false })
  assert.deepEqual(leerParametros(), { estacion: null, pantalla: false })
})

test('contadores vacíos arrancan en cero para las tres estaciones', () => {
  assert.deepEqual(contadoresVacios(), { cocina: 0, barra: 0, vitrina: 0 })
  assert.deepEqual(ESTACIONES, ['cocina', 'barra', 'vitrina'])
})

test('sin comandas o sin unidades pendientes el contador es cero', () => {
  assert.equal(contarPendientes(), 0)
  assert.equal(contarPendientes([]), 0)
  assert.equal(contarPendientes([{ comanda_id: '1', unidades: [] }]), 0)
  assert.equal(contarPendientes([{
    comanda_id: '1',
    unidades: [{ unidad_id: 'a', estado: 'cancelada' }, { unidad_id: 'b', estado: 'entregada' }],
  }]), 0)
})

test('cuenta ítems enviados y preparados en varias estaciones', () => {
  const cocina = [
    {
      comanda_id: 'c1',
      unidades: [
        { unidad_id: 'u1', estado: 'enviada' },
        { unidad_id: 'u2', estado: 'enviada' },
        { unidad_id: 'u3', estado: 'cancelada' },
      ],
    },
  ]
  const barra = [
    {
      comanda_id: 'b1',
      unidades: [
        { unidad_id: 'u4', estado: 'preparada' },
        { unidad_id: 'u5', estado: 'enviada' },
      ],
    },
    {
      comanda_id: 'b2',
      unidades: [{ unidad_id: 'u6', estado: 'preparada' }],
    },
  ]
  const vitrina = []

  const contadores = {
    cocina: contarPendientes(cocina),
    barra: contarPendientes(barra),
    vitrina: contarPendientes(vitrina),
  }
  assert.deepEqual(contadores, { cocina: 2, barra: 3, vitrina: 0 })
  assert.equal(etiquetaContador('Cocina', contadores.cocina), 'Cocina: 2 ítems pendientes')
  assert.equal(etiquetaContador('Barra', contadores.barra), 'Barra: 3 ítems pendientes')
  assert.equal(etiquetaContador('Vitrina', contadores.vitrina), 'Vitrina: sin pendientes')
})

test('al marcar listo (pasa a preparada) el contador de enviadas baja si se filtra', () => {
  const antes = [{
    comanda_id: 'c1',
    unidades: [
      { unidad_id: 'u1', estado: 'enviada' },
      { unidad_id: 'u2', estado: 'enviada' },
    ],
  }]
  assert.equal(contarPendientes(antes), 2)

  // Marcar listo: la unidad sigue pendiente hasta entregarla (sigue contando).
  const trasListo = [{
    comanda_id: 'c1',
    unidades: [
      { unidad_id: 'u1', estado: 'preparada' },
      { unidad_id: 'u2', estado: 'enviada' },
    ],
  }]
  assert.equal(contarPendientes(trasListo), 2)

  // Entregar: sale de la cola de la estación (ya no aparece o queda fuera de enviada/preparada).
  const trasEntrega = [{
    comanda_id: 'c1',
    unidades: [
      { unidad_id: 'u2', estado: 'enviada' },
    ],
  }]
  assert.equal(contarPendientes(trasEntrega), 1)

  const vacia = []
  assert.equal(contarPendientes(vacia), 0)
  assert.equal(etiquetaContador('Cocina', 1), 'Cocina: 1 ítem pendiente')
  assert.equal(etiquetaContador('Cocina', 0), 'Cocina: sin pendientes')
})
