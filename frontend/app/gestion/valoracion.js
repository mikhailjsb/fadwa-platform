'use client'

import { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import {
  textoPuntaje, textoVariacionPuntaje, textoFiabilidad, textoVsMercado,
  textoVecesHabitual, textoCompartidos, lineasTemasComentarios,
} from '../../lib/valoracion.js'

const BASE = '/cafeteria/mercado'

export function PanelReputacion({ competidores = [], puedeGestionar = false }) {
  const [val, setVal] = useState(null)
  const [cid, setCid] = useState('')
  const [act, setAct] = useState(null)
  const [aviso, setAviso] = useState('')
  const [cargando, setCargando] = useState(false)

  const cargar = () => api(`${BASE}/valoraciones`).then((r) => { if (r.estado === 200) setVal(r.datos) }).catch(() => null)
  useEffect(() => { cargar() }, [])
  useEffect(() => {
    if (!cid) { setAct(null); return }
    api(`${BASE}/competidores/${encodeURIComponent(cid)}/actividad`).then((r) => setAct(r.estado === 200 ? r.datos : null)).catch(() => setAct(null))
  }, [cid])

  async function sincronizar() {
    setCargando(true); setAviso('')
    const r = await api(`${BASE}/valoraciones/sincronizar`, { metodo: 'POST' }).catch(() => null)
    setCargando(false)
    if (!r || r.estado >= 400) return setAviso((r && r.datos && r.datos.detalle) || 'No se pudo consultar la valoración.')
    const d = r.datos
    setAviso(`Se actualizaron ${d.guardados} locales` + (d.sin_coincidencia.length ? `; sin coincidencia: ${d.sin_coincidencia.join(', ')}` : '') + '.')
    cargar()
  }

  const rend = act?.rendimiento
  return (
    <section className="panel" data-testid="radar-reputacion">
      <h2 className="ci-titulo-seccion">Reputación y rendimiento</h2>
      <p className="ci-sub">{val?.nota || 'Valoración pública, rendimiento de publicaciones y temas de comentarios. Solo agregados.'}</p>
      {puedeGestionar && (
        <div className="fila" style={{ marginBottom: 12 }}>
          <button type="button" onClick={sincronizar} disabled={cargando} data-testid="sincronizar-valoracion">
            {cargando ? 'Consultando…' : 'Actualizar valoraciones'}
          </button>
          {aviso && <span className="chico" role="status">{aviso}</span>}
        </div>
      )}
      <p data-testid="valoracion-vs-mercado"><strong>{textoVsMercado(val?.fadwa_vs_mercado)}</strong></p>
      <table className="tabla" data-testid="valoracion-ranking">
        <thead><tr><th>Local</th><th>Puntaje</th><th>Cambio</th><th>Reseñas nuevas</th></tr></thead>
        <tbody>
          {(val?.ranking || []).map((f) => (
            <tr key={f.competidor_id || 'propio'}>
              <td>{f.propio ? 'Fadwa (nosotros)' : f.nombre}</td>
              <td>{textoPuntaje(f)}{f.poco_fiable && <small> · {textoFiabilidad(f)}</small>}</td>
              <td>{textoVariacionPuntaje(f.variacion_puntaje)}</td>
              <td>{f.variacion_resenas == null ? '—' : f.variacion_resenas}</td>
            </tr>
          ))}
          {!(val?.ranking || []).length && <tr><td colSpan={4}>Sin valoraciones todavía: se consultan con la vigilancia o con el botón.</td></tr>}
        </tbody>
      </table>

      <h3 style={{ marginTop: 16 }}>Detalle por competidor</h3>
      <select value={cid} onChange={(e) => setCid(e.target.value)} aria-label="Competidor" data-testid="reputacion-competidor">
        <option value="">Elige un competidor</option>
        {competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
      </select>
      {act && (
        <div data-testid="reputacion-detalle">
          <h4>Qué publicaciones rinden más que lo habitual</h4>
          {rend?.muestra_insuficiente ? <p className="chico">{rend.nota}</p> : (
            <ul>
              {(rend?.mejores || []).map((r) => (
                <li key={r.observacion_id}>
                  {r.texto || 'Publicación'} — {textoVecesHabitual(r)}, {textoCompartidos(r)}
                  {r.es_colaboracion ? ' · en colaboración' : ''}
                </li>
              ))}
            </ul>
          )}
          <h4>De qué hablan los comentarios</h4>
          <ul>{lineasTemasComentarios(act.interaccion?.temas_comentarios).map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
    </section>
  )
}
