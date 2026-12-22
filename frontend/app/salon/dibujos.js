'use client'

/**
 * Ilustraciones SVG 2D vistas desde arriba (estilo plano arquitectónico / Sims),
 * en la paleta cálida Fadwa. viewBox 0 0 100 100; el contenedor escala al tamaño real.
 */

const STROKE = 'rgba(54, 33, 20, 0.45)'
const MUTED = 'rgba(116, 101, 87, 0.55)'

function Silla({ x, y, rot = 0, size = 14 }) {
  const w = size
  const h = size * 0.85
  return (
    <g transform={`translate(${x} ${y}) rotate(${rot})`} className="plano-silla">
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx="2.2" fill="var(--paper)" stroke={STROKE} strokeWidth="1.4" />
      <rect x={-w / 2 + 1.5} y={-h / 2 - 2.5} width={w - 3} height={3.2} rx="1" fill="rgba(182, 145, 67, 0.35)" stroke={MUTED} strokeWidth="0.8" />
    </g>
  )
}

/** Distribuye `n` sillas alrededor de una mesa (redonda / cuadrada / rectangular). */
export function SillasAlrededor({ forma, ancho, alto, asientos = 2 }) {
  const n = Math.min(Math.max(Number(asientos) || 2, 1), 12)
  const cx = ancho / 2
  const cy = alto / 2
  const size = Math.min(16, Math.max(10, Math.min(ancho, alto) * 0.18))
  const gap = size * 0.55 + 2
  const items = []

  if (forma === 'redonda') {
    const rx = cx + gap
    const ry = cy + gap
    for (let i = 0; i < n; i++) {
      const a = (Math.PI * 2 * i) / n - Math.PI / 2
      items.push(<Silla key={i} x={cx + Math.cos(a) * rx} y={cy + Math.sin(a) * ry} rot={(a * 180) / Math.PI + 90} size={size} />)
    }
    return <g className="plano-sillas">{items}</g>
  }

  // Cuadrada / rectangular: repartir por lados (arriba, derecha, abajo, izquierda).
  const lados = [[], [], [], []] // N E S W
  for (let i = 0; i < n; i++) lados[i % 4].push(i)
  const colocar = (lado, k, total) => {
    const t = (k + 1) / (total + 1)
    if (lado === 0) return { x: ancho * t, y: -gap, rot: 0 }
    if (lado === 1) return { x: ancho + gap, y: alto * t, rot: 90 }
    if (lado === 2) return { x: ancho * (1 - t), y: alto + gap, rot: 180 }
    return { x: -gap, y: alto * (1 - t), rot: 270 }
  }
  lados.forEach((ids, lado) => {
    ids.forEach((_, k) => {
      const p = colocar(lado, k, ids.length)
      items.push(<Silla key={`${lado}-${k}`} {...p} size={size} />)
    })
  })
  return <g className="plano-sillas">{items}</g>
}

/** Dibujo top-down del mobiliario; colores heredan fill/stroke del padre vía currentColor cuando aplica. */
/** Paleta del mesón Fadwa: menta + borde dorado por defecto; si hay color elegido, se usa ese. */
function paletaMeson(color) {
  // Color por defecto de Fadwa: menta con borde dorado. Cualquier otro color elegido se respeta.
  if (color?.id && color.id !== 'menta') return { base: color.fill, borde: color.stroke || '#b69143' }
  return { base: 'rgba(72, 168, 160, 0.45)', borde: '#b69143' }
}

export function DibujoObjeto({ tipo, w, h, color }) {
  const fill = color?.fill || 'rgba(223, 216, 202, 0.65)'
  const stroke = color?.stroke || MUTED
  const common = { fill, stroke, strokeWidth: 1.6 }

  switch (tipo) {
    case 'meson':
    case 'meson_barra': {
      const p = paletaMeson(color)
      return (
        <g>
          <rect width={w} height={h} rx="8" fill={p.base} stroke={p.borde} strokeWidth="2" />
          <rect x={w * 0.08} y={h * 0.06} width={w * 0.84} height={h * 0.88} rx="4" fill="rgba(255, 253, 247, 0.85)" stroke="#c9a45c" strokeWidth="1.2" />
          <rect x={w * 0.08} y={h * 0.06} width={w * 0.84} height={h * 0.1} rx="3" fill="rgba(182, 145, 67, 0.35)" stroke={p.borde} strokeWidth="1" />
        </g>
      )
    }
    case 'meson_l': {
      // Mesón en L: brazo largo + brazo corto. Por defecto menta con borde dorado.
      const thick = Math.min(w, h) * 0.38
      const p = paletaMeson(color)
      return (
        <g>
          <rect width={w} height={h} rx="6" fill="rgba(72, 168, 160, 0.12)" stroke="none" />
          <path d={`M 2 2 H ${w - 2} V ${thick} H ${thick} V ${h - 2} H 2 Z`}
            fill={p.base} stroke={p.borde} strokeWidth="2" />
          <path d={`M ${w * 0.08} ${h * 0.06} H ${w * 0.92} V ${thick * 0.78} H ${thick * 0.78} V ${h * 0.92} H ${w * 0.08} Z`}
            fill="rgba(255, 253, 247, 0.9)" stroke="#c9a45c" strokeWidth="1.1" />
        </g>
      )
    }
    case 'barra':
      return (
        <g>
          <rect width={w} height={h} rx="6" fill="rgba(72, 168, 160, 0.35)" stroke="#b69143" strokeWidth="1.8" />
          {[0.2, 0.4, 0.6, 0.8].map((t) => (
            <circle key={t} cx={w * 0.5} cy={h * t} r={Math.min(w, h) * 0.12} fill="var(--paper)" stroke={stroke} strokeWidth="1.2" />
          ))}
        </g>
      )
    case 'vitrina':
    case 'vitrina_dulces':
      return (
        <g>
          <rect width={w} height={h} rx="6" {...common} />
          <line x1={4} y1={h * 0.33} x2={w - 4} y2={h * 0.33} stroke={stroke} strokeWidth="1.2" />
          <line x1={4} y1={h * 0.66} x2={w - 4} y2={h * 0.66} stroke={stroke} strokeWidth="1.2" />
          <line x1={w * 0.33} y1={4} x2={w * 0.33} y2={h - 4} stroke={stroke} strokeWidth="1" opacity="0.5" />
          <line x1={w * 0.66} y1={4} x2={w * 0.66} y2={h - 4} stroke={stroke} strokeWidth="1" opacity="0.5" />
          {[0.22, 0.5, 0.78].map((t, i) => (
            <g key={i}>
              <rect x={w * 0.1} y={h * (t - 0.08)} width={w * 0.8} height={h * 0.12} rx="2"
                fill="rgba(182, 145, 67, 0.22)" stroke="#b69143" strokeWidth="0.8" />
              {[0.28, 0.5, 0.72].map((u) => (
                <rect key={u} x={w * u - w * 0.06} y={h * (t - 0.05)} width={w * 0.12} height={h * 0.06} rx="1"
                  fill="rgba(150, 62, 50, 0.2)" stroke="#a67c6d" strokeWidth="0.6" />
              ))}
            </g>
          ))}
        </g>
      )
    case 'vitrina_curva': {
      const r = Math.min(w, h) * 0.95
      return (
        <g>
          <path d={`M ${w * 0.08} ${h * 0.12} Q ${w * 0.5} ${h * 1.05} ${w * 0.92} ${h * 0.12} L ${w * 0.92} ${h * 0.22} Q ${w * 0.5} ${h * 1.15} ${w * 0.08} ${h * 0.22} Z`}
            {...common} />
          {[0.28, 0.5, 0.72].map((t, i) => (
            <ellipse key={i} cx={w * t} cy={h * (0.42 + Math.abs(0.5 - t) * 0.35)} rx={w * 0.1} ry={h * 0.07}
              fill="rgba(150, 62, 50, 0.12)" stroke={stroke} strokeWidth="0.9" />
          ))}
          <path d={`M ${w * 0.15} ${h * 0.18} Q ${w * 0.5} ${r * 0.85} ${w * 0.85} ${h * 0.18}`} fill="none" stroke={stroke} strokeWidth="1.2" opacity="0.5" />
        </g>
      )
    }
    case 'caja':
      return (
        <g>
          <rect width={w} height={h} rx="5" {...common} />
          <rect x={w * 0.18} y={h * 0.22} width={w * 0.64} height={h * 0.28} rx="2" fill="var(--paper)" stroke={stroke} strokeWidth="1.1" />
          <rect x={w * 0.28} y={h * 0.58} width={w * 0.44} height={h * 0.2} rx="2" fill="rgba(48, 127, 128, 0.2)" stroke={stroke} strokeWidth="1" />
        </g>
      )
    case 'cafetera':
      return (
        <g>
          <rect width={w} height={h} rx="5" {...common} />
          <rect x={w * 0.2} y={h * 0.12} width={w * 0.6} height={h * 0.18} rx="2" fill="rgba(54, 33, 20, 0.18)" stroke={stroke} strokeWidth="1" />
          <circle cx={w * 0.35} cy={h * 0.48} r={Math.min(w, h) * 0.12} fill="rgba(54, 33, 20, 0.25)" stroke={stroke} strokeWidth="1" />
          <circle cx={w * 0.65} cy={h * 0.48} r={Math.min(w, h) * 0.12} fill="rgba(54, 33, 20, 0.25)" stroke={stroke} strokeWidth="1" />
          <rect x={w * 0.22} y={h * 0.7} width={w * 0.56} height={h * 0.18} rx="2" fill="var(--paper)" stroke={stroke} strokeWidth="1" />
        </g>
      )
    case 'cafe_turco':
    case 'estacion_cafe_turco':
      return (
        <g>
          {/* Bandeja de arena caliente */}
          <rect width={w} height={h} rx="6" fill="rgba(182, 145, 67, 0.28)" stroke="#b69143" strokeWidth="1.6" />
          <ellipse cx={w * 0.5} cy={h * 0.55} rx={w * 0.38} ry={h * 0.32} fill="rgba(166, 124, 109, 0.45)" stroke="#a67c6d" strokeWidth="1.2" />
          {/* Cezve / ibrik de cobre */}
          <ellipse cx={w * 0.45} cy={h * 0.5} rx={w * 0.14} ry={h * 0.14} fill="rgba(201, 164, 92, 0.75)" stroke="#8a6a2e" strokeWidth="1.3" />
          <path d={`M ${w * 0.55} ${h * 0.42} Q ${w * 0.72} ${h * 0.48} ${w * 0.58} ${h * 0.6}`} fill="none" stroke="#8a6a2e" strokeWidth="2" />
          {/* Tacitas */}
          <circle cx={w * 0.72} cy={h * 0.32} r={Math.min(w, h) * 0.07} fill="var(--paper)" stroke="#746557" strokeWidth="1" />
          <circle cx={w * 0.82} cy={h * 0.42} r={Math.min(w, h) * 0.06} fill="var(--paper)" stroke="#746557" strokeWidth="1" />
        </g>
      )
    case 'samovar_te':
      return (
        <g>
          <rect width={w} height={h} rx="6" fill="rgba(182, 145, 67, 0.15)" stroke="#b69143" strokeWidth="1.5" />
          <ellipse cx={w * 0.5} cy={h * 0.48} rx={w * 0.22} ry={h * 0.28} fill="rgba(201, 164, 92, 0.7)" stroke="#8a6a2e" strokeWidth="1.4" />
          <rect x={w * 0.42} y={h * 0.18} width={w * 0.16} height={h * 0.12} rx="2" fill="rgba(54, 33, 20, 0.25)" stroke="#746557" strokeWidth="0.9" />
          <path d={`M ${w * 0.7} ${h * 0.4} Q ${w * 0.88} ${h * 0.5} ${w * 0.7} ${h * 0.62}`} fill="none" stroke="#8a6a2e" strokeWidth="2" />
          {[0.28, 0.42].map((t) => (
            <ellipse key={t} cx={w * 0.22} cy={h * t} rx={w * 0.08} ry={h * 0.06} fill="rgba(72, 168, 160, 0.2)" stroke="#307f80" strokeWidth="0.9" />
          ))}
        </g>
      )
    case 'refrigerador':
      return (
        <g>
          <rect width={w} height={h} rx="5" {...common} />
          <line x1={4} y1={h * 0.45} x2={w - 4} y2={h * 0.45} stroke={stroke} strokeWidth="1.4" />
          <rect x={w * 0.72} y={h * 0.18} width={w * 0.1} height={h * 0.16} rx="1" fill="var(--paper)" stroke={stroke} strokeWidth="0.9" />
          <rect x={w * 0.72} y={h * 0.58} width={w * 0.1} height={h * 0.22} rx="1" fill="var(--paper)" stroke={stroke} strokeWidth="0.9" />
        </g>
      )
    case 'lavafondo':
      return (
        <g>
          <rect width={w} height={h} rx="5" {...common} />
          <rect x={w * 0.08} y={h * 0.18} width={w * 0.38} height={h * 0.64} rx="4" fill="rgba(48, 127, 128, 0.15)" stroke={stroke} strokeWidth="1.2" />
          <rect x={w * 0.54} y={h * 0.18} width={w * 0.38} height={h * 0.64} rx="4" fill="rgba(48, 127, 128, 0.15)" stroke={stroke} strokeWidth="1.2" />
          <circle cx={w * 0.27} cy={h * 0.5} r={Math.min(w, h) * 0.06} fill="rgba(54, 33, 20, 0.2)" />
          <circle cx={w * 0.73} cy={h * 0.5} r={Math.min(w, h) * 0.06} fill="rgba(54, 33, 20, 0.2)" />
        </g>
      )
    case 'horno':
      return (
        <g>
          <rect width={w} height={h} rx="5" {...common} />
          <rect x={w * 0.15} y={h * 0.18} width={w * 0.7} height={h * 0.45} rx="3" fill="rgba(54, 33, 20, 0.12)" stroke={stroke} strokeWidth="1.2" />
          <circle cx={w * 0.3} cy={h * 0.78} r={Math.min(w, h) * 0.07} fill="var(--paper)" stroke={stroke} strokeWidth="1" />
          <circle cx={w * 0.5} cy={h * 0.78} r={Math.min(w, h) * 0.07} fill="var(--paper)" stroke={stroke} strokeWidth="1" />
          <circle cx={w * 0.7} cy={h * 0.78} r={Math.min(w, h) * 0.07} fill="var(--paper)" stroke={stroke} strokeWidth="1" />
        </g>
      )
    case 'vajillero':
    case 'vajillero_cultural':
    case 'estante':
    case 'estante_l':
      return (
        <g>
          <rect width={w} height={h} rx="4" {...common} />
          {[0.25, 0.5, 0.75].map((t) => (
            <line key={t} x1={4} y1={h * t} x2={w - 4} y2={h * t} stroke={stroke} strokeWidth="1.3" />
          ))}
          {(tipo === 'vajillero' || tipo === 'vajillero_cultural') && (
            <>
              <ellipse cx={w * 0.3} cy={h * 0.18} rx={w * 0.1} ry={h * 0.06} fill="rgba(150, 62, 50, 0.15)" stroke="#a67c6d" strokeWidth="0.8" />
              <ellipse cx={w * 0.55} cy={h * 0.18} rx={w * 0.08} ry={h * 0.05} fill="rgba(72, 168, 160, 0.2)" stroke="#307f80" strokeWidth="0.8" />
              <rect x={w * 0.2} y={h * 0.55} width={w * 0.55} height={h * 0.12} rx="1" fill="rgba(182, 145, 67, 0.2)" stroke="#b69143" strokeWidth="0.8" />
            </>
          )}
        </g>
      )
    case 'atril':
    case 'rincon_cultural':
      return (
        <g>
          <rect width={w} height={h} rx="4" fill="rgba(248, 244, 235, 0.95)" stroke={stroke} strokeWidth="1.5" />
          <polygon points={`${w * 0.2},${h * 0.7} ${w * 0.5},${h * 0.18} ${w * 0.8},${h * 0.7}`}
            fill="rgba(182, 145, 67, 0.25)" stroke={stroke} strokeWidth="1.2" />
          <line x1={w * 0.5} y1={h * 0.7} x2={w * 0.5} y2={h * 0.88} stroke={stroke} strokeWidth="2" />
          {tipo === 'rincon_cultural' && (
            <>
              <rect x={w * 0.12} y={h * 0.72} width={w * 0.22} height={h * 0.16} rx="1" fill="rgba(54, 33, 20, 0.15)" stroke={stroke} strokeWidth="0.8" />
              <rect x={w * 0.66} y={h * 0.72} width={w * 0.22} height={h * 0.16} rx="1" fill="rgba(54, 33, 20, 0.15)" stroke={stroke} strokeWidth="0.8" />
            </>
          )}
        </g>
      )
    case 'carro_cafe':
      return (
        <g>
          <rect width={w} height={h} rx="5" {...common} />
          <rect x={w * 0.12} y={h * 0.15} width={w * 0.76} height={h * 0.55} rx="3" fill="var(--paper)" stroke={stroke} strokeWidth="1.1" />
          <circle cx={w * 0.25} cy={h * 0.85} r={Math.min(w, h) * 0.08} fill="rgba(54, 33, 20, 0.25)" />
          <circle cx={w * 0.75} cy={h * 0.85} r={Math.min(w, h) * 0.08} fill="rgba(54, 33, 20, 0.25)" />
        </g>
      )
    case 'planta': {
      const r = Math.min(w, h) * 0.42
      return (
        <g>
          <ellipse cx={w / 2} cy={h / 2} rx={r * 0.55} ry={r * 0.55} fill="rgba(116, 101, 87, 0.35)" stroke={stroke} strokeWidth="1.2" />
          {[0, 60, 120, 180, 240, 300].map((deg) => {
            const a = (deg * Math.PI) / 180
            return (
              <ellipse key={deg} cx={w / 2 + Math.cos(a) * r * 0.45} cy={h / 2 + Math.sin(a) * r * 0.45}
                rx={r * 0.28} ry={r * 0.16} transform={`rotate(${deg} ${w / 2 + Math.cos(a) * r * 0.45} ${h / 2 + Math.sin(a) * r * 0.45})`}
                fill="rgba(48, 127, 128, 0.35)" stroke="#307f80" strokeWidth="0.9" />
            )
          })}
        </g>
      )
    }
    case 'jardinera':
      return (
        <g>
          <rect width={w} height={h} rx="4" fill="rgba(116, 101, 87, 0.2)" stroke={stroke} strokeWidth="1.5" />
          {[0.2, 0.4, 0.6, 0.8].map((t) => (
            <ellipse key={t} cx={w * t} cy={h * 0.42} rx={w * 0.08} ry={h * 0.28}
              fill="rgba(48, 127, 128, 0.4)" stroke="#307f80" strokeWidth="0.9" />
          ))}
        </g>
      )
    case 'alfombra':
    case 'alfombra_kilim':
      return (
        <g>
          <rect width={w} height={h} rx="6" fill="rgba(150, 62, 50, 0.14)" stroke="#7a3a32" strokeWidth="1.5" />
          <rect x={w * 0.06} y={h * 0.08} width={w * 0.88} height={h * 0.84} rx="4" fill="none" stroke="#b69143" strokeWidth="1.2" />
          {/* Geometría kilim: burdeo, terracota, oliva, dorado */}
          <polygon points={`${w * 0.5},${h * 0.18} ${w * 0.62},${h * 0.35} ${w * 0.5},${h * 0.5} ${w * 0.38},${h * 0.35}`}
            fill="rgba(150, 62, 50, 0.35)" stroke="#963e32" strokeWidth="0.8" />
          <polygon points={`${w * 0.5},${h * 0.5} ${w * 0.62},${h * 0.65} ${w * 0.5},${h * 0.82} ${w * 0.38},${h * 0.65}`}
            fill="rgba(48, 127, 128, 0.25)" stroke="#307f80" strokeWidth="0.8" />
          <rect x={w * 0.12} y={h * 0.2} width={w * 0.12} height={h * 0.6} fill="rgba(182, 145, 67, 0.25)" stroke="none" />
          <rect x={w * 0.76} y={h * 0.2} width={w * 0.12} height={h * 0.6} fill="rgba(182, 145, 67, 0.25)" stroke="none" />
        </g>
      )
    case 'sofa':
    case 'banca_kilim':
      return (
        <g>
          <rect width={w} height={h} rx="10" fill="rgba(182, 145, 67, 0.18)" stroke={stroke} strokeWidth="1.6" />
          <rect x={w * 0.06} y={h * 0.12} width={w * 0.88} height={h * 0.55} rx="6" fill="var(--paper)" stroke={stroke} strokeWidth="1.1" />
          {[0.22, 0.5, 0.78].map((t) => (
            <g key={t}>
              <rect x={w * t - w * 0.1} y={h * 0.2} width={w * 0.2} height={h * 0.38} rx="4"
                fill="rgba(150, 62, 50, 0.18)" stroke="#a67c6d" strokeWidth="0.9" />
              {/* Motivo tatreez en cojines */}
              <line x1={w * t - w * 0.06} y1={h * 0.28} x2={w * t + w * 0.06} y2={h * 0.48} stroke="#b69143" strokeWidth="0.8" opacity="0.7" />
              <line x1={w * t + w * 0.06} y1={h * 0.28} x2={w * t - w * 0.06} y2={h * 0.48} stroke="#963e32" strokeWidth="0.8" opacity="0.6" />
            </g>
          ))}
          <rect x={2} y={h * 0.72} width={w - 4} height={h * 0.22} rx="4" fill="rgba(116, 101, 87, 0.18)" stroke={stroke} strokeWidth="1" />
        </g>
      )
    case 'mesa_baja_arabe': {
      const r = Math.min(w, h) * 0.42
      return (
        <g>
          <polygon points={Array.from({ length: 8 }, (_, i) => {
            const a = (Math.PI * 2 * i) / 8 - Math.PI / 8
            return `${w / 2 + Math.cos(a) * r},${h / 2 + Math.sin(a) * r}`
          }).join(' ')} fill="rgba(116, 101, 87, 0.35)" stroke="#746557" strokeWidth="1.5" />
          <circle cx={w / 2} cy={h / 2} r={r * 0.55} fill="rgba(201, 164, 92, 0.35)" stroke="#b69143" strokeWidth="1.2" />
          <circle cx={w / 2} cy={h / 2} r={r * 0.18} fill="rgba(54, 33, 20, 0.2)" stroke="#746557" strokeWidth="0.9" />
        </g>
      )
    }
    case 'farol_arabe': {
      const r = Math.min(w, h) * 0.42
      return (
        <g>
          <circle cx={w / 2} cy={h / 2} r={r} fill="rgba(201, 164, 92, 0.35)" stroke="#b69143" strokeWidth="1.5" />
          <circle cx={w / 2} cy={h / 2} r={r * 0.55} fill="rgba(255, 253, 247, 0.7)" stroke="#c9a45c" strokeWidth="1" />
          {[0, 60, 120].map((deg) => (
            <line key={deg} x1={w / 2} y1={h / 2}
              x2={w / 2 + Math.cos((deg * Math.PI) / 180) * r * 0.9}
              y2={h / 2 + Math.sin((deg * Math.PI) / 180) * r * 0.9}
              stroke="#8a6a2e" strokeWidth="1" opacity="0.7" />
          ))}
          <circle cx={w / 2} cy={h / 2} r={r * 0.15} fill="#c9a45c" />
        </g>
      )
    }
    case 'olivo_terracota': {
      const r = Math.min(w, h) * 0.42
      return (
        <g>
          <ellipse cx={w / 2} cy={h / 2} rx={r * 0.5} ry={r * 0.5} fill="rgba(166, 124, 109, 0.55)" stroke="#963e32" strokeWidth="1.3" />
          {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => {
            const a = (deg * Math.PI) / 180
            return (
              <ellipse key={deg} cx={w / 2 + Math.cos(a) * r * 0.48} cy={h / 2 + Math.sin(a) * r * 0.48}
                rx={r * 0.22} ry={r * 0.12} transform={`rotate(${deg} ${w / 2 + Math.cos(a) * r * 0.48} ${h / 2 + Math.sin(a) * r * 0.48})`}
                fill="rgba(48, 127, 128, 0.4)" stroke="#307f80" strokeWidth="0.8" />
            )
          })}
        </g>
      )
    }
    case 'sillon':
      return (
        <g>
          <rect width={w} height={h} rx="12" fill="rgba(182, 145, 67, 0.16)" stroke={stroke} strokeWidth="1.5" />
          <rect x={w * 0.18} y={h * 0.22} width={w * 0.64} height={h * 0.48} rx="8" fill="var(--paper)" stroke={stroke} strokeWidth="1.1" />
          <rect x={w * 0.08} y={h * 0.15} width={w * 0.14} height={h * 0.55} rx="4" fill="rgba(150, 62, 50, 0.12)" stroke={stroke} strokeWidth="1" />
          <rect x={w * 0.78} y={h * 0.15} width={w * 0.14} height={h * 0.55} rx="4" fill="rgba(150, 62, 50, 0.12)" stroke={stroke} strokeWidth="1" />
        </g>
      )
    case 'puerta':
    case 'puerta_acceso': {
      // Arco de apertura arquitectónico de 90° (vista top-down).
      const largo = Math.max(w, h)
      const corto = Math.min(w, h)
      const horizontal = w >= h
      return (
        <g>
          <rect width={w} height={h} rx="2" fill="rgba(116, 101, 87, 0.25)" stroke={STROKE} strokeWidth="1.5" />
          {horizontal
            ? <path d={`M 0 ${h} A ${largo} ${largo} 0 0 1 ${largo * 0.85} ${h - corto * 0.2}`}
              fill="rgba(72, 168, 160, 0.08)" stroke="#3d9a92" strokeWidth="1.2" strokeDasharray="4 3" />
            : <path d={`M ${w} 0 A ${largo} ${largo} 0 0 1 ${w - corto * 0.2} ${largo * 0.85}`}
              fill="rgba(72, 168, 160, 0.08)" stroke="#3d9a92" strokeWidth="1.2" strokeDasharray="4 3" />}
        </g>
      )
    }
    case 'ventanal':
      return (
        <g>
          <rect width={w} height={h} rx="2" fill="rgba(72, 168, 160, 0.12)" stroke="#3d9a92" strokeWidth="1.5" />
          {(w >= h ? [0.25, 0.5, 0.75] : [0.25, 0.5, 0.75]).map((t) => (
            w >= h
              ? <line key={t} x1={w * t} y1={2} x2={w * t} y2={h - 2} stroke="#3d9a92" strokeWidth="1" opacity="0.55" />
              : <line key={t} x1={2} y1={h * t} x2={w - 2} y2={h * t} stroke="#3d9a92" strokeWidth="1" opacity="0.55" />
          ))}
        </g>
      )
    case 'pared':
    case 'muro':
      return <rect width={w} height={h} rx="2" fill="rgba(116, 101, 87, 0.28)" stroke={STROKE} strokeWidth="1.4" />
    case 'toldo':
      return (
        <g>
          <rect width={w} height={h} rx="3" fill="rgba(182, 145, 67, 0.15)" stroke="#b69143" strokeWidth="1.4" />
          {[0.2, 0.4, 0.6, 0.8].map((t) => (
            <path key={t} d={`M ${w * t} 2 Q ${w * t + w * 0.08} ${h * 0.55} ${w * t} ${h - 2}`}
              fill="none" stroke="#b69143" strokeWidth="1.1" opacity="0.7" />
          ))}
        </g>
      )
    case 'quitasol': {
      const r = Math.min(w, h) * 0.46
      return (
        <g>
          <circle cx={w / 2} cy={h / 2} r={r} fill="rgba(182, 145, 67, 0.14)" stroke="#b69143" strokeWidth="1.5" />
          {[0, 45, 90, 135].map((deg) => (
            <line key={deg} x1={w / 2} y1={h / 2}
              x2={w / 2 + Math.cos((deg * Math.PI) / 180) * r}
              y2={h / 2 + Math.sin((deg * Math.PI) / 180) * r}
              stroke="#b69143" strokeWidth="1" opacity="0.55" />
          ))}
          <circle cx={w / 2} cy={h / 2} r={Math.max(2.5, r * 0.08)} fill="#746557" />
        </g>
      )
    }
    case 'bano':
    case 'bano_personal':
      return (
        <g>
          <rect width={w} height={h} rx="6" {...common} />
          <rect x={w * 0.2} y={h * 0.2} width={w * 0.6} height={h * 0.55} rx="4" fill="rgba(48, 127, 128, 0.1)" stroke={stroke} strokeWidth="1.1" />
          <circle cx={w * 0.5} cy={h * 0.45} r={Math.min(w, h) * 0.12} fill="none" stroke={stroke} strokeWidth="1.2" />
        </g>
      )
    default:
      return <rect width={w} height={h} rx="6" {...common} />
  }
}

