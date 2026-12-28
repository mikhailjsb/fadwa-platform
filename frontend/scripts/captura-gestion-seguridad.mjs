/**
 * Captura de /gestion › Sistema › Seguridad a 1440×900 con API interceptada.
 */
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const outDir = process.env.SEG_SHOTS_DIR || '/opt/cursor/artifacts'
mkdirSync(outDir, { recursive: true })
const BASE = process.env.SEG_BASE_URL || 'http://127.0.0.1:3000'
const SUCURSAL = 'CENTRO'

const yo = {
  usuario_id: 'u-admin',
  usuario: 'Administración demo',
  roles: ['administracion', 'gerencia', 'auditoria'],
  sucursales: [{ sucursal_id: SUCURSAL, nombre: 'Chillán · Centro' }],
}

const observabilidad = {
  resumen: {
    total_eventos: 18,
    bloqueados_24h: 5,
    fallos_pin_24h: 7,
    rate_limits_24h: 3,
    ips_bloqueadas_activas: 1,
    fuera_zona_24h: 2,
    alertas_activas: [],
  },
  top_ips: [
    { ip: '203.0.113.10', conteo: 8, bloqueados: 2, pais: 'CL', region: 'Ñuble', ciudad: 'Chillán', ultimo: new Date().toISOString(), is_blocked: false },
    { ip: '198.51.100.1', conteo: 3, bloqueados: 1, pais: 'AR', region: 'BA', ciudad: 'Buenos Aires', ultimo: new Date().toISOString(), is_blocked: true },
  ],
  origenes_geo: [
    { pais: 'CL', region: 'Ñuble', ciudad: 'Chillán', conteo: 12 },
    { pais: 'AR', region: 'BA', ciudad: 'Buenos Aires', conteo: 2 },
  ],
  ips_bloqueadas: [
    { ip: '198.51.100.1', motivo: 'abuso de PIN', bloqueada_hasta: null, creado_por: 'gerencia', creado_en: new Date().toISOString() },
  ],
  eventos: {
    items: [
      { id: 1, creado_en: new Date().toISOString(), tipo: 'pin_invalido', severidad: 'media', ip: '203.0.113.10', pais: 'CL', region: 'Ñuble', ciudad: 'Chillán', mesa_id: 'M1', bloqueado: false },
      { id: 2, creado_en: new Date(Date.now() - 60000).toISOString(), tipo: 'limite_tasa', severidad: 'media', ip: '203.0.113.10', pais: 'CL', region: 'Ñuble', ciudad: 'Chillán', mesa_id: null, bloqueado: true },
      { id: 3, creado_en: new Date(Date.now() - 120000).toISOString(), tipo: 'geo_fuera_zona', severidad: 'baja', ip: '198.51.100.1', pais: 'AR', region: 'BA', ciudad: 'Buenos Aires', mesa_id: null, bloqueado: false },
      { id: 4, creado_en: new Date(Date.now() - 180000).toISOString(), tipo: 'pin_bloqueado_ip', severidad: 'alta', ip: '203.0.113.44', pais: 'CL', region: 'Biobío', ciudad: 'Concepción', mesa_id: 'M3', bloqueado: true },
    ],
    total: 18,
    pagina: 1,
    paginas: 1,
    por_pagina: 20,
  },
  capas: {
    edge_lockdown_activo: false,
    rate_limit_persistente: true,
    max_monto_qr_clp: 150000,
    expiracion_qr_min: 20,
    webhook_alertas_activo: false,
  },
}

async function main() {
  const browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })

  await page.route('**/api/**', async (route) => {
    const url = new URL(route.request().url())
    const path = url.pathname.replace(/^\/api/, '')
    const method = route.request().method()
    if (path === '/cafeteria/yo' && method === 'GET') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(yo) })
    }
    if (path === '/sesion' && method === 'GET') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ usuario: yo.usuario, roles: ['caja'] }) })
    }
    if (path.includes('/seguridad/observabilidad')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(observabilidad) })
    }
    if (path.startsWith('/cafeteria/avisos')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ avisos: [] }) })
    }
    if (path.startsWith('/cafeteria/')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({}) })
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
  })

  await page.goto(`${BASE}/gestion?seccion=sistema&pestana=seguridad`, { waitUntil: 'networkidle' })
  await page.waitForSelector('[data-testid="panel-seguridad"]', { timeout: 15000 })
  await page.waitForTimeout(500)
  const dest = join(outDir, 'gestion-seguridad-verif.png')
  await page.screenshot({ path: dest, fullPage: false })
  console.log('ok', dest)
  await browser.close()
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
