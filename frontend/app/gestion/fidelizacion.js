'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { enteroPositivo } from '../../lib/gestion.js'
import { lineasEstadoBarrido } from '../../lib/competencia.js'
import {
  etiquetaConsentimientoWhatsapp,
  formatearRun,
  nombreCanal,
  nombreNivelClub,
} from '../../lib/clientes.js'

const BASE = '/cafeteria/fidelizacion'

// Socios, acumulación/reversa idempotente, canjes, directorio unificado y opt-out de campañas.
export function PanelFidelizacion({ puedeOperar, ejecutar }) {
  const [socios, setSocios] = useState([])
  const [elegibles, setElegibles] = useState([])
  const [nuevo, setNuevo] = useState({ identificador: '', nombre: '', nivel: 'bronce', opt_out_campanas: false })
  const [mov, setMov] = useState({ socio_id: '', puntos: '50', referencia: '', recompensa: 'te-sobre', motivo: '' })
  const [dirQ, setDirQ] = useState('')
  const [directorio, setDirectorio] = useState([])
  const [dirError, setDirError] = useState('')
  const [barrido, setBarrido] = useState(null)
  const intento = useRef(crypto.randomUUID())

  const cargar = useCallback(async () => {
    const [r1, r2, r3] = await Promise.all([
      api(`${BASE}/socios`).catch(() => null),
      api(`${BASE}/campanas/elegibles`).catch(() => null),
      api(`${BASE}/vencimientos/estado`).catch(() => null),
    ])
    if (r3 && r3.estado === 200) setBarrido(r3.datos)
    if (r1 && r1.estado === 200) {
      setSocios(r1.datos.socios || [])
      if (!mov.socio_id && r1.datos.socios?.[0]) setMov((m) => ({ ...m, socio_id: r1.datos.socios[0].socio_id }))
    }
    if (r2 && r2.estado === 200) setElegibles(r2.datos.elegibles || [])
  }, [mov.socio_id])

  const cargarDirectorio = useCallback(async (consulta = '') => {
    const q = String(consulta || '').trim()
    setDirError('')
    try {
      const ruta = q ? `/cafeteria/clientes?q=${encodeURIComponent(q)}` : '/cafeteria/clientes'
      const r = await api(ruta)
      if (r.estado === 200) setDirectorio(r.datos.clientes || [])
      else {
        setDirectorio([])
        setDirError('No se pudo cargar el directorio de clientes.')
      }
    } catch {
      setDirectorio([])
      setDirError('Sin conexión: no se pudo buscar clientes.')
    }
  }, [])

  useEffect(() => { cargar() }, [cargar])
  useEffect(() => { cargarDirectorio() }, [cargarDirectorio])

  async function crearSocio() {
    const ok = await ejecutar(
      `fid-socio:${intento.current}`,
      `${BASE}/socios`,
      { ...nuevo, identificador: nuevo.identificador.trim(), nombre: nuevo.nombre.trim() },
      () => 'Socio registrado en el programa de fidelización.',
    )
    if (ok) { setNuevo({ identificador: '', nombre: '', nivel: 'bronce', opt_out_campanas: false }); intento.current = crypto.randomUUID(); cargar() }
  }

  async function toggleOptOut(s) {
    const ok = await ejecutar(
      `fid-opt:${s.socio_id}:${Date.now()}`,
      `${BASE}/socios/${encodeURIComponent(s.socio_id)}/opt-out`,
      { opt_out_campanas: !s.opt_out_campanas },
      () => (!s.opt_out_campanas ? `${s.nombre} excluido de campañas (opt-out).` : `${s.nombre} incluido nuevamente en campañas.`),
    )
    if (ok) cargar()
  }

  async function acumular() {
    const pts = enteroPositivo(mov.puntos)
    const ok = await ejecutar(
      `fid-acum:${mov.socio_id}:${mov.referencia}:${Date.now()}`,
      `${BASE}/socios/${encodeURIComponent(mov.socio_id)}/acumulaciones`,
      { puntos: pts, referencia_venta: mov.referencia.trim() },
      (d) => (d.repetido ? 'Esa referencia de venta ya había acumulado puntos (sin duplicar).' : `Puntos acumulados. Saldo: ${d.saldo_puntos}.`),
    )
    if (ok) cargar()
  }

  async function revertir() {
    const motivo = mov.motivo.trim()
    const ok = await ejecutar(
      `fid-rev:${mov.socio_id}:${mov.referencia}:${Date.now()}`,
      `${BASE}/socios/${encodeURIComponent(mov.socio_id)}/reversas`,
      { referencia_venta: mov.referencia.trim(), motivo },
      (d) => (d.repetido ? 'Esa referencia ya estaba revertida.' : `Puntos revertidos. Saldo: ${d.saldo_puntos}.`),
    )
    if (ok) cargar()
  }

  async function canjear() {
    const pts = enteroPositivo(mov.puntos)
    const ok = await ejecutar(
      `fid-canje:${mov.socio_id}:${Date.now()}`,
      `${BASE}/socios/${encodeURIComponent(mov.socio_id)}/canjes`,
      { puntos: pts, recompensa: mov.recompensa.trim() },
      (d) => `Canje registrado. Saldo restante: ${d.saldo_puntos}.`,
    )
    if (ok) cargar()
  }

  return (
    <div className="bloque">
      <section className="panel bloque">
        <h2>Fidelización y Club</h2>
        <p className="chico">
          Elegibles activos para campañas: <strong>{elegibles.length}</strong> (los socios con opt-out se excluyen automáticamente).
          Acumulación y reversa son idempotentes por referencia de venta; el canje bloquea sobregiros.
        </p>
        <p>
          <a className="boton" href={urlApi('/admin/fidelizacion/')} data-testid="enlace-reglas-club">
            Abrir editor de reglas del Club
          </a>
        </p>
        {puedeOperar && (
          <div className="campos">
            <label>Identificador (correo/RUT/tel)<input value={nuevo.identificador} onChange={(e) => setNuevo((x) => ({ ...x, identificador: e.target.value }))} /></label>
            <label>Nombre<input value={nuevo.nombre} onChange={(e) => setNuevo((x) => ({ ...x, nombre: e.target.value }))} /></label>
            <label>Nivel
              <select value={nuevo.nivel} onChange={(e) => setNuevo((x) => ({ ...x, nivel: e.target.value }))}>
                <option value="bronce">Bronce</option>
                <option value="plata">Plata</option>
                <option value="oro">Oro</option>
              </select>
            </label>
            <div><button className="primario" disabled={nuevo.identificador.trim().length < 2 || !nuevo.nombre.trim()} onClick={crearSocio}>Registrar socio</button></div>
          </div>
        )}
        {puedeOperar && socios.length > 0 && (
          <div className="campos" style={{ marginTop: '.6rem' }}>
            <label>Socio
              <select value={mov.socio_id} onChange={(e) => setMov((x) => ({ ...x, socio_id: e.target.value }))}>
                {socios.map((s) => <option key={s.socio_id} value={s.socio_id}>{s.nombre} ({s.saldo_puntos} pts)</option>)}
              </select>
            </label>
            <label>Puntos<input inputMode="numeric" value={mov.puntos} onChange={(e) => setMov((x) => ({ ...x, puntos: e.target.value }))} style={{ maxWidth: 90 }} /></label>
            <label>Referencia venta<input value={mov.referencia} placeholder="CTA-..." onChange={(e) => setMov((x) => ({ ...x, referencia: e.target.value }))} /></label>
            <label>Recompensa<input value={mov.recompensa} onChange={(e) => setMov((x) => ({ ...x, recompensa: e.target.value }))} /></label>
            <label>Motivo de reversa<input value={mov.motivo} placeholder="Ej. venta anulada" onChange={(e) => setMov((x) => ({ ...x, motivo: e.target.value }))} /></label>
            <div className="fila">
              <button disabled={!mov.socio_id || enteroPositivo(mov.puntos) === null || !mov.referencia.trim()} onClick={acumular}>Acumular</button>
              <button disabled={!mov.socio_id || !mov.referencia.trim() || mov.motivo.trim().length < 5} onClick={revertir} data-testid="reversa-fidelizacion">Revertir por referencia</button>
              <button disabled={!mov.socio_id || enteroPositivo(mov.puntos) === null || !mov.recompensa.trim()} onClick={canjear}>Canjear</button>
            </div>
          </div>
        )}
      </section>

      <section className="panel bloque" data-testid="directorio-clientes">
        <h3>Directorio unificado de clientes</h3>
        <p className="chico">Busca por celular, RUN, nombre o código socio. Ves visitas, gasto, canal habitual y puntos del Club.</p>
        <form className="fila" onSubmit={(e) => { e.preventDefault(); cargarDirectorio(dirQ) }}>
          <label>Buscar cliente
            <input value={dirQ} onChange={(e) => setDirQ(e.target.value)} placeholder="Celular, RUN, nombre o código" autoComplete="off" />
          </label>
          <button className="primario" type="submit">Buscar</button>
          <button type="button" onClick={() => { setDirQ(''); cargarDirectorio('') }}>Ver recientes</button>
        </form>
        {dirError && <p className="aviso error" role="alert">{dirError}</p>}
        {directorio.length === 0 && !dirError ? <p className="chico">No hay clientes para mostrar.</p> : (
          <div className="tabla-scroll"><table className="tabla">
            <thead>
              <tr>
                <th>Cliente</th><th>RUN / código</th><th>WhatsApp</th><th>Visitas</th><th>Gasto</th><th>Canal</th><th>Puntos</th><th>Pts 30 d</th><th>Nivel Club</th>
              </tr>
            </thead>
            <tbody>
              {directorio.map((c) => (
                <tr key={c.cliente_id}>
                  <td>
                    <strong>{c.nombre || 'Sin nombre'}</strong>
                    <div className="chico">{c.telefono_e164 || '—'}</div>
                  </td>
                  <td className="chico">
                    {c.run_normalizado ? formatearRun(c.run_normalizado) : (c.codigo_socio || c.club?.codigo_socio || '—')}
                  </td>
                  <td className="chico">
                    {etiquetaConsentimientoWhatsapp(
                      c.consentimiento_whatsapp ?? c.club?.consentimiento_whatsapp,
                      c.consentimiento_whatsapp_en ?? c.club?.consentimiento_whatsapp_en,
                    )}
                  </td>
                  <td>{c.visitas ?? 0}</td>
                  <td>{pesos(c.gasto_historico_clp)}</td>
                  <td>{nombreCanal(c.canal_habitual)}</td>
                  <td>{c.club ? c.club.saldo_puntos : '—'}</td>
                  <td>{c.club?.puntos_por_vencer_30d ?? c.puntos_por_vencer_30d ?? '—'}</td>
                  <td>{c.club ? nombreNivelClub(c.club.nivel) : 'Sin Club'}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </section>

      {barrido && (
        <section className="panel" data-testid="estado-barrido">
          <h3>Vencimiento de puntos</h3>
          <ul className="lista">{lineasEstadoBarrido(barrido).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>
        </section>
      )}

      <section className="panel">
        <div className="fila" style={{ justifyContent: 'space-between' }}>
          <h3 style={{ margin: 0 }}>Socios registrados ({socios.length})</h3>
          {puedeOperar && <a className="boton" href={urlApi(`${BASE}/socios/exportar.csv`)} download="socios_club_fadwa.csv" data-testid="exportar-socios">Descargar socios (CSV)</a>}
        </div>
        {socios.length === 0 ? <p className="chico">No hay socios registrados aún.</p> : (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Socio</th><th>Nivel</th><th>Saldo puntos</th><th>Campañas</th><th /></tr></thead>
            <tbody>
              {socios.map((s) => (
                <tr key={s.socio_id}>
                  <td><strong>{s.nombre}</strong><div className="chico">{s.identificador}</div></td>
                  <td>{nombreNivelClub(s.nivel) || s.nivel}</td>
                  <td><strong>{s.saldo_puntos}</strong></td>
                  <td>{s.opt_out_campanas ? <span className="alerta">Excluido (opt-out)</span> : 'Elegible'}</td>
                  <td>{puedeOperar && <button onClick={() => toggleOptOut(s)}>{s.opt_out_campanas ? 'Reactivar campañas' : 'Marcar opt-out'}</button>}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </section>
    </div>
  )
}
