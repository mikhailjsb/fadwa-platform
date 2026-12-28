import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const css = readFileSync(join(root, 'app/globals.css'), 'utf8')
const caja = readFileSync(join(root, 'app/caja/page.js'), 'utf8')

test('impresión: @page con nombre ticket/a4; default sin size 80mm', () => {
  assert.match(css, /@page\s+\{\s*margin:\s*10mm\s*;\s*\}/)
  assert.match(css, /@page\s+ticket\s*\{\s*size:\s*80mm\s+auto;\s*margin:\s*0\s*;\s*\}/)
  assert.match(css, /@page\s+a4\s*\{\s*size:\s*A4;\s*margin:\s*10mm\s*;\s*\}/)
  assert.match(css, /@page\s+doc-a4\s*\{\s*size:\s*A4/)
  assert.match(css, /@page\s+ticket-80\s*\{\s*size:\s*80mm\s+auto/)
  assert.match(css, /@page\s+qr-mesa\s*\{\s*size:\s*A4\s+landscape/)
  assert.match(css, /body\.imprime-comprobante\s+\.comprobante\s*\{[^}]*page:\s*ticket/s)
  assert.match(css, /body\.imprime-corte-ticket\s+\.corte-imprimible\s*\{[^}]*page:\s*ticket/s)
  assert.match(css, /body\.imprime-corte-a4\s+\.corte-imprimible\s*\{[^}]*page:\s*a4/s)
  assert.match(css, /body\.imprime-doc-a4[\s\S]*page:\s*doc-a4/)
  assert.match(css, /body\.imprime-qr-mesa\s+\.zona-impresion-qr[\s\S]*page:\s*qr-mesa/)
  assert.match(css, /body\.imprime-qr-mesa\s*>\s*\*:not\(\.zona-impresion-qr\)/)
  assert.doesNotMatch(css, /body\.imprime-qr-mesa\s+\*\s*\{\s*visibility:\s*hidden/)
  // No debe quedar un @page global forzando 80 mm.
  assert.doesNotMatch(css, /@page\s*\{\s*size:\s*80mm/)
})

test('F2 usa cambiarPestana(mostrador), no setPestana directo', () => {
  assert.match(caja, /cambiarPestanaRef\.current\('mostrador'\)/)
  assert.doesNotMatch(caja, /key\s*===\s*['"]F2['"][\s\S]{0,120}setPestana\(['"]mostrador['"]\)/)
})
