'use client'

import { useId, useRef, useState } from 'react'
import {
  ALTO_ETIQUETA_ZONA, colorAmbiente, esZona, estadoMesa, mesasEnChoque, mover, ajustar, limitar,
} from '../../lib/salon.js'

/** Símbolo geométrico mínimo por tipo de mobiliario (sin emoji). */
const GLIFO = {
  meson: 'M12 8h40v28H12z M20 14h24',
  barra: 'M8 18h48v20H8z M16 24h32',
  vitrina: 'M10 12h44v30H10z M10 22h44 M22 12v30 M42 12v30',
  vitrina_curva: 'M12 14c0 20 8 36 20 36s20-16 20-36H12z M18 22h28',
  caja: 'M14 16h36v24H14z M22 28h20',
  refrigerador: 'M18 8h28v44H18z M18 30h28 M32 18v8',
  lavafondo: 'M12 18h40v20H12z M32 22v12',
  horno: 'M14 12h36v36H14z M22 20h20v12H22z',
  cafetera: 'M20 14h24v28H20z M44 22h8v12 M28 8h8',
  cafe_turco: 'M22 18h20v22H22z M28 12h8 M18 28h4 M42 28h4',
  vajillero: 'M14 10h36v44H14z M14 24h36 M14 38h36 M22 14v36',
  atril: 'M20 48h24 M32 48V22 M18 22h28l-4 10H22z',
  estante: 'M10 14h44 M10 28h44 M10 42h44',
  bano: 'M18 12h28v40H18z M28 20v8',
  puerta: 'M20 8h24v48H20z',
  planta: 'M32 48V28 M22 34c6-8 14-8 20 0 M26 26c4-8 12-8 16 0',
  jardinera: 'M10 36h44v12H10z M20 20c4-10 10-10 14 0 M34 18c4-10 10-10 14 0',
  toldo: 'M8 28h48 M12 28c4 10 12 10 16 0 M36 28c4 10 12 10 16 0',
  pared: 'M28 6v52 M22 6h12',
  otro: 'M16 16h32v32H16z',
}

function Glifo({ tipo, size = 22 }) {
  const d = GLIFO[tipo]
  if (!d) return null
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className="plano-glifo">
      <path d={d} fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function detalleMesa(m, estado) {
  if (estado === 'ocupada') {
    if (m.saldo_clp !== null && m.saldo_clp !== undefined) {
      try { return new Intl.NumberFormat('es-CL', { style: 'currency', currency: 'CLP', maximumFractionDigits: 0 }).format(m.saldo_clp) }
      catch { return 'ocupada' }
    }
    return 'ocupada'
  }
  if (m.fusion_de && m.fusion_de.length) return `junta · ${m.asientos}`
  return `${m.asientos} asientos`
}

function colorDeZona(e) {
  const c = colorAmbiente(e.color || (e.tipo === 'zona_espera' ? 'teal_claro' : 'salvia'))
  return c
}

/** Dibuja el local a escala (1 unidad = 1 cm). Arrastre con mouse/dedo si `editable`; mobiliario si `editarFijos`. */
export default function PlanoSalon({
  plano, mesas, elementos = [], seleccionadas = [], seleccionElemento = null,
  onSeleccionar, onSeleccionarElemento, editable = false, editarFijos = false,
  onMoverMesa, onMoverElemento, grilla,
}) {
  const svg = useRef(null)
  const uid = useId().replace(/:/g, '')
  const [arrastre, setArrastre] = useState(null)
  const choque = mesasEnChoque(mesas, elementos)
  const W = plano.ancho_cm
  const H = plano.alto_cm
  const verGrilla = grilla ?? editable
  const zonas = elementos.map((e, i) => ({ e, i })).filter(({ e }) => esZona(e.tipo))
  const fijos = elementos.map((e, i) => ({ e, i })).filter(({ e }) => !esZona(e.tipo))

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

  const posicion = (tipo, id, base) => (arrastre && arrastre.tipo === tipo && arrastre.id === id
    ? { x: base.x + arrastre.dx, y: base.y + arrastre.dy } : base)

  return (
    <svg ref={svg} className={`plano-salon ${editable ? 'plano-editando' : 'plano-vista'}`}
      viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Plano del salón, ${W / 100} por ${H / 100} metros`}
      onPointerMove={arrastrar} onPointerUp={soltar} onPointerCancel={soltar}>
      <defs>
        <pattern id={`grilla-${uid}`} width="100" height="100" patternUnits="userSpaceOnUse">
          <path d="M 100 0 L 0 0 0 100" fill="none" stroke="var(--line)" strokeWidth="1.2" opacity="0.55" />
        </pattern>
        <linearGradient id={`piso-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--paper)" />
          <stop offset="100%" stopColor="var(--cream)" />
        </linearGradient>
      </defs>

      <rect x="0" y="0" width={W} height={H} fill={`url(#piso-${uid})`} className="plano-fondo" rx="10" />
      {verGrilla && <rect x="0" y="0" width={W} height={H} fill={`url(#grilla-${uid})`} pointerEvents="none" />}
      <rect x="3" y="3" width={W - 6} height={H - 6} className="plano-muro" rx="8" />

      {/* Escala: barra de 1 m en la esquina inferior. */}
      <g className="plano-escala" transform={`translate(16 ${H - 36})`} pointerEvents="none">
        <line x1="0" y1="0" x2="100" y2="0" stroke="var(--brown)" strokeWidth="2.5" />
        <line x1="0" y1="-6" x2="0" y2="6" stroke="var(--brown)" strokeWidth="2" />
        <line x1="100" y1="-6" x2="100" y2="6" stroke="var(--brown)" strokeWidth="2" />
        <text x="50" y="16" textAnchor="middle" className="plano-escala-texto" fontSize="12">1 m</text>
      </g>

      {zonas.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const col = colorDeZona(e)
        const elegida = seleccionElemento === i
        return (
          <g key={`z${i}`} transform={`translate(${p.x} ${p.y})`}
            className={`plano-fijo plano-zona ${editarFijos ? 'editable' : ''} ${elegida ? 'fijo-elegido' : ''}`}
            onPointerDown={(ev) => {
              if (editarFijos) empezar(ev, 'elemento', i, e)
              else if (editable && onSeleccionarElemento) onSeleccionarElemento(i)
            }}
            onClick={(ev) => { if (editable && onSeleccionarElemento) { ev.stopPropagation(); onSeleccionarElemento(i) } }}
            data-testid={`fijo-${i}`}>
            <rect width={e.ancho} height={e.alto} rx="16" fill={col.fill} stroke={col.stroke}
              strokeWidth={elegida ? 4 : 2} strokeDasharray="12 9" />
          </g>
        )
      })}

      {fijos.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const pad = Math.min(14, Math.max(8, Math.min(e.ancho, e.alto) * 0.08))
        const fs = Math.min(Math.max(Math.min(e.ancho, e.alto) / 5.2, 12), 18)
        const rot = e.rotacion || 0
        const cx = e.ancho / 2
        const cy = e.alto / 2
        const elegida = seleccionElemento === i
        return (
          <g key={`e${i}`} transform={`translate(${p.x} ${p.y}) rotate(${rot} ${cx} ${cy})`}
            className={`plano-fijo plano-${e.tipo} ${editarFijos ? 'editable' : ''} ${elegida ? 'fijo-elegido' : ''}`}
            onPointerDown={(ev) => {
              if (editarFijos) empezar(ev, 'elemento', i, e)
              else if (editable && onSeleccionarElemento) onSeleccionarElemento(i)
            }}
            onClick={(ev) => { if (editable && onSeleccionarElemento) { ev.stopPropagation(); onSeleccionarElemento(i) } }}
            data-testid={`fijo-${i}`}>
            <rect width={e.ancho} height={e.alto} rx="10" strokeWidth={elegida ? 3.2 : 1.6} />
            <g transform={`translate(${e.ancho / 2 - 11} ${pad})`} className="plano-glifo-wrap">
              <Glifo tipo={e.tipo} size={22} />
            </g>
            <foreignObject x={pad} y={pad + 24} width={Math.max(e.ancho - pad * 2, 1)} height={Math.max(e.alto - pad * 2 - 24, 1)}>
              <div className="plano-fijo-etiqueta" style={{ fontSize: `${fs}px` }}>
                <span>{e.nombre}</span>
              </div>
            </foreignObject>
          </g>
        )
      })}

      {mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined).map((m) => {
        const p = posicion('mesa', m.mesa_id, { x: m.pos_x, y: m.pos_y })
        const cx = m.ancho_cm / 2
        const cy = m.alto_cm / 2
        const estado = estadoMesa(m)
        const junta = !!(m.fusion_de && m.fusion_de.length)
        const fsNombre = Math.max(Math.min(m.ancho_cm, m.alto_cm) / 4.4, 15)
        const fsDet = Math.max(Math.min(m.ancho_cm, m.alto_cm) / 6.2, 12)
        return (
          <g key={m.mesa_id} transform={`translate(${p.x} ${p.y}) rotate(${m.rotacion} ${cx} ${cy})`}
            className={`plano-mesa ${estado}${junta ? ' junta' : ''} ${seleccionadas.includes(m.mesa_id) ? 'elegida' : ''} ${choque.has(m.mesa_id) ? 'choque' : ''} ${editable ? 'movible' : ''}`}
            onPointerDown={(ev) => empezar(ev, 'mesa', m.mesa_id, m)}
            onClick={(ev) => onSeleccionar && onSeleccionar(m.mesa_id, ev.shiftKey || ev.ctrlKey || ev.metaKey)}
            tabIndex={0} role="button"
            aria-label={`${m.nombre}: ${estado === 'ocupada' ? 'ocupada' : 'libre'}, ${m.asientos} asientos`}
            onKeyDown={(ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); onSeleccionar && onSeleccionar(m.mesa_id) } }}
            data-testid={`mesa-${m.mesa_id}`}>
            {m.forma === 'redonda'
              ? <ellipse cx={cx} cy={cy} rx={cx - 1} ry={cy - 1} />
              : <rect x="1" y="1" width={m.ancho_cm - 2} height={m.alto_cm - 2} rx={m.forma === 'rectangular' ? 10 : 14} />}
            <g transform={`rotate(${-m.rotacion} ${cx} ${cy})`}>
              <text x={cx} y={cy - fsDet * 0.35} textAnchor="middle" className="plano-nombre" fontSize={fsNombre}>{m.nombre}</text>
              <text x={cx} y={cy + fsNombre * 0.75} textAnchor="middle" className="plano-detalle" fontSize={fsDet}>
                {detalleMesa(m, estado)}
              </text>
            </g>
          </g>
        )
      })}

      {/* Etiquetas de zona al frente: nunca quedan tapadas por mesas; el nombre completo cabe sin cortarse a mitad. */}
      {zonas.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const col = colorDeZona(e)
        const largo = (e.nombre || '').length
        const fs = largo > 22 ? 12 : largo > 16 ? 13 : 15
        const needed = Math.round(largo * fs * 0.62 + 28)
        const maxAncho = Math.min(Math.max(e.ancho - 8, 120), 260)
        const dosLineas = needed > maxAncho && largo > 12
        const bw = Math.min(Math.max(dosLineas ? Math.ceil(needed * 0.58) : needed, 100), maxAncho)
        const bh = Math.min(ALTO_ETIQUETA_ZONA - (dosLineas ? 4 : 10), dosLineas ? 44 : 34)
        return (
          <g key={`badge-${i}`} transform={`translate(${p.x + 8} ${p.y + 8})`} className="plano-zona-badge" pointerEvents="none">
            <rect width={bw} height={bh} rx="10" fill="var(--paper)" stroke={col.stroke} strokeWidth="1.8" />
            <foreignObject x={0} y={0} width={bw} height={bh}>
              <div className="plano-zona-badge-texto" style={{ color: col.stroke, fontSize: `${fs}px` }}>{e.nombre}</div>
            </foreignObject>
          </g>
        )
      })}
    </svg>
  )
}
