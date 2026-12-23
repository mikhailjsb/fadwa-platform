'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'
import {
  ETIQUETA_METODO, ETIQUETA_NIVEL, nivelMasAlto, resumenDescubrimiento,
  resumenVigilancia, resumenAprobacion, fuentesPorAprobar, lineasEstadoVigilancia,
  ETIQUETA_NOTA, ETIQUETA_SOLIDEZ, textoConclusion, textoCobertura, textoPosicion,
  textoAlertaPrecio, textoParidad, textoPosicionRadar, textoTramo, textoHashtag,
  textoDisparadaPor, textoEstadoCorrida, textoEstadoFuente, textoEstadoEmpareje,
  textoSeveridad, textoTipoPrecio, textoMetodo, claveAltaFuenteWeb, lineasVistaPrevia, textoEjemploPrecio, lineasContacto,
} from '../../lib/competencia.js'

const BASE = '/cafeteria/mercado'
const SUBS = [
  { id: 'resumen', label: 'Resumen' },
  { id: 'paridad', label: 'Paridad' },
  { id: 'oportunidades', label: 'Oportunidades' },
  { id: 'promociones', label: 'Promociones' },
  { id: 'surtido', label: 'Surtido' },
  { id: 'fuentes', label: 'Fuentes' },
  { id: 'emparejar', label: 'Emparejar' },
]

// Competencia / Radar comercial: solo informativo; ninguna vista cambia precios ni la carta.
export function PanelCompetencia({ sucursal, puedeGestionar }) {
  const [sub, setSub] = useState('resumen')
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [resumen, setResumen] = useState(null)
  const [paridad, setParidad] = useState(null)
  const [oportunidades, setOportunidades] = useState(null)
  const [promociones, setPromociones] = useState(null)
  const [surtido, setSurtido] = useState(null)
  const [fuentes, setFuentes] = useState(null)
  const [catalogo, setCatalogo] = useState({ competidores: [], fuentes: [] })
  const [emparejamientos, setEmparejamientos] = useState(null)
  const [vigilancia, setVigilancia] = useState(null)
  const [zona, setZona] = useState('Chillán')
  const [categoria, setCategoria] = useState('cafeteria')
  const [resultado, setResultado] = useState('')
  const [motivoAprobar, setMotivoAprobar] = useState('Sitios comerciales públicos revisados')
  const [csvFuente, setCsvFuente] = useState('')
  const [csvTexto, setCsvTexto] = useState('')
  const [fuenteNueva, setFuenteNueva] = useState({
    competidor_id: '', url: '', metodo: 'web_publica', responsable: 'Administración',
    licencia: 'Sitio comercial público', vigencia_hasta: '',
  })
  const [elegido, setElegido] = useState('')
  const [historial, setHistorial] = useState(null)
  const [actividad, setActividad] = useState(null)
  const [contacto, setContacto] = useState(null)
  const [resVigilancia, setResVigilancia] = useState('')
  const [posicion, setPosicion] = useState(null)

  const cargar = useCallback(async () => {
    const s = encodeURIComponent(sucursal)
    const peticiones = [
      api(`${BASE}/radar/resumen?sucursal_id=${s}`).catch(() => null),
      api(`${BASE}/radar/paridad?sucursal_id=${s}`).catch(() => null),
      api(`${BASE}/radar/oportunidades?sucursal_id=${s}`).catch(() => null),
      api(`${BASE}/radar/promociones`).catch(() => null),
      api(`${BASE}/radar/surtido?sucursal_id=${s}`).catch(() => null),
      api(`${BASE}/fuentes/estado`).catch(() => null),
      api(`${BASE}/fuentes`).catch(() => null),
      api(`${BASE}/radar/emparejamientos`).catch(() => null),
      api(`${BASE}/vigilancia/estado`).catch(() => null),
      api(`${BASE}/posicion?sucursal_id=${s}`).catch(() => null),
    ]
    const [r, p, o, pr, su, f, k, e, v, pm] = await Promise.all(peticiones)
    if (r && r.estado === 403) return setAviso('Tu rol no puede ver la inteligencia de mercado.')
    if (r && r.estado === 200) setResumen(r.datos)
    if (p && p.estado === 200) setParidad(p.datos)
    if (o && o.estado === 200) setOportunidades(o.datos)
    if (pr && pr.estado === 200) setPromociones(pr.datos)
    if (su && su.estado === 200) setSurtido(su.datos)
    if (f && f.estado === 200) setFuentes(f.datos)
    if (k && k.estado === 200) setCatalogo(k.datos)
    if (e && e.estado === 200) setEmparejamientos(e.datos)
    if (v && v.estado === 200) setVigilancia(v.datos)
    if (pm && pm.estado === 200) setPosicion(pm.datos)
  }, [sucursal])

  useEffect(() => { cargar() }, [cargar])

  async function descubrir(ev) {
    ev.preventDefault()
    setOcupado(true)
    setResultado('')
    try {
      const r = await api(`${BASE}/descubrir`, {
        metodo: 'POST',
        cuerpo: { zona: zona.trim(), categoria: categoria.trim(), limite: 50 },
      })
      setResultado(r.estado === 200 ? resumenDescubrimiento(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  const [previas, setPrevias] = useState({})

  async function verPrevia(id) {
    setPrevias((p) => ({ ...p, [id]: { cargando: true } }))
    const r = await api(`${BASE}/fuentes/${encodeURIComponent(id)}/vista-previa`).catch(() => null)
    setPrevias((p) => ({ ...p, [id]: r && r.estado === 200 ? r.datos : { leida: false, motivo: r ? mensajeError(r.estado, r.datos) : 'no hay conexión con el sistema' } }))
  }

  async function decidirFuente(id, aprobar) {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/fuentes/${encodeURIComponent(id)}/${aprobar ? 'aprobar' : 'revocar'}`, { metodo: 'POST', cuerpo: { motivo: motivoAprobar.trim() } })
      setResVigilancia(r.estado === 200 ? (aprobar ? 'Fuente aprobada: se leerá en la próxima revisión.' : 'Fuente rechazada: no se leerá.') : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function aprobarDescubiertas() {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/fuentes/aprobar-descubiertas`, {
        metodo: 'POST', cuerpo: { motivo: motivoAprobar.trim() },
      })
      setResVigilancia(r.estado === 200 ? resumenAprobacion(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function ejecutarVigilancia() {
    setOcupado(true)
    setResVigilancia('')
    try {
      const r = await api(`${BASE}/vigilancia/ejecutar`, {
        metodo: 'POST', cuerpo: { descubrir: false, zona: zona.trim() || null },  // el descubrimiento tiene su propio formulario y tarda minutos
      })
      setResVigilancia(r.estado === 200 ? resumenVigilancia(r.datos) : mensajeError(r.estado, r.datos))
      if (r.estado === 200) await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function registrarFuenteWeb(ev) {
    ev.preventDefault()
    setOcupado(true)
    try {
      const r = await api(`${BASE}/fuentes`, {
        metodo: 'POST',
        cuerpo: {
          ...fuenteNueva,
          uso_comercial: true,
          retencion_dias: 90,
          cuota_diaria_items: 400,
          presupuesto_mensual_clp: 0,
          campos_permitidos: [],
          es_perfil_personal: false,
        },
        clave: claveAltaFuenteWeb(),
      })
      setResultado(r.estado === 200 ? 'Fuente web pública registrada (pendiente de aprobación).' : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setFuenteNueva((x) => ({ ...x, url: '', competidor_id: '' }))
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function cargarCsv(ev) {
    ev.preventDefault()
    if (!csvFuente || !csvTexto.trim()) return
    setOcupado(true)
    try {
      const r = await api(`${BASE}/radar/fuentes/${encodeURIComponent(csvFuente)}/carta-csv`, {
        metodo: 'POST', cuerpo: { csv: csvTexto },
      })
      setResultado(r.estado === 200
        ? `CSV: ${r.datos.filas_csv} filas, ${r.datos.precios_observados} precios guardados.`
        : mensajeError(r.estado, r.datos))
      if (r.estado === 200) {
        setCsvTexto('')
        await cargar()
      }
    } finally {
      setOcupado(false)
    }
  }

  async function confirmarEmp(id, aprobar) {
    setOcupado(true)
    try {
      const r = await api(`${BASE}/radar/emparejamientos/${encodeURIComponent(id)}/confirmar`, {
        metodo: 'POST', cuerpo: { aprobar, motivo: aprobar ? 'confirmado en panel' : 'rechazado en panel' },
      })
      if (r.estado !== 200) setAviso(mensajeError(r.estado, r.datos))
      else await cargar()
    } finally {
      setOcupado(false)
    }
  }

  async function verHistorial(id) {
    setElegido(id)
    setHistorial(null)
    setActividad(null)
    setContacto(null)
    if (!id) return
    api(`${BASE}/competidores/${encodeURIComponent(id)}/informe`).then((i) => {
      if (i && i.estado === 200) setContacto({ ...i.datos.contacto, nota: i.datos.nota_contacto, vacio: !i.datos.contacto })
    }).catch(() => {})
    api(`${BASE}/competidores/${encodeURIComponent(id)}/actividad`).then((a) => {
      if (a && a.estado === 200) setActividad(a.datos)
    }).catch(() => {})
    const r = await api(`${BASE}/radar/competidores/${encodeURIComponent(id)}/historial`).catch(() => null)
    if (r && r.estado === 200) setHistorial(r.datos)
    else setAviso(r ? mensajeError(r.estado, r.datos) : 'No hay conexión con el sistema.')
  }

  const kpis = resumen?.kpis
  const porAprobar = fuentesPorAprobar(catalogo.fuentes || [])

  return (
    <div className="competencia" data-testid="panel-competencia">
      {aviso && <div className="aviso error" role="alert">{aviso}</div>}
      <p className="chico">Radar comercial: solo informativo. Las recomendaciones no cambian tus precios ni la carta.</p>

      <nav className="fila" style={{ gap: '.35rem', flexWrap: 'wrap', marginBottom: '.75rem' }} aria-label="Secciones de competencia">
        {SUBS.map((s) => (
          <button
            key={s.id}
            type="button"
            className={sub === s.id ? 'primario' : ''}
            data-testid={`sub-${s.id}`}
            onClick={() => setSub(s.id)}
          >
            {s.label}
          </button>
        ))}
      </nav>

      {resultado && <p role="status" className="chico">{resultado}</p>}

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
                  <tr key={f.fuente_id}><td>{f.competidor}<br /><span className="chico">{f.url}</span>{f.ultimo_aviso && <><br /><span className="chico" data-testid="aviso-fuente">Último aviso: {f.ultimo_aviso}</span></>}</td>
                    <td><span className={`insignia ${f.nota === 'A' || f.nota === 'B' ? 'ok' : 'pendiente'}`}>{ETIQUETA_NOTA[f.nota] || f.nota}</span></td>
                    <td>{f.precios}</td><td>{f.comparables}</td><td className="chico">{f.ultima_lectura_horas == null ? '—' : `hace ${f.ultima_lectura_horas} h`}</td></tr>))}</tbody>
              </table></div>
              <p className="chico">A: 20 o más precios, 5 o más comparables y leída en las últimas 48 h. B: 8 o más precios. C: menos. Solo se afirma una posición con 3 o más competidores.</p>
            </>
          )}
          <p className="chico">{posicion.nota}</p>
        </section>
      )}

      {sub === 'resumen' && (
        <section className="panel" data-testid="radar-resumen">
          <h3>Resumen ejecutivo</h3>
          {kpis && (
            <ul className="lista">
              <li><span>Índice de paridad global</span><strong>{kpis.indice_paridad != null ? kpis.indice_paridad : '—'}</strong></li>
              <li><span>Productos con paridad</span><strong>{kpis.productos_con_paridad} de {kpis.productos_carta}</strong></li>
              <li><span>Oportunidades</span><strong>{kpis.oportunidades}</strong></li>
              <li><span>Fuentes</span><strong>{kpis.fuentes_aprobadas} aprobadas · {kpis.fuentes_pendientes} pendientes</strong></li>
            </ul>
          )}
          {vigilancia && (
            <ul className="lista">{lineasEstadoVigilancia(vigilancia).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>
          )}
          {resumen?.alertas?.length > 0 && (
            <>
              <h4>Alertas recientes</h4>
              <ul className="lista">{resumen.alertas.map((a) => (
                <li key={a.alerta_id}><span>{a.titulo}<br /><span className="chico">{a.detalle}</span></span>
                  <span className="insignia pendiente">{textoSeveridad(a.severidad)}</span></li>
              ))}</ul>
            </>
          )}
        </section>
      )}

      {sub === 'paridad' && (
        <section className="panel" data-testid="radar-paridad">
          <h3>Paridad de precios</h3>
          <p className="chico">Precio Fadwa vs mediana de competencia, ponderado por unidades vendidas en caja.</p>
          {paridad && paridad.filas.length === 0 && <p className="chico">Aún no hay datos de paridad. Aprueba señales o carga una carta.</p>}
          {paridad && paridad.filas.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Producto</th><th>Fadwa</th><th>Mediana mercado</th><th>vs mercado</th><th>Unidades</th><th>Muestra</th></tr></thead>
              <tbody>{paridad.filas.map((f) => (
                <tr key={f.producto_id}>
                  <td><strong>{f.producto}</strong><div className="chico">{f.categoria}</div></td>
                  <td>{pesos(f.precio_fadwa_clp)}</td>
                  <td>{f.mediana_mercado_clp != null ? pesos(f.mediana_mercado_clp) : '—'}</td>
                  <td>{textoParidad(f.diferencia_vs_mercado_pct)}</td>
                  <td>{f.unidades_vendidas}</td>
                  <td className="chico">{f.muestra}{f.confianza_media != null ? ` · ${Math.round(f.confianza_media * 100)} %` : ''}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {sub === 'oportunidades' && (
        <section className="panel" data-testid="radar-oportunidades">
          <h3>Oportunidades</h3>
          <p className="chico">Cruce con costo de receta y ventas reales. Solo recomendación: no aplica cambios.</p>
          {oportunidades && oportunidades.filas.length === 0 && <p className="chico">Sin oportunidades con costo y muestra de mercado suficientes.</p>}
          {oportunidades && oportunidades.filas.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Producto</th><th>Precio</th><th>Costo</th><th>Margen</th><th>Mercado</th><th>Posición</th><th>Rango sugerido</th></tr></thead>
              <tbody>{oportunidades.filas.map((f) => (
                <tr key={f.producto_id}>
                  <td><strong>{f.producto}</strong><div className="chico">{f.recomendacion}</div></td>
                  <td>{pesos(f.precio_actual_clp)}</td>
                  <td>{pesos(f.costo_receta_clp)}</td>
                  <td>{f.margen_actual_pct != null ? `${f.margen_actual_pct} %` : '—'}</td>
                  <td>{pesos(f.mediana_mercado_clp)} <span className="chico">(n={f.muestra})</span></td>
                  <td>{textoPosicionRadar(f.posicion_mercado)}</td>
                  <td className="chico">{pesos(f.rango_sugerido_clp.desde)} – {pesos(f.rango_sugerido_clp.hasta)}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {sub === 'promociones' && (
        <section className="panel" data-testid="radar-promociones">
          <h3>Promociones y cambios</h3>
          {promociones && promociones.cambios_precio?.length === 0 && promociones.promociones?.length === 0 && (
            <p className="chico">Sin cambios de precio ni promociones nuevas detectadas.</p>
          )}
          {promociones?.cambios_precio?.length > 0 && (
            <>
              <h4>Cambios de precio</h4>
              <ul className="lista">{promociones.cambios_precio.map((a, i) => (
                <li key={i}><span>{textoAlertaPrecio({ ...a, tipo: 'cambio_precio', valor_anterior_clp: a.precio_anterior_clp, valor_nuevo_clp: a.precio_nuevo_clp })}
                  <br /><span className="chico">{a.fecha}{a.enlace ? <> · <a href={a.enlace} target="_blank" rel="noopener noreferrer">ver fuente</a></> : null}</span></span></li>
              ))}</ul>
            </>
          )}
          {promociones?.promociones?.length > 0 && (
            <>
              <h4>Promociones y combos</h4>
              <ul className="lista">{promociones.promociones.map((p) => (
                <li key={p.precio_id}><span>{p.competidor}: {p.producto} a {pesos(p.precio_clp)}
                  <br /><span className="chico">{p.fecha}{p.enlace ? <> · <a href={p.enlace} target="_blank" rel="noopener noreferrer">fuente</a></> : null}</span></span>
                  <span className="insignia ok">{textoTipoPrecio(p.tipo_precio)}</span></li>
              ))}</ul>
            </>
          )}
        </section>
      )}

      {sub === 'surtido' && (
        <section className="panel" data-testid="radar-surtido">
          <h3>Huecos de surtido</h3>
          <p className="chico">Productos canónicos vistos en competidores y ausentes en la carta de Fadwa.</p>
          {surtido && surtido.filas.length === 0 && <p className="chico">No hay huecos detectados con los datos actuales.</p>}
          {surtido && surtido.filas.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Producto</th><th>Categoría</th><th>Competidores</th><th>Mediana</th><th>Muestra</th></tr></thead>
              <tbody>{surtido.filas.map((f) => (
                <tr key={f.catalogo_id}>
                  <td><strong>{f.producto}</strong></td>
                  <td>{f.categoria}</td>
                  <td>{f.competidores_con_producto}</td>
                  <td>{f.mediana_mercado_clp != null ? pesos(f.mediana_mercado_clp) : '—'}</td>
                  <td>{f.muestra}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {sub === 'fuentes' && (
        <section className="panel" data-testid="radar-fuentes">
          <h3>Fuentes y vigilancia</h3>
          {puedeGestionar && (
            <div className="panel" data-testid="vigilancia" style={{ marginBottom: '.75rem' }}>
              <h4>Vigilancia automática de la competencia</h4>
              <p className="chico">El sistema busca cafeterías de la zona y lee sus cartas públicas dos veces al día (mañana y tarde). «Revisar ahora» lee de inmediato las fuentes aprobadas. Tú apruebas las fuentes nuevas.</p>
              {vigilancia && <ul className="lista" data-testid="estado-vigilancia">{lineasEstadoVigilancia(vigilancia).map((l, i) => <li key={i}><span className="chico">{l}</span></li>)}</ul>}
              <div className="fila" style={{ flexWrap: 'wrap' }}>
                <button type="button" className="primario" disabled={ocupado} onClick={ejecutarVigilancia} data-testid="ejecutar-vigilancia">{ocupado ? 'Trabajando…' : 'Revisar ahora'}</button>
              </div>
              {porAprobar.length > 0 && (
                <div data-testid="aprobar-fuentes">
                  <p><strong>{porAprobar.length}</strong> {porAprobar.length === 1 ? 'fuente descubierta espera' : 'fuentes descubiertas esperan'} tu aprobación:</p>
                  <ul className="lista" data-testid="fuentes-por-aprobar">{porAprobar.slice(0, 12).map((f) => (
                    <li key={f.fuente_id} style={{ display: 'block' }}>
                      <div className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
                        <span className="chico">{f.url}</span>
                        <span className="fila" style={{ flexWrap: 'wrap' }}>
                          <button type="button" disabled={ocupado || previas[f.fuente_id]?.cargando} onClick={() => verPrevia(f.fuente_id)} data-testid={`previa-${f.fuente_id}`}>Ver qué leería</button>
                          <button type="button" className="primario" disabled={ocupado || motivoAprobar.trim().length < 5} onClick={() => decidirFuente(f.fuente_id, true)}>Aprobar</button>
                          <button type="button" className="peligro" disabled={ocupado || motivoAprobar.trim().length < 5} onClick={() => decidirFuente(f.fuente_id, false)}>Rechazar</button>
                        </span>
                      </div>
                      {previas[f.fuente_id] && (previas[f.fuente_id].cargando
                        ? <p className="chico">Leyendo el sitio…</p>
                        : (
                          <div data-testid="vista-previa">
                            {lineasVistaPrevia(previas[f.fuente_id]).map((l, i) => <p key={i} className="chico">{l}</p>)}
                            {previas[f.fuente_id].ejemplos?.length > 0 && <ul className="lista">{previas[f.fuente_id].ejemplos.map((e, i) => <li key={i}><span className="chico">{textoEjemploPrecio(e)}</span></li>)}</ul>}
                            <p className="chico">Solo es una lectura de prueba: no se guarda nada.</p>
                          </div>))}
                    </li>))}</ul>
                  {porAprobar.length > 12 && <p className="chico">y {porAprobar.length - 12} más…</p>}
                  <div className="fila">
                    <label>Motivo (de la aprobación o del rechazo)<input value={motivoAprobar} onChange={(e) => setMotivoAprobar(e.target.value)} minLength={5} maxLength={300} /></label>
                    <button type="button" className="primario" disabled={ocupado || motivoAprobar.trim().length < 5} onClick={aprobarDescubiertas}>Aprobar todas</button>
                  </div>
                </div>
              )}
              {resVigilancia && <p role="status">{resVigilancia}</p>}
            </div>
          )}
          {vigilancia?.ultima_corrida && (
            <p className="chico">
              Última corrida: {textoEstadoCorrida(vigilancia.ultima_corrida.estado)} · {textoDisparadaPor(vigilancia.ultima_corrida.disparada_por)} · {new Date(vigilancia.ultima_corrida.iniciada_en).toLocaleString('es-CL')}
            </p>
          )}

          <h4>Estado de las fuentes {fuentes && <span className="chico">({fuentes.resumen.total} · {fuentes.resumen.con_alertas} con avisos)</span>}</h4>
          {fuentes && fuentes.fuentes.length === 0 && <p className="chico">Aún no hay fuentes. Descubre competidores o registra una web pública.</p>}
          {fuentes && fuentes.fuentes.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Competidor y fuente</th><th>Estado</th><th>Hoy</th><th>Avisos</th></tr></thead>
              <tbody>
                {fuentes.fuentes.map((f) => {
                  const nivel = nivelMasAlto(f.alertas)
                  return (
                    <tr key={f.fuente_id}>
                      <td><strong>{f.competidor}</strong><br /><span className="chico">{textoMetodo(f.metodo)} · {f.url}</span></td>
                      <td><span className={`insignia ${nivel === 'ok' ? 'ok' : 'pendiente'}`}>{ETIQUETA_NIVEL[nivel]}</span><br /><span className="chico">{textoEstadoFuente(f.estado)}</span></td>
                      <td>{f.items_hoy} de {f.cuota_diaria_items}</td>
                      <td>{f.alertas.length === 0 ? <span className="chico">Sin avisos</span> : <ul className="lista">{f.alertas.map((a, i) => <li key={i}>{a.texto}</li>)}</ul>}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table></div>
          )}

          {puedeGestionar && (
            <>
              <h4>Alta de fuente web pública</h4>
              <form className="campos" onSubmit={registrarFuenteWeb}>
                <label>Competidor
                  <select required value={fuenteNueva.competidor_id} onChange={(e) => setFuenteNueva((x) => ({ ...x, competidor_id: e.target.value }))}>
                    <option value="">Elegir…</option>
                    {catalogo.competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
                  </select>
                </label>
                <label>URL HTTPS<input required value={fuenteNueva.url} placeholder="https://…" onChange={(e) => setFuenteNueva((x) => ({ ...x, url: e.target.value }))} /></label>
                <label>Vigencia<input required type="date" value={fuenteNueva.vigencia_hasta} onChange={(e) => setFuenteNueva((x) => ({ ...x, vigencia_hasta: e.target.value }))} /></label>
                <button className="primario" disabled={ocupado} type="submit">Registrar web pública</button>
              </form>

              <h4>Carga CSV de carta competidora</h4>
              <p className="chico">Columnas: producto, precio; opcionales: tamaño, tipo, categoría, enlace. La fuente debe estar aprobada.</p>
              <form className="campos" onSubmit={cargarCsv}>
                <label>Fuente aprobada
                  <select required value={csvFuente} onChange={(e) => setCsvFuente(e.target.value)}>
                    <option value="">Elegir…</option>
                    {(catalogo.fuentes || []).filter((f) => f.estado === 'aprobada').map((f) => (
                      <option key={f.fuente_id} value={f.fuente_id}>{f.url} ({textoMetodo(f.metodo)})</option>
                    ))}
                  </select>
                </label>
                <label>CSV<textarea value={csvTexto} onChange={(e) => setCsvTexto(e.target.value)} rows={5} placeholder={'producto,precio,tamaño\nLatte,3500,grande'} style={{ width: '100%', fontFamily: 'inherit' }} /></label>
                <button className="primario" disabled={ocupado || !csvFuente || !csvTexto.trim()} type="submit">Cargar carta</button>
              </form>

              <h4>Encontrar competidores por zona</h4>
              <form className="fila" onSubmit={descubrir}>
                <label>Zona<input value={zona} onChange={(e) => setZona(e.target.value)} maxLength={80} required /></label>
                <label>Categoría<input value={categoria} onChange={(e) => setCategoria(e.target.value)} maxLength={80} required list="cats-mercado" /></label>
                <datalist id="cats-mercado">
                  <option value="cafeteria" /><option value="panaderia" /><option value="pasteleria" /><option value="tienda_cafe" />
                </datalist>
                <button className="primario" disabled={ocupado}>{ocupado ? 'Buscando…' : 'Buscar'}</button>
              </form>
              <p className="chico">Usa datos abiertos. Las fuentes quedan pendientes hasta que otra persona las apruebe.</p>
            </>
          )}

          <h4>Historial de precios por competidor</h4>
          <div className="fila">
            <select aria-label="Competidor historial" value={elegido} onChange={(e) => verHistorial(e.target.value)}>
              <option value="">Elegir competidor…</option>
              {catalogo.competidores.map((c) => <option key={c.competidor_id} value={c.competidor_id}>{c.nombre}</option>)}
            </select>
            {elegido && <a className="boton" href={urlApi(`${BASE}/competidores/${encodeURIComponent(elegido)}/informe?formato=csv`)} data-testid="exportar-informe">Descargar para planilla</a>}
          </div>
          {historial && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Producto</th><th>Precio</th><th>Tipo</th><th>Fecha</th><th>Confianza</th></tr></thead>
              <tbody>{historial.serie.map((p) => (
                <tr key={p.precio_id}>
                  <td>{p.nombre_original || p.producto}{p.variante ? ` · ${p.variante}` : ''}</td>
                  <td>{pesos(p.precio_clp)}</td>
                  <td>{textoTipoPrecio(p.tipo_precio)}</td>
                  <td className="chico">{new Date(p.observado_en).toLocaleString('es-CL')}</td>
                  <td className="chico">{Math.round(p.confianza * 100)} %</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
          {contacto && (
            <div data-testid="contacto-competidor" style={{ marginTop: '1rem' }}>
              <h4>Contacto del negocio</h4>
              {contacto.vacio
                ? <p className="chico">Aún no se capturó contacto de este negocio: se completa cuando se lee su sitio aprobado.</p>
                : <ul className="lista">{lineasContacto(contacto).map((l, i) => <li key={i}><span>{l}</span></li>)}</ul>}
              <p className="chico">{contacto.nota}</p>
            </div>
          )}
          {actividad && (
            <div data-testid="actividad-competidor" style={{ marginTop: '1rem' }}>
              <h4>Actividad en redes (últimos 30 días)</h4>
              {actividad.frecuencia.muestra_insuficiente
                ? <p className="chico">Muestra insuficiente: {actividad.frecuencia.publicaciones} de {actividad.frecuencia.minimo} publicaciones necesarias. Se completa a medida que el sistema revisa sus cuentas aprobadas.</p>
                : <><p><strong>Cuándo publica:</strong></p><ul className="lista">{actividad.frecuencia.mejores_tramos.map((t, i) => <li key={i}><span>{textoTramo(t)}</span></li>)}</ul></>}
              {actividad.hashtags.length > 0 && <><p><strong>Hashtags más usados:</strong></p><ul className="lista">{actividad.hashtags.map((h) => <li key={h.hashtag}><span>{textoHashtag(h)}</span></li>)}</ul></>}
              {actividad.interaccion.publicaciones_con_dato > 0 && <p className="chico">Interacción pública total: {actividad.interaccion.total} en {actividad.interaccion.publicaciones_con_dato} publicaciones (indicador, no ventas). {actividad.interaccion.nota_temas}</p>}
              <p className="chico">{actividad.nota}</p>
            </div>
          )}
        </section>
      )}

      {sub === 'emparejar' && (
        <section className="panel" data-testid="radar-emparejar">
          <h3>Emparejar carta Fadwa ↔ mercado</h3>
          <p className="chico">Sugerencias automáticas por similitud; la confirmación es humana y deja trazabilidad.</p>
          {emparejamientos && emparejamientos.emparejamientos.length === 0 && <p className="chico">Sin emparejamientos. Se generan al abrir esta vista si hay catálogo y carta.</p>}
          {emparejamientos && emparejamientos.emparejamientos.length > 0 && (
            <div className="tabla-scroll"><table className="tabla">
              <thead><tr><th>Canónico</th><th>Producto Fadwa</th><th>Estado</th><th>Confianza</th><th /></tr></thead>
              <tbody>{emparejamientos.emparejamientos.map((e) => (
                <tr key={e.emparejamiento_id}>
                  <td><strong>{e.catalogo}</strong><div className="chico">{e.categoria}</div></td>
                  <td>{e.producto}{e.variante ? ` · ${e.variante}` : ''}</td>
                  <td><span className={`insignia ${e.estado === 'confirmado' ? 'ok' : 'pendiente'}`}>{textoEstadoEmpareje(e.estado)}</span></td>
                  <td className="chico">{Math.round(e.confianza * 100)} % · {e.origen}</td>
                  <td className="fila">
                    {puedeGestionar && e.estado === 'sugerido' && (
                      <>
                        <button type="button" className="primario" disabled={ocupado} onClick={() => confirmarEmp(e.emparejamiento_id, true)}>Confirmar</button>
                        <button type="button" disabled={ocupado} onClick={() => confirmarEmp(e.emparejamiento_id, false)}>Rechazar</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </section>
      )}
    </div>
  )
}
