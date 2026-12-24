'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { etiquetaUnidad } from '../../lib/bodega.js'
import { mensajeError } from '../../lib/mensajes.js'
import { filaVacia, filasAReceta, filasExtraALineas, lineasExtraAFilas, recetaAFilas } from '../../lib/recetas.js'

async function guardar(ruta, cuerpo) {
  const r = await api(ruta, { metodo: 'PUT', cuerpo })
  return r.estado === 200 ? { ok: true, datos: r.datos } : { ok: false, texto: mensajeError(r.estado, r.datos) }
}

function SelectorInsumo({ insumos, valor, onCambio, etiqueta }) {
  return (
    <select value={valor} onChange={(e) => onCambio(e.target.value)} aria-label={etiqueta}>
      <option value="">Elegir insumo…</option>
      {insumos.map((x) => <option key={x.insumo_id} value={x.insumo_id}>{x.nombre} ({etiquetaUnidad(x.unidad) || x.unidad})</option>)}
    </select>
  )
}

/** Recetas por tamaño y extras. Cantidades siempre en la unidad base del insumo (g, ml, u). */
export function Recetas({ sucursal, insumos }) {
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  return (
    <div>
      <h2>Recetas por tamaño y extras</h2>
      <p className="chico">Cada cantidad va en la unidad del insumo (gramos, mililitros, unidades). Lo que definas aquí es lo que la caja descuenta al cobrar.</p>
      {aviso.texto && <div role={aviso.tipo === 'error' ? 'alert' : 'status'} className={`aviso ${aviso.tipo}`}>{aviso.texto}</div>}
      <RecetaPorTamano sucursal={sucursal} insumos={insumos} avisar={setAviso} />
      <Extras sucursal={sucursal} insumos={insumos} avisar={setAviso} />
    </div>
  )
}

function RecetaPorTamano({ sucursal, insumos, avisar }) {
  const [carta, setCarta] = useState([])
  const [productoId, setProductoId] = useState('')
  const [varianteId, setVarianteId] = useState('')
  const [filas, setFilas] = useState([filaVacia()])
  const [rev, setRev] = useState(null)
  useEffect(() => {
    api(`/cafeteria/sucursales/${sucursal}/carta`).then((r) => { if (r.estado === 200) setCarta(r.datos.filter((p) => (p.variantes || []).length > 0)) }).catch(() => {})
  }, [sucursal])
  const producto = carta.find((p) => p.producto_id === productoId)
  const cargar = useCallback(async () => {
    if (!productoId || !varianteId) return
    const r = await api(`/cafeteria/productos/${encodeURIComponent(productoId)}/variantes/${encodeURIComponent(varianteId)}/receta`).catch(() => null)
    if (r && r.estado === 200) { setRev(r.datos.rev); setFilas(recetaAFilas(r.datos.receta).concat(filaVacia())) }
  }, [productoId, varianteId])
  useEffect(() => { cargar() }, [cargar])
  const poner = (i, parche) => setFilas((fs) => fs.map((f, j) => (j === i ? { ...f, ...parche } : f)))

  async function enviar(e) {
    e.preventDefault()
    const c = filasAReceta(filas)
    if (c.error) return avisar({ tipo: 'error', texto: c.error })
    const r = await guardar(`/cafeteria/productos/${encodeURIComponent(productoId)}/variantes/${encodeURIComponent(varianteId)}/receta`, { receta: c.receta })
    avisar(r.ok ? { tipo: 'ok', texto: r.datos.sin_cambio ? 'La receta ya era esa; no se creó otra revisión.' : `Receta guardada (revisión ${r.datos.rev}). Rige para lo que se pida desde ahora.` } : { tipo: 'error', texto: r.texto })
    if (r.ok) cargar()
  }

  return (
    <section aria-label="Receta por tamaño">
      <h3>Receta de un tamaño</h3>
      {carta.length === 0 ? <p className="chico">Aún no hay productos con tamaños en la carta de este local.</p> : (
        <form onSubmit={enviar}>
          <div className="fila">
            <select value={productoId} onChange={(e) => { setProductoId(e.target.value); setVarianteId(''); setFilas([filaVacia()]); setRev(null) }} aria-label="Producto">
              <option value="">Elegir producto…</option>
              {carta.map((p) => <option key={p.producto_id} value={p.producto_id}>{p.nombre}</option>)}
            </select>
            <select value={varianteId} onChange={(e) => { setVarianteId(e.target.value); setFilas([filaVacia()]); setRev(null) }} disabled={!producto} aria-label="Tamaño">
              <option value="">Elegir tamaño…</option>
              {(producto?.variantes || []).map((v) => <option key={v.variante_id} value={v.variante_id}>{v.nombre}</option>)}
            </select>
          </div>
          {varianteId && (
            <>
              <p className="chico">{rev ? `Revisión vigente: ${rev}.` : 'Este tamaño aún no tiene receta propia: hoy descuenta la receta base del producto.'}</p>
              {filas.map((f, i) => (
                <div className="fila" key={i}>
                  <SelectorInsumo insumos={insumos} valor={f.insumo_id} onCambio={(v) => poner(i, { insumo_id: v })} etiqueta={`Insumo ${i + 1}`} />
                  <input inputMode="decimal" placeholder="Cantidad" value={f.cantidad} onChange={(e) => poner(i, { cantidad: e.target.value })} aria-label={`Cantidad ${i + 1}`} style={{ maxWidth: '7rem' }} />
                  <span className="chico">{etiquetaUnidad(insumos.find((x) => x.insumo_id === f.insumo_id)?.unidad) || ''}</span>
                </div>
              ))}
              <div className="fila">
                <button type="button" onClick={() => setFilas((fs) => [...fs, filaVacia()])}>+ Insumo</button>
                <button className="primario">Guardar receta</button>
              </div>
            </>
          )}
        </form>
      )}
    </section>
  )
}

const extraVacio = () => ({ id: '', nombre: '', precio: '0', activo: true, productos: [], filas: [] })

function Extras({ sucursal, insumos, avisar }) {
  const [lista, setLista] = useState([])
  const [carta, setCarta] = useState([])
  const [e, setE] = useState(null)
  const cargar = useCallback(async () => {
    const [a, b] = await Promise.all([api('/cafeteria/modificadores').catch(() => null), api(`/cafeteria/sucursales/${sucursal}/carta`).catch(() => null)])
    if (a && a.estado === 200) setLista(a.datos)
    if (b && b.estado === 200) setCarta(b.datos)
  }, [sucursal])
  useEffect(() => { cargar() }, [cargar])
  const editar = (m) => setE({ id: m.modificador_id, nombre: m.nombre, precio: String(m.precio_extra_clp), activo: m.activo, productos: m.productos || [], filas: lineasExtraAFilas(m.receta) })
  const poner = (i, parche) => setE((x) => ({ ...x, filas: x.filas.map((f, j) => (j === i ? { ...f, ...parche } : f)) }))

  async function enviar(ev) {
    ev.preventDefault()
    const id = (e.id || e.nombre).normalize('NFD').replace(/\p{M}/gu, '').trim().toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-|-$/g, '')
    const precio = Number(e.precio)
    if (!id || !e.nombre.trim()) return avisar({ tipo: 'error', texto: 'El extra necesita un identificador y un nombre.' })
    if (!Number.isInteger(precio) || precio < 0) return avisar({ tipo: 'error', texto: 'El precio extra es un monto entero en pesos, cero o más.' })
    const lineas = filasExtraALineas(e.filas)
    if (lineas.error) return avisar({ tipo: 'error', texto: lineas.error })
    const cuerpo = { nombre: e.nombre.trim(), precio_extra_clp: precio, productos: e.productos, activo: e.activo, ...(lineas.receta.length ? { receta: lineas.receta } : {}) }
    const r = await guardar(`/cafeteria/modificadores/${encodeURIComponent(id)}`, cuerpo)
    avisar(r.ok ? { tipo: 'ok', texto: `Extra «${e.nombre.trim()}» guardado.` } : { tipo: 'error', texto: r.texto })
    if (r.ok) { setE(null); cargar() }
  }

  return (
    <section aria-label="Extras" style={{ marginTop: '1.5rem' }}>
      <h3>Extras (leche de avena, shot extra…)</h3>
      <ul className="lista">
        {lista.map((m) => (
          <li key={m.modificador_id} className="fila" style={{ justifyContent: 'space-between' }}>
            <span>{m.nombre} · +${m.precio_extra_clp}{m.activo ? '' : ' · desactivado'}<div className="chico">{(m.productos || []).length} producto(s) · {(m.receta || []).length ? `${m.receta.length} insumo(s)` : 'solo cobra, no descuenta'}</div></span>
            <button type="button" onClick={() => editar(m)}>Editar</button>
          </li>
        ))}
        {lista.length === 0 && <li className="chico">Aún no hay extras.</li>}
      </ul>
      {!e && <button type="button" onClick={() => setE({ ...extraVacio(), filas: [] })}>Nuevo extra</button>}
      {e && (
        <form onSubmit={enviar}>
          <div className="fila">
            <input placeholder="Nombre (ej. Leche de avena)" value={e.nombre} onChange={(ev) => setE({ ...e, nombre: ev.target.value, id: e.id || '' })} aria-label="Nombre del extra" />
            <input placeholder="Identificador (opcional, ej. avena)" value={e.id} onChange={(ev) => setE({ ...e, id: ev.target.value })} aria-label="Identificador del extra" />
            <input inputMode="numeric" placeholder="Precio extra $" value={e.precio} onChange={(ev) => setE({ ...e, precio: ev.target.value })} aria-label="Precio extra" style={{ maxWidth: '8rem' }} />
          </div>
          <label className="casilla chico"><input type="checkbox" checked={e.activo} onChange={(ev) => setE({ ...e, activo: ev.target.checked })} /> Se ofrece en la caja</label>
          <fieldset><legend className="chico">Se puede pedir en</legend>
            <div className="lista-casillas">
              {carta.map((p) => (
                <label key={p.producto_id} className="casilla chico">
                  <input type="checkbox" checked={e.productos.includes(p.producto_id)} onChange={(ev) => setE({ ...e, productos: ev.target.checked ? [...e.productos, p.producto_id] : e.productos.filter((x) => x !== p.producto_id) })} />
                  <span>{p.nombre}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <p className="chico">Qué descuenta (déjalo vacío si solo cobra). «Suma» agrega una cantidad fija; «reemplaza» cambia un insumo de la receta por otro en la misma cantidad que lleva cada tamaño (1 = igual).</p>
          {e.filas.map((f, i) => (
            <div className="fila" key={i}>
              <select value={f.modo || 'suma'} onChange={(ev) => poner(i, { modo: ev.target.value })} aria-label={`Modo ${i + 1}`}>
                <option value="suma">Suma</option><option value="reemplaza">Reemplaza</option>
              </select>
              <SelectorInsumo insumos={insumos} valor={f.insumo_id} onCambio={(v) => poner(i, { insumo_id: v })} etiqueta={`Insumo del extra ${i + 1}`} />
              <input inputMode="decimal" placeholder={f.modo === 'reemplaza' ? 'Proporción (1 = igual)' : 'Cantidad'} value={f.cantidad} onChange={(ev) => poner(i, { cantidad: ev.target.value })} aria-label={`Cantidad del extra ${i + 1}`} style={{ maxWidth: '8rem' }} />
              {f.modo === 'reemplaza' && <SelectorInsumo insumos={insumos} valor={f.reemplaza_insumo_id || ''} onCambio={(v) => poner(i, { reemplaza_insumo_id: v })} etiqueta={`Insumo que reemplaza ${i + 1}`} />}
            </div>
          ))}
          <div className="fila">
            <button type="button" onClick={() => setE({ ...e, filas: [...e.filas, { modo: 'suma', insumo_id: '', cantidad: '', reemplaza_insumo_id: '' }] })}>+ Insumo</button>
            <button className="primario">Guardar extra</button>
            <button type="button" onClick={() => setE(null)}>Cancelar</button>
          </div>
        </form>
      )}
    </section>
  )
}
