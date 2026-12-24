'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'

const BASE = '/cafeteria/cierre'
const GRUPOS = { tarjeta: 'Tarjeta', transferencia: 'Transferencia', tercero: 'De terceros', propina: 'Propina', otro: 'Otro' }
const NATURALEZAS = { venta_propia: 'Venta propia', venta_tercero: 'Venta de un tercero (se rinde aparte)', propina: 'Propina (del personal)', informativo: 'Solo informa' }
const ROLES = { '': 'Ninguno (solo se anota)', componente_tarjeta: 'Parte de la tarjeta (suma en el voucher)', total_tarjeta: 'Total del voucher', anulaciones: 'Anulaciones', propina_tarjeta: 'Propina con tarjeta', propina_efectivo: 'Propina en efectivo', vueltos: 'Vueltos', fundacion: 'Fundación' }
const DOCUMENTOS = { cierre: 'Cierre de caja', corte_x: 'Corte X (parcial)', corte_z: 'Corte Z (cierre de turno)' }
const PAPELES = { termico80: 'Impresora térmica 80 mm', termico58: 'Impresora térmica 58 mm', a4: 'Hoja A4' }
const SECCIONES = { efectivo: 'Efectivo', tarjeta: 'Tarjeta (Getnet)', transferencia: 'Transferencias', terceros: 'De terceros', propinas: 'Propinas', personas: 'Personas del turno', validaciones: 'Cosas por revisar', firmas: 'Firmas' }

/** Mantenedor del cierre de caja: ítems, documentos (papel y textos) y propinas del mes. Todo editable desde aquí. */
export function PanelCierre({ sucursal, puedeEditar }) {
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  return (
    <div className="bloque">
      <h2>Cierre de caja</h2>
      <p className="chico">Qué ítems tiene el cierre, cómo se imprime cada documento y cuánto corresponde de propinas. Lo que cambies aquí rige desde el próximo cierre.</p>
      {aviso.texto && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
      <Conceptos sucursal={sucursal} puedeEditar={puedeEditar} avisar={setAviso} />
      <Documentos sucursal={sucursal} puedeEditar={puedeEditar} avisar={setAviso} />
      <Propinas sucursal={sucursal} />
    </div>
  )
}

async function guardar(ruta, cuerpo) {
  const r = await api(ruta, { metodo: 'PUT', cuerpo })
  return r.estado === 200 ? { ok: true, datos: r.datos } : { ok: false, texto: mensajeError(r.estado, r.datos) }
}

function Conceptos({ sucursal, puedeEditar, avisar }) {
  const [lista, setLista] = useState([])
  const [nuevo, setNuevo] = useState({ id: '', nombre: '', grupo: 'otro', naturaleza: 'informativo', rol: '', con_cantidad: false })
  const cargar = useCallback(async () => {
    const r = await api(`${BASE}/${sucursal}/conceptos?todos=true`).catch(() => null)
    if (r && r.estado === 200) setLista(r.datos)
  }, [sucursal])
  useEffect(() => { cargar() }, [cargar])
  const poner = (id, parche) => setLista((xs) => xs.map((x) => (x.concepto_id === id ? { ...x, ...parche } : x)))

  async function enviar(c) {
    const r = await guardar(`${BASE}/conceptos/${c.concepto_id}`, { nombre: c.nombre, orden: Number(c.orden) || 0, activo: c.activo, con_cantidad: c.con_cantidad })
    avisar(r.ok ? { tipo: 'ok', texto: `«${c.nombre}» guardado.` } : { tipo: 'error', texto: r.texto })
    if (r.ok) cargar()
  }
  async function crear(e) {
    e.preventDefault()
    const id = nuevo.id.trim() || nuevo.nombre.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 40)
    const r = await guardar(`${BASE}/conceptos/${id}`, { nombre: nuevo.nombre, grupo: nuevo.grupo, naturaleza: nuevo.naturaleza, rol: nuevo.rol || null, con_cantidad: nuevo.con_cantidad, orden: 100 })
    avisar(r.ok ? { tipo: 'ok', texto: `Ítem «${nuevo.nombre}» creado.` } : { tipo: 'error', texto: r.texto })
    if (r.ok) { setNuevo({ id: '', nombre: '', grupo: 'otro', naturaleza: 'informativo', rol: '', con_cantidad: false }); cargar() }
  }

  return (
    <section className="panel bloque">
      <h3>Ítems del cierre</h3>
      <p className="chico">Lo que se anota al cerrar el turno además del efectivo. Los de fábrica se pueden renombrar, ordenar y ocultar; los nuevos pueden participar en las validaciones según su función.</p>
      <div className="tabla-scroll"><table className="tabla">
        <thead><tr><th>Nombre</th><th>Qué es</th><th>Orden</th><th>Se usa</th><th /></tr></thead>
        <tbody>
          {lista.map((c) => (
            <tr key={c.concepto_id} data-testid={`concepto-${c.concepto_id}`}>
              <td><input aria-label={`Nombre de ${c.concepto_id}`} value={c.nombre} disabled={!puedeEditar} maxLength={60} onChange={(e) => poner(c.concepto_id, { nombre: e.target.value })} />
                <div className="chico">{c.base ? 'de fábrica' : 'creado aquí'}</div></td>
              <td className="chico">{GRUPOS[c.grupo]} · {NATURALEZAS[c.naturaleza]}{c.rol ? ` · ${ROLES[c.rol]}` : ''}</td>
              <td><input aria-label={`Orden de ${c.concepto_id}`} inputMode="numeric" style={{ maxWidth: '4.5rem' }} value={c.orden} disabled={!puedeEditar} onChange={(e) => poner(c.concepto_id, { orden: e.target.value })} /></td>
              <td><label className="casilla chico"><input type="checkbox" checked={c.activo} disabled={!puedeEditar} onChange={(e) => poner(c.concepto_id, { activo: e.target.checked })} /> Visible</label></td>
              <td>{puedeEditar && <button type="button" onClick={() => enviar(c)}>Guardar</button>}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      {puedeEditar && (
        <form onSubmit={crear}>
          <h4>Agregar un ítem</h4>
          <div className="campos">
            <label>Nombre<input value={nuevo.nombre} maxLength={60} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} required /></label>
            <label>Grupo<select value={nuevo.grupo} onChange={(e) => setNuevo({ ...nuevo, grupo: e.target.value })}>{Object.entries(GRUPOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
            <label>Qué es el dinero<select value={nuevo.naturaleza} onChange={(e) => setNuevo({ ...nuevo, naturaleza: e.target.value })}>{Object.entries(NATURALEZAS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
            <label>Función en las validaciones<select value={nuevo.rol} onChange={(e) => setNuevo({ ...nuevo, rol: e.target.value })}>{Object.entries(ROLES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
            <label className="casilla chico"><input type="checkbox" checked={nuevo.con_cantidad} onChange={(e) => setNuevo({ ...nuevo, con_cantidad: e.target.checked })} /> También se anota cuántas operaciones fueron</label>
            <button className="primario">Agregar ítem</button>
          </div>
        </form>
      )}
    </section>
  )
}

const aTextoEtiquetas = (e) => Object.entries(e || {}).map(([k, v]) => `${k} = ${v}`).join('\n')
function deTextoEtiquetas(texto) {
  const out = {}
  for (const linea of texto.split('\n')) {
    if (!linea.trim()) continue
    const i = linea.indexOf('=')
    if (i < 1) return { error: `«${linea.trim()}»: escribe clave = texto` }
    out[linea.slice(0, i).trim()] = linea.slice(i + 1).trim()
  }
  return { etiquetas: out }
}

function Documentos({ sucursal, puedeEditar, avisar }) {
  const [tipo, setTipo] = useState('cierre')
  const [p, setP] = useState(null)
  const [etiquetas, setEtiquetas] = useState('')
  const cargar = useCallback(async () => {
    const r = await api(`${BASE}/${sucursal}/plantillas/${tipo}`).catch(() => null)
    if (r && r.estado === 200) { setP(r.datos); setEtiquetas(aTextoEtiquetas(r.datos.etiquetas)) }
  }, [sucursal, tipo])
  useEffect(() => { cargar() }, [cargar])
  if (!p) return null
  const lineas = (k) => (p[k] || []).join('\n')
  const ponerLineas = (k, v) => setP({ ...p, [k]: v.split('\n') })

  async function enviar(e) {
    e.preventDefault()
    const et = deTextoEtiquetas(etiquetas)
    if (et.error) return avisar({ tipo: 'error', texto: et.error })
    const r = await guardar(`${BASE}/plantillas/${tipo}`, { papel: p.papel, copias: Number(p.copias) || 1, encabezado: p.encabezado, pie: p.pie, secciones: p.secciones, etiquetas: et.etiquetas })
    avisar(r.ok ? { tipo: 'ok', texto: `Documento «${DOCUMENTOS[tipo]}» guardado.` } : { tipo: 'error', texto: r.texto })
    if (r.ok) cargar()
  }

  return (
    <form className="panel bloque" onSubmit={enviar}>
      <h3>Cómo se imprime</h3>
      <p className="chico">Papel, textos y secciones de cada documento. La impresora térmica se usa desde el navegador con el papel que elijas.</p>
      <div className="campos">
        <label>Documento<select value={tipo} onChange={(e) => setTipo(e.target.value)}>{Object.entries(DOCUMENTOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Papel<select value={p.papel} disabled={!puedeEditar} onChange={(e) => setP({ ...p, papel: e.target.value })}>{Object.entries(PAPELES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Copias<input inputMode="numeric" style={{ maxWidth: '5rem' }} value={p.copias} disabled={!puedeEditar} onChange={(e) => setP({ ...p, copias: e.target.value })} /></label>
      </div>
      <div className="campos">
        <label>Encabezado (una línea por renglón, hasta 6)<textarea rows={3} value={lineas('encabezado')} disabled={!puedeEditar} onChange={(e) => ponerLineas('encabezado', e.target.value)} /></label>
        <label>Pie (hasta 6)<textarea rows={3} value={lineas('pie')} disabled={!puedeEditar} onChange={(e) => ponerLineas('pie', e.target.value)} /></label>
      </div>
      <fieldset><legend className="chico">Qué lleva el documento</legend>
        <div className="fila" style={{ flexWrap: 'wrap' }}>
          {Object.entries(SECCIONES).map(([k, v]) => (
            <label key={k} className="casilla chico"><input type="checkbox" checked={p.secciones[k] !== false} disabled={!puedeEditar}
              onChange={(e) => setP({ ...p, secciones: { ...p.secciones, [k]: e.target.checked } })} /> {v}</label>
          ))}
        </div>
      </fieldset>
      <label>Nombres de los campos (opcional; una línea «clave = texto», por ejemplo <code>efectivo.contado = Conteo del cajón</code>)
        <textarea rows={4} value={etiquetas} disabled={!puedeEditar} onChange={(e) => setEtiquetas(e.target.value)} /></label>
      {puedeEditar && <div><button className="primario">Guardar documento</button></div>}
    </form>
  )
}

function Propinas({ sucursal }) {
  const hoy = new Date()
  const [mes, setMes] = useState(`${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}`)
  const [datos, setDatos] = useState(null)
  useEffect(() => {
    api(`${BASE}/${sucursal}/propinas?mes=${mes}`).then((r) => setDatos(r.estado === 200 ? r.datos : null)).catch(() => setDatos(null))
  }, [sucursal, mes])
  return (
    <section className="panel bloque">
      <h3>Propinas del mes</h3>
      <p className="chico">Lo contado en cada turno se reparte entre las personas que trabajaron ese turno, en partes iguales, y se suma por mes.</p>
      <label>Mes<input type="month" value={mes} onChange={(e) => setMes(e.target.value)} /></label>
      {!datos && <p className="chico">No hay datos para ese mes.</p>}
      {datos && (
        <>
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Persona</th><th>Turnos</th><th>Propinas del mes</th></tr></thead>
            <tbody>
              {datos.personas.map((x) => <tr key={x.usuario_id}><td>{x.nombre}</td><td>{x.turnos}</td><td>{pesos(x.total_clp)}</td></tr>)}
              {datos.sin_asignar_clp > 0 && <tr><td className="alerta">Turnos sin personas asignadas</td><td /><td className="alerta">{pesos(datos.sin_asignar_clp)}</td></tr>}
              <tr><td><strong>Total</strong></td><td /><td><strong>{pesos(datos.total_clp)}</strong></td></tr>
            </tbody>
          </table></div>
          {datos.sin_asignar_clp > 0 && <p className="chico alerta">Hay propinas de turnos donde no se anotó quiénes trabajaron: no se pueden repartir hasta corregirlo en el cierre de ese turno.</p>}
          <a href={urlApi(`${BASE}/${sucursal}/propinas?mes=${mes}&formato=csv`)} className="chico">Descargar para Excel</a>
        </>
      )}
    </section>
  )
}
