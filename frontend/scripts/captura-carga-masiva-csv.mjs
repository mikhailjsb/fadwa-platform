/**
 * Captura 1440×900 del modal Carga masiva CSV en Bodega y compras (dry-run).
 * Uso: BASE=http://127.0.0.1:3000 node scripts/captura-carga-masiva-csv.mjs
 */
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'

const BASE = process.env.BASE || 'http://127.0.0.1:3000'
const OUT = process.env.OUT || '/opt/cursor/artifacts'
mkdirSync(OUT, { recursive: true })

const ambito = {
  usuario: 'admin',
  roles: ['administracion', 'gerencia', 'bodega'],
  sucursales: [{ sucursal_id: 'A', nombre: 'Centro' }],
  empresa: { id: 'E1', rut: '76.000.000-0', razon_social: 'Fadwa' },
}

const dryRun = {
  ok: true,
  dry_run: true,
  total_filas: 2,
  validas: 2,
  errores: [],
  resumen_cambios: [
    { fila: 2, nombre: 'Leche', insumo_id: 'leche', stock_actual: '5000', stock_sistema: '0', stock_minimo: '1000', unidad: 'ml' },
    { fila: 3, nombre: 'Café', insumo_id: 'cafe', stock_actual: '2000', stock_sistema: '0', stock_minimo: '200', unidad: 'g' },
  ],
  aplicados: 0,
}

const navegador = await chromium.launch({
  executablePath: process.env.CHROME || '/usr/bin/google-chrome',
  args: ['--no-sandbox'],
})
const ctx = await navegador.newContext({ viewport: { width: 1440, height: 900 } })
await ctx.route('**/api/**', async (route) => {
  const path = new URL(route.request().url()).pathname.replace(/^\/api/, '')
  const json = (o, s = 200) => route.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(o) })
  if (path === '/cafeteria/yo') return json(ambito)
  if (path === '/sesion') return json({ usuario: 'admin', rol: 'caja', roles: ['administracion', 'bodega'], totp_activado: true })
  if (path.includes('/estaciones/resumen')) return json({ estaciones: [] })
  if (path.includes('/avisos')) return json({ avisos: [], sin_leer: 0, no_leidos: 0 })
  if (path.includes('/existencias')) {
    return json([
      { insumo_id: 'leche', nombre: 'Leche', unidad: 'ml', saldo: 0, ubicaciones: [] },
      { insumo_id: 'cafe', nombre: 'Café', unidad: 'g', saldo: 0, ubicaciones: [] },
    ])
  }
  if (path.includes('/importar-csv/')) return json(dryRun)
  if (path.includes('/plantilla-csv/')) {
    return route.fulfill({
      status: 200,
      contentType: 'text/csv; charset=utf-8',
      headers: { 'Content-Disposition': 'attachment; filename="fadwa-plantilla-stock.csv"' },
      body: '\ufeffinsumo_id;nombre;unidad;stock_actual;stock_minimo\n',
    })
  }
  if (path.includes('/lista-semanal') || path.includes('/lista-compras')) {
    return json({
      semana: '2026-W01',
      guardada: null,
      ahora: { cuentas_abiertas: 0, lineas: [], traslados: [] },
    })
  }
  if (path.includes('/reposicion') || path.includes('/sugerencia')) return json([])
  return json({}, 200)
})

const page = await ctx.newPage()
await page.goto(`${BASE}/bodega`, { waitUntil: 'networkidle' })
await page.waitForTimeout(1200)
const clicked = await page.evaluate(() => {
  const b = document.querySelector('[data-testid="abrir-carga-masiva-csv-main"]')
    || document.querySelector('[data-testid="abrir-carga-masiva-csv"]')
  if (!b) return false
  b.click()
  return true
})
if (!clicked) {
  await page.screenshot({ path: join(OUT, 'bodega-carga-masiva-fail.png'), fullPage: false })
  throw new Error('no apareció el botón Carga masiva CSV')
}
await page.waitForSelector('[data-testid=modal-carga-masiva]', { timeout: 10000 })
await page.getByTestId('texto-csv').fill(
  'insumo_id;nombre;unidad;stock_actual;stock_minimo\nleche;Leche;ml;5000;1000\ncafe;Café;g;2000;200\n',
)
await page.getByTestId('validar-csv').click()
await page.waitForSelector('[data-testid=resumen-dry-run]', { timeout: 10000 })
await page.waitForSelector('[data-testid=preview-csv]', { timeout: 10000 })
await page.waitForTimeout(300)
const dest = join(OUT, 'bodega-carga-masiva-verif.png')
await page.screenshot({ path: dest, fullPage: false })
console.log('OK', dest)
await navegador.close()
