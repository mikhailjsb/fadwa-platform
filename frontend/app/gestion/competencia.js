'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import { ETIQUETA_METODO, ETIQUETA_NIVEL, nivelMasAlto, resumenAprobacion, resumenDescubrimiento, resumenVigilancia, fuentesPorAprobar, lineasEstadoVigilancia, ETIQUETA_NOTA, ETIQUETA_SOLIDEZ, textoConclusion, textoCobertura, textoPosicion, textoAlertaPrecio, textoHashtag, textoTramo, textoVariacion, textoVsFadwa } from '../../lib/competencia.js'

const BASE = '/cafeteria/mercado'

// Competencia: estado de las fuentes, comparativa de precios, alertas de cambio, informe por competidor y descubrimiento por zona.
// Solo informativo: ninguna de estas vistas cambia precios ni la carta.
export function PanelCompetencia({ sucursal, puedeGestionar }) {
  const [fuentes, setFuentes] = useState(null)
  const [comparativa, setComparativa] = useState(null)
  const [alertas, setAlertas] = useState(null)
  const [catalogo, setCatalogo] = useState({ competidores: [] })
  const [umbral, setUmbral] = useState('10')
  const [elegido, setElegido] = useState('')
  const [informe, setInforme] = useState(null)
  const [actividad, setActividad] = useState(null)
  const [zona, setZona] = useState('Chillán')
  const [categoria, setCategoria] = useState('cafetería')
  const [resultado, setResultado] = useState('')
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [motivo, setMotivo] = useState('Sitios comerciales públicos revisados')
  const [resVigilancia, setResVigilancia] = useState('')
  const [estadoVig, setEstadoVig] = useState(null)
  const [posicion, setPosicion] = useState(null)

  const cargar = useCallback(async () => {
    const u = Math.min(Math.max(Number(umbral) || 10, 1), 100)
    const [f, c, a, k, ev, pm] = await Promise.all([
      api(`${BASE}/fuentes/estado`).catch(() => null),
      api(`${BASE}/comparativa-precios?sucursal_id=${encodeURIComponent(sucursal)}`).catch(() => null),
      api(`${BASE}/alertas-precios?umbral_pct=${u}`).catch(() => null),
      api(`${BASE}/fuentes`).catch(() => null),
      api(`${BASE}/vigilancia/estado`).catch(() => null),
      api(`${BASE}/posicion?sucursal_id=${encodeURIComponent(sucursal)}`).catch(() => null),
    ])
    if (f && f.estado === 200) setFuentes(f.datos)
    else if (f && f.estado === 403) return setAviso('Tu rol no puede ver la inteligencia de mercado.')
    if (c && c.estado === 200) setComparativa(c.datos)
    if (a && a.estado === 200) setAlertas(a.datos)
    if (k && k.estado === 200) setCatalogo(k.datos)
    if (ev && ev.estado === 200) setEstadoVig(ev.datos)
    if (pm && pm.estado === 200) setPosicion(pm.datos)
  }, [sucursal, umbral])
  useEffect(() => { cargar() }, [cargar])

  async function verInforme(id) {
    setElegido(id)
    setInforme(null)
    setActividad(null)
    if (!id) return
    api(`${BASE}/competidores/${encodeURIComponent(id)}/actividad`).then((a) => { if (a && a.estado === 200) setActividad(a.datos) }).catch(() => {})
    const r = await api(`${BASE}/competidores/${encodeURIComponent(id)}/informe`).catch(() => null)
    if (r && r.estado === 200) setInforme(r.datos)
    else setAviso(r ? mensajeError(r.estado, r.datos) : 'No hay conexión con el sistema.')
  }

  async function descubrir(e) {
    e.preventDefault()
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/descubrir`, { metodo: 'POST', cuerpo: { zona: zona.trim(), categoria: categoria.trim(), limite: 50 } })
      setResultado(r.estado === 200 ? resumenDescubrimiento(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function ejecutarVigilancia() {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/vigilancia/ejecutar`, { metodo: 'POST', cuerpo: { descubrir: false } })
      setResVigilancia(r.estado === 200 ? resumenVigilancia(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function aprobarDescubiertas() {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/fuentes/aprobar-descubiertas`, { metodo: 'POST', cuerpo: { motivo: motivo.trim() } })
      setResVigilancia(r.estado === 200 ? resumenAprobacion(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  const porAprobar = fuentesPorAprobar(catalogo.fuentes || [])

  return (
    <div className="competencia" data-testid="panel-competencia">
      {aviso && <div className="aviso error" role="alert">{aviso}</div>}
      <p className="chico">Solo informativo: estas vistas no cambian tus precios ni la carta.</p>

      {posicion && (
        <section className="panel" data-testid="posicion-mercado">
          <h3>Dónde está Fadwa frente al mercado</h3>
          <p><strong>{textoConclusion(posicion.filas)}</strong></p>
          <p className="chico" data-testid="cobertura">{textoCobertura(posicion.cobertura)}</p>
          {posicion.hallazgos.length > 0 && <ul className="lista" data-testid="hallazgos">{posicion.hallazgos.map((h, i) => <li key={i}><span>{h.texto}</span><span className={`insignia ${h.tipo === 'sobre' ? 'pendiente' : 'ok'}`}>{h.tipo === 'sobre' ? 'más caro' : 'más barato'}</span></li>)}</ul>}
          {posicion.filas.length === 0 ? <p className="chico">Todavía no hay precios de la competencia. Aprueba las fuentes de la sección «Vigilancia automática».</p> : (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Producto</th><th>Competidores</th><th>Mínimo</th><th>Mediana</th><th>Máximo</th><th>Fadwa</th><th>Posición</th></tr></thead>
              <tbody>{posicion.filas.slice(0, 40).map((f, i) => (
                <tr key={i}>
                  <td><strong>{f.producto}</strong>{f.variante ? <span className="chico"> · {f.variante}</span> : <span className="chico"> · sin tamaño (referencial)</span>}
                    <details><summary className="chico">ver precios</summary><ul className="lista">{f.detalle.map((d, j) => <li key={j}><span className="chico">{d.competidor}: {pesos(d.precio_clp)} · {d.fecha}{d.fuente ? <> · <a href={d.fuente} target="_blank" rel="noopener noreferrer">fuente</a></> : null}</span></li>)}</ul></details></td>
                  <td>{f.competidores} <span className={`insignia ${f.solidez === 'solida' ? 'ok' : 'pendiente'}`}>{ETIQUETA_SOLIDEZ[f.solidez]}</span></td>
                  <td>{pesos(f.minimo_clp)}</td><td>{pesos(f.mediana_clp)}</td><td>{pesos(f.maximo_clp)}</td>
                  <td>{f.fadwa_precio_clp ? pesos(f.fadwa_precio_clp) : '—'}</td>
                  <td className="chico">{f.comparable ? textoPosicion(f) : 'No comparable: falta el tamaño'}</td>
                </tr>))}</tbody>
            </table></div>
          )}
          {posicion.excluidos_por_atipicos > 0 && <p className="chico">{posicion.excluidos_por_atipicos} precios se dejaron fuera por no ser de una taza o una porción (tortas enteras, bolsas de café).</p>}
          {posicion.fuentes.length > 0 && (
            <>
              <h4>Certificación de las fuentes</h4>
              <div className="tabla-scroll"><table className="tabla" data-testid="certificacion">
                <thead><tr><th>Negocio</th><th>Nota</th><th>Precios</th><th>Comparables</th><th>Última lectura</th></tr></thead>
                <tbody>{posicion.fuentes.map((f) => (
                  <tr key={f.fuente_id}><td>{f.competidor}<br /><span className="chico">{f.url}</span></td>
                    <td><span className={`insignia ${f.nota === 'A' || f.nota === 'B' ? 'ok' : 'pendiente'}`}>{ETIQUETA_NOTA[f.nota] || f.nota}</span></td>
                    <td>{f.precios}</td><td>{f.comparables}</td><td className="chico">{f.ultima_lectura_horas == null ? '—' : `hace ${f.ultima_lectura_horas} h`}</td></tr>))}</tbody>
              </table></div>
              <p className="chico">A: 20 o más precios, 5 o más comparables y leída en las últimas 48 h. B: 8 o más precios. C: menos. Solo se afirma una posición con 3 o más competidores.</p>
            </>
          )}
          <p className="chico">{posicion.nota}</p>
        </section>
      )}

      <section className="panel" data-testid="estado-fuentes">
        <h3>Estado de las fuentes {fuentes && <span className="chico">({fuentes.resumen.total} fuentes, {fuentes.resumen.con_alertas} con alertas)</span>}</h3>
        {fuentes && fuentes.fuentes.length === 0 && <p className="chico">Aún no hay fuentes registradas. Registra un competidor y su fuente en «Mercado y eventos».</p>}
        {fuentes && fuentes.fuentes.length > 0 && (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Competidor y fuente</th><th>Estado</th><th>Hoy</th><th>Costo del mes</th><th>Licencia hasta</th><th>Avisos</th></tr></thead>
            <tbody>
              {fuentes.fuentes.map((f) => { const nivel = nivelMasAlto(f.alertas); return (
                <tr key={f.fuente_id}>
                  <td><strong>{f.competidor}</strong><br /><span className="chico">{ETIQUETA_METODO[f.metodo] || f.metodo} · {f.url}</span></td>
                  <td><span className={`insignia ${nivel === 'ok' ? 'ok' : 'pendiente'}`}>{ETIQUETA_NIVEL[nivel]}</span><br /><span className="chico">{f.estado}</span></td>
                  <td>{f.items_hoy} de {f.cuota_diaria_items}</td>
                  <td>{pesos(f.costo_mes_clp)}{f.presupuesto_mensual_clp ? <span className="chico"> de {pesos(f.presupuesto_mensual_clp)}</span> : null}</td>
                  <td>{f.vigencia_hasta}</td>
                  <td>{f.alertas.length === 0 ? <span className="chico">Sin avisos</span> : <ul className="lista">{f.alertas.map((a, i) => <li key={i} className={a.nivel === 'bloqueo' ? 'salon-alerta' : ''}>{a.texto}</li>)}</ul>}</td>
                </tr>) })}
            </tbody>
          </table></div>
        )}
      </section>

      <section className="panel" data-testid="alertas-precio">
        <div className="fila" style={{ justifyContent: 'space-between' }}>
          <h3 style={{ margin: 0 }}>Alertas de precio y promociones</h3>
          <label className="fila" style={{ flexWrap: 'nowrap' }}>Avisar desde un cambio de <input type="number" min={1} max={100} value={umbral} onChange={(e) => setUmbral(e.target.value)} style={{ width: '5rem' }} /> %</label>
        </div>
        {alertas && alertas.alertas.length === 0 && <p className="chico">Sin cambios de precio ni promociones nuevas en los últimos {alertas.dias} días.</p>}
        {alertas && alertas.alertas.length > 0 && (
          <ul className="lista">{alertas.alertas.map((a, i) => (
            <li key={i}><span>{textoAlertaPrecio(a)}<br /><span className="chico">{a.fecha}{a.enlace ? <> · <a href={a.enlace} target="_blank" rel="noopener noreferrer">ver fuente</a></> : null}</span></span>
              <span className={`insignia ${a.tipo === 'cambio_precio' ? 'pendiente' : 'ok'}`}>{a.tipo === 'cambio_precio' ? 'cambio de precio' : 'promoción nueva'}</span></li>))}</ul>
        )}
      </section>

      <section className="panel" data-testid="comparativa-precios">
        <h3>Comparativa de precios</h3>
        {comparativa && comparativa.filas.length === 0 && <p className="chico">Todavía no hay precios aprobados de la competencia. Aparecen cuando una señal recolectada se revisa y aprueba.</p>}
        {comparativa && comparativa.filas.length > 0 && (
          <div className="tabla-scroll"><table className="tabla">
            <thead><tr><th>Producto</th><th>Competidor</th><th>Precio</th><th>Antes</th><th>Cambio</th><th>Contra Fadwa</th><th>Dato</th></tr></thead>
            <tbody>{comparativa.filas.map((f, i) => (
              <tr key={i}>
                <td><strong>{f.producto}</strong>{f.variante ? <span className="chico"> · {f.variante}</span> : null}{f.promociones_vigentes.length > 0 && <div className="chico">En oferta: {f.promociones_vigentes.map((p) => `${pesos(p.precio_clp)}${p.vigencia ? ` (${p.vigencia})` : ''}`).join(', ')}</div>}</td>
                <td>{f.competidor}</td>
                <td>{pesos(f.precio_actual_clp)}</td>
                <td>{f.precio_anterior_clp ? pesos(f.precio_anterior_clp) : '—'}</td>
                <td>{textoVariacion(f.variacion_pct)}</td>
                <td className="chico">{f.fadwa_precio_clp ? `${pesos(f.fadwa_precio_clp)} · ${textoVsFadwa(f.diferencia_vs_fadwa_pct)}` : textoVsFadwa(null)}</td>
                <td className="chico">{f.fecha} · confianza {Math.round(f.confianza * 100)} %{f.fuente ? <> · <a href={f.fuente} target="_blank" rel="noopener noreferrer">fuente</a></> : null}</td>
              </tr>))}</tbody>
          </table></div>
        )}
        {comparativa && comparativa.promociones_sin_precio_regular.length > 0 && (
          <><h4>Promociones sin precio regular conocido</h4><ul className="lista">{comparativa.promociones_sin_precio_regular.map((p, i) => <li key={i}><span>{p.competidor}: {p.producto} a {pesos(p.precio_clp)}{p.vigencia ? ` (${p.vigencia})` : ''}</span><span className="chico">{p.fecha}</span></li>)}</ul></>
        )}
      </section>

      <section className="panel" data-testid="informe-competidor">
        <h3>Informe por competidor</h3>
        <div className="fila">
          <select aria-label="Competidor" value={elegido} onChange={(e) => verInforme(e.target.value)}>
            <option value="">Elegir competidor…</option>
            {catalogo.competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre} · {c.zona}</option>)}
          </select>
          {informe && <a className="boton" href={urlApi(`${BASE}/competidores/${encodeURIComponent(elegido)}/informe?formato=csv`)} data-testid="exportar-informe">Descargar para planilla</a>}
        </div>
        {informe && (
          <div className="informe">
            <h4>{informe.competidor.nombre} <span className="chico">· {informe.competidor.categoria} · {informe.competidor.zona} · datos al {informe.fecha_corte}</span></h4>
            {informe.hay_datos_sin_licencia_vigente && <div className="aviso error" role="alert">Hay fuentes sin licencia vigente, sin aprobación o sin uso comercial: esos datos no deben usarse para decidir.</div>}
            <p>Precios conocidos: <strong>{informe.precios.length}</strong> · promociones vistas: <strong>{informe.promociones_vistas.length}</strong> · publicaciones en 30 días: <strong>{informe.actividad.publicaciones_30_dias}</strong> · confianza promedio: <strong>{Math.round(informe.calidad.confianza_promedio * 100)} %</strong> ({informe.calidad.pendientes_de_revision} señales por revisar)</p>
            <div className="tabla-scroll"><table className="tabla"><thead><tr><th>Producto</th><th>Precio</th><th>Cambio</th><th>Fecha</th></tr></thead>
              <tbody>{informe.precios.map((p, i) => <tr key={i}><td>{p.producto}{p.variante ? ` · ${p.variante}` : ''}</td><td>{pesos(p.precio_clp)}</td><td>{textoVariacion(p.variacion_pct)}</td><td>{p.fecha}</td></tr>)}</tbody></table></div>
            <h4>Fuentes usadas</h4>
            <ul className="lista">{informe.fuentes.map((f) => <li key={f.fuente_id}><span>{f.url}<br /><span className="chico">{ETIQUETA_METODO[f.metodo] || f.metodo} · {f.licencia} · vigente hasta {f.vigencia_hasta}</span></span><span className={`insignia ${f.datos_vigentes ? 'ok' : 'pendiente'}`}>{f.datos_vigentes ? 'vigente' : f.estado === 'aprobada' ? 'licencia vencida' : f.estado}</span></li>)}</ul>
            <p className="chico">{informe.nota_contacto}</p>
            {actividad && (
              <div data-testid="actividad-competidor">
                <h4>Actividad en redes (últimos 30 días)</h4>
                {actividad.frecuencia.muestra_insuficiente
                  ? <p className="chico">Muestra insuficiente: {actividad.frecuencia.publicaciones} de {actividad.frecuencia.minimo} publicaciones necesarias. Se completa a medida que el sistema revisa sus cuentas aprobadas.</p>
                  : <><p><strong>Cuándo publica:</strong></p><ul className="lista">{actividad.frecuencia.mejores_tramos.map((t, i) => <li key={i}><span>{textoTramo(t)}</span></li>)}</ul></>}
                {actividad.hashtags.length > 0 && <><p><strong>Hashtags más usados:</strong></p><ul className="lista">{actividad.hashtags.map((h) => <li key={h.hashtag}><span>{textoHashtag(h)}</span></li>)}</ul></>}
                {actividad.interaccion.publicaciones_con_dato > 0 && <p className="chico">Interacción pública total: {actividad.interaccion.total} en {actividad.interaccion.publicaciones_con_dato} publicaciones (indicador, no ventas). {actividad.interaccion.nota_temas}</p>}
                <p className="chico">{actividad.nota}</p>
              </div>
            )}
          </div>
        )}
      </section>

      {puedeGestionar && (
        <section className="panel" data-testid="vigilancia">
          <h3>Vigilancia automática de la competencia</h3>
          <p className="chico">El sistema busca cafeterías de la zona y lee sus cartas públicas dos veces al día (mañana y tarde). «Revisar ahora» lee de inmediato las fuentes aprobadas. No hay captura manual: tú solo apruebas las fuentes nuevas.</p>
          {estadoVig && <ul className="lista" data-testid="estado-vigilancia">{lineasEstadoVigilancia(estadoVig).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>}
          <div className="fila">
            <button className="primario" onClick={ejecutarVigilancia} disabled={ocupado} data-testid="ejecutar-vigilancia">{ocupado ? 'Trabajando…' : 'Revisar ahora'}</button>
          </div>
          {porAprobar.length > 0 && (
            <div data-testid="aprobar-fuentes">
              <p><strong>{porAprobar.length}</strong> {porAprobar.length === 1 ? 'fuente descubierta espera' : 'fuentes descubiertas esperan'} tu aprobación:</p>
              <ul className="lista">{porAprobar.slice(0, 8).map((f) => <li key={f.fuente_id}><span className="chico">{f.url}</span></li>)}</ul>
              {porAprobar.length > 8 && <p className="chico">y {porAprobar.length - 8} más…</p>}
              <div className="fila">
                <label>Motivo de la aprobación<input value={motivo} onChange={(e) => setMotivo(e.target.value)} minLength={5} maxLength={300} /></label>
                <button className="primario" onClick={aprobarDescubiertas} disabled={ocupado || motivo.trim().length < 5}>Aprobar todas</button>
              </div>
            </div>
          )}
          {resVigilancia && <p role="status">{resVigilancia}</p>}
        </section>
      )}

      {puedeGestionar && (
        <section className="panel" data-testid="descubrir">
          <h3>Encontrar competidores por zona</h3>
          <form className="fila" onSubmit={descubrir}>
            <label>Zona (barrio, ciudad, región o país)<input value={zona} onChange={(e) => setZona(e.target.value)} maxLength={80} required /></label>
            <label>Categoría<input value={categoria} onChange={(e) => setCategoria(e.target.value)} maxLength={80} required /></label>
            <button className="primario" disabled={ocupado || !zona.trim() || !categoria.trim()}>{ocupado ? 'Buscando…' : 'Buscar'}</button>
          </form>
          {resultado && <p role="status">{resultado}</p>}
          <p className="chico">Usa datos abiertos de mapas. Registra los negocios y deja su sitio web como fuente <strong>pendiente de aprobación</strong>: no se recolecta nada hasta que otra persona la apruebe.</p>
        </section>
      )}
    </div>
  )
}
