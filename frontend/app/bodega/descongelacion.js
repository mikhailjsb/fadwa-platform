'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api.js'
import { etiquetaUnidad, textoPropuesta } from '../../lib/bodega.js'
import { fechaChile } from '../../lib/formato.js'

const BASE = '/cafeteria/descongelacion'

// RF-071 / SDD-08 (CA-08.01): condición de guardado y descongelación por porciones sin crear stock.
// Mientras no exista protocolo sanitario aprobado (VT-07), solo opera en modo simulado.
export function Descongelacion({ sucursal, insumos, ejecutar }) {
  const [insumoId, setInsumoId] = useState(insumos[0]?.insumo_id || '')
  const [lotes, setLotes] = useState(null)
  const [demanda, setDemanda] = useState('4')
  const [propuesta, setPropuesta] = useState(null)
  const [porciones, setPorciones] = useState({})
  const [horas, setHoras] = useState({})
  const [motivos, setMotivos] = useState({})
  const intento = useRef(crypto.randomUUID())

  const cargar = useCallback(async () => {
    if (!sucursal || !insumoId) return
    const r = await api(`${BASE}/${sucursal}/insumos/${encodeURIComponent(insumoId)}`).catch(() => null)
    if (r && r.estado === 200) setLotes(r.datos.lotes || [])
  }, [sucursal, insumoId])

  useEffect(() => { setPropuesta(null); cargar() }, [cargar])

  async function pedirPropuesta() {
    const n = Number(demanda)
    if (!Number.isInteger(n) || n < 0) return
    const r = await api(`${BASE}/${sucursal}/insumos/${encodeURIComponent(insumoId)}/propuesta?demanda=${n}`).catch(() => null)
    if (r && r.estado === 200) setPropuesta(r.datos)
  }

  async function cambiarCondicion(loteId, condicion) {
    const ok = await ejecutar(
      `condicion:${loteId}:${condicion}:${Date.now()}`,
      `${BASE}/lotes/${encodeURIComponent(loteId)}/condicion`,
      { condicion },
      `Condición actualizada a ${condicion}.`,
    )
    if (ok) cargar()
  }

  async function descongelar(loteId) {
    // Se envía lo que la pantalla muestra: el campo aparece con 2 porciones y 24 horas aunque nadie lo haya tocado.
    const p = Number(porciones[loteId] ?? '2')
    const h = Number(horas[loteId] ?? '24')
    const ok = await ejecutar(
      `descongelar:${loteId}:${intento.current}`,
      `${BASE}/${sucursal}/lotes/${encodeURIComponent(loteId)}`,
      { porciones: p, plazo_horas: h, modo: 'simulado' },
      'Descongelación registrada (modo simulado hasta protocolo sanitario aprobado).',
    )
    if (ok) { intento.current = crypto.randomUUID(); cargar() }
  }

  async function cerrar(descId, estado) {
    const motivo = (motivos[descId] || '').trim()
    const ok = await ejecutar(
      `cerrar-desc:${descId}:${estado}:${Date.now()}`,
      `${BASE}/${encodeURIComponent(descId)}/cierre`,
      { estado, ...(motivo ? { motivo } : {}) },
      estado === 'usada' ? 'Porción marcada como usada.' : 'Porciones descartadas: salen del stock, no hace falta dar de baja aparte.',
    )
    if (ok) cargar()
  }

  return (
    <div className="bloque">
      <section className="panel bloque">
        <h2>Caducidad y descongelación por porciones</h2>
        <p className="chico">
          Descongelar reparte porciones del mismo lote sin crear stock en el kardex. El plazo interno lo define la persona;
          opera en modo <strong>simulado</strong> hasta que Gerencia apruebe el protocolo sanitario.
        </p>
        <div className="campos">
          <label>
            Insumo
            <select value={insumoId} onChange={(e) => setInsumoId(e.target.value)}>
              {insumos.map((i) => <option key={i.insumo_id} value={i.insumo_id}>{i.nombre} ({etiquetaUnidad(i.unidad) || i.unidad})</option>)}
            </select>
          </label>
          <label>
            Demanda estimada (porciones)
            <input inputMode="numeric" value={demanda} onChange={(e) => setDemanda(e.target.value)} style={{ maxWidth: 110 }} />
          </label>
          <div><button onClick={pedirPropuesta}>Sugerir por FEFO</button></div>
        </div>
        {propuesta && (
          <div className="aviso ok">
            <strong>Propuesta FEFO.</strong> {textoPropuesta(propuesta)} Requiere aprobación manual por lote.
          </div>
        )}
      </section>

      <section className="panel">
        <h3>Lotes del insumo</h3>
        {!lotes && <p className="chico">Cargando…</p>}
        {lotes && lotes.length === 0 && <p className="chico">No hay lotes registrados para este insumo.</p>}
        {lotes && lotes.length > 0 && (
          <div className="tabla-scroll"><table className="tabla">
            <thead>
              <tr><th>Lote / vencimiento</th><th>Condición</th><th>Saldo (cong. / asig.)</th><th>Descongelar (simulado)</th></tr>
            </thead>
            <tbody>
              {lotes.map((l) => (
                <tr key={l.lote_id}>
                  <td>
                    <strong>{l.lote_id}</strong>
                    <div className="chico">Límite: {l.fecha_limite || 'sin fecha'} · {l.apto ? 'apto' : l.motivo_no_apto}</div>
                  </td>
                  <td>
                    <select value={l.condicion} onChange={(e) => cambiarCondicion(l.lote_id, e.target.value)}>
                      <option value="ambiente">Ambiente</option>
                      <option value="refrigerado">Refrigerado</option>
                      <option value="congelado">Congelado</option>
                    </select>
                  </td>
                  <td>
                    Total {l.saldo} · sin descongelar {l.congeladas} · descongelado vigente {l.asignadas_aptas}
                    {(l.descongelaciones || []).map((d) => (
                      <div key={d.id} className="chico" style={{ marginTop: 4 }}>
                        {d.porciones} porc. · vence {fechaChile(d.vence_en)} ({d.vencida ? 'vencida' : 'vigente'}, {d.modo})
                        {(
                          <span className="fila" style={{ marginTop: 2 }}>
                            <button onClick={() => cerrar(d.id, 'usada')}>Usada</button>
                            <input placeholder="Motivo descarte" value={motivos[d.id] || ''}
                              onChange={(e) => setMotivos((m) => ({ ...m, [d.id]: e.target.value }))} style={{ maxWidth: 160 }} />
                            <button onClick={() => cerrar(d.id, 'descartada')} title="Las porciones salen del stock al descartar; no hace falta dar de baja aparte.">Descartar</button>
                          </span>
                        )}
                      </div>
                    ))}
                  </td>
                  <td>
                    {l.condicion === 'congelado' && l.apto && l.congeladas > 0 ? (
                      <div className="fila">
                        <input inputMode="numeric" placeholder="Porc." value={porciones[l.lote_id] ?? '2'} style={{ width: 65 }}
                          onChange={(e) => setPorciones((x) => ({ ...x, [l.lote_id]: e.target.value }))} />
                        <input inputMode="numeric" placeholder="Horas" value={horas[l.lote_id] ?? '24'} style={{ width: 65 }}
                          onChange={(e) => setHoras((x) => ({ ...x, [l.lote_id]: e.target.value }))} />
                        <button className="primario" onClick={() => descongelar(l.lote_id)}>Descongelar</button>
                      </div>
                    ) : <span className="chico">{l.condicion !== 'congelado' ? 'Marca como «congelado» para descongelar' : !l.apto ? `No se puede: ${l.motivo_no_apto}` : 'No quedan porciones sin descongelar'}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </section>
    </div>
  )
}
