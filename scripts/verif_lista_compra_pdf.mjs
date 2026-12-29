#!/usr/bin/env node
/**
 * T-87: genera PDF A4 de la Lista de compra (HTML aislado) y PNG por página.
 * Artefactos:
 *   /opt/cursor/artifacts/lista-compra-pdf.pdf
 *   /opt/cursor/artifacts/lista-compra-pdf-page-1.png
 *   (+ page-2 si aplica)
 */
import { mkdirSync, writeFileSync, readFileSync, copyFileSync, readdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'
import { execFileSync } from 'node:child_process'
import { pathToFileURL } from 'node:url'

const require = createRequire(import.meta.url)
const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const { chromium } = require(join(root, 'frontend/node_modules/playwright'))
const { documentoListaCompraHtml } = await import(pathToFileURL(join(root, 'frontend/lib/competencia.js')).href)

const outDir = '/opt/cursor/artifacts'
mkdirSync(outDir, { recursive: true })

const logoPath = join(root, 'frontend/public/logo-fadwa.png')
const logoB64 = readFileSync(logoPath).toString('base64')
const logoUrl = `data:image/png;base64,${logoB64}`

function item(id, nombre, cant, unidad, rubro, costo = null) {
  return {
    insumo_id: id,
    nombre,
    cantidad_sugerida: cant,
    unidad,
    rubro_compra: rubro,
    costo_reposicion_estimado_clp: costo,
  }
}

const arabe = [
  item(1, 'Tahini', 2, 'g', 'especialidad_arabe', 4500),
  item(2, 'Zatar', 2, 'g', 'especialidad_arabe', 3200),
  item(3, 'Sameh vegetal', 1, 'u', 'especialidad_arabe', 2800),
  item(4, 'Sahlep', 2, 'g', 'especialidad_arabe', 5100),
  item(5, 'Mermelada de rosas', 1, 'u', 'especialidad_arabe', 3900),
  item(6, 'Jabón de olivo', 2, 'u', 'especialidad_arabe', 2400),
  item(7, 'Agua de rosas', 50, 'ml', 'especialidad_arabe', 1800),
  item(8, 'Aceitunas con pimiento 400 g', 2, 'u', 'especialidad_arabe', 4200),
  item(9, 'Makdus', 1, 'u', 'especialidad_arabe', 5500),
  item(10, 'Té Dogus', 1, 'u', 'especialidad_arabe', 2100),
  item(11, 'Hierba Maramie', 1, 'u', 'especialidad_arabe', 1600),
  item(12, 'Arroz Basmati', 1, 'kg', 'especialidad_arabe', 3500),
  item(13, 'Hojas de parra', 1, 'u', 'especialidad_arabe', 4800),
]
const pastel = [
  item(14, 'Alfajor', 12, 'u', 'pasteleria_produccion', 6000),
  item(15, 'Cheesecake', 1, 'u', 'pasteleria_produccion', 12000),
  item(16, 'Ceregli', 8, 'u', 'pasteleria_produccion', 7200),
  item(17, 'Burma', 16, 'u', 'pasteleria_produccion', 9800),
  item(18, 'Greibe', 10, 'u', 'pasteleria_produccion', 5400),
  item(19, 'Mini kuchen', 6, 'u', 'pasteleria_produccion', 4800),
  item(20, 'Panal de membrillo', 4, 'u', 'pasteleria_produccion', 3600),
  item(21, 'Bomba de trufa', 8, 'u', 'pasteleria_produccion', 6400),
]
const superItems = [
  item(22, 'Aceite de oliva', 10, 'ml', 'supermercado', 5900),
  item(23, 'Huevo', 2, 'u', 'supermercado', 4500),
  item(24, 'Leche entera', 2, 'L', 'supermercado', 2400),
  item(25, 'Azúcar', 1, 'kg', 'supermercado', 1200),
  item(26, 'Harina', 2, 'kg', 'supermercado', 1800),
  item(27, 'Café molido', 500, 'g', 'supermercado', 6200),
]
const vega = [
  item(28, 'Palta', 500, 'g', 'frescos_vega', 3500),
  item(29, 'Limón', 1, 'kg', 'frescos_vega', 1800),
  item(30, 'Tomate', 1, 'kg', 'frescos_vega', 1600),
  item(31, 'Menta fresca', 100, 'g', 'frescos_vega', 900),
]

const items = [...arabe, ...pastel, ...superItems, ...vega]
const total = items.reduce((a, it) => a + (it.costo_reposicion_estimado_clp || 0), 0)

const panel = {
  items,
  costo_total_estimado_clp: total,
  costo_parcial: true,
  ruta_compra: {
    total_paradas: 4,
    paradas: [
      {
        parada_id: 'arabe',
        nombre: 'Proveedor Especialidad Árabe',
        rubro: 'especialidad_arabe',
        etiqueta_rubro: 'Especialidad árabe',
        es_proveedor_registrado: false,
        items: arabe,
      },
      {
        parada_id: 'pastel',
        nombre: 'Pastelería y producción propia',
        rubro: 'pasteleria_produccion',
        etiqueta_rubro: 'Pastelería y producción propia',
        es_proveedor_registrado: false,
        items: pastel,
      },
      {
        parada_id: 'super',
        nombre: 'Cugat',
        rubro: 'supermercado',
        etiqueta_rubro: 'Supermercado',
        es_tienda_verificada: true,
        items: superItems,
      },
      {
        parada_id: 'vega',
        nombre: 'Mercado Municipal de Chillán',
        rubro: 'frescos_vega',
        etiqueta_rubro: 'Frescos / Vega',
        es_tienda_verificada: true,
        items: vega,
      },
    ],
  },
}

const html = documentoListaCompraHtml(panel, {
  local: 'Chillán',
  fecha: '28-12-2026',
  logoUrl,
})

// Sanity: no leaked gestion chrome / sin-proveedor spam
for (const bad of [
  'Sin proveedor registrado',
  'Inteligencia comercial: las recomendaciones',
  'Resumen de competencia',
  'Dónde estamos y qué hacer esta semana',
]) {
  if (html.includes(bad)) {
    console.error('HTML filtró texto prohibido:', bad)
    process.exit(1)
  }
}

const htmlPath = join(outDir, 'lista-compra-pdf.html')
writeFileSync(htmlPath, html)

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome',
  args: ['--no-sandbox', '--disable-dev-shm-usage'],
})
const page = await browser.newPage()
await page.setContent(html, { waitUntil: 'networkidle' })
const pdfPath = join(outDir, 'lista-compra-pdf.pdf')
await page.pdf({
  path: pdfPath,
  format: 'A4',
  printBackground: true,
  margin: { top: '0', right: '0', bottom: '0', left: '0' },
})
await browser.close()

execFileSync('pdftoppm', ['-png', '-r', '150', pdfPath, join(outDir, 'lista-compra-pdf-page')], { stdio: 'inherit' })

const pages = readdirSync(outDir)
  .filter((f) => /^lista-compra-pdf-page-\d+\.png$/.test(f))
  .sort()
console.log(JSON.stringify({
  pdf: pdfPath,
  html: htmlPath,
  pages: pages.map((f) => join(outDir, f)),
  items: items.length,
  bytes: readFileSync(pdfPath).length,
}, null, 2))
