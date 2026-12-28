'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { fechaHoraChile } from '../../lib/formato.js'

const BASE = '/seguridad'

const TIPOS = [
  ['', 'Todos los tipos'],
  ['pin_invalido', 'PIN inválido'],
  ['pin_bloqueado_ip', 'PIN bloqueado (IP)'],
  ['mesa_bloqueada', 'Mesa bloqueada'],
  ['circuit_breaker_mesa', 'Circuit breaker mesa'],
  ['limite_tasa', 'Límite de tasa'],
  ['ip_bloqueada', 'IP bloqueada'],
  ['autoban_ip', 'Auto-bloqueo IP'],
  ['origen_invalido', 'Origen inválido'],
  ['mesa_inactiva', 'Mesa inactiva'],
  ['monto_excedido', 'Monto excedido'],
  ['qr_invalido', 'QR inválido'],
  ['geo_bloqueado', 'Geo bloqueado'],
  ['geo_fuera_zona', 'Fuera de zona'],
  ['saturacion_sucursal', 'Saturación sucursal'],
  ['alerta_umbral', 'Alerta de umbral'],
]

const SEVERIDADES = [
  ['', 'Todas'],
  ['baja', 'Baja'],
  ['media', 'Media'],
  ['alta', 'Alta'],
  ['critica', 'Crítica'],
]

function chipGeo(pais, region, ciudad) {
  const partes = [pais, region, ciudad].filter(Boolean)
  return partes.length ? partes.join(' · ') : '—'
}

function etiquetaTipo(tipo) {
  const mapa = Object.fromEntries(TIPOS.filter(([id]) => id))
  return mapa[tipo] || tipo
}

function claseSev(sev) {
  if (sev === 'critica') return 'seg-badge seg-critica'
  if (sev === 'alta') return 'seg-badge seg-alta'
  if (sev === 'baja') return 'seg-badge seg-baja'
  return 'seg-badge seg-media'
}

export function PanelSeguridad({ puedeGestionar, ejecutar }) {
  const [datos, setDatos] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [tipo, setTipo] = useState('')
  const [severidad, setSeveridad] = useState('')
  const [buscar, setBuscar] = useState('')
  const [pagina, setPagina] = useState(1)
  const [ipNueva, setIpNueva] = useState('')
  const [motivoNuevo, setMotivoNuevo] = useState('bloqueo manual')
  const [minutosNuevo, setMinutosNuevo] = useState('')
  const [rail, setRail] = useState('top')

  const cargar = useCallback(async () => {
    setCargando(true)
    setError('')
    const q = new URLSearchParams({
      horas: '24',
      pagina: String(pagina),
      por_pagina: '20',
      ...(tipo ? { tipo } : {}),
      ...(severidad ? { severidad } : {}),
      ...(buscar.trim() ? { buscar: buscar.trim() } : {}),
    })
    try {
      const r = await api(`${BASE}/observabilidad?${q}`)
      if (r.estado === 200) setDatos(r.datos)
      else setError(r.datos?.detail || 'No se pudo cargar la observabilidad')
    } catch {
      setError('Sin conexión con el sistema')
    } finally {
      setCargando(false)
    }
  }, [pagina, tipo, severidad, buscar])

  useEffect(() => { cargar() }, [cargar])

  async function bloquearIp(ip, motivo = 'bloqueo desde el panel') {
    if (!puedeGestionar || !ip) return
    const ok = await ejecutar(
      `seg-block:${ip}:${Date.now()}`,
      `${BASE}/ips-bloqueadas`,
      { ip, motivo, minutos: minutosNuevo ? Number(minutosNuevo) : null },
      () => `IP ${ip} bloqueada`,
    )
    if (ok) {
      setIpNueva('')
      cargar()
    }
  }

  async function desbloquearIp(ip) {
    if (!puedeGestionar || !ip) return
    try {
      const r = await api(`${BASE}/ips-bloqueadas/${encodeURIComponent(ip)}`, { metodo: 'DELETE' })
      if (r.estado === 200) cargar()
    } catch {
      /* silencioso: el aviso global cubre caídas */
    }
  }

  const resumen = datos?.resumen || {}
  const alertas = resumen.alertas_activas || []
  const eventos = datos?.eventos || { items: [], total: 0, pagina: 1, paginas: 1 }
  const capas = datos?.capas || {}
  const autonomas = resumen.acciones_autonomas_24h ?? 0
  const paisesTxt = Array.isArray(capas.paises_permitidos) && capas.paises_permitidos.length
    ? capas.paises_permitidos.join(', ')
    : (capas.geo_enforcement_activo === false ? 'sin restricción' : 'CL')

  return (
    <section className="panel bloque seg-panel" data-testid="panel-seguridad">
      <header className="seg-cabecera">
        <div>
          <h2>Seguridad del canal público</h2>
          <p className="chico">
            Intentos abusivos, orígenes geográficos y capas de protección del menú QR y pedidos web.
          </p>
        </div>
        <div className="seg-cabecera-acciones">
          <span className="seg-badge seg-autonoma" data-testid="seg-defensa-autonoma" title="La plataforma neutraliza amenazas sin intervención manual">
            Defensa autónoma activa
            {autonomas > 0
              ? ` · ${autonomas} bloqueo${autonomas === 1 ? '' : 's'} automático${autonomas === 1 ? '' : 's'} hoy`
              : ''}
          </span>
          <button type="button" onClick={cargar} disabled={cargando}>
            {cargando ? 'Actualizando…' : 'Actualizar'}
          </button>
        </div>
      </header>

      {error && <div className="aviso error" role="alert">{error}</div>}

      {alertas.length === 0 ? (
        <div className="aviso ok seg-banner" role="status" data-testid="seg-banner-ok">
          Sin anomalías críticas en la última hora
        </div>
      ) : (
        <div className="aviso error seg-banner" role="alert" data-testid="seg-banner-alerta">
          {alertas.length} alerta{alertas.length === 1 ? '' : 's'} alta/crítica en la última hora
          {alertas[0]?.tipo ? ` · última: ${etiquetaTipo(alertas[0].tipo)} (${alertas[0].ip})` : ''}
        </div>
      )}

      <div className="ci-kpis seg-kpis" data-testid="seg-kpis">
        <div className="ci-kpi">
          <div className="ci-lab">Intentos bloqueados (24h)</div>
          <div className="ci-val">{resumen.bloqueados_24h ?? '—'}</div>
        </div>
        <div className="ci-kpi">
          <div className="ci-lab">Fallos de PIN (24h)</div>
          <div className="ci-val">{resumen.fallos_pin_24h ?? '—'}</div>
        </div>
        <div className="ci-kpi">
          <div className="ci-lab">IPs en bloqueo activo</div>
          <div className="ci-val">{resumen.ips_bloqueadas_activas ?? '—'}</div>
        </div>
        <div className="ci-kpi">
          <div className="ci-lab">Tráfico fuera de Ñuble/CL</div>
          <div className="ci-val">{resumen.fuera_zona_24h ?? '—'}</div>
        </div>
      </div>

      <div className="seg-workspace">
        <div className="seg-main">
          <div className="fila seg-filtros">
            <label>Tipo
              <select value={tipo} onChange={(e) => { setTipo(e.target.value); setPagina(1) }}>
                {TIPOS.map(([id, nom]) => <option key={id || 'all'} value={id}>{nom}</option>)}
              </select>
            </label>
            <label>Severidad
              <select value={severidad} onChange={(e) => { setSeveridad(e.target.value); setPagina(1) }}>
                {SEVERIDADES.map(([id, nom]) => <option key={id || 'all'} value={id}>{nom}</option>)}
              </select>
            </label>
            <label>Buscar IP / mesa
              <input
                value={buscar}
                onChange={(e) => setBuscar(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { setPagina(1); cargar() } }}
                placeholder="203.0.113… o M1"
              />
            </label>
            <button type="button" className="primario" onClick={() => { setPagina(1); cargar() }}>Filtrar</button>
          </div>

          <h3 className="seg-subtitulo">Feed de eventos de seguridad</h3>
          <div className="tabla-scroll">
            <table className="tabla seg-tabla" data-testid="seg-eventos">
              <thead>
                <tr>
                  <th>Hora (CLT)</th>
                  <th>IP</th>
                  <th>Origen</th>
                  <th>Tipo</th>
                  <th>Mesa</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {(eventos.items || []).length === 0 && (
                  <tr><td colSpan={6} className="chico">Sin eventos en el período filtrado.</td></tr>
                )}
                {(eventos.items || []).map((ev) => (
                  <tr key={ev.id}>
                    <td className="chico">{fechaHoraChile(ev.creado_en)}</td>
                    <td><code className="seg-ip">{ev.ip}</code></td>
                    <td><span className="seg-geo">{chipGeo(ev.pais, ev.region, ev.ciudad)}</span></td>
                    <td>
                      <span className={claseSev(ev.severidad)}>{etiquetaTipo(ev.tipo)}</span>
                    </td>
                    <td className="chico">{ev.mesa_id || ev.mesa_etiqueta || '—'}</td>
                    <td>
                      {puedeGestionar && ev.ip && (
                        <button type="button" className="chico" onClick={() => bloquearIp(ev.ip)}>
                          Bloquear IP
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="fila seg-paginacion" data-testid="seg-paginacion">
            <button type="button" disabled={pagina <= 1} onClick={() => setPagina((p) => Math.max(1, p - 1))}>
              Anterior
            </button>
            <span className="chico">Página {eventos.pagina || pagina} de {eventos.paginas || 1}</span>
            <button
              type="button"
              disabled={(eventos.pagina || pagina) >= (eventos.paginas || 1)}
              onClick={() => setPagina((p) => p + 1)}
            >
              Siguiente
            </button>
          </div>
        </div>

        <aside className="seg-rail">
          <div className="pestanas pestanas-sub seg-rail-tabs" role="tablist" aria-label="Paneles laterales">
            <button type="button" role="tab" aria-selected={rail === 'top'} className={rail === 'top' ? 'primario' : ''} onClick={() => setRail('top')}>Top IPs</button>
            <button type="button" role="tab" aria-selected={rail === 'bloq'} className={rail === 'bloq' ? 'primario' : ''} onClick={() => setRail('bloq')}>IPs bloqueadas</button>
            <button type="button" role="tab" aria-selected={rail === 'capas'} className={rail === 'capas' ? 'primario' : ''} onClick={() => setRail('capas')}>Capas</button>
          </div>

          {rail === 'top' && (
            <div className="seg-card">
              <h3>Top IPs y orígenes</h3>
              <ul className="lista">
                {(datos?.top_ips || []).map((t) => (
                  <li key={t.ip}>
                    <span>
                      <code className="seg-ip">{t.ip}</code>
                      <span className="chico"> · {chipGeo(t.pais, t.region, t.ciudad)}</span>
                      {t.is_blocked && <span className="seg-badge seg-alta">bloqueada</span>}
                    </span>
                    <strong>{t.conteo}</strong>
                  </li>
                ))}
                {(datos?.top_ips || []).length === 0 && <li className="chico">Sin actividad reciente.</li>}
              </ul>
              <h4 className="chico" style={{ marginTop: '0.8rem' }}>Orígenes geográficos</h4>
              <ul className="lista">
                {(datos?.origenes_geo || []).slice(0, 8).map((o, i) => (
                  <li key={`${o.pais}-${o.region}-${o.ciudad}-${i}`}>
                    <span className="chico">{chipGeo(o.pais, o.region, o.ciudad)}</span>
                    <strong>{o.conteo}</strong>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {rail === 'bloq' && (
            <div className="seg-card">
              <h3>IPs bloqueadas</h3>
              {puedeGestionar && (
                <div className="seg-bloqueo-manual">
                  <label>IP
                    <input value={ipNueva} onChange={(e) => setIpNueva(e.target.value)} placeholder="203.0.113.10" />
                  </label>
                  <label>Motivo
                    <input value={motivoNuevo} onChange={(e) => setMotivoNuevo(e.target.value)} />
                  </label>
                  <label>Minutos (vacío = permanente)
                    <input value={minutosNuevo} onChange={(e) => setMinutosNuevo(e.target.value)} inputMode="numeric" />
                  </label>
                  <button
                    type="button"
                    className="primario"
                    disabled={!ipNueva.trim()}
                    onClick={() => bloquearIp(ipNueva.trim(), motivoNuevo)}
                  >
                    Bloquear
                  </button>
                </div>
              )}
              <ul className="lista">
                {(datos?.ips_bloqueadas || []).map((b) => (
                  <li key={b.ip}>
                    <span>
                      <code className="seg-ip">{b.ip}</code>
                      <span className="chico"> · {b.motivo}</span>
                    </span>
                    {puedeGestionar && (
                      <button type="button" onClick={() => desbloquearIp(b.ip)}>Desbloquear</button>
                    )}
                  </li>
                ))}
                {(datos?.ips_bloqueadas || []).length === 0 && <li className="chico">Ninguna IP en bloqueo activo.</li>}
              </ul>
            </div>
          )}

          {rail === 'capas' && (
            <div className="seg-card" data-testid="seg-capas">
              <h3>Estado de capas de protección</h3>
              <ul className="lista">
                <li><span>Bloqueo de borde (edge)</span><strong>{capas.edge_lockdown_activo ? 'activo' : 'inactivo'}</strong></li>
                <li><span>Tasa persistente</span><strong>{capas.rate_limit_persistente ? 'sí' : 'no'}</strong></li>
                <li><span>Tope QR (CLP)</span><strong>{capas.max_monto_qr_clp?.toLocaleString('es-CL') ?? '—'}</strong></li>
                <li><span>Expiración QR (min)</span><strong>{capas.expiracion_qr_min ?? '—'}</strong></li>
                <li><span>Webhook de alertas</span><strong>{capas.webhook_alertas_activo ? 'activo' : 'inactivo'}</strong></li>
                <li>
                  <span>Auto-ban progresivo</span>
                  <strong>
                    {capas.autoban_activo
                      ? (capas.autoban_progresion || '30m → 6h → 24h')
                      : 'inactivo'}
                  </strong>
                </li>
                <li><span>Umbral auto-ban (puntaje/10m)</span><strong>{capas.autoban_puntaje ?? '—'}</strong></li>
                <li><span>Países permitidos</span><strong>{paisesTxt}</strong></li>
                <li><span>Tope QR impagos/sucursal</span><strong>{capas.max_abiertos_sucursal ?? '—'}</strong></li>
              </ul>
            </div>
          )}
        </aside>
      </div>
    </section>
  )
}
