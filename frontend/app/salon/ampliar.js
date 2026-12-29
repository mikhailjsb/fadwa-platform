'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, ApiCaida } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import {
  COLORES_AMBIENTE, FORMAS, MEDIDA_OBJETO, PLANTILLA_EXPANSION, PLANTILLA_OFICINA_14, TIPOS_OBJETO,
  cambios, colorAmbiente, cuadroUnion, esZona, estadoMesa, lugarLibre, lugarLibreElemento,
  etiquetaMesa, lugaresLibres, mensajeSalon, mesasEnChoque, mesasUnicas, numerarMesas, ordenarSalonFadwa, partesMesasSalon, quitarElemento,
} from '../../lib/salon.js'
import AccionesRapidas from './acciones.js'
import GaleriaAgregar from './galeria.js'
import PlanoSalon from './plano.js'

/**
 * Vista ampliada del plano desde caja: seleccionar mesas con comodidad y, si el rol
 * puede configurar, ordenar el salón (mover, ubicar, juntar, guardar o cancelar).
 */
export default function AmpliarPlano({
  abierto, onCerrar, sucursal, puedeEditar, salonInicial, onGuardado,
  seleccionadas = [], onSeleccionarVista, cuentaDeMesa,
}) {
  const [mesas, setMesas] = useState([])
  const [elementos, setElementos] = useState([])
  const [medidas, setMedidas] = useState({ ancho_cm: PLANTILLA_OFICINA_14.ancho_cm, alto_cm: PLANTILLA_OFICINA_14.alto_cm })
  const [original, setOriginal] = useState(null)
  const [editar, setEditar] = useState(false)
  const [moverFijos, setMoverFijos] = useState(true)
  const [sels, setSels] = useState([])
  const [selFijo, setSelFijo] = useState(null)
  const [variasAlTocar, setVariasAlTocar] = useState(false)
  const [detalleAbierto, setDetalleAbierto] = useState(false)
  const [aviso, setAviso] = useState(null)
  const [ocupado, setOcupado] = useState(false)

  useEffect(() => {
    if (!abierto || !salonInicial) return
    setOriginal(salonInicial)
    setMesas(mesasUnicas(salonInicial.mesas || []))
    setElementos(salonInicial.plano ? salonInicial.plano.elementos : [])
    if (salonInicial.plano) setMedidas({ ancho_cm: salonInicial.plano.ancho_cm, alto_cm: salonInicial.plano.alto_cm })
    setEditar(false)
    setSels([])
    setSelFijo(null)
    setDetalleAbierto(false)
    setAviso(null)
    setMoverFijos(false)
    setVariasAlTocar(false)
  }, [abierto, salonInicial])

  useEffect(() => {
    if (!abierto) return
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const esc = (e) => { if (e.key === 'Escape' && !ocupado) onCerrar() }
    window.addEventListener('keydown', esc)
    return () => { document.body.style.overflow = prev; window.removeEventListener('keydown', esc) }
  }, [abierto, ocupado, onCerrar])

  const plano = useMemo(() => ({ ancho_cm: medidas.ancho_cm, alto_cm: medidas.alto_cm }), [medidas])
  const lista = cambios(original ? original.mesas : [], mesas)
  const planoCambiado = !!original && (!!original.plano
    && (original.plano.ancho_cm !== medidas.ancho_cm || original.plano.alto_cm !== medidas.alto_cm
      || JSON.stringify(original.plano.elementos) !== JSON.stringify(elementos)))
  const sucio = lista.length > 0 || (editar && planoCambiado)
  const sel = sels.length === 1 ? sels[0] : ''
  const elegida = mesas.find((m) => m.mesa_id === sel)
  const elegidas = mesas.filter((m) => sels.includes(m.mesa_id))
  const union = elegidas.length >= 2 ? cuadroUnion(elegidas) : null
  const enChoque = mesasEnChoque(mesas, elementos)
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const { sinUbicar, guardadas } = partesMesasSalon(mesas)
  const fuera = [...sinUbicar, ...guardadas]

  const cambiar = (id, parche) => setMesas((ms) => ms.map((m) => (m.mesa_id === id ? { ...m, ...parche } : m)))
  const tocar = (id, junta) => {
    if (!editar && onSeleccionarVista) {
      onSeleccionarVista(id)
      return
    }
    setSelFijo(null)
    setDetalleAbierto(false)
    setSels((a) => ((junta || variasAlTocar) && editar ? (a.includes(id) ? a.filter((x) => x !== id) : [...a, id]) : [id]))
  }
  const tocarFijo = (i) => { setSels([]); setSelFijo(i); setDetalleAbierto(false); setMoverFijos(true) }
  const fijo = selFijo !== null ? elementos[selFijo] : null
  const zonas = elementos.filter((e) => esZona(e.tipo))
  const cambiarFijo = (i, parche) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...parche } : e)))

  function sacarMesaDelPlano(m) {
    if (m.fusion_de && m.fusion_de.length) return
    cambiar(m.mesa_id, { pos_x: null, pos_y: null })
    setSels([])
    setDetalleAbierto(false)
    setAviso({ tipo: 'ok', texto: `«${m.nombre}» pasó a Mesas sin ubicar. Su QR y su historial se conservan.` })
  }

  const borrarSeleccionFija = useCallback(() => {
    setSelFijo((i) => {
      if (i === null) return null
      setElementos((es) => {
        const nombre = es[i]?.nombre
        const next = quitarElemento(es, i)
        if (nombre) setAviso({ tipo: 'ok', texto: `Se quitó «${nombre}» del plano.` })
        return next
      })
      setDetalleAbierto(false)
      return null
    })
  }, [])

  useEffect(() => {
    if (!abierto || !editar) return undefined
    function tecla(e) {
      if (e.key !== 'Delete' && e.key !== 'Backspace') return
      const t = e.target
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
      if (selFijo === null) return
      e.preventDefault()
      borrarSeleccionFija()
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [abierto, editar, selFijo, borrarSeleccionFija])

  async function llamar(metodo, ruta, cuerpo) {
    setOcupado(true)
    setAviso(null)
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/salon${ruta}`, { metodo, cuerpo })
      if (r.estado !== 200) { setAviso({ tipo: 'error', texto: mensajeSalon(r.estado, r.datos) }); return null }
      return r.datos
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
      return null
    } finally {
      setOcupado(false)
    }
  }

  async function guardar() {
    if (planoCambiado) {
      const p = await llamar('PUT', '/plano', { ancho_cm: medidas.ancho_cm, alto_cm: medidas.alto_cm, elementos })
      if (!p) return
    }
    if (lista.length) {
      const m = await llamar('PUT', '/mesas', { mesas: lista })
      if (!m) return
    }
    setAviso({ tipo: 'ok', texto: 'Plano guardado. La caja ya lo ve así.' })
    setEditar(false)
    if (onGuardado) await onGuardado()
  }

  function descartar() {
    if (!original) return
    setMesas(mesasUnicas(original.mesas || []))
    setElementos(original.plano ? original.plano.elementos : [])
    if (original.plano) setMedidas({ ancho_cm: original.plano.ancho_cm, alto_cm: original.plano.alto_cm })
    setSels([])
    setSelFijo(null)
    setEditar(false)
    setAviso(null)
  }

  async function agregarMesa() {
    const pos = lugarLibre(puestas, elementos, plano, 80, 80)
    const nueva = await llamar('POST', '/mesas', { ...pos, ancho_cm: 80, alto_cm: 80, forma: 'cuadrada', asientos: 2 })
    if (!nueva) return
    setOriginal((o) => ({ ...o, mesas: [...(o.mesas || []), nueva] }))
    setMesas((ms) => [...ms, nueva])
    setSels([nueva.mesa_id])
    setAviso({ tipo: 'ok', texto: `Sumé «${nueva.nombre}», la siguiente en orden. Arrástrala y pulsa «Guardar».` })
  }

  async function agregarVarias(n = 4) {
    const lugares = lugaresLibres(n, puestas, elementos, plano)
    const r = await llamar('POST', '/mesas/lote', { mesas: lugares.map((p) => ({ ...p, ancho_cm: 80, alto_cm: 80, forma: 'cuadrada', asientos: 2 })) })
    if (!r) return
    setOriginal((o) => ({ ...o, mesas: [...(o.mesas || []), ...r.creadas] }))
    setMesas((ms) => [...ms, ...r.creadas])
    setSels(r.creadas.map((m) => m.mesa_id))
    setAviso({ tipo: 'ok', texto: `Sumé ${r.creadas.length} mesas en orden (${r.creadas.map((m) => m.nombre).join(', ')}). Arrástralas y pulsa «Guardar».` })
  }

  async function juntar() {
    const r = await llamar('POST', '/mesas/fusionar', { mesa_ids: sels })
    if (!r) return
    setAviso({ tipo: 'ok', texto: `Quedó «${r.mesa.nombre}» con ${r.mesa.asientos} asientos.` })
    setSels([r.mesa.mesa_id])
    if (onGuardado) await onGuardado()
  }

  async function separar() {
    const r = await llamar('POST', `/mesas/${elegida.mesa_id}/separar`)
    if (!r) return
    setAviso({ tipo: 'ok', texto: 'Las mesas volvieron a su lugar.' })
    setSels([])
    if (onGuardado) await onGuardado()
  }

  if (!abierto || !salonInicial || !salonInicial.plano) return null

  const idsVista = editar ? sels : seleccionadas

  return (
    <div className="modal-plano" role="dialog" aria-modal="true" aria-labelledby="titulo-ampliar-plano" data-testid="ampliar-plano"
      onMouseDown={(e) => { if (e.target === e.currentTarget && !ocupado && !sucio) onCerrar() }}>
      <div className="modal-plano-panel">
        <div className="modal-plano-cabecera">
          <h2 id="titulo-ampliar-plano">{editar ? 'Ordenar salón' : 'Plano ampliado'}</h2>
          {puedeEditar && !editar && <button className="primario" onClick={() => setEditar(true)} data-testid="ordenar-salon-editar">Ordenar salón</button>}
          {editar && <>
            <button onClick={agregarMesa} disabled={ocupado}>+ Mesa</button>
            <button onClick={() => agregarVarias(4)} disabled={ocupado}>+ 4 mesas</button>
            <button onClick={() => setMesas(numerarMesas(mesas))} disabled={ocupado}>Numerar</button>
            <button className="primario" onClick={guardar} disabled={ocupado || !sucio} data-testid="guardar-plano-modal">Guardar</button>
            <button onClick={descartar} disabled={ocupado}>{sucio ? 'Cancelar cambios' : 'Salir de edición'}</button>
          </>}
          <button onClick={() => { if (sucio && !window.confirm('Hay cambios sin guardar. ¿Cerrar de todas formas?')) return; descartar(); onCerrar() }} disabled={ocupado} data-testid="cerrar-ampliar-plano">Cerrar</button>
        </div>
        {aviso && <div className={`aviso ${aviso.tipo === 'error' ? 'error' : 'ok'}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {editar && <p className="chico salon-ayuda">Toca una mesa, ambiente u objeto: lápiz para editar, basurero para quitar (las mesas van a «Mesas sin ubicar» sin perder el QR). {enChoque.size > 0 && <strong className="salon-alerta">Hay {enChoque.size} mesas en choque.</strong>}</p>}
        {!editar && <p className="chico salon-ayuda">Toca una mesa para abrirla en caja. {puedeEditar ? 'Pulsa «Ordenar salón» para mover, ubicar o juntar mesas.' : 'Para cambiar la distribución pide a administración.'}</p>}

        <div className="modal-plano-cuerpo">
          <div className="plano-envoltorio">
            {editar && elegida && (
              <AccionesRapidas
                titulo={elegida.nombre}
                editando={detalleAbierto}
                onEditar={() => setDetalleAbierto((v) => !v)}
                onBorrar={() => sacarMesaDelPlano(elegida)}
                disabled={ocupado || !!(elegida.fusion_de && elegida.fusion_de.length)}
                borrarTitulo="Sacar del plano hacia Mesas sin ubicar. El QR y el historial se conservan."
                borrarLabel={`Sacar ${elegida.nombre} hacia Mesas sin ubicar`}
              />
            )}
            {editar && fijo && (
              <AccionesRapidas
                titulo={fijo.nombre}
                editando={detalleAbierto}
                onEditar={() => setDetalleAbierto((v) => !v)}
                onBorrar={borrarSeleccionFija}
                disabled={ocupado}
                borrarTitulo={esZona(fijo.tipo) ? 'Quitar este ambiente del plano' : 'Quitar este objeto del plano'}
                borrarLabel={`Quitar ${fijo.nombre} del plano`}
              />
            )}
            <div className="plano-contenedor">
              <PlanoSalon plano={plano} mesas={mesas} elementos={elementos} seleccionadas={idsVista}
                seleccionElemento={selFijo}
                onSeleccionar={tocar} onSeleccionarElemento={editar ? tocarFijo : undefined}
                editable={editar} editarFijos={editar && moverFijos}
                onMoverMesa={(id, pos) => cambiar(id, pos)}
                onMoverElemento={(i, pos) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...pos } : e)))}
                onRedimensionarMesa={(id, parche) => cambiar(id, parche)}
                onRedimensionarElemento={(i, parche) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...parche } : e)))} />
            </div>
            {zonas.length > 0 && (
              <ul className="leyenda leyenda-ambientes chico" aria-label="Ambientes">
                {zonas.map((z, i) => {
                  const c = colorAmbiente(z.color || (z.tipo === 'zona_espera' ? 'teal_claro' : 'salvia'))
                  return <li key={`${z.nombre}-${i}`}><i className="l-ambiente" style={{ background: c.fill, borderColor: c.stroke }} /> {z.nombre}</li>
                })}
              </ul>
            )}
          </div>

          <aside className="salon-lateral">
            <section className="bandeja-mesas" data-testid="bandeja-sin-ubicar">
              <h3>Mesas sin ubicar</h3>
              {sinUbicar.length === 0 && <p className="chico">Todas las mesas activas están en el plano.</p>}
              {sinUbicar.length > 0 && (
                <div className="grilla">
                  {sinUbicar.map((m) => (
                    <button key={m.mesa_id} type="button" className={`mesa ${estadoMesa(m) === 'ocupada' ? 'ocupada' : ''}`}
                      disabled={ocupado || (editar ? false : !cuentaDeMesa)}
                      onClick={() => {
                        if (editar) {
                          const p = lugarLibre(puestas, elementos, plano, m.ancho_cm || 80, m.alto_cm || 80)
                          cambiar(m.mesa_id, { activa: true, pos_x: p.pos_x, pos_y: p.pos_y })
                          setSels([m.mesa_id])
                        } else if (onSeleccionarVista) onSeleccionarVista(m.mesa_id)
                      }}>
                      <strong>{etiquetaMesa(m)}</strong>
                      <span className="chico">{editar ? 'Poner en el salón' : (m.cuenta_id ? `Saldo ${pesos(m.saldo_clp)}` : 'Abrir')}</span>
                    </button>
                  ))}
                </div>
              )}
            </section>
            {guardadas.length > 0 && (
              <section className="bandeja-mesas" data-testid="bandeja-guardadas">
                <h3>Mesas guardadas</h3>
                <div className="grilla">
                  {guardadas.map((m) => (
                    <button key={m.mesa_id} type="button" className="mesa"
                      disabled={ocupado || !editar}
                      onClick={() => {
                        if (!editar) return
                        const p = lugarLibre(puestas, elementos, plano, m.ancho_cm || 80, m.alto_cm || 80)
                        cambiar(m.mesa_id, { activa: true, pos_x: p.pos_x, pos_y: p.pos_y })
                        setSels([m.mesa_id])
                      }}>
                      <strong>{etiquetaMesa(m)}</strong>
                      <span className="chico">{editar ? 'Poner en el salón' : 'Guardada'}</span>
                    </button>
                  ))}
                </div>
              </section>
            )}

            {editar && elegida && detalleAbierto && (
              <section className="panel salon-editor" data-testid="detalle-mesa">
                <h3>{elegida.nombre}</h3>
                <label>Nombre<input value={elegida.nombre} maxLength={40} onChange={(e) => cambiar(elegida.mesa_id, { nombre: e.target.value })} /></label>
                <div className="fila">
                  <label>Forma<select value={elegida.forma} onChange={(e) => cambiar(elegida.mesa_id, { forma: e.target.value })}>{FORMAS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
                  <label>Asientos<input type="number" min={1} max={30} value={elegida.asientos} onChange={(e) => cambiar(elegida.mesa_id, { asientos: Math.min(Math.max(Number(e.target.value) || 1, 1), 30) })} /></label>
                </div>
                <div className="fila">
                  <label>Ancho (cm)<input type="number" min={30} max={400} step={10} value={elegida.ancho_cm} onChange={(e) => cambiar(elegida.mesa_id, { ancho_cm: Math.min(Math.max(Number(e.target.value) || 30, 30), 400) })} /></label>
                  <label>Largo (cm)<input type="number" min={30} max={400} step={10} value={elegida.alto_cm} onChange={(e) => cambiar(elegida.mesa_id, { alto_cm: Math.min(Math.max(Number(e.target.value) || 30, 30), 400) })} /></label>
                </div>
                {elegida.fusion_de && elegida.fusion_de.length > 0 && (
                  <button onClick={separar} disabled={ocupado || sucio || !!elegida.cuenta_id}>Separar las {elegida.fusion_de.length} mesas</button>)}
              </section>
            )}

            {editar && elegidas.length > 1 && (
              <section className="panel">
                <h3>{elegidas.length} mesas elegidas</h3>
                <p className="chico">{elegidas.map((m) => m.nombre).join(' · ')}</p>
                {!union.cabe && <p className="salon-alerta">Quedan muy separadas (máximo 4 m).</p>}
                <button className="primario" onClick={juntar} disabled={ocupado || sucio || !union.cabe || elegidas.some((m) => m.cuenta_id)}>Juntar</button>
                <button onClick={() => setSels([])}>Quitar selección</button>
              </section>
            )}

            {editar && fijo && detalleAbierto && (
              <section className="panel salon-editor" data-testid="panel-fijo">
                <h3>{esZona(fijo.tipo) ? 'Ambiente' : 'Objeto'}</h3>
                <label>Nombre<input value={fijo.nombre} maxLength={60} onChange={(e) => cambiarFijo(selFijo, { nombre: e.target.value })} /></label>
                <div className="colores-ambiente" role="group" aria-label="Color">
                  {COLORES_AMBIENTE.map((c) => (
                    <button key={c.id} type="button" className={`swatch ${fijo.color === c.id ? 'activo' : ''}`}
                      title={c.nombre} style={{ background: c.fill, borderColor: c.stroke }}
                      onClick={() => cambiarFijo(selFijo, { color: c.id })} />
                  ))}
                </div>
                <div className="fila">
                  <label>Ancho (cm)<input type="number" min={10} max={2000} step={10} value={fijo.ancho}
                    onChange={(e) => cambiarFijo(selFijo, { ancho: Math.min(Math.max(Number(e.target.value) || 10, 10), 2000) })} /></label>
                  <label>Largo (cm)<input type="number" min={10} max={2000} step={10} value={fijo.alto}
                    onChange={(e) => cambiarFijo(selFijo, { alto: Math.min(Math.max(Number(e.target.value) || 10, 10), 2000) })} /></label>
                </div>
                <div className="fila" role="group" aria-label="Girar">
                  <button type="button" onClick={() => cambiarFijo(selFijo, { rotacion: ((fijo.rotacion || 0) + 345) % 360 })}>↺ 15°</button>
                  <button type="button" onClick={() => cambiarFijo(selFijo, { rotacion: ((fijo.rotacion || 0) + 15) % 360 })}>↻ 15°</button>
                  <button type="button" onClick={() => cambiarFijo(selFijo, { rotacion: ((fijo.rotacion || 0) + 90) % 360 })}>90°</button>
                </div>
                <button type="button" className="peligro" data-testid="panel-borrar-fijo"
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={(e) => { e.preventDefault(); e.stopPropagation(); borrarSeleccionFija() }}>
                  Quitar del plano
                </button>
              </section>
            )}

            {editar && (
              <section className="panel" data-testid="panel-agregar-modal">
                <h3>Agregar</h3>
                <GaleriaAgregar disabled={ocupado} onElegir={(item) => {
                  if (item.clase === 'zona') {
                    const pos = lugarLibreElemento(elementos, plano, item.ancho, item.alto, { comoZona: true })
                    setElementos((es) => [...es, { tipo: item.nombre === 'Área de espera' ? 'zona_espera' : 'zona', nombre: item.nombre, color: item.color, rotacion: 0, ancho: item.ancho, alto: item.alto, ...pos }])
                    setSelFijo(elementos.length)
                    setMoverFijos(true)
                    setDetalleAbierto(true)
                    return
                  }
                  if (item.clase === 'objeto') {
                    const [ancho, alto] = MEDIDA_OBJETO[item.tipo] || [80, 80]
                    const pos = lugarLibreElemento(elementos, plano, ancho, alto)
                    const nombre = item.nombre || (TIPOS_OBJETO.find(([t]) => t === item.tipo) || [item.tipo, item.tipo])[1]
                    const color = (item.tipo === 'meson_l' || item.tipo === 'meson_barra' || item.tipo === 'meson') ? 'menta' : 'crema'
                    setElementos((es) => [...es, { tipo: item.tipo, nombre, ancho, alto, rotacion: 0, color, ...pos }])
                    setSelFijo(elementos.length)
                    setMoverFijos(true)
                    setDetalleAbierto(true)
                    return
                  }
                  if (item.clase === 'mesa') {
                    const pos = lugarLibre(puestas, elementos, plano, item.ancho_cm, item.alto_cm)
                    llamar('POST', '/mesas', { ...pos, ancho_cm: item.ancho_cm, alto_cm: item.alto_cm, forma: item.forma, asientos: item.asientos }).then((nueva) => {
                      if (!nueva) return
                      setOriginal((o) => ({ ...o, mesas: [...(o.mesas || []), nueva] }))
                      setMesas((ms) => [...ms, nueva])
                      setSels([nueva.mesa_id])
                      setDetalleAbierto(true)
                    })
                  }
                }} />
                <label className="casilla"><input type="checkbox" checked={variasAlTocar} onChange={(e) => setVariasAlTocar(e.target.checked)} /> Elegir varias mesas</label>
                <label className="casilla"><input type="checkbox" checked={moverFijos} onChange={(e) => setMoverFijos(e.target.checked)} /> Arrastrar ambientes y objetos</label>
                <button type="button" className="primario" data-testid="ordenar-salon-fadwa-modal" onClick={() => {
                  const r = ordenarSalonFadwa(mesas, PLANTILLA_OFICINA_14)
                  setMedidas(r.medidas); setElementos(r.elementos); setMesas(r.mesas); setSelFijo(null); setSels([])
                  setAviso({ tipo: 'ok', texto: `Salón ordenado como «${PLANTILLA_OFICINA_14.nombre}». Guarda para aplicar.` })
                }}>Ordenar salón Fadwa</button>
                <button type="button" onClick={() => { setMedidas({ ancho_cm: PLANTILLA_OFICINA_14.ancho_cm, alto_cm: PLANTILLA_OFICINA_14.alto_cm }); setElementos(PLANTILLA_OFICINA_14.elementos.map((e) => ({ ...e }))) }}>Cargar plano Oficina 14 (solo mobiliario)</button>
                <button type="button" onClick={() => { setMedidas({ ancho_cm: PLANTILLA_EXPANSION.ancho_cm, alto_cm: PLANTILLA_EXPANSION.alto_cm }); setElementos(PLANTILLA_EXPANSION.elementos.map((e) => ({ ...e }))) }}>Proyección expansión (Of. 13 + 14 / Patio)</button>
                <p className="chico">{puestas.length} mesas · local {medidas.ancho_cm / 100} × {medidas.alto_cm / 100} m · {fuera.length} fuera</p>
              </section>
            )}
          </aside>
        </div>
      </div>
    </div>
  )
}
