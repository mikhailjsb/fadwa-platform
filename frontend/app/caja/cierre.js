'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { NIVEL, aplicarSugerencias, formularioDesdeEstado, lineasCierre, medidasPapel, partidasCambiadas } from '../../lib/cierre.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'

const BASE = '/cafeteria/cierre'
const TITULO_GRUPO = { tarjeta: 'Voucher de Getnet', propina: 'Propinas', tercero: 'De terceros fuera del POS (Fundación)', transferencia: 'Transferencias', otro: 'Otros' }
const AYUDA_GRUPO = {
  tarjeta: 'Copia los montos tal como salen en el voucher del cierre de la terminal. El sistema comprueba que sumen y que coincidan con lo cobrado.',
  propina: 'Las propinas no son venta: se reparten entre quienes trabajaron el turno.',
  tercero: 'Lo de la Fundación que se vende en el POS ya se calcula solo. Aquí va solo lo que se cobró fuera del sistema; se rinde aparte.',
}

/** Datos del cierre del turno: voucher de Getnet, propinas, Fundación, personas del turno y evidencia. El sistema valida solo. */
export function DatosCierre({ sucursal, turnoId, roles }) {
  const [estado, setEstado] = useState(null)
  const [valores, setValores] = useState({})
  const [nota, setNota] = useState('')
  const [personal, setPersonal] = useState([])
  const [personas, setPersonas] = useState([])
  const [plantilla, setPlantilla] = useState(null)
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  const [problemas, setProblemas] = useState([])
  const [ocupado, setOcupado] = useState(false)
  const [leidos, setLeidos] = useState([])   // ítems que el voucher llenó solos: hay que confirmarlos
  const archivo = useRef(null)
  const edita = roles.includes('caja') || roles.includes('administracion')

  const cargar = useCallback(async () => {
    if (!turnoId) return
    try {
      const r = await api(`${BASE}/turnos/${encodeURIComponent(turnoId)}`)
      if (r.estado === 200) { setEstado(r.datos); setValores(formularioDesdeEstado(r.datos)); setPersonas(r.datos.personas.map((p) => p.usuario_id)) }
      else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch { setAviso({ tipo: 'error', texto: 'Sin conexión con el sistema.' }) }
  }, [turnoId])

  useEffect(() => { cargar() }, [cargar])
  useEffect(() => {
    if (!sucursal) return
    api(`${BASE}/${sucursal}/personal`).then((r) => r.estado === 200 && setPersonal(r.datos)).catch(() => {})
    api(`${BASE}/${sucursal}/plantillas/cierre`).then((r) => r.estado === 200 && setPlantilla(r.datos)).catch(() => {})
  }, [sucursal])

  if (!estado) return aviso.texto ? <div className={`aviso ${aviso.tipo}`} role="alert">{aviso.texto}</div> : <p className="chico">Cargando el cierre…</p>

  const cambios = partidasCambiadas(valores, estado)
  const personasCambiaron = JSON.stringify([...personas].sort()) !== JSON.stringify(estado.personas.map((p) => p.usuario_id).sort())
  const grupos = ['tarjeta', 'propina', 'tercero', 'transferencia', 'otro']
    .map((g) => [g, estado.conceptos.filter((c) => c.grupo === g)]).filter(([, lista]) => lista.length)

  async function guardar() {
    setProblemas([])
    if (cambios.problemas.length) return setProblemas(cambios.problemas)
    if (cambios.corrige && nota.trim().length < 5) return setProblemas(['Cambiaste algo que ya estaba anotado: escribe el motivo (mínimo 5 letras).'])
    setOcupado(true)
    try {
      if (cambios.partidas.length) {
        const origen = cambios.partidas.some((p) => estado.conceptos.find((c) => c.concepto_id === p.concepto_id)?.grupo === 'tarjeta') ? 'voucher' : 'manual'
        const r = await api(`${BASE}/turnos/${encodeURIComponent(turnoId)}/partidas`, { metodo: 'PUT', cuerpo: { partidas: cambios.partidas, nota: nota.trim() || null, origen } })
        if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
      if (personasCambiaron) {
        const r = await api(`${BASE}/turnos/${encodeURIComponent(turnoId)}/personas`, { metodo: 'PUT', cuerpo: { usuario_ids: personas } })
        if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      }
      setNota('')
      setLeidos([])
      setAviso({ tipo: 'ok', texto: 'Datos del cierre guardados.' })
      await cargar()
    } catch { setAviso({ tipo: 'error', texto: 'Sin conexión: no se guardó. Vuelve a intentarlo.' }) } finally { setOcupado(false) }
  }

  async function subir(e) {
    const f = e.target.files && e.target.files[0]
    if (!f) return
    setOcupado(true)
    setAviso({ tipo: '', texto: 'Guardando la foto y leyendo el voucher…' })
    const datos = new FormData()
    datos.append('archivo', f)
    try {
      const r = await fetch(urlApi(`${BASE}/turnos/${encodeURIComponent(turnoId)}/leer-voucher`), { method: 'POST', body: datos, credentials: 'include' })
      const cuerpo = await r.json().catch(() => ({}))
      if (r.status !== 200) return setAviso({ tipo: 'error', texto: mensajeError(r.status, cuerpo) })
      const nuevo = await api(`${BASE}/turnos/${encodeURIComponent(turnoId)}`)
      if (nuevo.estado === 200) {
        setEstado(nuevo.datos)
        const base = formularioDesdeEstado(nuevo.datos)
        if (cuerpo.leido && cuerpo.partidas.length) {
          const { valores: conLeido, ids } = aplicarSugerencias(base, cuerpo.partidas)
          setValores(conLeido)
          setLeidos(ids)
        } else setValores(base)
      }
      const avisos = (cuerpo.avisos || []).join(' ')
      setAviso(cuerpo.leido
        ? { tipo: avisos ? 'error' : 'ok', texto: `Guardé la foto tal cual y leí el voucher: revisa los montos marcados y confirma con «Guardar datos del cierre». ${avisos}`.trim() }
        : { tipo: 'error', texto: avisos || 'La foto quedó guardada.' })
    } catch { setAviso({ tipo: 'error', texto: 'Sin conexión: no se subió la foto.' }) } finally { setOcupado(false); if (archivo.current) archivo.current.value = '' }
  }

  const medidas = medidasPapel(plantilla && plantilla.papel)
  const lineas = plantilla ? lineasCierre(estado, plantilla, pesos) : []
  const campo = (id, k, v) => setValores((x) => ({ ...x, [id]: { ...x[id], [k]: v } }))

  return (
    <section className="panel bloque" data-testid="datos-cierre">
      <h2>Datos del cierre</h2>
      <p className="chico">El sistema ya calculó lo que cobró. Aquí solo anotas lo que no sabe (voucher de Getnet, propinas, Fundación) y quiénes trabajaron; él revisa que todo cuadre.</p>
      {aviso.texto && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
      <div className="tabla-scroll"><table className="tabla">
        <tbody>
          <tr><td>Efectivo: fondo {pesos(estado.efectivo.fondo_inicial_clp)} + ventas {pesos(estado.efectivo.ventas_efectivo_clp)}</td><td><strong>Debería haber {pesos(estado.efectivo.esperado_clp)}</strong></td></tr>
          <tr><td>Tarjeta según el sistema ({estado.tarjeta.sistema_cantidad} operaciones)</td><td><strong>{pesos(estado.tarjeta.sistema_clp)}</strong></td></tr>
          <tr><td>Transferencias según el sistema</td><td><strong>{pesos(estado.transferencia.sistema_clp)}</strong></td></tr>
          {estado.terceros.filter((t) => t.titular_id && t.monto_clp > 0).map((t) => (
            <tr key={t.titular_id}><td>{t.nombre}: se rinde aparte, no es venta de Fadwa</td><td><strong>{pesos(t.monto_clp)}</strong></td></tr>
          ))}
          <tr><td>Venta según caja (efectivo + tarjeta + transferencias)</td><td><strong>{pesos(estado.planilla.venta_segun_caja_clp)}</strong></td></tr>
          {estado.planilla.fundacion_clp > 0 && <tr><td>Venta propia de Fadwa (sin lo de terceros)</td><td><strong>{pesos(estado.planilla.venta_propia_clp)}</strong></td></tr>}
        </tbody>
      </table></div>
      {grupos.map(([g, lista]) => (
        <fieldset key={g} className="panel" style={{ border: '1px dashed var(--line)' }}>
          <legend>{TITULO_GRUPO[g]}</legend>
          {AYUDA_GRUPO[g] && <p className="chico">{AYUDA_GRUPO[g]}</p>}
          <div className="campos">
            {lista.map((c) => (
              <div key={c.concepto_id} className="fila">
                <label>{c.nombre} $<input inputMode="numeric" disabled={!edita} value={(valores[c.concepto_id] || {}).monto || ''} onChange={(e) => campo(c.concepto_id, 'monto', e.target.value)}
                  style={leidos.includes(c.concepto_id) ? { background: '#fff6d6', outline: '2px solid #b69143' } : undefined} data-leido={leidos.includes(c.concepto_id) ? 'si' : undefined} /></label>
                {c.con_cantidad && <label>N.º<input inputMode="numeric" disabled={!edita} style={{ maxWidth: '5rem' }} value={(valores[c.concepto_id] || {}).cantidad || ''} onChange={(e) => campo(c.concepto_id, 'cantidad', e.target.value)} /></label>}
              </div>
            ))}
          </div>
          {g === 'tarjeta' && (
            <div className="fila">
              <label>Foto o PDF del voucher: se guarda tal cual y el sistema lo lee para proponerte los montos
                <input type="file" ref={archivo} accept="image/jpeg,image/png,image/webp,application/pdf" capture="environment" disabled={!edita || ocupado} onChange={subir} data-testid="subir-voucher" />
              </label>
              {estado.evidencias.map((v) => (
                <a key={v.evidencia_id} href={urlApi(`${BASE}/turnos/${encodeURIComponent(turnoId)}/evidencias/${v.evidencia_id}`)} target="_blank" rel="noopener noreferrer" className="chico">{v.nombre}</a>
              ))}
            </div>
          )}
        </fieldset>
      ))}
      <fieldset className="panel" style={{ border: '1px dashed var(--line)' }}>
        <legend>Quiénes trabajaron este turno</legend>
        <p className="chico">Las propinas del mes se reparten entre las personas de cada turno.</p>
        <div className="fila" style={{ flexWrap: 'wrap' }}>
          {personal.map((p) => (
            <label key={p.usuario_id} className="casilla chico">
              <input type="checkbox" disabled={!edita} checked={personas.includes(p.usuario_id)}
                onChange={(e) => setPersonas((xs) => (e.target.checked ? [...xs, p.usuario_id] : xs.filter((x) => x !== p.usuario_id)))} /> {p.nombre}
            </label>
          ))}
        </div>
      </fieldset>
      {estado.validaciones.length > 0 && (
        <ul className="lista" data-testid="validaciones-cierre">
          {estado.validaciones.map((v) => (
            <li key={v.codigo} className={v.nivel === 'ok' ? '' : v.nivel === 'error' ? 'alerta' : 'chico alerta'}><strong>{NIVEL[v.nivel]}:</strong> {v.texto}</li>
          ))}
        </ul>
      )}
      {cambios.corrige && (
        <label>Motivo de la corrección (obligatorio: cambiaste algo ya anotado)<input value={nota} maxLength={500} onChange={(e) => setNota(e.target.value)} /></label>
      )}
      {problemas.length > 0 && <ul className="chico alerta" role="alert">{problemas.map((p) => <li key={p}>{p}</li>)}</ul>}
      <div className="fila no-imprimir">
        {edita && <button className="primario" disabled={ocupado || (!cambios.partidas.length && !personasCambiaron)} onClick={guardar}>Guardar datos del cierre</button>}
        <button type="button" disabled={!plantilla} onClick={() => imprimirConClase('imprime-cierre')} data-testid="imprimir-cierre">Imprimir el cierre ({plantilla ? medidas.pagina.replace(' auto', '') : '…'})</button>
      </div>
      {estado.correcciones > 0 && <p className="chico">Este cierre tiene {estado.correcciones} corrección(es): el historial completo queda guardado.</p>}
      {plantilla && (
        <div className="cierre-imprimible" style={{ width: medidas.ancho, fontSize: medidas.letra }} data-papel={plantilla.papel} data-testid="cierre-imprimible">
          <style>{`@media print { @page { size: ${medidas.pagina}; margin: ${medidas.margen}; } }`}</style>
          {Array.from({ length: plantilla.copias || 1 }).map((_, n) => (
            <div key={n} className="cierre-copia">
              {lineas.map((l, i) => {
                if (l.t === 'sep') return <hr key={i} />
                if (l.t === 'titulo') return <div key={i} style={{ fontWeight: 700, marginTop: '1mm' }}>{l.a}</div>
                if (l.t === 'firma') return <div key={i} style={{ marginTop: '9mm', borderTop: '1px solid #000', textAlign: 'center' }}>{l.a}</div>
                if (l.t === 'texto') return <div key={i} style={{ textAlign: l.centro ? 'center' : 'left', fontWeight: l.fuerte ? 700 : 400 }}>{l.a}</div>
                return <div key={i} style={{ display: 'flex', justifyContent: 'space-between', gap: '2mm' }}><span>{l.a}</span><span>{l.b}</span></div>
              })}
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
