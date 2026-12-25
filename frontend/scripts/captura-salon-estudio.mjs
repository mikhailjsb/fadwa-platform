/**
 * Capturas reales de /salon (Next.js en localhost) con API interceptada:
 * plano Oficina 14 + inspector en 3 pestañas, viewport 1440×900.
 */
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { PLANTILLA_OFICINA_14 } from '../lib/salon.js'

const raiz = join(dirname(fileURLToPath(import.meta.url)), '..')
const outDir = process.env.SALON_SHOTS_DIR || '/opt/cursor/artifacts'
mkdirSync(outDir, { recursive: true })

const BASE = process.env.SALON_BASE_URL || 'http://127.0.0.1:3000'
const SUCURSAL = 'suc-demo'

const mesas = [
  ...PLANTILLA_OFICINA_14.slots_mesas.slice(0, 6).map((p, i) => ({
    mesa_id: `M${i + 1}`,
    nombre: `Mesa ${i + 1}`,
    pos_x: p.pos_x,
    pos_y: p.pos_y,
    ancho_cm: 80,
    alto_cm: 80,
    forma: 'cuadrada',
    rotacion: 0,
    asientos: 4,
    activa: true,
    cuenta_id: null,
    estado_operativo: 'libre',
  })),
  {
    mesa_id: 'M99',
    nombre: 'Mesa terraza',
    pos_x: null,
    pos_y: null,
    ancho_cm: 80,
    alto_cm: 80,
    forma: 'redonda',
    rotacion: 0,
    asientos: 2,
    activa: false,
    cuenta_id: null,
    estado_operativo: 'libre',
  },
]

const salon = {
  plano: {
    ancho_cm: PLANTILLA_OFICINA_14.ancho_cm,
    alto_cm: PLANTILLA_OFICINA_14.alto_cm,
    elementos: PLANTILLA_OFICINA_14.elementos.map((e) => ({ ...e })),
  },
  mesas,
  distribuciones: [],
  resumen: {
    mesas_ocupadas: 0,
    mesas_activas: 6,
    ocupacion_pct: 0,
    permanencia_promedio_min: null,
    espera_servicio_promedio_min: null,
    mesas_por_limpiar: 0,
    umbrales: {},
  },
}

const yo = {
  usuario_id: 'u-admin',
  nombre: 'Administración demo',
  roles: ['administracion', 'gerencia', 'caja'],
  sucursales: [{ sucursal_id: SUCURSAL, nombre: 'Chillán · Oficina 14' }],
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
    if (path === `/cafeteria/sucursales/${SUCURSAL}/salon` && method === 'GET') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(salon) })
    }
    if (path === `/cafeteria/sucursales/${SUCURSAL}/salon/equipo` && method === 'GET') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
    }
    if (path.startsWith('/cafeteria/inteligencia/') && method === 'GET') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ranking_mesas: [] }) })
    }
    if (path.startsWith('/cafeteria/sucursales/') && path.includes('/estaciones/resumen')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ estaciones: [], web: { por_preparar: 0, por_entregar: 0 } }) })
    }
    if (path.startsWith('/cafeteria/avisos')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
  })

  await page.goto(`${BASE}/salon`, { waitUntil: 'networkidle' })
  await page.getByTestId('editar-plano').click()
  await page.getByTestId('salon-inspector').waitFor()

  const assertPlanoVisible = async (nombre) => {
    const plano = page.locator('.salon-plano .plano-salon')
    await plano.waitFor({ state: 'visible' })
    const box = await plano.boundingBox()
    if (!box || box.y + box.height < 80) throw new Error(`Plano no visible en ${nombre}`)
    const scrollY = await page.evaluate(() => window.scrollY)
    const docH = await page.evaluate(() => document.documentElement.scrollHeight)
    const winH = await page.evaluate(() => window.innerHeight)
    if (docH > winH + 120) {
      console.warn(`[aviso] scroll de página en ${nombre}: doc=${docH} win=${winH}`)
    }
    return { scrollY, docH, winH, planoY: box.y, planoH: box.height }
  }

  // Mobiliario (Tradición por defecto)
  await page.getByTestId('pestana-mobiliario').click()
  await page.getByTestId('galeria-agregar').waitFor()
  let info = await assertPlanoVisible('mobiliario')
  await page.screenshot({ path: join(outDir, 'salon_estudio_mobiliario.png'), fullPage: false })
  console.log('mobiliario', info)

  // Mesas
  await page.getByTestId('pestana-mesas').click()
  await page.getByTestId('mesas-sin-ubicar').waitFor()
  info = await assertPlanoVisible('mesas')
  await page.screenshot({ path: join(outDir, 'salon_estudio_mesas.png'), fullPage: false })
  console.log('mesas', info)

  // Local
  await page.getByTestId('pestana-local').click()
  await page.getByTestId('panel-local').waitFor()
  info = await assertPlanoVisible('local')
  await page.screenshot({ path: join(outDir, 'salon_estudio_local.png'), fullPage: false })
  console.log('local', info)

  // Subfiltro operación
  await page.getByTestId('pestana-mobiliario').click()
  await page.getByTestId('filtro-mobiliario').getByRole('button', { name: 'Operación' }).click()
  info = await assertPlanoVisible('mobiliario-operacion')
  await page.screenshot({ path: join(outDir, 'salon_estudio_mobiliario_operacion.png'), fullPage: false })
  console.log('operacion', info)

  // Exigir que la página no cree scroll infinito (margen corta de chrome)
  if (info.docH > info.winH + 8) {
    throw new Error(`Scroll de página excesivo: doc=${info.docH} win=${info.winH}`)
  }

  await browser.close()
  console.log('OK capturas en', outDir)
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
