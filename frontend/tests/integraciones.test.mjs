import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

test('Sistema › Integraciones monta el panel de conectores y outbox sin menú nuevo', () => {
  const page = readFileSync(new URL('../app/gestion/page.js', import.meta.url), 'utf8')
  const panel = readFileSync(new URL('../app/gestion/integraciones.js', import.meta.url), 'utf8')
  assert.match(page, /PanelIntegraciones/)
  assert.match(page, /pestana === 'operabilidad'/)
  assert.match(panel, /data-testid="panel-integraciones"/)
  assert.match(panel, /Cola transaccional \(Outbox\)/)
  assert.match(panel, /Procesar cola ahora/)
  assert.doesNotMatch(panel, /RF-\d+|VT-\d+|SDD-\d+|ADR-\d+/)
  for (const p of ['getnet', 'sii_dte', 'nubox', 'google_oauth', 'eventos_web']) {
    assert.match(panel, new RegExp(p))
  }
})
