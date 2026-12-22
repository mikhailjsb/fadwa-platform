/**
 * Blindaje: en frontend/app y frontend/lib no deben aparecer códigos internos
 * (RF-/VT-/SDD-/ADR-/DA-/CA-) en texto de interfaz; solo en comentarios.
 */
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const AQUI = fileURLToPath(new URL('.', import.meta.url))
const FRONT = join(AQUI, '..')
const RAICES = [join(FRONT, 'app'), join(FRONT, 'lib')]
const EXTENSIONES = new Set(['.js', '.jsx', '.ts', '.tsx'])
const CODIGO = /\b(RF|VT|SDD|ADR|DA|CA)-\d+\b/g

function listar(dir, out = []) {
  for (const nombre of readdirSync(dir)) {
    const ruta = join(dir, nombre)
    const st = statSync(ruta)
    if (st.isDirectory()) listar(ruta, out)
    else if (EXTENSIONES.has(ruta.slice(ruta.lastIndexOf('.')))) out.push(ruta)
  }
  return out
}

/** Quita comentarios de línea y de bloque respetando literales de cadena y plantillas. */
function sinComentarios(fuente) {
  let out = ''
  let i = 0
  let estado = 'codigo'
  while (i < fuente.length) {
    const c = fuente[i]
    const n = fuente[i + 1]
    if (estado === 'codigo') {
      if (c === "'") { estado = 'simple'; out += c; i += 1 }
      else if (c === '"') { estado = 'doble'; out += c; i += 1 }
      else if (c === '`') { estado = 'plantilla'; out += c; i += 1 }
      else if (c === '/' && n === '/') { estado = 'linea'; i += 2 }
      else if (c === '/' && n === '*') { estado = 'bloque'; i += 2 }
      else { out += c; i += 1 }
    } else if (estado === 'simple') {
      out += c
      if (c === '\\' && i + 1 < fuente.length) { out += fuente[i + 1]; i += 2 }
      else if (c === "'") { estado = 'codigo'; i += 1 }
      else i += 1
    } else if (estado === 'doble') {
      out += c
      if (c === '\\' && i + 1 < fuente.length) { out += fuente[i + 1]; i += 2 }
      else if (c === '"') { estado = 'codigo'; i += 1 }
      else i += 1
    } else if (estado === 'plantilla') {
      out += c
      if (c === '\\' && i + 1 < fuente.length) { out += fuente[i + 1]; i += 2 }
      else if (c === '`') { estado = 'codigo'; i += 1 }
      else i += 1
    } else if (estado === 'linea') {
      if (c === '\n') { out += c; estado = 'codigo' }
      i += 1
    } else if (estado === 'bloque') {
      if (c === '*' && n === '/') { estado = 'codigo'; i += 2 }
      else {
        if (c === '\n') out += c
        i += 1
      }
    }
  }
  return out
}

function fugas() {
  const halladas = []
  for (const raiz of RAICES) {
    for (const archivo of listar(raiz)) {
      const texto = sinComentarios(readFileSync(archivo, 'utf8'))
      const lineas = texto.split('\n')
      for (let n = 0; n < lineas.length; n += 1) {
        const m = lineas[n].match(CODIGO)
        if (m) {
          halladas.push(`${relative(FRONT, archivo)}:${n + 1}: ${[...new Set(m)].join(', ')}`)
        }
      }
    }
  }
  return halladas
}

test('la interfaz y lib no exponen códigos internos RF/VT/SDD/ADR/DA/CA', () => {
  const lista = fugas()
  assert.equal(
    lista.length,
    0,
    `Códigos internos en texto visible (no comentarios):\n${lista.join('\n')}`,
  )
})
