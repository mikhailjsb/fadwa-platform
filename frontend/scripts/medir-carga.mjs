/**
 * Mide el JavaScript que baja cada ruta (producción: `next build && next start -p 3200`) con la API simulada.
 * Uso: BASE=http://127.0.0.1:3200 node scripts/medir-carga.mjs [/ruta1,/ruta2]
 */
import { chromium } from 'playwright'
const BASE = process.env.BASE || 'http://127.0.0.1:3200'
const RUTAS = (process.argv[2] || '/gestion?seccion=clientes&pestana=inicio,/gestion?seccion=clientes&pestana=competencia,/caja,/salon,/bodega,/cocina,/carta').split(',')
const n = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] })
for (const ruta of RUTAS) {
  const c = await n.newContext({ viewport: { width: 1440, height: 900 } })
  await c.route('**/api/**', (r) => { const u = new URL(r.request().url()).pathname.replace(/^\/api/, ''); const j = (o, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(o) })
    if (u === '/cafeteria/yo') return j({ usuario: 'd', roles: ['gerencia', 'administracion', 'caja', 'finanzas'], sucursales: [{ sucursal_id: 'S1', nombre: 'Centro' }] })
    return j({ detalle: 'x' }, 404) })
  const p = await c.newPage(); let js = 0, nJs = 0, api = 0
  p.on('response', async (r) => { const u = r.url(); if (u.includes('/api/')) { api++; return } if (/\.js(\?|$)/.test(u)) { nJs++; try { js += (await r.body()).length } catch {} } })
  const t0 = Date.now(); await p.goto(BASE + ruta, { waitUntil: 'networkidle' })
  console.log(ruta.padEnd(52), `JS ${String(Math.round(js / 1024)).padStart(5)} KB en ${String(nJs).padStart(2)} archivos · ${String(api).padStart(2)} llamadas a la API · ${Date.now() - t0} ms`)
  await c.close()
}
await n.close()
