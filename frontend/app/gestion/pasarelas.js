'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api.js'

const BASE = '/cafeteria/pasarelas'

const CAMPOS = {
  getnet: [
    ['comercio_id', 'ID de comercio'],
    ['api_key', 'API key'],
    ['api_secret', 'API secret'],
  ],
  webpay: [
    ['commerce_code', 'Código de comercio'],
    ['api_key', 'API key'],
    ['api_secret', 'API secret'],
  ],
  mercadopago: [
    ['public_key', 'Public key'],
    ['access_token', 'Access token'],
  ],
  khipu: [
    ['receiver_id', 'ID receptor'],
    ['secret', 'Secreto'],
  ],
  flow: [
    ['api_key', 'API key'],
    ['api_secret', 'API secret'],
  ],
}

function copiar(texto) {
  if (typeof navigator !== 'undefined' && navigator.clipboard) {
    return navigator.clipboard.writeText(texto)
  }
  return Promise.reject(new Error('sin portapapeles'))
}

/** Panel real de pasarelas de pago (#222). Credenciales siempre enmascaradas al leer. */
export function PanelPasarelas({ puedeOperar, ejecutar }) {
  const [datos, setDatos] = useState(null)
  const [editando, setEditando] = useState(null)
  const [creds, setCreds] = useState({})
  const [prueba, setPrueba] = useState(null)
  const [copiado, setCopiado] = useState('')

  const cargar = useCallback(async () => {
    const r = await api(BASE).catch(() => null)
    if (r && r.estado === 200) setDatos(r.datos)
  }, [])

  useEffect(() => { cargar() }, [cargar])

  async function guardarPolitica(valor) {
    const ok = await ejecutar(
      `pasarelas-politica:${Date.now()}`,
      `${BASE}/politica`,
      { pago_online_obligatorio: valor },
      () => (valor
        ? 'Pago online obligatorio activo: el QR de retiro solo sale tras confirmar el pago.'
        : 'Pago online obligatorio desactivado.'),
    )
    if (ok) cargar()
  }

  async function guardar(proveedor, extras = {}) {
    const cuerpo = { ...extras }
    const limpios = Object.fromEntries(
      Object.entries(creds).filter(([, v]) => String(v || '').trim()),
    )
    if (Object.keys(limpios).length) cuerpo.credenciales = limpios
    const ok = await ejecutar(
      `pasarelas:${proveedor}:${Date.now()}`,
      `${BASE}/${proveedor}`,
      cuerpo,
      () => `Pasarela ${proveedor} actualizada.`,
    )
    if (ok) {
      setEditando(null)
      setCreds({})
      cargar()
    }
  }

  async function probar(proveedor) {
    setPrueba(null)
    const r = await api(`${BASE}/${proveedor}/probar`, { metodo: 'POST', cuerpo: {} }).catch(() => null)
    if (r && r.estado === 200) setPrueba(r.datos)
    else setPrueba({ ok: false, detalle: 'No se pudo probar la configuración.', proveedor })
  }

  if (!datos) return <p className="chico">Cargando pasarelas…</p>

  return (
    <section className="panel bloque" data-testid="panel-pasarelas">
      <h2>Pasarelas de pago</h2>
      <p className="chico">
        Configura Getnet, Webpay Plus, Mercado Pago y transferencia verificada (Khipu).
        Las llaves se guardan cifradas; aquí solo ves si están configuradas y los últimos cuatro caracteres.
      </p>

      <div className="fila" style={{ alignItems: 'center', gap: '1rem', marginBottom: '1rem' }}>
        <label className="chico" style={{ display: 'flex', alignItems: 'center', gap: '.5rem' }}>
          <input
            type="checkbox"
            checked={!!datos.pago_online_obligatorio}
            disabled={!puedeOperar}
            onChange={(e) => guardarPolitica(e.target.checked)}
            data-testid="pago-online-obligatorio"
          />
          Pago online obligatorio para pedidos web
        </label>
      </div>

      <ul className="lista-pasarelas" style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: '1rem' }}>
        {(datos.pasarelas || []).map((p) => (
          <li key={p.proveedor} className="panel" style={{ padding: '1rem', background: 'var(--paper)', border: '1px solid var(--line)' }}
            data-testid={`pasarela-${p.proveedor}`}>
            <div className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: '.5rem' }}>
              <div>
                <strong>{p.nombre}</strong>
                {' '}
                <span className="insignia" data-testid={`entorno-${p.proveedor}`}>
                  {p.entorno === 'produccion' ? 'Producción' : 'Pruebas (sandbox)'}
                </span>
                {p.activa ? <span className="insignia" style={{ marginLeft: '.35rem' }}>Activa</span> : null}
              </div>
              {puedeOperar && (
                <div className="fila" style={{ gap: '.35rem' }}>
                  <button type="button" className={p.activa ? '' : 'primario'}
                    onClick={() => guardar(p.proveedor, { activa: !p.activa })}>
                    {p.activa ? 'Desactivar' : 'Activar'}
                  </button>
                  <button type="button" onClick={() => {
                    setEditando(editando === p.proveedor ? null : p.proveedor)
                    setCreds({})
                    setPrueba(null)
                  }}>
                    {editando === p.proveedor ? 'Cerrar' : 'Credenciales'}
                  </button>
                  <button type="button" onClick={() => probar(p.proveedor)}>Probar conexión</button>
                </div>
              )}
            </div>

            <p className="chico" style={{ marginTop: '.6rem' }}>
              Credenciales: {p.tiene_credenciales
                ? <>configuradas ({p.api_key_enmascarada || '••••'} / {p.secret_enmascarado || '••••'})</>
                : 'sin configurar'}
            </p>

            <div className="fila" style={{ alignItems: 'center', gap: '.5rem', marginTop: '.4rem', flexWrap: 'wrap' }}>
              <span className="chico">Webhook (solo lectura):</span>
              <code className="chico" data-testid={`webhook-${p.proveedor}`}>{p.webhook_url}</code>
              <button type="button" className="chico" onClick={() => {
                copiar(p.webhook_url).then(() => {
                  setCopiado(p.proveedor)
                  setTimeout(() => setCopiado(''), 2000)
                }).catch(() => {})
              }}>
                {copiado === p.proveedor ? 'Copiado' : 'Copiar'}
              </button>
            </div>

            {editando === p.proveedor && puedeOperar && (
              <form className="bloque" style={{ marginTop: '.8rem' }} onSubmit={(e) => {
                e.preventDefault()
                const entorno = e.target.entorno.value
                const prioridad = Number(e.target.prioridad.value)
                guardar(p.proveedor, { entorno, prioridad })
              }}>
                <div className="fila" style={{ gap: '.8rem', flexWrap: 'wrap' }}>
                  <label className="chico">Entorno
                    <select name="entorno" defaultValue={p.entorno} aria-label={`Entorno ${p.nombre}`}>
                      <option value="sandbox">Pruebas (sandbox)</option>
                      <option value="produccion">Producción</option>
                    </select>
                  </label>
                  <label className="chico">Prioridad
                    <input name="prioridad" type="number" min={1} max={999} defaultValue={p.prioridad} style={{ width: '5rem' }} />
                  </label>
                </div>
                <p className="chico" style={{ marginTop: '.6rem' }}>
                  Deja en blanco un campo para no cambiarlo. Nunca se muestran los valores completos guardados.
                </p>
                <div style={{ display: 'grid', gap: '.5rem', marginTop: '.4rem' }}>
                  {(CAMPOS[p.proveedor] || []).map(([id, label]) => (
                    <label key={id} className="chico">{label}
                      <input
                        type="password"
                        autoComplete="off"
                        placeholder={id.includes('secret') || id.includes('token') || id === 'secret'
                          ? (p.secret_enmascarado || '••••')
                          : (p.api_key_enmascarada || '••••')}
                        value={creds[id] || ''}
                        onChange={(e) => setCreds((prev) => ({ ...prev, [id]: e.target.value }))}
                        data-testid={`cred-${p.proveedor}-${id}`}
                      />
                    </label>
                  ))}
                </div>
                <button type="submit" className="primario" style={{ marginTop: '.8rem' }}>Guardar</button>
              </form>
            )}
          </li>
        ))}
      </ul>

      {prueba && (
        <div className={`aviso ${prueba.ok ? 'ok' : 'error'}`} role="status" data-testid="resultado-prueba-pasarela">
          {prueba.proveedor}: {prueba.ok ? 'Conexión/configuración OK' : 'Revisar'}. {prueba.detalle}
        </div>
      )}
    </section>
  )
}
