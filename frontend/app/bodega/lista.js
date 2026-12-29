'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { fechaChile, pesos } from '../../lib/formato.js'
import { cantidad, precioVisible, saludInventario } from '../../lib/bodega.js'
import { mensajeError } from '../../lib/mensajes.js'

const BASE = '/cafeteria/abastecimiento'
const HREF_ABASTECIMIENTO = '/bodega?grupo=compras&pestana=abastecimiento'
const ESTADO = { agotado: 'Agotado', bajo_minimo: 'En su mínimo o menos', justo: 'Justo: quedará en su mínimo al cerrar las cuentas abiertas', semana: 'No alcanza para lo que se usa en una semana' }
const verMercado = (m, unidad) => { const p = precioVisible(m.neto_por_unidad, unidad); return p ? `${pesos(p.valor)} / ${p.unidad}` : '—' }
const cifra = (v) => (v === null || v === undefined ? '—' : Number(v).toLocaleString('es-CL', { maximumFractionDigits: 2 }))

/**
 * Reporte visual de salud del inventario en Existencias (no es lista de compra).
 * Usa las existencias ya cargadas + mínimos de reposición si están disponibles.
 */
export function SaludInventario({ sucursal, existencias }) {
  const [reposicion, setReposicion] = useState([])

  useEffect(() => {
    if (!sucursal) return
    let vivo = true
    api(`${BASE}/${sucursal}/reposicion`)
      .then((r) => { if (vivo && r.estado === 200) setReposicion(r.datos || []) })
      .catch(() => {})
    return () => { vivo = false }
  }, [sucursal])

  const salud = saludInventario(existencias || [], reposicion)
  const { ok, critico, sin_conteo: sinConteo, total } = salud
  const vacio = !total

  return (
    <section className="panel bloque salud-inventario" data-testid="salud-inventario">
      <div className="salud-inventario-fila">
        <div className="salud-inventario-izq">
          <h2>Salud de inventario</h2>
          <p className="chico">
            {vacio
              ? 'Sin insumos registrados.'
              : `Cobertura de los ${total.toLocaleString('es-CL')} insumos del local (reporte, no lista de compra).`}
          </p>
          {!vacio && (
            <>
              <div
                className="salud-barra"
                role="img"
                aria-label={`Con stock OK ${ok.cuenta} (${ok.pct}%). Bajo mínimo o crítico ${critico.cuenta} (${critico.pct}%). Sin conteo inicial ${sinConteo.cuenta} (${sinConteo.pct}%).`}
                data-testid="salud-barra-cobertura"
              >
                {ok.cuenta > 0 && <span className="salud-seg ok" style={{ flexGrow: ok.cuenta }} />}
                {critico.cuenta > 0 && <span className="salud-seg critico" style={{ flexGrow: critico.cuenta }} />}
                {sinConteo.cuenta > 0 && <span className="salud-seg sin-conteo" style={{ flexGrow: sinConteo.cuenta }} />}
              </div>
              <ul className="salud-leyenda" data-testid="salud-leyenda">
                <li><span className="salud-punto ok" aria-hidden="true" /> Con stock OK · {ok.cuenta} ({ok.pct}%)</li>
                <li><span className="salud-punto critico" aria-hidden="true" /> Bajo mínimo / Crítico · {critico.cuenta} ({critico.pct}%)</li>
                <li><span className="salud-punto sin-conteo" aria-hidden="true" /> Sin conteo inicial · {sinConteo.cuenta} ({sinConteo.pct}%)</li>
              </ul>
            </>
          )}
        </div>
        <a
          className="enlace salud-enlace-abastecimiento"
          href={HREF_ABASTECIMIENTO}
          data-testid="ir-a-abastecimiento"
        >
          Ir a Abastecimiento →
        </a>
      </div>
    </section>
  )
}

// Lista de compras de la semana (legado exportado): el motor operativo vive en Abastecimiento.
// Se conserva el componente y sus llamadas a lista-semanal para no romper callers/tests.
export function ListaSemanal({ sucursal, prepara, ejecutar }) {
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')
  const [verAhora, setVerAhora] = useState(false)

  const cargar = useCallback(async () => {
    if (!sucursal) return
    try {
      const r = await api(`${BASE}/${sucursal}/lista-semanal`)
      if (r.estado === 200) { setDatos(r.datos); setError('') } else setError(mensajeError(r.estado, r.datos))
    } catch {
      setError('Sin conexión con el sistema.')
    }
  }, [sucursal])

  useEffect(() => { cargar() }, [cargar])

  async function preparar() {
    await ejecutar(`lista-semanal:${sucursal}:${datos.semana}`, `${BASE}/${sucursal}/lista-semanal`, {}, 'Lista de la semana preparada.')
    await cargar()
  }

  if (error) return <div className="aviso error" role="alert">{error}</div>
  if (!datos) return null
  const g = datos.guardada
  const lista = g && !verAhora ? g : datos.ahora
  return (
    <section className="panel bloque">
      <h2>Lista de compras de la semana</h2>
      <p className="chico">{g ? `Preparada por ${g.preparada_por || '—'} el ${fechaChile(g.preparada_en)}.`
        : 'Se prepara los lunes. La de esta semana todavía no está preparada: abajo ves lo que falta en este momento.'}</p>
      {lista.cuentas_abiertas > 0 && <p className="chico">{lista.cuentas_abiertas === 1 ? 'Hay 1 cuenta abierta con productos que todavía no se descuentan' : `Hay ${lista.cuentas_abiertas} cuentas abiertas con productos que todavía no se descuentan`} del inventario.</p>}
      {lista.lineas.length === 0 && <p className="chico">No falta nada.</p>}
      {lista.lineas.length > 0 && (
        <div className="tabla-scroll">
          <table className="tabla">
            <thead><tr><th>Insumo</th><th>Queda en total</th><th>Bodega / cocina</th><th>Uso por semana</th><th>En cuentas abiertas</th><th>Mínimo / ideal</th><th>Ya pedido</th><th>Sugerido</th><th>Más barato en Chillán</th></tr></thead>
            <tbody>
              {lista.lineas.map((l) => (
                <tr key={l.insumo_id}>
                  <td>{l.nombre}<div className={`chico ${l.estado === 'agotado' ? 'alerta' : ''}`}>{ESTADO[l.estado]}</div>
                    {l.minimo === null && <div className="chico">Sin mínimo configurado</div>}</td>
                  <td>{cantidad(l.disponible, l.unidad)}</td>
                  <td>{l.en_bodega === undefined ? '—' : `${cantidad(l.en_bodega, l.unidad)} / ${cantidad(l.en_cocina, l.unidad)}`}</td>
                  <td>{Number(l.consumo_semanal) ? cantidad(l.consumo_semanal, l.unidad) : '—'}</td>
                  <td>{Number(l.en_cuentas_abiertas) ? cantidad(l.en_cuentas_abiertas, l.unidad) : '—'}</td>
                  <td>{cantidad(l.minimo, l.unidad)} / {cantidad(l.objetivo, l.unidad)}</td>
                  <td>{Number(l.en_camino) ? cifra(l.en_camino) : '—'}</td>
                  <td>{cifra(l.sugerido)}</td>
                  <td>{l.mercado ? <>{verMercado(l.mercado, l.unidad)}<div className="chico">{l.mercado.comercio}</div>
                    {l.mercado.por_actualizar && <div className="chico alerta">Actualizar precio</div>}</> : <span className="chico">Sin precio: anótalo en «Precios»</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {(lista.traslados || []).length > 0 && (
        <>
          <h3>Traer de la bodega (no comprar)</h3>
          <p className="chico">En la cocina falta, pero hay guardado. Anótalo en «Pasar a cocina» cuando lo lleves.</p>
          <div className="tabla-scroll">
            <table className="tabla">
              <thead><tr><th>Insumo</th><th>En cocina</th><th>En bodega</th><th>Traer</th></tr></thead>
              <tbody>
                {lista.traslados.map((t) => (
                  <tr key={t.insumo_id}><td>{t.nombre}</td><td>{cantidad(t.en_cocina, t.unidad)}</td><td>{cantidad(t.en_bodega, t.unidad)}</td><td>{cantidad(t.cantidad, t.unidad)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div className="fila">
        {!g && prepara && <button className="primario" disabled={!!datos.impedimento} onClick={preparar}>Preparar la lista de esta semana</button>}
        {g && <button onClick={() => setVerAhora((v) => !v)}>{verAhora ? 'Ver la lista guardada' : 'Ver cómo está ahora'}</button>}
        <a className="enlace" href={urlApi(`${BASE}/${sucursal}/lista-compras.csv`)} download>Descargar para Excel</a>
      </div>
      {!g && prepara && datos.impedimento && <p className="chico">Todavía no se puede preparar: {datos.impedimento}.</p>}
      {lista.lineas.some((l) => l.sugerido !== null) && <p className="chico">Para pedir lo sugerido, ve a «Pedir compra».</p>}
      {lista.lineas.some((l) => !l.mercado || l.mercado.por_actualizar) && <p className="chico">Antes de comprar, actualiza en «Precios» los precios de mercado marcados (sin IVA, Chillán).</p>}
    </section>
  )
}
