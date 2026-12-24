import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const css = readFileSync(join(root, 'app/globals.css'), 'utf8')

/** Extrae el bloque CSS de un selector exacto (no un sufijo de otro selector). */
function bloqueRegla(selector) {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  // Evita coincidir p. ej. `.acordeon-cat .grilla-carta` al buscar `.grilla-carta`.
  const re = new RegExp(`(?:^|[}\\n])\\s*${esc}\\s*\\{([^}]*)\\}`, 'm')
  const m = css.match(re)
  assert.ok(m, `no se encontró la regla ${selector}`)
  return m[1]
}

test('grilla-carta: filas max-content + align-content start (no colapsan con muchos productos)', () => {
  const cuerpo = bloqueRegla('.grilla-carta')
  assert.match(cuerpo, /grid-auto-rows:\s*max-content/)
  assert.match(cuerpo, /align-content:\s*start/)
  assert.match(cuerpo, /overflow:\s*auto/)
  assert.match(cuerpo, /max-height:/)
})

test('producto-carta: min-height real para no colapsar a 0px con overflow:hidden', () => {
  const cuerpo = bloqueRegla('.producto-carta')
  assert.match(cuerpo, /min-height:\s*4\.5rem/)
  assert.match(cuerpo, /overflow:\s*hidden/)
})

test('otros grids con max-height + overflow también fijan filas max-content', () => {
  for (const sel of [
    '.ticket-lineas',
    '.destino-insumos-lista',
    '.lista-casillas',
    '.salon-club-lista',
  ]) {
    const cuerpo = bloqueRegla(sel)
    assert.match(cuerpo, /grid-auto-rows:\s*max-content/, `${sel} sin grid-auto-rows`)
    assert.match(cuerpo, /align-content:\s*start/, `${sel} sin align-content`)
  }
})
