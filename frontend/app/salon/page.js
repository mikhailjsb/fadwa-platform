'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, ApiCaida } from '../../lib/api.js'
import { Barra, useAmbito } from '../../lib/ambito.js'
import { pesos } from '../../lib/formato.js'
import { FORMAS, PLANTILLA_OFICINA_14, cambios, cuadroUnion, estadoMesa, lugarLibre, lugaresLibres, mensajeSalon, mesasEnChoque, numerarMesas } from '../../lib/salon.js'
import PlanoSalon from './plano.js'

// Plano del salón: ver cómo está el local y, quien lo administra, ubicar y mover las mesas (eventos) y guardar distribuciones.
export default function Salon() {
  const { ambito, sucursal, setSucursal, error: errorAmbito, salir } = useAmbito()
  const [datos, setDatos] = useState(null)
  const [mesas, setMesas] = useState([])
  const [elementos, setElementos] = useState([])
  const [medidas, setMedidas] = useState({ ancho_cm: 450, alto_cm: 900 })
  const [editar, setEditar] = useState(false)
  const [moverFijos, setMoverFijos] = useState(false)
  const [sels, setSels] = useState([])
  const [variasAlTocar, setVariasAlTocar] = useState(false)
  const [cuantas, setCuantas] = useState(4)
  const [aviso, setAviso] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [nombreDist, setNombreDist] = useState('')
  const [distElegida, setDistElegida] = useState('')
  const puedeEditar = !!ambito && ['administracion', 'gerencia'].some((r) => ambito.roles.includes(r))

  const cargar = useCallback(async (conservar = false) => {
    if (!sucursal) return
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/salon`)
      if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeSalon(r.estado, r.datos) })
      setDatos(r.datos)
      if (!conservar) {
        setMesas(r.datos.mesas)
        setElementos(r.datos.plano ? r.datos.plano.elementos : [])
        if (r.datos.plano) setMedidas({ ancho_cm: r.datos.plano.ancho_cm, alto_cm: r.datos.plano.alto_cm })
      }
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
    }
  }, [sucursal])
  useEffect(() => { cargar() }, [cargar])

  const plano = useMemo(() => ({ ancho_cm: medidas.ancho_cm, alto_cm: medidas.alto_cm }), [medidas])
  const lista = cambios(datos ? datos.mesas : [], mesas)
  const planoCambiado = !!datos && (!datos.plano
    || datos.plano.ancho_cm !== medidas.ancho_cm || datos.plano.alto_cm !== medidas.alto_cm || JSON.stringify(datos.plano.elementos) !== JSON.stringify(elementos))
  const sucio = lista.length > 0 || (editar && planoCambiado && !!datos && !!datos.plano)
  const sel = sels.length === 1 ? sels[0] : ''
  const elegida = mesas.find((m) => m.mesa_id === sel)
  const elegidas = mesas.filter((m) => sels.includes(m.mesa_id))
  const union = elegidas.length >= 2 ? cuadroUnion(elegidas) : null
  const setSel = (id) => setSels(id ? [id] : [])
  const tocar = (id, junta) => setSels((a) => ((junta || variasAlTocar) && editar ? (a.includes(id) ? a.filter((x) => x !== id) : [...a, id]) : [id]))
  const enChoque = mesasEnChoque(mesas, elementos)
  const puestas = mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const fuera = mesas.filter((m) => (m.activa === false || m.pos_x === null || m.pos_x === undefined) && !m.fusionada_en && !(m.activa === false && m.fusion_de && m.fusion_de.length))

  const cambiar = (id, parche) => setMesas((ms) => ms.map((m) => (m.mesa_id === id ? { ...m, ...parche } : m)))

  async function llamar(metodo, ruta, cuerpo, ok) {
    setOcupado(true)
    setAviso(null)
    try {
      const r = await api(`/cafeteria/sucursales/${sucursal}/salon${ruta}`, { metodo, cuerpo })
      if (r.estado !== 200) { setAviso({ tipo: 'error', texto: mensajeSalon(r.estado, r.datos) }); return null }
      if (ok) setAviso({ tipo: 'ok', texto: ok })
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
    await cargar()
  }

  async function agregarMesa() {
    const base = { ancho_cm: 80, alto_cm: 80 }
    const pos = lugarLibre(puestas, elementos, plano, base.ancho_cm, base.alto_cm)
    const nueva = await llamar('POST', '/mesas', { ...pos, ...base, forma: 'cuadrada', asientos: 2 }, null)
    if (!nueva) return
    setDatos((d) => ({ ...d, mesas: [...d.mesas, nueva] }))
    setMesas((ms) => [...ms, nueva])
    setSel(nueva.mesa_id)
  }

  async function agregarVarias() {
    const n = Math.min(Math.max(Number(cuantas) || 1, 1), 20)
    const lugares = lugaresLibres(n, puestas, elementos, plano)
    const r = await llamar('POST', '/mesas/lote', { mesas: lugares.map((p) => ({ ...p, ancho_cm: 80, alto_cm: 80, forma: 'cuadrada', asientos: 2 })) }, null)
    if (!r) return
    setDatos((d) => ({ ...d, mesas: [...d.mesas, ...r.creadas] }))
    setMesas((ms) => [...ms, ...r.creadas])
    setSels(r.creadas.map((m) => m.mesa_id))
    setAviso({ tipo: 'ok', texto: `Agregué ${r.creadas.length} mesas. Arrástralas a su lugar y pulsa «Guardar».` })
  }

  async function juntar() {
    const r = await llamar('POST', '/mesas/fusionar', { mesa_ids: sels }, null)
    if (!r) return
    setAviso({ tipo: 'ok', texto: `Quedó «${r.mesa.nombre}» con ${r.mesa.asientos} asientos. Para deshacerlo, elígela y pulsa «Separar».` })
    setSels([r.mesa.mesa_id])
    await cargar()
  }

  async function separar() {
    const r = await llamar('POST', `/mesas/${elegida.mesa_id}/separar`, undefined, null)
    if (!r) return
    setAviso({ tipo: 'ok', texto: 'Las mesas volvieron a su lugar.' })
    setSels([])
    await cargar()
  }

  async function guardarDistribucion() {
    const d = await llamar('POST', '/distribuciones', { nombre: nombreDist.trim() }, null)
    if (!d) return
    setAviso({ tipo: 'ok', texto: d.reemplazo ? `Se actualizó «${d.nombre}».` : `Guardé «${d.nombre}»: ${d.mesas} mesas.` })
    setNombreDist('')
    await cargar(true)
  }

  async function aplicarDistribucion() {
    const d = datos.distribuciones.find((x) => x.id === distElegida)
    if (!d || !window.confirm(`Poner el salón como «${d.nombre}»? Las mesas se moverán; las cuentas abiertas no se pierden.`)) return
    const r = await llamar('POST', `/distribuciones/${distElegida}/aplicar`, undefined, null)
    if (!r) return
    setAviso({ tipo: r.omitidas.length ? 'error' : 'ok', texto: r.omitidas.length
      ? `Listo, con avisos: ${r.omitidas.map((o) => `${o.mesa} (${o.motivo})`).join(', ')}.` : `El salón quedó como «${r.nombre}».` })
    setSels([])
    await cargar()
  }

  async function borrarDistribucion() {
    const d = datos.distribuciones.find((x) => x.id === distElegida)
    if (!d || !window.confirm(`Borrar la distribución «${d.nombre}»? Las mesas no cambian.`)) return
    if (await llamar('DELETE', `/distribuciones/${distElegida}`, undefined, 'Distribución borrada.')) { setDistElegida(''); await cargar(true) }
  }

  const usarPlantilla = () => { setMedidas({ ancho_cm: PLANTILLA_OFICINA_14.ancho_cm, alto_cm: PLANTILLA_OFICINA_14.alto_cm }); setElementos(PLANTILLA_OFICINA_14.elementos) }

  function descartar() {
    setMesas(datos.mesas)
    setElementos(datos.plano ? datos.plano.elementos : [])
    if (datos.plano) setMedidas({ ancho_cm: datos.plano.ancho_cm, alto_cm: datos.plano.alto_cm })
    setSels([])
  }

  return (
    <>
      <Barra titulo="Salón" ambito={ambito} sucursal={sucursal} setSucursal={setSucursal} salir={salir} />
      <main className="pagina">
        <h1 className="titulo-pantalla">Salón</h1>
        {(errorAmbito) && <div className="aviso error" role="alert">{errorAmbito}</div>}
        {aviso && <div className={`aviso ${aviso.tipo === 'error' ? 'error' : ''}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {datos && !datos.plano && !editar && (
          <section className="panel salon-vacio" data-testid="salon-sin-plano">
            <h2>Este local aún no tiene plano</h2>
            <p>Dibújalo una vez y la caja verá dónde está cada mesa. Puedes partir con el plano de la Oficina N°14 (Edificio Los Roques) y ajustar lo que haga falta.</p>
            {puedeEditar
              ? <div className="fila"><button className="primario" onClick={() => { usarPlantilla(); setEditar(true) }}>Usar el plano de la Oficina N°14</button>
                <button onClick={() => { setMedidas({ ancho_cm: 450, alto_cm: 900 }); setElementos([]); setEditar(true) }}>Empezar en blanco</button></div>
              : <p className="chico">Pídele a administración que lo configure.</p>}
          </section>
        )}
        {datos && (datos.plano || editar) && (
          <div className="salon">
            <section className="panel salon-plano">
              <div className="fila salon-barra">
                <h2 style={{ margin: 0 }}>Plano del salón</h2>
                <span className="esp" />
                {puedeEditar && !editar && <button className="primario" onClick={() => setEditar(true)} data-testid="editar-plano">Editar plano</button>}
                {editar && <>
                  <button onClick={agregarMesa} disabled={ocupado || !datos.plano} title={datos.plano ? '' : 'Guarda el plano primero'} data-testid="agregar-mesa">+ Agregar mesa</button>
                  <button onClick={() => setMesas(numerarMesas(mesas))} disabled={ocupado} title="Nombra las mesas Mesa 1, 2, 3… de arriba abajo y de izquierda a derecha" data-testid="numerar">Numerar en orden</button>
                  <button className="primario" onClick={guardar} disabled={ocupado || !(sucio || planoCambiado)} data-testid="guardar-plano">Guardar</button>
                  <button onClick={() => { descartar(); setEditar(false) }} disabled={ocupado}>{sucio || planoCambiado ? 'Descartar' : 'Salir de edición'}</button>
                </>}
              </div>
              {editar && <p className="chico salon-ayuda">Arrastra una mesa para moverla: se alinea sola cada 10 cm. Toca una mesa para cambiar su nombre, forma o giro; con Mayús o «Elegir varias» marcas más de una para juntarlas. {enChoque.size > 0 && <strong className="salon-alerta"> Hay {enChoque.size} mesas que se pisan o chocan con el mobiliario (en rojo).</strong>}</p>}
              <div className="plano-contenedor">
                <PlanoSalon plano={plano} mesas={mesas} elementos={elementos} seleccionadas={sels} onSeleccionar={tocar} editable={editar} editarFijos={editar && moverFijos}
                  onMoverMesa={(id, pos) => cambiar(id, pos)} onMoverElemento={(i, pos) => setElementos((es) => es.map((e, k) => (k === i ? { ...e, ...pos } : e)))} />
              </div>
              <ul className="leyenda chico"><li><i className="l-libre" /> Libre</li><li><i className="l-ocupada" /> Ocupada</li><li><i className="l-choque" /> Choca</li><li>{puestas.length} mesas en el salón</li></ul>
            </section>

            <aside className="salon-lateral">
              <section className="panel" data-testid="panel-mesa">
                <h3>{elegida ? elegida.nombre : elegidas.length > 1 ? `${elegidas.length} mesas elegidas` : 'Mesa'}</h3>
                {!elegida && elegidas.length < 2 && <p className="chico">{editar ? 'Toca una mesa del plano para editarla.' : 'Toca una mesa para ver su estado.'}</p>}
                {elegidas.length > 1 && (
                  <div className="salon-editor" data-testid="panel-juntar">
                    <p className="chico">{elegidas.map((m) => m.nombre).join(' · ')}</p>
                    <p>Juntadas ocuparían <strong>{union.ancho} × {union.alto} cm</strong> y sumarían <strong>{Math.min(elegidas.reduce((t, m) => t + m.asientos, 0), 30)} asientos</strong>.</p>
                    {!union.cabe && <p className="salon-alerta">Quedan muy separadas (máximo 4 m): acércalas antes.</p>}
                    {elegidas.some((m) => m.cuenta_id) && <p className="salon-alerta">Hay una cuenta abierta: ciérrala antes de juntar.</p>}
                    {sucio && <p className="chico">Guarda los cambios del plano antes de juntar.</p>}
                    <button className="primario" onClick={juntar} disabled={ocupado || sucio || !union.cabe || elegidas.some((m) => m.cuenta_id)} data-testid="juntar">Juntar en una sola mesa</button>
                    <button onClick={() => setSels([])}>Quitar la selección</button>
                  </div>
                )}
                {elegida && !editar && (
                  <div className="salon-estado">
                    <p><span className={`insignia ${estadoMesa(elegida) === 'ocupada' ? 'pendiente' : 'ok'}`}>{estadoMesa(elegida) === 'ocupada' ? 'Ocupada' : 'Libre'}</span> · {elegida.asientos} asientos</p>
                    {elegida.cuenta_id && <p className="chico">Saldo por cobrar {pesos(elegida.saldo_clp)}</p>}
                    <a className="boton" href="/caja">Ir a la caja</a>
                  </div>
                )}
                {elegida && editar && (
                  <div className="salon-editor">
                    <label>Nombre<input value={elegida.nombre} maxLength={40} onChange={(e) => cambiar(elegida.mesa_id, { nombre: e.target.value })} /></label>
                    <div className="fila">
                      <label>Forma<select value={elegida.forma} onChange={(e) => cambiar(elegida.mesa_id, { forma: e.target.value })}>{FORMAS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
                      <label>Asientos<input type="number" min={1} max={30} value={elegida.asientos} onChange={(e) => cambiar(elegida.mesa_id, { asientos: Math.min(Math.max(Number(e.target.value) || 1, 1), 30) })} /></label>
                    </div>
                    <div className="fila">
                      <label>Ancho (cm)<input type="number" min={30} max={400} step={10} value={elegida.ancho_cm} onChange={(e) => cambiar(elegida.mesa_id, { ancho_cm: Math.min(Math.max(Number(e.target.value) || 30, 30), 400) })} /></label>
                      <label>Largo (cm)<input type="number" min={30} max={400} step={10} value={elegida.alto_cm} onChange={(e) => cambiar(elegida.mesa_id, { alto_cm: Math.min(Math.max(Number(e.target.value) || 30, 30), 400) })} /></label>
                    </div>
                    <div className="fila" role="group" aria-label="Girar">
                      <button onClick={() => cambiar(elegida.mesa_id, { rotacion: (elegida.rotacion + 345) % 360 })} aria-label="Girar a la izquierda">↺ 15°</button>
                      <button onClick={() => cambiar(elegida.mesa_id, { rotacion: (elegida.rotacion + 15) % 360 })} aria-label="Girar a la derecha">↻ 15°</button>
                      <button onClick={() => cambiar(elegida.mesa_id, { rotacion: (elegida.rotacion + 90) % 360 })}>90°</button>
                      <span className="chico">{elegida.rotacion}°</span>
                    </div>
                    <div className="flechas" role="group" aria-label="Mover 10 centímetros">
                      {[['↑', 0, -10], ['←', -10, 0], ['→', 10, 0], ['↓', 0, 10]].map(([t, dx, dy]) => (
                        <button key={t} aria-label={`Mover ${t}`} onClick={() => cambiar(elegida.mesa_id, { pos_x: Math.max((elegida.pos_x || 0) + dx, 0), pos_y: Math.max((elegida.pos_y || 0) + dy, 0) })}>{t}</button>))}
                    </div>
                    {elegida.fusion_de && elegida.fusion_de.length > 0 && (
                      <button onClick={separar} disabled={ocupado || sucio || !!elegida.cuenta_id} data-testid="separar">Separar las {elegida.fusion_de.length} mesas</button>)}
                    {!(elegida.fusion_de && elegida.fusion_de.length) && <>
                      <button className="peligro" onClick={() => { cambiar(elegida.mesa_id, { activa: false }); setSels([]) }} data-testid="guardar-mesa">Guardar esta mesa fuera del salón</button>
                      <p className="chico">Sale del plano y de la caja hasta que la pongas de nuevo. Su QR y su historial no se pierden.</p></>}
                  </div>
                )}
              </section>

              {editar && (
                <section className="panel">
                  <h3>Local</h3>
                  <div className="fila">
                    <label>Ancho (m)<input type="number" min={2} max={50} step={0.5} value={medidas.ancho_cm / 100} onChange={(e) => setMedidas({ ...medidas, ancho_cm: Math.round(Math.min(Math.max(Number(e.target.value) || 2, 2), 50) * 100) })} /></label>
                    <label>Largo (m)<input type="number" min={2} max={50} step={0.5} value={medidas.alto_cm / 100} onChange={(e) => setMedidas({ ...medidas, alto_cm: Math.round(Math.min(Math.max(Number(e.target.value) || 2, 2), 50) * 100) })} /></label>
                  </div>
                  <div className="fila">
                    <label>Agregar varias<input type="number" min={1} max={20} value={cuantas} onChange={(e) => setCuantas(e.target.value)} /></label>
                    <button onClick={agregarVarias} disabled={ocupado || !datos.plano} data-testid="agregar-varias">Agregar {Math.min(Math.max(Number(cuantas) || 1, 1), 20)}</button>
                  </div>
                  <label className="casilla"><input type="checkbox" checked={variasAlTocar} onChange={(e) => setVariasAlTocar(e.target.checked)} data-testid="elegir-varias" /> Elegir varias al tocar (para juntarlas)</label>
                  <label className="casilla"><input type="checkbox" checked={moverFijos} onChange={(e) => setMoverFijos(e.target.checked)} /> Mover también el mobiliario fijo</label>
                  <button onClick={usarPlantilla}>Cargar el plano de la Oficina N°14</button>
                  <p className="chico">Las medidas de cada equipo son las del plano; las posiciones son aproximadas y se corrigen arrastrando.</p>
                </section>
              )}

              {fuera.length > 0 && (
                <section className="panel">
                  <h3>Mesas fuera del plano</h3>
                  <ul className="lista">
                    {fuera.map((m) => (
                      <li key={m.mesa_id}><span>{m.nombre}</span>
                        {editar && <button onClick={() => { const p = lugarLibre(puestas, elementos, plano, m.ancho_cm, m.alto_cm); cambiar(m.mesa_id, { activa: true, pos_x: p.pos_x, pos_y: p.pos_y }); setSel(m.mesa_id) }}>Poner en el salón</button>}
                      </li>))}
                  </ul>
                </section>
              )}

              <section className="panel" data-testid="distribuciones">
                <h3>Distribuciones</h3>
                <p className="chico">Guarda cómo está el salón hoy («Normal», «Evento»…) y vuelve a él con un clic.</p>
                {datos.distribuciones.length === 0 && <p className="chico">Aún no hay distribuciones guardadas.</p>}
                {datos.distribuciones.length > 0 && (
                  <div className="fila">
                    <select aria-label="Distribución" value={distElegida} onChange={(e) => setDistElegida(e.target.value)}>
                      <option value="">Elegir…</option>{datos.distribuciones.map((d) => <option key={d.id} value={d.id}>{d.nombre}</option>)}
                    </select>
                    {puedeEditar && <>
                      <button className="primario" onClick={aplicarDistribucion} disabled={ocupado || !distElegida || sucio}>Aplicar</button>
                      <button onClick={borrarDistribucion} disabled={ocupado || !distElegida}>Borrar</button></>}
                  </div>
                )}
                {puedeEditar && (
                  <form className="fila" onSubmit={(e) => { e.preventDefault(); guardarDistribucion() }}>
                    <label>Guardar el salón actual como<input value={nombreDist} maxLength={60} placeholder="Ej.: Evento" onChange={(e) => setNombreDist(e.target.value)} /></label>
                    <button disabled={ocupado || !nombreDist.trim() || sucio || planoCambiado}>Guardar</button>
                  </form>
                )}
                {puedeEditar && (sucio || planoCambiado) && <p className="chico">Guarda los cambios del plano antes de guardar o aplicar una distribución.</p>}
              </section>
            </aside>
          </div>
        )}
      </main>
    </>
  )
}
