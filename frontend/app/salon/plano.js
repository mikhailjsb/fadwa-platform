'use client'

import { useRef, useState } from 'react'
import { estadoMesa, mesasEnChoque, mover, ajustar, limitar } from '../../lib/salon.js'

const ICONO = { meson: '▭', vitrina: '▦', caja: '▣', refrigerador: '❄', lavafondo: '◌', horno: '▤', cafetera: '☕', estante: '☰', bano: '⚲', zona_espera: '', puerta: '', otro: '' }

/** Dibuja el local a escala (1 unidad = 1 cm). Las mesas se arrastran con mouse o dedo cuando `editable`; el mobiliario fijo también si `editarFijos`. */
export default function PlanoSalon({ plano, mesas, elementos = [], seleccionada, onSeleccionar, editable = false, editarFijos = false, onMoverMesa, onMoverElemento }) {
  const svg = useRef(null)
  const [arrastre, setArrastre] = useState(null)
  const choque = mesasEnChoque(mesas, elementos)
  const W = plano.ancho_cm
  const H = plano.alto_cm

  function cmPorPx() {
    const r = svg.current.getBoundingClientRect()
    return W / r.width
  }

  function empezar(e, tipo, id, pieza) {
    if (!(tipo === 'mesa' ? editable : editarFijos)) return
    e.currentTarget.setPointerCapture(e.pointerId)
    setArrastre({ tipo, id, x0: e.clientX, y0: e.clientY, pieza, dx: 0, dy: 0 })
  }
  function arrastrar(e) {
    if (!arrastre) return
    const k = cmPorPx()
    setArrastre({ ...arrastre, dx: (e.clientX - arrastre.x0) * k, dy: (e.clientY - arrastre.y0) * k })
  }
  function soltar() {
    if (!arrastre) return
    const { tipo, id, pieza, dx, dy } = arrastre
    setArrastre(null)
    if (Math.abs(dx) < 3 && Math.abs(dy) < 3) return
    if (tipo === 'mesa') onMoverMesa && onMoverMesa(id, mover(pieza, dx, dy, plano))
    else {
      const l = limitar(ajustar(pieza.x + dx), ajustar(pieza.y + dy), pieza.ancho, pieza.alto, plano)
      onMoverElemento && onMoverElemento(id, { x: l.x, y: l.y })
    }
  }

  const posicion = (tipo, id, base) => (arrastre && arrastre.tipo === tipo && arrastre.id === id ? { x: base.x + arrastre.dx, y: base.y + arrastre.dy } : base)

  return (
    <svg ref={svg} className="plano-salon" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Plano del salón, ${W / 100} por ${H / 100} metros`}
      onPointerMove={arrastrar} onPointerUp={soltar} onPointerCancel={soltar}>
      <defs>
        <pattern id="grilla" width="100" height="100" patternUnits="userSpaceOnUse"><path d="M 100 0 L 0 0 0 100" fill="none" stroke="#e8e1d2" strokeWidth="1" /></pattern>
      </defs>
      <rect x="0" y="0" width={W} height={H} className="plano-fondo" />
      <rect x="0" y="0" width={W} height={H} fill="url(#grilla)" />
      <rect x="0" y="0" width={W} height={H} className="plano-muro" />
      {elementos.map((e, i) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        return (
          <g key={`e${i}`} transform={`translate(${p.x} ${p.y})`} className={`plano-fijo plano-${e.tipo} ${editarFijos ? 'editable' : ''}`}
            onPointerDown={(ev) => empezar(ev, 'elemento', i, e)} data-testid={`fijo-${i}`}>
            <rect width={e.ancho} height={e.alto} rx={e.tipo === 'zona_espera' ? 14 : 6} />
            <text x={e.ancho / 2} y={e.alto / 2} textAnchor="middle" dominantBaseline="middle" className="plano-etiqueta-fija"
              fontSize={Math.max(Math.min(e.ancho, e.alto) / 5, 16)}>{ICONO[e.tipo] ? `${ICONO[e.tipo]} ` : ''}{e.nombre}</text>
          </g>
        )
      })}
      {mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined).map((m) => {
        const p = posicion('mesa', m.mesa_id, { x: m.pos_x, y: m.pos_y })
        const cx = m.ancho_cm / 2
        const cy = m.alto_cm / 2
        const estado = estadoMesa(m)
        return (
          <g key={m.mesa_id} transform={`translate(${p.x} ${p.y}) rotate(${m.rotacion} ${cx} ${cy})`}
            className={`plano-mesa ${estado} ${seleccionada === m.mesa_id ? 'elegida' : ''} ${choque.has(m.mesa_id) ? 'choque' : ''} ${editable ? 'movible' : ''}`}
            onPointerDown={(ev) => empezar(ev, 'mesa', m.mesa_id, m)} onClick={() => onSeleccionar && onSeleccionar(m.mesa_id)}
            tabIndex={0} role="button" aria-label={`${m.nombre}: ${estado === 'ocupada' ? 'ocupada' : 'libre'}, ${m.asientos} asientos`}
            onKeyDown={(ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); onSeleccionar && onSeleccionar(m.mesa_id) } }} data-testid={`mesa-${m.mesa_id}`}>
            {m.forma === 'redonda'
              ? <ellipse cx={cx} cy={cy} rx={cx} ry={cy} />
              : <rect width={m.ancho_cm} height={m.alto_cm} rx={m.forma === 'rectangular' ? 8 : 12} />}
            <g transform={`rotate(${-m.rotacion} ${cx} ${cy})`}>
              <text x={cx} y={cy - 6} textAnchor="middle" className="plano-nombre" fontSize={Math.max(Math.min(m.ancho_cm, m.alto_cm) / 4.2, 16)}>{m.nombre}</text>
              <text x={cx} y={cy + Math.max(Math.min(m.ancho_cm, m.alto_cm) / 4, 16)} textAnchor="middle" className="plano-detalle" fontSize={Math.max(Math.min(m.ancho_cm, m.alto_cm) / 6, 13)}>
                {estado === 'ocupada' ? 'ocupada' : `${m.asientos} asientos`}
              </text>
            </g>
          </g>
        )
      })}
    </svg>
  )
}
