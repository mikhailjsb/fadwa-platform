/**
 * Auditoría de UX/UI con la pila real (API de demo + front): por cada ruta y tamaño de pantalla mide lo que un ojo cansado no ve.
 *   BASE=http://127.0.0.1:3002 USUARIOS=gerente node scripts/auditoria-ux.mjs      (RAIZ y PYTHON como en recorrido-e2e.mjs)
 * Revisa: objetivos táctiles chicos, botones sin nombre, campos sin etiqueta, imágenes sin alt, texto con poco contraste,
 * desborde horizontal, texto cortado, botones deshabilitados sin explicación y estilos de botón inconsistentes.
 */
import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const BASE = process.env.BASE || 'http://127.0.0.1:3002'
const CLAVE = process.env.DEMO_CLAVE || 'demo-local-fadwa-sintetica'
const SALIDA = process.env.SALIDA || '/tmp/ux'
const USUARIOS = (process.env.USUARIOS || 'gerente').split(',')
const TAMANOS = [{ n: 'escritorio', w: 1440, h: 900 }, { n: 'tablet', w: 1024, h: 768 }, { n: 'celular', w: 390, h: 844 }]
mkdirSync(SALIDA, { recursive: true })
const codigo = () => execFileSync(process.env.PYTHON || 'python3', ['-c', "import os,sys;os.environ['FADWA_SIN_ENV']='1';sys.path.insert(0,'.');sys.path.insert(0,'scripts');import demo_local;from servicio import totp;print(totp.codigo(demo_local.DEMO_TOTP))"], { cwd: process.env.RAIZ || '..', encoding: 'utf8' }).trim()

// se ejecuta dentro de la página
function medir(tactil) {
  const visible = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && r.bottom > 0 && r.top < document.documentElement.scrollHeight }
  const nombre = (e) => (e.getAttribute('aria-label') || e.getAttribute('title') || e.innerText || e.value || e.querySelector('img[alt]')?.alt || '').trim()
  const corto = (e) => `${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''}${e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.') : ''} «${nombre(e).slice(0, 28)}»`
  const lum = (c) => { const m = c.match(/[\d.]+/g)?.map(Number); if (!m) return null; const [r, g, b] = m.slice(0, 3).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }); return 0.2126 * r + 0.7152 * g + 0.0722 * b }
  const fondo = (e) => { for (let x = e; x; x = x.parentElement) { const c = getComputedStyle(x).backgroundColor; const m = c.match(/[\d.]+/g); if (m && (m.length < 4 || Number(m[3]) > 0.9)) return c } return 'rgb(255,255,255)' }
  const r = { chicos: [], sinNombre: [], sinEtiqueta: [], sinAlt: [], contraste: [], cortados: [], deshabilitados: [], estilos: {}, desborde: document.documentElement.scrollWidth - document.documentElement.clientWidth }
  const minimo = tactil ? 44 : 28
  for (const e of document.querySelectorAll('button, a[href], [role=tab], [role=button], select, input:not([type=hidden])')) {
    if (!visible(e) || e.closest('nextjs-portal')) continue
    const b = e.getBoundingClientRect()
    if ((b.height < minimo || b.width < minimo) && !(e.tagName === 'A' && getComputedStyle(e).display === 'inline')) r.chicos.push(`${corto(e)} ${Math.round(b.width)}×${Math.round(b.height)}`)
    if (['BUTTON', 'A'].includes(e.tagName) && !nombre(e)) r.sinNombre.push(corto(e))
    if (['INPUT', 'SELECT', 'TEXTAREA'].includes(e.tagName) && !['checkbox', 'radio', 'submit', 'button'].includes(e.type)) {
      const tiene = e.labels?.length || e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || e.closest('label') || e.getAttribute('title')
      if (!tiene) r.sinEtiqueta.push(corto(e) + ` ph=«${(e.placeholder || '').slice(0, 20)}»`)
    }
    if (e.tagName === 'BUTTON' && e.disabled && !(e.title || e.getAttribute('aria-describedby'))) r.deshabilitados.push(corto(e))
    if (e.tagName === 'BUTTON') { const s = getComputedStyle(e); const k = `${e.className.split(/\s+/)[0] || '(sin clase)'}|r${s.borderRadius}|h${Math.round(b.height / 4) * 4}`; r.estilos[k] = (r.estilos[k] || 0) + 1 }
  }
  for (const i of document.querySelectorAll('img')) if (visible(i) && !i.hasAttribute('alt')) r.sinAlt.push(i.src.split('/').pop().slice(0, 30))
  const vistos = new Set()
  for (const e of document.querySelectorAll('p, span, td, th, li, label, h1, h2, h3, h4, a, button, small, strong, div')) {
    if (!visible(e) || e.closest('nextjs-portal') || !e.childNodes.length) continue
    const texto = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(' ').trim()
    if (texto.length < 2) continue
    const s = getComputedStyle(e); const fg = lum(s.color), bg = lum(fondo(e))
    if (fg != null && bg != null) {
      const ratio = (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05); const grande = parseFloat(s.fontSize) >= 18.7 || (parseFloat(s.fontSize) >= 14 && Number(s.fontWeight) >= 700)
      if (ratio < (grande ? 3 : 4.5) && !vistos.has(texto + s.color)) { vistos.add(texto + s.color); r.contraste.push(`${ratio.toFixed(1)} «${texto.slice(0, 30)}» ${s.color} sobre ${fondo(e)}`) }
    }
    if ((e.scrollWidth > e.clientWidth + 2 && ['hidden', 'clip'].includes(s.overflowX) && s.textOverflow !== 'ellipsis')) r.cortados.push(corto(e))
  }
  return r
}

const n = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] })
const informe = {}
for (const usuario of USUARIOS) {
  const ctx = await n.newContext({ viewport: { width: 1440, height: 900 } })
  const p = await ctx.newPage()
  await p.goto(BASE + '/', { waitUntil: 'networkidle' })
  await p.getByLabel('Usuario').fill(usuario); await p.getByLabel('Clave').first().fill(CLAVE); await p.getByRole('button', { name: /Ingresar/ }).click()
  if (await p.getByTestId('input-totp').waitFor({ timeout: 4000 }).then(() => true).catch(() => false)) { await p.getByTestId('input-totp').fill(codigo()); await p.getByTestId('confirmar-totp').click() }
  await p.waitForURL((u) => u.pathname !== '/', { timeout: 15000 }).catch(() => {})
  const rutas = (process.env.RUTAS || '/caja,/salon,/cocina,/carta,/bodega?grupo=stock&pestana=existencias,/gestion?seccion=clientes&pestana=inicio,/gestion?seccion=clientes&pestana=competencia,/efectivo,/cuenta').split(',')
  for (const t of TAMANOS) {
    await p.setViewportSize({ width: t.w, height: t.h })
    for (const ruta of rutas) {
      await p.goto(BASE + ruta, { waitUntil: 'networkidle', timeout: 25000 }).catch(() => {})
      await p.waitForTimeout(600)
      const r = await p.evaluate(medir, t.n !== 'escritorio')
      informe[`${usuario}|${t.n}|${ruta}`] = r
      await p.screenshot({ path: join(SALIDA, `${t.n}_${ruta.replace(/[^a-z0-9]+/gi, '_')}.png`) }).catch(() => {})
    }
  }
  await ctx.close()
}
await n.close()
writeFileSync(join(SALIDA, 'informe.json'), JSON.stringify(informe, null, 2))
for (const [clave, r] of Object.entries(informe)) {
  const resumen = [`desborde ${r.desborde}px`, `chicos ${r.chicos.length}`, `sin nombre ${r.sinNombre.length}`, `sin etiqueta ${r.sinEtiqueta.length}`, `sin alt ${r.sinAlt.length}`, `contraste ${r.contraste.length}`, `cortados ${r.cortados.length}`, `deshab. mudos ${r.deshabilitados.length}`]
  console.log(clave.padEnd(78), resumen.join(' · '))
}
console.log('\nESTILOS DE BOTÓN (clase|radio|alto) más usados:')
const est = {}; for (const r of Object.values(informe)) for (const [k, v] of Object.entries(r.estilos)) est[k] = (est[k] || 0) + v
console.log(Object.entries(est).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, v]) => `  ${String(v).padStart(4)}  ${k}`).join('\n'))
