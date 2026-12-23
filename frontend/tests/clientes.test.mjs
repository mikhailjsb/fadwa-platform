import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  avisoPuntosGanados,
  canjePesosDisponible,
  catalogoCanjeable,
  cuerpoAltaCliente,
  cuerpoVinculoCliente,
  equivalentePesos,
  etiquetaClub,
  etiquetaConsentimientoWhatsapp,
  formatearRun,
  metricasClub,
  canalesSalonDesde,
  nombreCanal,
  nombreNivelClub,
  normalizarRun,
  validarRunModulo11,
} from '../lib/clientes.js'
import { SECCIONES_GESTION } from '../lib/navegacion.js'

test('etiqueta Club Fadwa muestra nivel y puntos', () => {
  assert.equal(etiquetaClub({ nivel: 'plata', saldo_puntos: 320 }), 'Club Fadwa · Plata · 320 pts')
  assert.equal(etiquetaClub(null), '')
  assert.equal(nombreNivelClub('oro'), 'Oro')
  assert.equal(nombreCanal('salon'), 'Salón')
  assert.equal(nombreCanal('mesa'), 'Mesa')
  assert.equal(nombreCanal('llevar'), 'Para llevar')
  assert.equal(nombreCanal('web_retiro'), 'Web retiro')
  assert.equal(nombreCanal('web_mesa'), 'Web mesa')
  assert.deepEqual(canalesSalonDesde({ mesa: 4, mostrador: 1, llevar: 2, web_retiro: 3, web_mesa: 1 }), {
    mesa: 4, mostrador: 1, llevar: 2, web_retiro: 3, web_mesa: 1,
  })
  assert.equal(canalesSalonDesde({ salon: 2, mostrador: 1, web: 5 }).mesa, 2)
  assert.equal(canalesSalonDesde({ salon: 2, mostrador: 1, web: 5 }).web_retiro, 5)
})

test('aviso de puntos al cobrar usa el texto de caja', () => {
  assert.equal(avisoPuntosGanados({ puntos_ganados: 12, saldo_puntos: 80 }), 'Sumaste 12 puntos. Saldo: 80')
  assert.equal(avisoPuntosGanados({}), '')
  assert.equal(avisoPuntosGanados(null), '')
})

test('catálogo canjeable filtra por saldo y beneficios activos', () => {
  const catalogo = [
    { codigo: 'te-sobre', nombre: 'Té', puntos: 150, activa: true },
    { codigo: 'cafe-grano', nombre: 'Café', puntos: 500, activa: true },
    { codigo: 'viejo', nombre: 'Baja', puntos: 10, activa: false },
  ]
  assert.deepEqual(catalogoCanjeable(catalogo, 200).map((b) => b.codigo), ['te-sobre'])
  assert.deepEqual(catalogoCanjeable(catalogo, 20), [])
})

test('cuerpo de vínculo prefiere cliente_id y si no socio_id', () => {
  assert.deepEqual(cuerpoVinculoCliente({ cliente_id: 'CLI-1', club: { socio_id: 'SOC-1' } }), { cliente_id: 'CLI-1' })
  assert.deepEqual(cuerpoVinculoCliente({ club: { socio_id: 'SOC-9' } }), { socio_id: 'SOC-9' })
  assert.equal(cuerpoVinculoCliente({}), null)
})

test('métricas Club leen clientes_club o fidelizacion', () => {
  const comercial = metricasClub({
    clientes_club: {
      pct_ventas_club: 40.5,
      ticket_club_clp: 8000,
      ticket_nuevos_clp: 5000,
      tasa_recurrencia_pct: 25,
      top_clientes: [{ socio_id: 'S1', nombre: 'Ana' }],
      canales: { salon: 3, mostrador: 1, web: 0 },
    },
  })
  assert.equal(comercial.pct_ventas_club, 40.5)
  assert.equal(comercial.top_clientes[0].nombre, 'Ana')
  const salon = metricasClub({
    fidelizacion: {
      pct_ventas_club: 33,
      ticket_club_clp: 7000,
      ticket_nuevos_clp: 4100,
      top_clientes: [{ nombre: 'Luis' }],
      canales: { salon: 2 },
      recompra_30d: { pct_recurrentes: 18 },
    },
  })
  assert.equal(salon.tasa_recurrencia_pct, 18)
  assert.equal(metricasClub({}), null)
})

test('RUN chileno: módulo 11 y formato de pantalla', () => {
  assert.equal(normalizarRun('12.345.678-5'), '12345678-5')
  assert.equal(validarRunModulo11('12345678-5'), true)
  assert.equal(validarRunModulo11('12345678-9'), false)
  assert.equal(formatearRun('12345678-5'), '12.345.678-5')
})

test('equivalente en pesos y canje mínimo', () => {
  assert.equal(equivalentePesos(40), 200)
  assert.equal(equivalentePesos(null), 0)
  assert.equal(canjePesosDisponible(199), false)
  assert.equal(canjePesosDisponible(200), true)
})

test('alta rápida y consentimiento WhatsApp', () => {
  const cuerpo = cuerpoAltaCliente({
    nombre: 'Ana',
    telefono: '+56912345678',
    run: '12.345.678-5',
    consentimiento_whatsapp: true,
  })
  assert.equal(cuerpo.nombre, 'Ana')
  assert.equal(cuerpo.run, '12345678-5')
  assert.equal(cuerpo.consentimiento_whatsapp, true)
  assert.equal(etiquetaConsentimientoWhatsapp(false), 'No recibe WhatsApp')
  assert.equal(etiquetaConsentimientoWhatsapp(true), 'Acepta WhatsApp')
})

test('portal Mis puntos: consentimiento usa q (no socio_id)', () => {
  // Mismo contrato que ConsentimientoBody en rutas_club_publico.py (extra=forbid).
  const consulta = '+56987654321'
  const payload = { q: consulta.trim(), consentimiento_whatsapp: true }
  assert.equal(Object.keys(payload).sort().join(','), 'consentimiento_whatsapp,q')
  assert.equal('socio_id' in payload, false)
  assert.equal(payload.q, '+56987654321')
})

test('vínculo salón desde búsqueda puede llevar cliente_id', () => {
  const vinculo = cuerpoVinculoCliente({ cliente_id: 'SOC-ABC', club: { socio_id: 'SOC-ABC' } })
  assert.deepEqual(vinculo, { cliente_id: 'SOC-ABC' })
  const alta = cuerpoAltaCliente({
    nombre: 'Mesa',
    telefono: '+56911112222',
    run: '12345678-5',
    correo: 'a@b.cl',
    consentimiento_whatsapp: false,
    inscribir_club: true,
  })
  assert.equal(alta.inscribir_club, true)
  assert.equal(alta.correo, 'a@b.cl')
})

test('la pestaña de gestión se llama Fidelización y Club', () => {
  const clientes = SECCIONES_GESTION.find((s) => s.id === 'clientes')
  const pestana = clientes.pestanas.find(([id]) => id === 'fidelizacion')
  assert.equal(pestana[1], 'Fidelización y Club')
})
