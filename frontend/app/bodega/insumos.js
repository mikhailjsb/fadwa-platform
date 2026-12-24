'use client'

import { useState } from 'react'
import { etiquetaUnidad } from '../../lib/bodega.js'
import { parsearInsumos, UNIDADES_INSUMO, validarInsumo } from '../../lib/insumos.js'

/** Alta de insumos: sin esto no se puede recibir, contar ni armar recetas. Una unidad base por insumo (g, ml, u, porción). */
export function Insumos({ sucursal, insumos, ejecutar }) {
  const [f, setF] = useState({ nombre: '', unidad: '', costo: '' })
  const [varios, setVarios] = useState('')
  const [avisos, setAvisos] = useState([])
  const [ocupado, setOcupado] = useState(false)

  async function enviar(lista) {
    setOcupado(true)
    const ok = await ejecutar(`insumos:${JSON.stringify(lista)}`, `/cafeteria/sucursales/${sucursal}/inventario/importar`, { insumos: lista },
      (d) => {
        const i = d.insumos
        const partes = [i.creados && `${i.creados} creado(s)`, i.actualizados && `${i.actualizados} actualizado(s)`, i.sin_cambio && `${i.sin_cambio} ya estaban`].filter(Boolean)
        const rechazos = i.rechazados.map((r) => `${r.insumo}: ${r.motivo}`)
        return { tipo: rechazos.length ? 'error' : 'ok', texto: `Insumos: ${partes.join(', ') || 'sin cambios'}.${rechazos.length ? ` No se guardó: ${rechazos.join('; ')}.` : ''}` }
      })
    setOcupado(false)
    return ok
  }

  async function agregarUno(e) {
    e.preventDefault()
    const r = validarInsumo(f)
    if (r.error) return setAvisos([r.error])
    setAvisos([])
    if (await enviar([r.insumo])) setF({ nombre: '', unidad: f.unidad, costo: '' })
  }

  async function agregarVarios(e) {
    e.preventDefault()
    const r = parsearInsumos(varios)
    setAvisos(r.errores)
    if (!r.insumos.length) return
    if (await enviar(r.insumos) && !r.errores.length) setVarios('')
  }

  return (
    <div className="bloque">
      <section className="panel">
        <h2>Agregar un insumo</h2>
        <p className="chico">Un insumo es lo que compras y guardas: café, leche, vasos. Se cuenta siempre en su unidad más pequeña; al recibir una compra indicas cuánto trae cada paquete (por ejemplo, un saco de 1000 g).</p>
        <form onSubmit={agregarUno}>
          <div className="campos">
            <label>Nombre<input value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} placeholder="Ej. Café en grano" maxLength={120} /></label>
            <label>¿En qué se cuenta?
              <select value={f.unidad} onChange={(e) => setF({ ...f, unidad: e.target.value })}>
                <option value="">Elegir…</option>
                {UNIDADES_INSUMO.map(([u, t]) => <option key={u} value={u}>{t}</option>)}
              </select>
            </label>
            <label>Costo de referencia por {f.unidad ? etiquetaUnidad(f.unidad) : 'unidad'} $ (opcional)<input inputMode="decimal" value={f.costo} onChange={(e) => setF({ ...f, costo: e.target.value })} placeholder="Sirve hasta que registres tu primera compra" /></label>
            <button className="primario" disabled={ocupado}>Guardar insumo</button>
          </div>
        </form>
        {avisos.length > 0 && <ul className="chico" role="alert">{avisos.map((a) => <li key={a}>{a}</li>)}</ul>}
        <details style={{ marginTop: '1rem' }}>
          <summary className="chico">Tengo una lista: pegar varios de una vez</summary>
          <form onSubmit={agregarVarios}>
            <p className="chico">Una línea por insumo: nombre; unidad (g, ml, u o porcion); costo por unidad (opcional). Ej.: <code>Café en grano; g; 24</code></p>
            <textarea rows={6} value={varios} onChange={(e) => setVarios(e.target.value)} style={{ width: '100%' }} aria-label="Lista de insumos" />
            <button className="primario" disabled={ocupado || !varios.trim()}>Guardar la lista</button>
          </form>
        </details>
      </section>
      <section className="panel">
        <h2>Insumos que ya existen ({insumos.length})</h2>
        {insumos.length === 0 ? <p className="chico">Todavía no hay insumos. Agrega el primero arriba.</p> : (
          <div className="tabla-scroll">
            <table className="tabla">
              <thead><tr><th>Insumo</th><th>Se cuenta en</th></tr></thead>
              <tbody>{insumos.map((x) => <tr key={x.insumo_id}><td>{x.nombre}</td><td>{etiquetaUnidad(x.unidad) || x.unidad}</td></tr>)}</tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
