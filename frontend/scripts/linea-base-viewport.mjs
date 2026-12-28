/**
 * Línea base de densidad: abre cada ruta a 1440×900 con la API simulada (sesión de gerencia, datos vacíos) y
 * reporta alto de página, niveles de navegación visibles y h1. Uso: BASE=http://127.0.0.1:3000 node scripts/linea-base-viewport.mjs
 * Mide el shell y los contenedores, no los datos reales: con datos reales las tablas largas crecen más.
 */
import { chromium } from 'playwright'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const BASE = process.env.BASE || 'http://127.0.0.1:3000'
const OUT = process.env.OUT || '/tmp/linea-base'
mkdirSync(OUT, { recursive: true })
const RUTAS = (process.env.RUTAS || '/caja,/salon,/cocina,/carta,/bodega,/efectivo,/accesos,/gestion?seccion=clientes&pestana=inteligencia,/gestion?seccion=clientes&pestana=competencia,/gestion?seccion=finanzas&pestana=cierre,/gestion?seccion=sistema&pestana=seguridad').split(',')
const ambito = { usuario: 'demo', roles: ['gerencia', 'administracion', 'caja'], sucursales: [{ sucursal_id: 'S1', nombre: 'Centro' }] }

const navegador = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] })
const ctx = await navegador.newContext({ viewport: { width: 1440, height: 900 } })
await ctx.route('**/api/**', (r) => {
  const u = new URL(r.request().url()).pathname.replace(/^\/api/, '')
  const json = (o, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(o) })
  if (u === '/cafeteria/yo') return json(ambito)
  if (u.endsWith('/estaciones/resumen')) return json({ estaciones: [] })
  if (u.includes('/avisos')) return json({ avisos: [], no_leidos: 0 })
  return json({ detalle: 'sin datos de prueba' }, 404)
})
const filas = []
for (const ruta of RUTAS) {
  const p = await ctx.newPage()
  const errores = []
  p.on('pageerror', (e) => errores.push(String(e).slice(0, 120)))
  await p.goto(BASE + ruta, { waitUntil: 'networkidle' }).catch(() => {})
  await p.waitForTimeout(600)
  const m = await p.evaluate(() => ({
    alto: document.documentElement.scrollHeight, h1: document.querySelectorAll('h1').length,
    lateral: !!document.querySelector('.lateral'), migas: [...document.querySelectorAll('.migas span')].map((x) => x.textContent),
    pestanas: document.querySelectorAll('[role=tablist] button, .nav-grupos button, .ci-tabs button').length,
    niveles: ['.lateral-item', '.lateral-hijo', '.nav-grupos', '.pestanas', '.ci-tabs'].filter((s) => document.querySelector(s)).length,
  }))
  const archivo = ruta.replace(/[^a-z0-9]+/gi, '_').replace(/^_|_$/g, '') || 'inicio'
  await p.screenshot({ path: join(OUT, `${archivo}.png`) })
  filas.push({ ruta, ...m, cabe_en_900: m.alto <= 900, errores })
  await p.close()
}
await navegador.close()
writeFileSync(join(OUT, 'informe.json'), JSON.stringify(filas, null, 2))
for (const f of filas) console.log(f.ruta.padEnd(52), 'alto', String(f.alto).padStart(5), f.cabe_en_900 ? 'OK ' : 'LARGO', 'h1', f.h1, 'lateral', f.lateral, 'migas', f.migas.join(' > '), f.errores.length ? 'ERR ' + f.errores[0] : '')
