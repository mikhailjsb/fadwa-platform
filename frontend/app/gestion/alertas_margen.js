'use client'

import { useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { textoCaida, textoInsumo, textoSugerencia } from '../../lib/alerta_margen.js'
import { pesos } from '../../lib/formato.js'

export function AlertasMargen({ sucursal }) {
  const [datos, setDatos] = useState(null)
  useEffect(() => {
    if (!sucursal) return
    api(`/cafeteria/mercado/radar/alertas-costo?sucursal_id=${encodeURIComponent(sucursal)}`)
      .then((r) => setDatos(r.estado === 200 ? r.datos : null)).catch(() => setDatos(null))
  }, [sucursal])
  if (!datos || !datos.alertas.length) return null
  return (
    <section className="panel aviso-margen" data-testid="alertas-margen" aria-label="Productos que pierden margen">
      <h3>Subió un costo: {datos.alertas.length} {datos.alertas.length === 1 ? 'producto pierde' : 'productos pierden'} margen</h3>
      <ul>
        {datos.alertas.slice(0, 5).map((a) => (
          <li key={a.producto_id}>
            <strong>{a.producto}</strong> — {textoCaida(a)}; costo {pesos(a.costo_antes_clp)} → {pesos(a.costo_ahora_clp)}
            {' '}por {a.insumos.map(textoInsumo).join(', ')}. <span className="chico">{textoSugerencia(a)}</span>
          </li>
        ))}
      </ul>
      <p className="chico">{datos.nota}</p>
    </section>
  )
}
