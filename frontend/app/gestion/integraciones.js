'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { fechaChile } from '../../lib/formato.js'
import { Paginacion } from './paginacion.js'

const BASE = '/integraciones'

const CAMPOS = {
  getnet: [
    ['comercio_id', 'ID de comercio'],
    ['api_key', 'API key'],
    ['api_secret', 'API secret'],
    ['webhook_secret', 'Secreto webhook'],
  ],
  sii_dte: [
    ['api_key', 'Certificado / API key'],
    ['api_secret', 'Clave secreta'],
  ],
  nubox: [
    ['client_id', 'Client ID'],
    ['client_secret', 'Client secret'],
    ['api_key', 'API key'],
  ],
  google_oauth: [
    ['client_id', 'Client ID'],
    ['client_secret', 'Client secret'],
  ],
  eventos_web: [
    ['api_key', 'API key (opcional)'],
  ],
}

function badgeCircuito(estado) {
  if (estado === 'abierto') return 'alerta'
  if (estado === 'semi_abierto') return 'aviso'
  return ''
}

/** Panel de conectores externos + cola outbox dentro de Sistema › Integraciones. */
export function PanelIntegraciones({ puedeOperar, ejecutar }) {
  const [estado, setEstado] = useState(null)
  const [outbox, setOutbox] = useState(null)
  const [filtroEstado, setFiltroEstado] = useState('')
  const [pagina, setPagina] = useState(1)
  const [editando, setEditando] = useState(null)
  const [form, setForm] = useState({ modo: 'simulado', endpoint_url: '', activo: false, credenciales: {} })
  const [prueba, setPrueba] = useState(null)
  const [avisoLocal, setAvisoLocal] = useState('')

  const cargarEstado = useCallback(async () => {
    const r = await api(`${BASE}/estado`).catch(() => null)
    if (r && r.estado === 200) setEstado(r.datos)
  }, [])

  const cargarOutbox = useCallback(async () => {
    const q = new URLSearchParams({ pagina: String(pagina), por_pagina: '15' })
    if (filtroEstado) q.set('estado', filtroEstado)
    const r = await api(`${BASE}/outbox?${q}`).catch(() => null)
    if (r && r.estado === 200) setOutbox(r.datos)
  }, [pagina, filtroEstado])

  useEffect(() => { cargarEstado() }, [cargarEstado])
  useEffect(() => { cargarOutbox() }, [cargarOutbox])

  function abrirConfig(c) {
    setEditando(c.proveedor)
    setForm({
      modo: c.modo || 'simulado',
      endpoint_url: c.endpoint_url || '',
      activo: !!c.activo,
      credenciales: {},
    })
    setPrueba(null)
    setAvisoLocal('')
  }

  async function guardar() {
    const cuerpo = {
      modo: form.modo,
      endpoint_url: form.endpoint_url || null,
      activo: form.activo,
    }
    const limpios = Object.fromEntries(
      Object.entries(form.credenciales || {}).filter(([, v]) => String(v || '').trim()),
    )
    if (Object.keys(limpios).length) cuerpo.credenciales = limpios
    const r = await api(`${BASE}/config/${editando}`, { metodo: 'PUT', cuerpo }).catch(() => null)
    if (r && r.estado === 200) {
      setEditando(null)
      setAvisoLocal('Configuración guardada (credenciales cifradas).')
      cargarEstado()
    } else {
      setAvisoLocal((r && r.datos && (r.datos.detail || r.datos.detalle)) || 'No se pudo guardar.')
    }
  }

  async function probar(proveedor) {
    setPrueba(null)
    const r = await api(`${BASE}/probar/${proveedor}`, { metodo: 'POST', cuerpo: {} }).catch(() => null)
    if (r && r.estado === 200) {
      setPrueba(r.datos)
      cargarEstado()
    } else {
      setPrueba({ ok: false, detalle: 'No se pudo probar la conexión.', proveedor })
    }
  }

  async function procesarCola() {
    const ok = await ejecutar(
      `int-outbox:${Date.now()}`,
      `${BASE}/outbox/procesar`,
      { limite: 20 },
      (d) => `Cola: ${d.completados || 0} ok, ${d.reintentos || 0} reintento(s), ${d.fallidos || 0} fallo(s).`,
    )
    if (ok) { cargarOutbox(); cargarEstado() }
  }

  async function reintentar(id) {
    const ok = await ejecutar(
      `int-retry:${id}:${Date.now()}`,
      `${BASE}/outbox/${id}/reintentar`,
      {},
      () => `Ítem #${id} vuelto a pendiente.`,
    )
    if (ok) cargarOutbox()
  }

  if (!estado) return <p className="chico">Cargando integraciones…</p>

  const conectores = estado.conectores || []
  const resumen = outbox?.resumen || { pendientes: 0, completados: 0, fallidos: 0 }
  const infoPag = outbox ? {
    total: outbox.total,
    pagina: outbox.pagina,
    paginas: outbox.paginas,
    desde: outbox.total ? (outbox.pagina - 1) * outbox.por_pagina + 1 : 0,
    hasta: Math.min(outbox.pagina * outbox.por_pagina, outbox.total),
  } : null

  return (
    <section className="panel bloque" data-testid="panel-integraciones">
      <h2>Integraciones externas</h2>
      <p className="chico">
        Getnet, SII/DTE, Nubox, Google OAuth y eventos web. Credenciales cifradas en reposo;
        la cola transaccional evita perder cobros o boletas si el proveedor cae.
      </p>
      {avisoLocal && <p className="chico aviso">{avisoLocal}</p>}

      <div className="fila" style={{ flexWrap: 'wrap', gap: '0.75rem' }}>
        {conectores.map((c) => (
          <article key={c.proveedor} className="bloque" style={{ minWidth: '240px', flex: '1 1 240px', margin: 0 }} data-testid={`int-card-${c.proveedor}`}>
            <h3 style={{ marginBottom: '0.25rem' }}>{c.nombre}</h3>
            <p className="chico" style={{ margin: '0.15rem 0' }}>
              Modo: <strong>{c.modo}</strong>
              {c.activo ? ' · activo' : ' · inactivo'}
            </p>
            <p className={`chico ${badgeCircuito(c.circuito_estado)}`} style={{ margin: '0.15rem 0' }}>
              Circuito: {c.circuito_estado}
            </p>
            <p className="chico" style={{ margin: '0.15rem 0' }}>
              Credenciales: {c.tiene_credenciales ? (c.credenciales_mascara || '••••') : 'sin configurar'}
            </p>
            <p className="chico" style={{ margin: '0.15rem 0' }}>
              Último check: {c.ultimo_check_en ? fechaChile(c.ultimo_check_en) : '—'}
              {c.ultimo_check_ok === true ? ' · ok' : c.ultimo_check_ok === false ? ' · fallo' : ''}
            </p>
            <div className="fila" style={{ gap: '0.4rem', marginTop: '0.5rem' }}>
              {puedeOperar && (
                <>
                  <button type="button" className="primario" onClick={() => probar(c.proveedor)}>Probar conexión</button>
                  <button type="button" onClick={() => abrirConfig(c)}>Configurar</button>
                </>
              )}
            </div>
          </article>
        ))}
      </div>

      {prueba && (
        <p className={`chico ${prueba.ok ? '' : 'alerta'}`} role="status">
          Prueba {prueba.proveedor}: {prueba.ok ? 'OK' : 'falló'} — {prueba.detalle}
        </p>
      )}

      {editando && (
        <div className="bloque" data-testid="int-config-drawer" style={{ marginTop: '1rem' }}>
          <h3>Configurar {NOMBRE(editando)}</h3>
          <p className="chico">Los secretos son solo escritura: al guardar se cifran; nunca se vuelven a mostrar.</p>
          <div className="fila" style={{ flexWrap: 'wrap', gap: '0.75rem' }}>
            <label>Modo
              <select value={form.modo} onChange={(e) => setForm({ ...form, modo: e.target.value })}>
                <option value="simulado">Simulado</option>
                <option value="sandbox">Sandbox</option>
                <option value="produccion">Producción</option>
              </select>
            </label>
            <label>Endpoint HTTPS
              <input
                type="url"
                value={form.endpoint_url}
                onChange={(e) => setForm({ ...form, endpoint_url: e.target.value })}
                placeholder="https://…"
                style={{ minWidth: '280px' }}
              />
            </label>
            <label className="fila">
              <input type="checkbox" checked={form.activo} onChange={(e) => setForm({ ...form, activo: e.target.checked })} />
              Activo
            </label>
          </div>
          <div className="fila" style={{ flexWrap: 'wrap', gap: '0.75rem', marginTop: '0.5rem' }}>
            {(CAMPOS[editando] || []).map(([k, label]) => (
              <label key={k}>{label}
                <input
                  type="password"
                  autoComplete="new-password"
                  value={form.credenciales[k] || ''}
                  onChange={(e) => setForm({
                    ...form,
                    credenciales: { ...form.credenciales, [k]: e.target.value },
                  })}
                  placeholder="•••• (solo escritura)"
                />
              </label>
            ))}
          </div>
          <div className="fila" style={{ gap: '0.5rem', marginTop: '0.75rem' }}>
            <button type="button" className="primario" onClick={guardar}>Guardar</button>
            <button type="button" onClick={() => setEditando(null)}>Cancelar</button>
          </div>
        </div>
      )}

      <h3 style={{ marginTop: '1.25rem' }}>Cola transaccional (Outbox)</h3>
      <div className="fila" style={{ gap: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <span className="chico">Pendientes: <strong>{resumen.pendientes}</strong></span>
        <span className="chico">Completados: <strong>{resumen.completados}</strong></span>
        <span className="chico">Fallidos: <strong>{resumen.fallidos}</strong></span>
        <label className="chico">Filtrar
          <select value={filtroEstado} onChange={(e) => { setFiltroEstado(e.target.value); setPagina(1) }}>
            <option value="">Todos</option>
            <option value="pendiente">Pendientes</option>
            <option value="completado">Completados</option>
            <option value="fallo_permanente">Fallidos</option>
            <option value="en_proceso">En proceso</option>
          </select>
        </label>
        {puedeOperar && (
          <button type="button" className="primario" onClick={procesarCola}>Procesar cola ahora</button>
        )}
        <button type="button" onClick={cargarOutbox}>Actualizar</button>
      </div>

      {!outbox || outbox.items.length === 0 ? (
        <p className="chico">Sin ítems en la cola con el filtro actual.</p>
      ) : (
        <>
          <div className="tabla-scroll">
            <table className="tabla" data-testid="int-outbox-tabla">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Proveedor / evento</th>
                  <th>Estado</th>
                  <th>Intentos</th>
                  <th>Creado</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {outbox.items.map((it) => (
                  <tr key={it.id}>
                    <td>#{it.id}</td>
                    <td className="chico">{it.proveedor}<br /><strong>{it.tipo_evento}</strong></td>
                    <td className={it.estado === 'fallo_permanente' ? 'alerta' : ''}>{it.estado}</td>
                    <td>{it.intentos}/{it.max_intentos}</td>
                    <td className="chico">{it.creado_en ? fechaChile(it.creado_en) : '—'}</td>
                    <td>
                      {puedeOperar && it.estado === 'fallo_permanente' && (
                        <button type="button" onClick={() => reintentar(it.id)}>Reintentar</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Paginacion info={infoPag} onCambiar={setPagina} testId="int-outbox-pag" />
        </>
      )}
    </section>
  )
}

function NOMBRE(proveedor) {
  return ({
    getnet: 'Getnet POS',
    sii_dte: 'SII / DTE Boleta',
    nubox: 'Nubox',
    google_oauth: 'Google OAuth',
    eventos_web: 'API Eventos Web',
  })[proveedor] || proveedor
}
