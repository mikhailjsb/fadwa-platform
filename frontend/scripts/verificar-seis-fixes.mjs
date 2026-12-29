/**
 * Verificación headless 1440×900 de los fixes E2E de navegación/densidad.
 * Uso: BASE=http://127.0.0.1:3000 node scripts/verificar-seis-fixes.mjs
 */
import { chromium } from 'playwright'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const BASE = process.env.BASE || 'http://127.0.0.1:3000'
const OUT = process.env.OUT || '/opt/cursor/artifacts'
mkdirSync(OUT, { recursive: true })

const ambito = {
  usuario: 'demo',
  roles: ['gerencia', 'administracion', 'caja', 'bodega', 'compras', 'finanzas', 'produccion'],
  sucursales: [{ sucursal_id: 'S1', nombre: 'Centro' }],
  empresa: { nombre: 'Fadwa' },
}

const navegador = await chromium.launch({
  executablePath: process.env.CHROME || '/usr/bin/google-chrome',
  args: ['--no-sandbox'],
})
const ctx = await navegador.newContext({ viewport: { width: 1440, height: 900 } })
await ctx.route('**/api/**', (r) => {
  const u = new URL(r.request().url()).pathname.replace(/^\/api/, '')
  const json = (o, s = 200) => r.fulfill({ status: s, contentType: 'application/json', body: JSON.stringify(o) })
  if (u === '/cafeteria/yo') return json(ambito)
  if (u === '/sesion') return json({ ok: true })
  if (u.endsWith('/estaciones/resumen')) return json({ estaciones: [] })
  if (u.includes('/avisos')) return json({ avisos: [], no_leidos: 0 })
  if (u.includes('/existencias')) return json([])
  if (u.includes('/carta-publica')) {
    return json({
      productos: [{
        producto_id: 'p1', nombre: 'Café', menu: 'carta', categoria: 'Calientes', categoria_id: 'cal',
        estacion: 'barra', precio_clp: 2500, precio_publicado_clp: 2500, pendiente: true, activo: true, disponible: true,
      }],
      pendientes: 103,
      revision: { numero: 1, publicada_en: '2026-12-01T12:00:00Z' },
      retirados: 0,
    })
  }
  if (u.includes('/mesas-qr')) return json([])
  if (u.includes('/cierre')) return json({ titulares: [], productos: [], items: [], documentos: [], propinas: [] })
  return json({ detalle: 'sin datos de prueba' }, 404)
})

const informe = { ok: true, checks: [] }
function check(nombre, pass, detalle = '') {
  informe.checks.push({ nombre, pass: !!pass, detalle })
  if (!pass) informe.ok = false
  console.log(pass ? 'OK ' : 'FAIL', nombre, detalle)
}

async function pagina(ruta) {
  const p = await ctx.newPage()
  const consola = []
  p.on('console', (msg) => { if (msg.type() === 'error') consola.push(msg.text()) })
  p.on('pageerror', (e) => consola.push(String(e)))
  await p.goto(BASE + ruta, { waitUntil: 'networkidle' }).catch(() => {})
  await p.waitForTimeout(900)
  return { p, consola }
}

{
  const { p } = await pagina('/bodega?grupo=compras')
  const texto = (await p.locator('.pestanas button[aria-selected=true]').textContent().catch(() => '') || '').trim()
  await p.screenshot({ path: join(OUT, 'verify-bodega-compras.png') })
  check('bodega?grupo=compras abre Abastecimiento', texto === 'Abastecimiento' && /pestana=abastecimiento/.test(p.url()), `tab="${texto}" url=${p.url()}`)
  await p.close()
}

{
  const { p, consola } = await pagina('/caja')
  const hidratacion = consola.filter((t) => /#418|Hydration|hydrat/i.test(t))
  await p.screenshot({ path: join(OUT, 'verify-caja.png') })
  check('/caja sin error #418', hidratacion.length === 0, hidratacion[0] || 'ok')
  await p.close()
}

{
  const { p } = await pagina('/carta?tab=carta')
  await p.waitForSelector('[data-testid=carta-pestanas]', { timeout: 5000 }).catch(() => {})
  const hojas = await p.locator('[data-testid=carta-pestanas] button').allTextContents()
  const toolbar = await p.locator('[data-testid=carta-toolbar]').boundingBox()
  const pub = await p.locator('[data-testid=publicar-carta]').boundingBox()
  const pill = await p.locator('[data-testid=pill-pendientes]').boundingBox().catch(() => null)
  await p.screenshot({ path: join(OUT, 'verify-carta.png') })
  const orden = ['Carta principal', 'Menú Interludio', 'Ciclo de vida', 'Promociones', 'QR de mesas', 'Estudio de diseño']
  check('carta tiene 6 hojas en orden', JSON.stringify(hojas) === JSON.stringify(orden), JSON.stringify(hojas))
  check(
    'toolbar Publicar carta en 1 línea',
    !!(toolbar && pub && pill && Math.abs(pub.y - pill.y) < 24 && toolbar.height < 90),
    `h=${toolbar?.height}`,
  )
  await p.locator('[data-testid=carta-pestanas] button', { hasText: 'QR de mesas' }).click()
  await p.waitForTimeout(300)
  check('carta persiste ?tab= en URL', /[?&]tab=qr/.test(p.url()), p.url())
  await p.close()
}

{
  const { p } = await pagina('/gestion?seccion=finanzas&pestana=cierre')
  const hojas = await p.locator('[data-testid=cierre-hojas] button').allTextContents()
  const alto = await p.evaluate(() => document.documentElement.scrollHeight)
  await p.screenshot({ path: join(OUT, 'verify-cierre.png') })
  check('cierre hojas Configuración|Ítems|Propinas|Impresión', JSON.stringify(hojas) === JSON.stringify(['Configuración', 'Ítems', 'Propinas', 'Impresión']), JSON.stringify(hojas))
  check('cierre cabe cerca de 900px', alto <= 980, `alto=${alto}`)
  await p.close()
}

writeFileSync(join(OUT, 'verify-seis-fixes.json'), JSON.stringify(informe, null, 2))
await navegador.close()
process.exit(informe.ok ? 0 : 1)
