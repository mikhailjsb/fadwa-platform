/**
 * Recorrido E2E real (sin simulaciones): API local con datos de demo + front. Entra por el formulario de ingreso con cada usuario,
 * recorre cada ruta del menú y cada hoja (pestaña) y reporta errores de JavaScript, de consola, respuestas HTTP >= 400 y avisos de error.
 *
 *   python scripts/demo_local.py                       # API en :8000 (base de demo)
 *   BACKEND_URL=http://127.0.0.1:8000 npx next dev -p 3002
 *   BASE=http://127.0.0.1:3002 USUARIOS=cajera,gerente node scripts/recorrido-e2e.mjs
 * Variables: DEMO_CLAVE (clave de demo), PYTHON (para el código TOTP), SALIDA (carpeta de capturas e informe).
 */
import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const BASE = process.env.BASE || 'http://127.0.0.1:3002'
const CLAVE = process.env.DEMO_CLAVE || 'demo-local-fadwa-sintetica'
const SALIDA = process.env.SALIDA || '/tmp/recorrido'
const USUARIOS = (process.env.USUARIOS || 'cajera,cocina,bodega,administra,compras,gerente,supervisora').split(',')
mkdirSync(SALIDA, { recursive: true })

function codigoTotp() {
  const py = process.env.PYTHON || 'python3'
  return execFileSync(py, ['-c', "import os,sys;os.environ['FADWA_SIN_ENV']='1';sys.path.insert(0,'.');sys.path.insert(0,'scripts');import demo_local;from servicio import totp;print(totp.codigo(demo_local.DEMO_TOTP))"], { cwd: process.env.RAIZ || '..', encoding: 'utf8' }).trim()
}

const hallazgos = []
const navegador = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] })

async function ingresar(pagina, usuario) {
  await pagina.goto(BASE + '/', { waitUntil: 'networkidle' })
  await pagina.getByLabel('Usuario').fill(usuario)
  await pagina.getByLabel('Clave').first().fill(CLAVE)
  await pagina.getByRole('button', { name: /Ingresar/ }).click()
  const totp = pagina.getByTestId('input-totp')
  if (await totp.waitFor({ timeout: 4000 }).then(() => true).catch(() => false)) {
    await totp.fill(codigoTotp())
    await pagina.getByTestId('confirmar-totp').click()
  }
  await pagina.waitForURL((u) => !/\/$|\/login/.test(u.pathname) || u.pathname === '/cuenta', { timeout: 15000 }).catch(() => {})
  await pagina.waitForLoadState('networkidle').catch(() => {})
}

for (const usuario of USUARIOS) {
  const ctx = await navegador.newContext({ viewport: { width: 1440, height: 900 } })
  const p = await ctx.newPage()
  let donde = 'ingreso'
  const reg = (tipo, detalle) => hallazgos.push({ usuario, donde, tipo, detalle: String(detalle).slice(0, 300) })
  p.on('pageerror', (e) => reg('js', e.message || e))
  p.on('console', (m) => { if (m.type() === 'error' && !/favicon|Failed to load resource/.test(m.text())) reg('consola', m.text()) })
  p.on('response', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/') && r.status() >= 400 && !(r.status() === 401 && /\/sesion|\/yo$/.test(u.pathname))) reg(r.status() >= 500 ? 'http5xx' : 'http4xx', `${r.request().method()} ${u.pathname.replace('/api', '')}${u.search} → ${r.status()}`)
  })
  await ingresar(p, usuario)
  console.log(`\n== ${usuario}: aterrizó en ${new URL(p.url()).pathname}`)
  if (new URL(p.url()).pathname === '/') { reg('login', 'no salió del ingreso'); await ctx.close(); continue }
  // rutas del menú (todas, con hijos desplegados)
  await p.waitForSelector('.lateral', { timeout: 8000 }).catch(() => {})
  if (await p.locator('body.lateral-colapsado').count()) { await p.locator('.lateral-colapsar').click({ force: true }).catch(() => {}); await p.waitForTimeout(300) }   // colapsado en las pantallas de operación: se abre para ver todos los accesos
  for (const b of await p.locator('.lateral-chev-boton').all()) if ((await b.getAttribute('aria-expanded')) === 'false') await b.click({ force: true }).catch(() => {})
  const lab = p.locator('.lateral-modo-titulo.plegable'); if (await lab.count() && (await lab.getAttribute('aria-expanded')) === 'false') await lab.click({ force: true }).catch(() => {})
  const rutas = [...new Set(await p.locator('.lateral a[href]').evaluateAll((as) => as.map((a) => a.getAttribute('href')).filter((h) => h && h.startsWith('/') && h !== '/')))]
  console.log(`   ${rutas.length} rutas en el menú`)
  for (const ruta of rutas) {
    donde = ruta
    if (process.env.VERBOSO) console.log('   →', ruta)
    await p.goto(BASE + ruta, { waitUntil: 'networkidle', timeout: 20000 }).catch((e) => reg('navegacion', e.message))
    await p.waitForTimeout(500)
    const info = await p.evaluate(() => ({
      alto: document.documentElement.scrollHeight,
      avisos: [...document.querySelectorAll('.aviso.error,[role=alert]')].map((a) => a.textContent.trim()).filter(Boolean).slice(0, 3),
      sinContenido: (document.querySelector('main')?.innerText || '').trim().length < 20,
    }))
    info.avisos.forEach((a) => reg('aviso', a))
    if (info.sinContenido) reg('vacio', 'la pantalla no muestra contenido')
    // hojas: cada pestaña visible
    const nombresHojas = [...new Set((await p.locator('main [role=tab]').allTextContents()).map((t) => t.trim()).filter(Boolean))]
    for (const nombre of nombresHojas) {
      donde = `${ruta} › ${nombre.slice(0, 40)}`
      const hoja = p.locator('main [role=tab]', { hasText: nombre }).first()
      if (!(await hoja.click({ timeout: 2500 }).then(() => true).catch(() => false))) continue   // la lista de hojas cambia según la vista: se omite la que ya no está
      await p.waitForLoadState('networkidle', { timeout: 4000 }).catch(() => {})
      await p.waitForTimeout(250)
      const av = await p.evaluate(() => [...document.querySelectorAll('.aviso.error,[role=alert]')].map((a) => a.textContent.trim()).filter(Boolean).slice(0, 2))
      av.forEach((a) => reg('aviso', a))
    }
    donde = ruta
    await p.screenshot({ path: join(SALIDA, `${usuario}_${ruta.replace(/[^a-z0-9]+/gi, '_')}.png`) }).catch(() => {})
    console.log(`   ${ruta.padEnd(58)} alto ${String(info.alto).padStart(5)}  hojas ${nombresHojas.length}`)
  }
  await ctx.close()
}
await navegador.close()

// resumen único por (tipo, detalle, donde)
const vistos = new Map()
for (const h of hallazgos) { const k = `${h.tipo}|${h.detalle}`; if (!vistos.has(k)) vistos.set(k, { ...h, veces: 0, en: new Set() }); const v = vistos.get(k); v.veces++; v.en.add(`${h.usuario}:${h.donde}`) }
const lista = [...vistos.values()].map((v) => ({ tipo: v.tipo, detalle: v.detalle, veces: v.veces, ejemplo: [...v.en].slice(0, 3) }))
  .sort((a, b) => ['js', 'http5xx', 'consola', 'aviso', 'vacio', 'login', 'navegacion', 'http4xx'].indexOf(a.tipo) - ['js', 'http5xx', 'consola', 'aviso', 'vacio', 'login', 'navegacion', 'http4xx'].indexOf(b.tipo))
writeFileSync(join(SALIDA, 'informe.json'), JSON.stringify(lista, null, 2))
console.log(`\n=== ${lista.length} hallazgos distintos (${hallazgos.length} en total) ===`)
for (const h of lista) console.log(`[${h.tipo}] x${h.veces}  ${h.detalle}\n      ${h.ejemplo.join(' | ')}`)
