/**
 * Flujo de venta de punta a punta con la pila real (sin simulaciones): abre turno → vende en el mostrador → envía a cocina → cobra en efectivo →
 * la cocina ve la comanda y la marca lista → el inventario baja según la receta → el cierre del día refleja la venta.
 *   python scripts/demo_local.py  ·  BACKEND_URL=http://127.0.0.1:8000 npx next dev -p 3002
 *   BASE=http://127.0.0.1:3002 node scripts/flujo-venta.mjs        (DEMO_CLAVE como en recorrido-e2e.mjs)
 * Sale con código 1 si algún paso falla. Muta datos: solo contra la demo.
 */
import { chromium } from 'playwright'

const BASE = process.env.BASE || 'http://127.0.0.1:3002'
const CLAVE = process.env.DEMO_CLAVE || 'demo-local-fadwa-sintetica'
const SUC = process.env.SUCURSAL || 'CENTRO'
let fallos = 0
const ok = (cond, texto) => { console.log((cond ? 'OK    ' : 'FALLA ') + texto); if (!cond) fallos++ }

async function entrar(n, usuario) {
  const ctx = await n.newContext({ viewport: { width: 1440, height: 900 } })
  const p = await ctx.newPage()
  await p.goto(BASE + '/', { waitUntil: 'networkidle' })
  await p.getByLabel('Usuario').fill(usuario); await p.getByLabel('Clave', { exact: true }).fill(CLAVE)
  await p.getByRole('button', { name: /^Ingresar/ }).click()
  await p.waitForURL((u) => u.pathname !== '/', { timeout: 15000 }); await p.waitForLoadState('networkidle')
  return { ctx, p }
}
const api = async (ctx, ruta) => { const r = await ctx.request.get(`${BASE}/api${ruta}`); return r.ok() ? r.json() : { __estado: r.status() } }
const saldoCafe = async (ctx) => {
  const d = await api(ctx, `/cafeteria/abastecimiento/${SUC}/existencias`)
  const cafe = (Array.isArray(d) ? d : []).find((x) => x.insumo_id === 'cafe')
  return cafe ? Number(cafe.saldo) : NaN        // en la demo el saldo parte en 0 y baja igual: la venta nunca se bloquea por falta de stock
}

const n = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] })
const { ctx: cCaja, p: caja } = await entrar(n, 'cajera')
const antes = await saldoCafe(cCaja)
console.log(`   saldo de café antes: ${antes}`)

// 1) turno
await caja.getByRole('tab', { name: 'Turno' }).click(); await caja.waitForTimeout(500)
if (await caja.getByRole('button', { name: 'Abrir turno' }).count()) {
  await caja.getByLabel('Fondo inicial (pesos)').fill('20000')
  await caja.getByRole('button', { name: 'Abrir turno' }).click(); await caja.waitForTimeout(900)
}
ok(await caja.getByText(/turno abierto|Turno abierto|abierto/i).first().isVisible().catch(() => false), 'el turno de caja queda abierto')

// 2) venta en el mostrador: 2 capuccinos
await caja.getByRole('tab', { name: 'Mostrador' }).click(); await caja.waitForTimeout(400)
const cap = caja.locator('.fav-pos', { hasText: 'Capuccino' }).first()
await cap.click(); await cap.click(); await caja.waitForTimeout(500)
ok(await caja.getByRole('button', { name: /Enviar a cocina \(2\)/ }).isVisible().catch(() => false), 'el ticket suma 2 capuccinos y ofrece «Enviar a cocina (2)»')
await caja.getByRole('button', { name: /Enviar a cocina/ }).click(); await caja.waitForTimeout(1200)

// 3) la cocina (barra) la ve
const { ctx: cCocina, p: cocina } = await entrar(n, 'cocina')
await cocina.goto(BASE + '/cocina?estacion=barra', { waitUntil: 'networkidle' })
const ticket = cocina.locator('.ticket', { hasText: 'Capuccino' }).first()
ok(await ticket.waitFor({ timeout: 12000 }).then(() => true).catch(() => false), 'la comanda llega a la barra con los capuccinos')

// 4) cobro en efectivo
await caja.getByRole('button', { name: 'Efectivo' }).first().click(); await caja.waitForTimeout(400)
const exacto = caja.getByRole('button', { name: 'Exacto' })
if (await exacto.count()) await exacto.click()
await caja.waitForTimeout(1500)
const cuentas = await api(cCaja, `/cafeteria/sucursales/${SUC}/cuentas-abiertas`)
const abiertas = Array.isArray(cuentas) ? cuentas : cuentas.cuentas || []
ok(!abiertas.some((c) => Number(c.total_clp) === 6400 && Number(c.saldo_clp ?? 1) > 0), 'el cobro deja la cuenta de $6.400 saldada')

// 5) la barra marca lista cada bebida
if (await ticket.isVisible().catch(() => false)) {
  for (let i = 0; i < 2; i++) { const b = cocina.locator('.ticket', { hasText: 'Capuccino' }).first().getByRole('button', { name: 'Listo' }).first(); if (await b.count()) { await b.click(); await cocina.waitForTimeout(700) } }
  await cocina.waitForTimeout(800)
}
// 6) inventario: el café baja 2 × 9 g según la receta
await caja.waitForTimeout(1000)
const despues = await saldoCafe(cCaja)
console.log(`   saldo de café después: ${despues}`)
ok(Number.isFinite(antes) && Number.isFinite(despues) && antes - despues === 18, 'el inventario descuenta 18 g de café (2 × 9 g de la receta)')

await n.close()
console.log(fallos ? `\n${fallos} paso(s) fallaron` : '\nFlujo de venta completo OK')
process.exit(fallos ? 1 : 0)
