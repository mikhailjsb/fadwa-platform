'use client'

import { useState } from 'react'
import { api, accion } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import {
  detalleSaldoClub,
  equivalentePesos,
  etiquetaConsentimientoWhatsapp,
  formatearRun,
  nombreNivelClub,
} from '../../lib/clientes.js'

/**
 * Portal público Club Fadwa — consulta de saldo por celular o código socio.
 * Backend esperado: GET /publico/club/mis-puntos?q= · POST /publico/club/consentimiento
 */
export default function MisPuntos() {
  const [consulta, setConsulta] = useState('')
  const [cargando, setCargando] = useState(false)
  const [ficha, setFicha] = useState(null)
  const [error, setError] = useState('')
  const [waPendiente, setWaPendiente] = useState(false)

  async function buscar(e) {
    e?.preventDefault?.()
    const q = consulta.trim()
    if (q.length < 2) {
      setError('Escribe tu celular o código de socio.')
      return
    }
    setCargando(true)
    setError('')
    setFicha(null)
    try {
      const r = await api(`/publico/club/mis-puntos?q=${encodeURIComponent(q)}`)
      if (r.estado === 200) {
        setFicha(r.datos)
      } else if (r.estado === 404) {
        setError('No encontramos un socio con ese dato. Revisa celular o código.')
      } else {
        setError(mensajeError(r.estado, r.datos) || 'No se pudo consultar el saldo.')
      }
    } catch {
      setError('Sin conexión. Vuelve a intentarlo en unos segundos.')
    } finally {
      setCargando(false)
    }
  }

  async function toggleWhatsapp() {
    if (!ficha?.socio_id) return
    const nuevo = !ficha.consentimiento_whatsapp
    setWaPendiente(true)
    setError('')
    try {
      const r = await accion(
        `club-wa:${ficha.socio_id}:${nuevo ? 'on' : 'off'}`,
        '/publico/club/consentimiento',
        { socio_id: ficha.socio_id, consentimiento_whatsapp: nuevo },
      )
      if (r.estado === 200) {
        setFicha((prev) => ({
          ...prev,
          consentimiento_whatsapp: nuevo,
          consentimiento_whatsapp_en: r.datos.consentimiento_whatsapp_en ?? prev.consentimiento_whatsapp_en,
        }))
      } else {
        setError(mensajeError(r.estado, r.datos) || 'No se pudo actualizar WhatsApp.')
      }
    } catch {
      setError('Sin conexión. No se guardó el cambio de WhatsApp.')
    } finally {
      setWaPendiente(false)
    }
  }

  const saldo = Number(ficha?.saldo_puntos)
  const eq = ficha?.equivalente_pesos_clp != null
    ? Number(ficha.equivalente_pesos_clp)
    : equivalentePesos(saldo)

  return (
    <main className="mis-puntos-portal">
      <header className="mis-puntos-hero">
        <p className="mis-puntos-marca">Club Fadwa</p>
        <h1>Mis puntos</h1>
        <p className="mis-puntos-lead">Consulta tu saldo, beneficios y movimientos con tu celular o código de socio.</p>
      </header>

      <section className="panel mis-puntos-busqueda">
        <form onSubmit={buscar} className="mis-puntos-form">
          <label>
            Celular o código socio / QR
            <input
              value={consulta}
              onChange={(e) => setConsulta(e.target.value)}
              placeholder="+56 9 … o código impreso"
              autoComplete="tel"
              data-testid="mis-puntos-consulta"
            />
          </label>
          <button type="submit" className="primario" disabled={cargando || consulta.trim().length < 2}>
            {cargando ? 'Consultando…' : 'Ver mi saldo'}
          </button>
        </form>
        {error && <p className="aviso error" role="alert">{error}</p>}
      </section>

      {ficha && (
        <section className="mis-puntos-ficha panel" data-testid="mis-puntos-ficha">
          <div className="mis-puntos-saldo">
            <p className="chico">Hola{ficha.nombre ? `, ${ficha.nombre}` : ''}</p>
            <p className="mis-puntos-pts">
              <strong>{Number.isFinite(saldo) ? saldo : 0}</strong>
              <span> puntos</span>
            </p>
            <p className="chico">
              Nivel {nombreNivelClub(ficha.nivel) || 'Bronce'}
              {Number.isFinite(eq) && eq > 0 ? ` · Equivalente ≈ ${pesos(eq)}` : ''}
            </p>
            {detalleSaldoClub(ficha) && <p className="chico">{detalleSaldoClub(ficha)}</p>}
          </div>

          <div className="mis-puntos-codigo">
            <p className="chico">Tu código digital</p>
            <p className="mis-puntos-codigo-valor" data-testid="codigo-socio">
              {ficha.codigo_socio || ficha.codigo_qr || '—'}
            </p>
            {ficha.codigo_qr_url ? (
              <img src={ficha.codigo_qr_url} alt="Código QR del socio" className="mis-puntos-qr" />
            ) : (
              <p className="chico">Muestra este código en caja para identificarte.</p>
            )}
          </div>

          <label className="mis-puntos-wa fila" style={{ alignItems: 'center', gap: '.6rem' }}>
            <input
              type="checkbox"
              checked={!!ficha.consentimiento_whatsapp}
              disabled={waPendiente}
              onChange={toggleWhatsapp}
              data-testid="toggle-whatsapp"
            />
            <span>
              Recibir novedades por WhatsApp
              <span className="chico" style={{ display: 'block' }}>
                {etiquetaConsentimientoWhatsapp(ficha.consentimiento_whatsapp, ficha.consentimiento_whatsapp_en)}
              </span>
            </span>
          </label>

          {ficha.run_normalizado && (
            <p className="chico">RUN {formatearRun(ficha.run_normalizado)}</p>
          )}

          {Array.isArray(ficha.movimientos) && ficha.movimientos.length > 0 && (
            <div className="mis-puntos-cartola">
              <h2>Movimientos recientes</h2>
              <ul className="lista chico">
                {ficha.movimientos.map((m, i) => (
                  <li key={m.id || i}>
                    <span>{m.descripcion || m.tipo || 'Movimiento'}</span>
                    <span>
                      {m.puntos > 0 ? `+${m.puntos}` : m.puntos}
                      {m.fecha ? ` · ${m.fecha}` : ''}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      <footer className="mis-puntos-pie chico">
        <p>Fadwa Coffee · 1 punto = $5 en beneficios del Club.</p>
      </footer>
    </main>
  )
}