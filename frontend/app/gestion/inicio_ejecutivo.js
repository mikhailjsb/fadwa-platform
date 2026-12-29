'use client'

import { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { puedeVerCostos } from '../../lib/roles.js'
import { useAmbito } from '../../lib/ambito.js'
import { resumenMargen, resumenQuiebres, textoIndiceParidad, textoReputacion, textoVentaDia } from '../../lib/inicio.js'

const pedir = (ruta) => api(ruta).then((r) => (r.estado === 200 ? r.datos : null)).catch(() => null)

function Tarjeta({ titulo, valor, detalle, href, alerta, testId }) {
  const cuerpo = (
    <>
      <span className="chico">{titulo}</span>
      <strong className={`inicio-valor${alerta ? ' alerta' : ''}`}>{valor}</strong>
      <span className="chico">{detalle}</span>
    </>
  )
  return href
    ? <a className="inicio-tarjeta" href={href} data-testid={testId}>{cuerpo}</a>
    : <div className="inicio-tarjeta" data-testid={testId}>{cuerpo}</div>
}

/** Resumen ejecutivo: lo que hay que mirar hoy, en una pantalla. Cada tarjeta lleva a su detalle. */
export function InicioEjecutivo({ sucursal }) {
  const { ambito } = useAmbito()
  const veCostos = puedeVerCostos(ambito?.roles || [])
  const [d, setD] = useState(null)
  useEffect(() => {
    if (!sucursal || !ambito) return              // sin el ámbito no se sabe si pedir costos: evitaba pedir todo dos veces
    const s = encodeURIComponent(sucursal)
    Promise.all([
      pedir(`/cafeteria/inteligencia/sucursales/${s}/resumen-diario`),
      veCostos ? pedir(`/cafeteria/mercado/radar/alertas-costo?sucursal_id=${s}`) : Promise.resolve(null),
      pedir(`/cafeteria/mercado/radar/resumen?sucursal_id=${s}`),
      pedir('/cafeteria/mercado/valoraciones'),
    ]).then(([dia, margen, radar, val]) => setD({ dia, margen, radar, val }))
  }, [sucursal, ambito, veCostos])

  if (!d) return <p className="chico">Cargando el resumen…</p>
  const venta = textoVentaDia(d.dia)
  const quiebres = resumenQuiebres(d.dia)
  const margen = resumenMargen(d.margen)
  const paridad = textoIndiceParidad(d.radar?.kpis?.indice_paridad)
  const alertas = (d.radar?.alertas || []).filter((a) => !a.leida).slice(0, 4)
  return (
    <div className="bloque" data-testid="inicio-ejecutivo">
      <div className="inicio-rejilla">
        <Tarjeta testId="kpi-venta" titulo="Venta del día" valor={venta.valor} detalle={venta.detalle} href="/gestion?seccion=clientes&pestana=inteligencia" />
        <Tarjeta testId="kpi-quiebres" titulo="Quiebres de stock" valor={quiebres.cuenta} detalle={quiebres.texto} alerta={quiebres.cuenta > 0} href="/bodega?grupo=compras&pestana=abastecimiento" />
        {veCostos && <Tarjeta testId="kpi-margen" titulo="Márgenes en riesgo" valor={margen.cuenta} detalle={margen.texto} alerta={margen.cuenta > 0} href="/gestion?seccion=clientes&pestana=inteligencia" />}
        <Tarjeta testId="kpi-mercado" titulo="Índice de precios vs mercado" valor={paridad.valor} detalle={paridad.detalle} href="/gestion?seccion=clientes&pestana=competencia" />
      </div>
      <div className="inicio-columnas">
        <section className="panel">
          <h3>Más vendidos hoy</h3>
          <ul className="chico">
            {(d.dia?.top5 || []).length === 0 && <li>Sin ventas aún</li>}
            {(d.dia?.top5 || []).map((p) => <li key={p.producto_id}>{p.nombre} ({p.unidades_netas})</li>)}
          </ul>
          <p className="chico">Hora punta: {d.dia?.hora_punta ? d.dia.hora_punta.hora : '—'} · Mermas del día: {d.dia?.mermas_dia?.unidades ?? 0} u</p>
        </section>
        <section className="panel">
          <h3>Mercado y reputación</h3>
          <p className="chico">{textoReputacion(d.val)}</p>
          <p className="chico">
            {d.radar?.kpis ? `${d.radar.kpis.oportunidades} oportunidades de precio · ${d.radar.kpis.fuentes_pendientes} fuentes por aprobar` : 'Sin datos del radar'}
          </p>
          <ul className="chico">{alertas.map((a) => <li key={a.alerta_id}>{a.titulo}</li>)}</ul>
        </section>
      </div>
    </div>
  )
}
