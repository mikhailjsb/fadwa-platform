import { test } from 'node:test'
import assert from 'node:assert/strict'
import { filasAReceta, filasExtraALineas, lineasExtraAFilas, recetaAFilas } from '../lib/recetas.js'

test('las filas de una receta se validan y se convierten', () => {
  assert.deepEqual(filasAReceta([{ insumo_id: 'cafe', cantidad: '27' }, { insumo_id: 'leche', cantidad: '250,5' }, { insumo_id: '', cantidad: '' }]), { receta: { cafe: 27, leche: 250.5 } })
  assert.ok(filasAReceta([{ insumo_id: 'cafe', cantidad: '0' }]).error)
  assert.ok(filasAReceta([{ insumo_id: '', cantidad: '5' }]).error)
  assert.ok(filasAReceta([{ insumo_id: 'a', cantidad: '1' }, { insumo_id: 'a', cantidad: '2' }]).error)
  assert.ok(filasAReceta([]).error, 'una receta vacía no se guarda')
  assert.deepEqual(recetaAFilas({ cafe: '27.000000' }), [{ insumo_id: 'cafe', cantidad: '27' }])
})

test('las filas de un extra distinguen suma y reemplazo', () => {
  const r = filasExtraALineas([
    { modo: 'reemplaza', insumo_id: 'avena', cantidad: '1', reemplaza_insumo_id: 'leche' },
    { modo: 'suma', insumo_id: 'cafe', cantidad: '9', reemplaza_insumo_id: '' },
  ])
  assert.deepEqual(r.receta, [{ modo: 'reemplaza', insumo_id: 'avena', cantidad: 1, reemplaza_insumo_id: 'leche' }, { modo: 'suma', insumo_id: 'cafe', cantidad: 9 }])
  assert.ok(filasExtraALineas([{ modo: 'reemplaza', insumo_id: 'avena', cantidad: '1', reemplaza_insumo_id: '' }]).error)
  assert.deepEqual(filasExtraALineas([]).receta, [], 'un extra sin receta solo cobra')
  assert.equal(lineasExtraAFilas([{ modo: 'suma', insumo_id: 'cafe', cantidad: '9.000000', reemplaza_insumo_id: null }])[0].cantidad, '9')
})
