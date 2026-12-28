import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  ACTIVOS_POR_PAGINA,
  HISTORICO_POR_PAGINA,
  clasificarComandas,
  claveComanda,
  esComandaActiva,
  filtrarHistorico,
  filaHistorico,
  formatoAntiguedad,
  leerParametros,
  nivelAntiguedad,
  paginaActivos,
  paginaHistorico,
  porImprimir,
  textoListosAntiguos,
  unirHistorico,
} from '../lib/cocina.js'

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

test('autoimprimir y comandas por imprimir (un cambio del pedido se imprime de nuevo)', () => {
  assert.equal(leerParametros('?autoimprimir=1').autoimprimir, true)
  assert.equal(leerParametros('?autoimprimir=no').autoimprimir, false)
  const a = { comanda_id: 'C1', revision: 1 }, b = { comanda_id: 'C2', revision: 1 }
  const vistas = new Set([claveComanda(a)])
  assert.deepEqual(porImprimir([a, b], vistas), [b])
  assert.deepEqual(porImprimir([{ ...a, revision: 2 }, b], vistas).map(claveComanda), ['C1:2', 'C2:1'])
  assert.deepEqual(porImprimir([], vistas), [])
})

test('formato de antigüedad nunca muestra minutos crudos enormes', () => {
  assert.equal(formatoAntiguedad(14), '14 min')
  assert.equal(formatoAntiguedad(59), '59 min')
  assert.equal(formatoAntiguedad(60), '1 h')
  assert.equal(formatoAntiguedad(200), '3 h 20 m')
  assert.equal(formatoAntiguedad(24 * 60), '1 día')
  assert.equal(formatoAntiguedad(10402), '7 días')
  assert.equal(formatoAntiguedad(null), '')
  assert.equal(nivelAntiguedad(10), 'normal')
  assert.equal(nivelAntiguedad(45), 'ambar')
  assert.equal(nivelAntiguedad(10402), 'rojo')
})

test('clasifica activos vs listos antiguos (≤30 min listo sigue en activos)', () => {
  const ahora = Date.parse('2026-12-28T12:00:00Z')
  const enPrep = {
    comanda_id: 'A1', enviada_en: '2026-12-28T11:50:00Z',
    unidades: [{ unidad_id: 'u1', producto: 'Café', estado: 'enviada', actualizado_en: '2026-12-28T11:50:00Z' }],
  }
  const listoReciente = {
    comanda_id: 'A2', enviada_en: '2026-12-28T11:40:00Z',
    unidades: [{ unidad_id: 'u2', producto: 'Té', estado: 'preparada', listo_en: '2026-12-28T11:45:00Z', actualizado_en: '2026-12-28T11:45:00Z' }],
  }
  const listoViejo = {
    comanda_id: 'A3', enviada_en: '2026-12-21T10:00:00Z',
    unidades: [{ unidad_id: 'u3', producto: 'Sándwich', estado: 'preparada', listo_en: '2026-12-21T10:10:00Z', actualizado_en: '2026-12-21T10:10:00Z' }],
  }
  assert.equal(esComandaActiva(enPrep, ahora), true)
  assert.equal(esComandaActiva(listoReciente, ahora), true)
  assert.equal(esComandaActiva(listoViejo, ahora), false)

  const { activos, listosAntiguos } = clasificarComandas([enPrep, listoReciente, listoViejo], ahora)
  assert.deepEqual(activos.map((c) => c.comanda_id), ['A1', 'A2'])
  assert.deepEqual(listosAntiguos.map((c) => c.comanda_id), ['A3'])
  assert.match(textoListosAntiguos(16), /16 listos antiguos en Histórico/)
  assert.match(textoListosAntiguos(1), /1 listo antiguo en Histórico/)
})

test('paginación de activos (8) e histórico (12) sin scroll infinito', () => {
  assert.equal(ACTIVOS_POR_PAGINA, 8)
  assert.equal(HISTORICO_POR_PAGINA, 12)
  const activos = Array.from({ length: 20 }, (_, i) => ({ comanda_id: `C${i}` }))
  const p1 = paginaActivos(activos, 1)
  assert.equal(p1.items.length, 8)
  assert.equal(p1.paginas, 3)
  assert.equal(p1.pagina, 1)
  const hist = Array.from({ length: 25 }, (_, i) => ({ comanda_id: `H${i}` }))
  const h2 = paginaHistorico(hist, 2)
  assert.equal(h2.items.length, 12)
  assert.equal(h2.pagina, 2)
  assert.equal(h2.paginas, 3)
})

test('filtros de histórico: listos, rezagados, entregados y búsqueda', () => {
  const ahora = Date.parse('2026-12-28T12:00:00Z')
  const filas = unirHistorico([
    {
      comanda_id: 'C-LISTO', mesa: 'Mesa 1', enviada_en: '2026-12-28T10:00:00Z',
      unidades: [{ unidad_id: 'a', producto: 'Latte', estado: 'preparada', listo_en: '2026-12-28T10:05:00Z' }],
    },
    {
      comanda_id: 'C-REZ', mesa: 'Barra', enviada_en: '2026-12-20T10:00:00Z',
      unidades: [{ unidad_id: 'b', producto: 'Sándwich', estado: 'preparada', listo_en: '2026-12-20T10:05:00Z' }],
    },
    {
      comanda_id: 'C-ENT', mesa_id: 'A1', mesa: 'Mesa A1', enviada_en: '2026-12-28T09:00:00Z',
      unidades: [{ unidad_id: 'c', producto: 'Torta', estado: 'entregada', actualizado_en: '2026-12-28T09:30:00Z' }],
    },
  ], [], ahora)
  assert.equal(filtrarHistorico(filas, { filtro: 'listos' }).length, 2)
  assert.equal(filtrarHistorico(filas, { filtro: 'rezagados' }).map((f) => f.comanda_id).join(), 'C-REZ')
  assert.equal(filtrarHistorico(filas, { filtro: 'entregados' }).map((f) => f.comanda_id).join(), 'C-ENT')
  assert.equal(filtrarHistorico(filas, { busqueda: 'latte' }).map((f) => f.comanda_id).join(), 'C-LISTO')
  assert.equal(filtrarHistorico(filas, { busqueda: 'mesa a1' }).map((f) => f.comanda_id).join(), 'C-ENT')
  const rez = filaHistorico({
    comanda_id: 'X', enviada_en: '2026-12-20T10:00:00Z',
    unidades: [{ unidad_id: 'z', producto: 'X', estado: 'preparada', listo_en: '2026-12-20T10:00:00Z' }],
  }, ahora)
  assert.equal(rez.rezagado, true)
  assert.match(rez.antiguedad, /días/)
})
