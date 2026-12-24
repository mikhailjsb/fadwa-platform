'use client'

import { useState } from 'react'

/** Gráficos SVG de ciencia de datos para Inteligencia Comercial (paleta Fadwa). */

function SvgTooltipFlotante({ tip }) {
  if (!tip) return null
  return (
    <div
      className="ci-svg-tooltip"
      style={{ position: 'fixed', left: tip.x, top: tip.y, zIndex: 80 }}
      role="tooltip"
    >
      {tip.text}
    </div>
  )
}

function posTooltip(e) {
  return { x: e.clientX + 14, y: e.clientY + 10 }
}

const COLOR = {
  teal: '#307f80',
  brown: '#362114',
  gold: '#b69143',
  cream: '#f8f4eb',
  paper: '#fffdf7',
  rojo: '#b9382c',
  amarillo: '#c48a1c',
  verde: '#2b7a5b',
  muted: '#746557',
  line: '#dfd8ca',
}

export function colorSemaforo(s) {
  if (s === 'rojo') return COLOR.rojo
  if (s === 'verde') return COLOR.verde
  if (s === 'amarillo') return COLOR.amarillo
  return COLOR.muted
}

/** Histograma de brechas: clic en barra filtra la matriz. */
export function HistogramaBrechas({ tramos = [], activo = null, onSeleccionar }) {
  const [tip, setTip] = useState(null)
  const max = Math.max(1, ...tramos.map((t) => t.cantidad || 0))
  const w = 520
  const h = 180
  const pad = { t: 16, r: 12, b: 48, l: 36 }
  const innerW = w - pad.l - pad.r
  const innerH = h - pad.t - pad.b
  const gap = 10
  const barW = tramos.length ? (innerW - gap * (tramos.length - 1)) / tramos.length : innerW

  return (
    <figure className="ci-grafico" data-testid="histograma-brechas" onMouseLeave={() => setTip(null)}>
      <figcaption>Distribución de brechas (Fadwa vs mediana)</figcaption>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Histograma de brechas de precio" className="ci-svg">
        {[0, 0.5, 1].map((f) => {
          const y = pad.t + innerH * (1 - f)
          return (
            <g key={f}>
              <line x1={pad.l} x2={w - pad.r} y1={y} y2={y} stroke={COLOR.line} strokeWidth="1" />
              <text x={pad.l - 6} y={y + 3} textAnchor="end" fontSize="10" fill={COLOR.muted}>{Math.round(max * f)}</text>
            </g>
          )
        })}
        {tramos.map((t, i) => {
          const x = pad.l + i * (barW + gap)
          const bh = (t.cantidad / max) * innerH
          const y = pad.t + innerH - bh
          const fill = colorSemaforo(t.color)
          const selected = activo === t.tramo
          return (
            <g key={t.tramo} style={{ cursor: onSeleccionar ? 'pointer' : 'default' }}
              onClick={() => onSeleccionar?.(activo === t.tramo ? null : t.tramo)}
              onMouseEnter={(e) => setTip({ ...posTooltip(e), text: `${t.etiqueta}: ${t.cantidad} productos` })}
              onMouseMove={(e) => setTip({ ...posTooltip(e), text: `${t.etiqueta}: ${t.cantidad} productos` })}
              data-testid={`histo-${t.tramo}`}>
              <rect x={x} y={y} width={barW} height={Math.max(bh, t.cantidad ? 2 : 0)}
                rx="4" fill={fill} opacity={selected || !activo ? 0.95 : 0.35}
                stroke={selected ? COLOR.brown : 'transparent'} strokeWidth="2">
                <title>{`${t.etiqueta}: ${t.cantidad} productos`}</title>
              </rect>
              <text x={x + barW / 2} y={pad.t + innerH + 14} textAnchor="middle" fontSize="9" fill={COLOR.brown}>{t.etiqueta}</text>
              <text x={x + barW / 2} y={y - 4} textAnchor="middle" fontSize="11" fontWeight="600" fill={COLOR.brown}>{t.cantidad}</text>
            </g>
          )
        })}
      </svg>
      <SvgTooltipFlotante tip={tip} />
    </figure>
  )
}

/** Barras horizontales: índice Fadwa vs mercado por categoría (100 = paridad). */
export function BarrasIndiceCategoria({ filas = [] }) {
  const [tip, setTip] = useState(null)
  const w = 520
  const rowH = 28
  const pad = { t: 8, r: 56, b: 24, l: 120 }
  const h = pad.t + pad.b + Math.max(1, filas.length) * rowH
  const innerW = w - pad.l - pad.r
  const indices = filas.map((f) => f.indice ?? 100)
  const minI = Math.min(85, ...indices, 100)
  const maxI = Math.max(115, ...indices, 100)
  const scale = (v) => pad.l + ((v - minI) / (maxI - minI || 1)) * innerW
  const x100 = scale(100)

  return (
    <figure className="ci-grafico" data-testid="barras-indice-categoria" onMouseLeave={() => setTip(null)}>
      <figcaption>Índice de precio por categoría (100 = paridad)</figcaption>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Índice Fadwa por categoría" className="ci-svg">
        <line x1={x100} x2={x100} y1={pad.t} y2={h - pad.b} stroke={COLOR.gold} strokeWidth="2" strokeDasharray="4 3" />
        <text x={x100} y={h - 6} textAnchor="middle" fontSize="10" fill={COLOR.gold}>100</text>
        {filas.length === 0 && (
          <text x={w / 2} y={h / 2} textAnchor="middle" fontSize="12" fill={COLOR.muted}>Sin cruce de mercado por categoría</text>
        )}
        {filas.map((f, i) => {
          const y = pad.t + i * rowH + 4
          const x = scale(f.indice)
          const left = Math.min(x100, x)
          const width = Math.abs(x - x100)
          return (
            <g key={f.categoria}
              onMouseEnter={(e) => setTip({ ...posTooltip(e), text: `${f.categoria}: índice ${f.indice} (${f.brecha_pct > 0 ? '+' : ''}${f.brecha_pct} %)` })}
              onMouseMove={(e) => setTip({ ...posTooltip(e), text: `${f.categoria}: índice ${f.indice} (${f.brecha_pct > 0 ? '+' : ''}${f.brecha_pct} %)` })}
            >
              <text x={pad.l - 8} y={y + 12} textAnchor="end" fontSize="11" fill={COLOR.brown}>{f.categoria}</text>
              <rect x={left} y={y} width={Math.max(width, 2)} height={16} rx="3" fill={colorSemaforo(f.semaforo)} opacity="0.85">
                <title>{`${f.categoria}: índice ${f.indice} (${f.brecha_pct > 0 ? '+' : ''}${f.brecha_pct} %)`}</title>
              </rect>
              <text x={x + (x >= x100 ? 6 : -6)} y={y + 12} textAnchor={x >= x100 ? 'start' : 'end'} fontSize="11" fontWeight="600" fill={COLOR.brown}>
                {String(f.indice).replace('.', ',')}
              </text>
            </g>
          )
        })}
      </svg>
      <SvgTooltipFlotante tip={tip} />
    </figure>
  )
}

/** Dispersión / burbujas: brecha % × ventas; tamaño ~ |impacto|. */
export function BurbujasImpacto({ puntos = [] }) {
  const [tip, setTip] = useState(null)
  const w = 520
  const h = 240
  const pad = { t: 20, r: 20, b: 40, l: 48 }
  const innerW = w - pad.l - pad.r
  const innerH = h - pad.t - pad.b
  const conDato = puntos.filter((p) => p.brecha_pct != null)
  const xs = conDato.map((p) => p.brecha_pct)
  const ys = conDato.map((p) => p.unidades_vendidas_30d || 0)
  const minX = Math.min(-20, ...(xs.length ? xs : [0]))
  const maxX = Math.max(20, ...(xs.length ? xs : [0]))
  const maxY = Math.max(5, ...(ys.length ? ys : [0]))
  const sx = (v) => pad.l + ((v - minX) / (maxX - minX || 1)) * innerW
  const sy = (v) => pad.t + innerH - (v / maxY) * innerH
  const impactos = conDato.map((p) => Math.abs(p.impacto_mensual_clp || 0))
  const maxImp = Math.max(1, ...impactos)
  const x0 = sx(0)

  return (
    <figure className="ci-grafico" data-testid="burbujas-impacto" onMouseLeave={() => setTip(null)}>
      <figcaption>Impacto comercial (brecha % × ventas 30 días)</figcaption>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Dispersión de impacto comercial" className="ci-svg">
        <rect x={pad.l} y={pad.t} width={sx(0) - pad.l} height={innerH}
          fill={COLOR.rojo} opacity="0.06" />
        <text x={pad.l + 6} y={pad.t + 14} fontSize="10" fill={COLOR.rojo}>Alta venta + bajo mercado = pérdida</text>
        <line x1={pad.l} x2={w - pad.r} y1={pad.t + innerH} y2={pad.t + innerH} stroke={COLOR.line} />
        <line x1={pad.l} x2={pad.l} y1={pad.t} y2={pad.t + innerH} stroke={COLOR.line} />
        <line x1={x0} x2={x0} y1={pad.t} y2={pad.t + innerH} stroke={COLOR.gold} strokeDasharray="4 3" />
        <text x={w / 2} y={h - 8} textAnchor="middle" fontSize="10" fill={COLOR.muted}>Brecha % vs mediana</text>
        <text x={12} y={h / 2} textAnchor="middle" fontSize="10" fill={COLOR.muted} transform={`rotate(-90 12 ${h / 2})`}>Unidades 30 días</text>
        {conDato.length === 0 && (
          <text x={w / 2} y={h / 2} textAnchor="middle" fontSize="12" fill={COLOR.muted}>Sin productos con cruce de mercado</text>
        )}
        {conDato.map((p) => {
          const r = p.sin_ventas || !p.impacto_mensual_clp
            ? 5
            : 6 + (Math.abs(p.impacto_mensual_clp) / maxImp) * 14
          const tip = p.sin_ventas || p.impacto_base === 'sin_ventas'
            ? `${p.producto}: sin ventas POS en 30 días (no se inventa impacto)`
            : `${p.producto}: brecha ${p.brecha_pct} %, ${p.unidades_vendidas_30d} u., impacto ${p.impacto_mensual_clp?.toLocaleString('es-CL')} CLP/mes`
          const tipText = tip
          return (
            <circle key={p.producto_id} cx={sx(p.brecha_pct)} cy={sy(p.unidades_vendidas_30d || 0)}
              r={r} fill={colorSemaforo(p.semaforo)} opacity="0.75" stroke={COLOR.paper} strokeWidth="1"
              onMouseEnter={(e) => setTip({ ...posTooltip(e), text: tipText })}
              onMouseMove={(e) => setTip({ ...posTooltip(e), text: tipText })}
            >
              <title>{tipText}</title>
            </circle>
          )
        })}
      </svg>
      <SvgTooltipFlotante tip={tip} />
    </figure>
  )
}

/** Radar geoespacial: anillos 300/600/1000/2000 m centrados en Fadwa. */
export function RadarGeoespacial({ ancla, competidores = [], radioMax = 2000, seleccionado = null, onSeleccionar }) {
  const size = 420
  const cx = size / 2
  const cy = size / 2
  const maxR = 170
  const anillos = [300, 600, 1000, 2000].filter((r) => r <= (radioMax || 2000) || radioMax == null)
  const escala = maxR / (radioMax || 2000)
  const visibles = competidores.filter((c) => c.distancia_m != null && c.rumbo_grados != null
    && (radioMax == null || c.distancia_m <= radioMax))

  function xy(dist, rumbo) {
    const rad = ((rumbo - 90) * Math.PI) / 180
    const r = Math.min(dist, radioMax || 2000) * escala
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) }
  }

  return (
    <figure className="ci-grafico ci-radar-geo" data-testid="radar-geoespacial">
      <figcaption>
        Radar a pie desde {ancla?.nombre || 'Cafetería Fadwa'}
        {ancla?.direccion ? ` · ${ancla.direccion}` : ''}
      </figcaption>
      <svg viewBox={`0 0 ${size} ${size}`} role="img" aria-label="Radar geoespacial de competencia" className="ci-svg">
        <circle cx={cx} cy={cy} r={maxR + 8} fill={COLOR.cream} stroke={COLOR.line} />
        {anillos.map((r) => (
          <g key={r}>
            <circle cx={cx} cy={cy} r={r * escala} fill="none" stroke={COLOR.line} strokeWidth="1.2" />
            <text x={cx + 4} y={cy - r * escala + 10} fontSize="9" fill={COLOR.muted}>
              {r >= 1000 ? `${r / 1000} km` : `${r} m`}
            </text>
          </g>
        ))}
        <line x1={cx} y1={cy - maxR} x2={cx} y2={cy + maxR} stroke={COLOR.line} strokeDasharray="3 3" />
        <line x1={cx - maxR} y1={cy} x2={cx + maxR} y2={cy} stroke={COLOR.line} strokeDasharray="3 3" />
        <text x={cx} y={cy - maxR - 6} textAnchor="middle" fontSize="10" fill={COLOR.brown}>N</text>
        <text x={cx} y={cy + maxR + 14} textAnchor="middle" fontSize="10" fill={COLOR.brown}>S</text>
        <text x={cx + maxR + 10} y={cy + 3} textAnchor="start" fontSize="10" fill={COLOR.brown}>E</text>
        <text x={cx - maxR - 10} y={cy + 3} textAnchor="end" fontSize="10" fill={COLOR.brown}>O</text>
        <circle cx={cx} cy={cy} r="8" fill={COLOR.teal} stroke={COLOR.paper} strokeWidth="2">
          <title>{ancla?.nombre || 'Fadwa'}</title>
        </circle>
        <text x={cx} y={cy + 22} textAnchor="middle" fontSize="10" fontWeight="600" fill={COLOR.teal}>Fadwa</text>
        {visibles.map((c) => {
          const p = xy(c.distancia_m, c.rumbo_grados)
          const sel = seleccionado === c.competidor_id
          return (
            <g key={c.competidor_id} style={{ cursor: 'pointer' }}
              onClick={() => onSeleccionar?.(sel ? null : c.competidor_id)}
              data-testid={`geo-punto-${c.competidor_id}`}>
              <circle cx={p.x} cy={p.y} r={sel ? 9 : 7}
                fill={colorSemaforo(c.semaforo)}
                stroke={sel ? COLOR.brown : COLOR.paper} strokeWidth={sel ? 2.5 : 1.5}
                opacity="0.92">
                <title>{`${c.nombre} · ${c.distancia_m} m · ${c.minutos_caminata ?? '—'} min`}</title>
              </circle>
              {c.alertas_osint_nuevas > 0 && (
                <circle cx={p.x + 6} cy={p.y - 6} r="4" fill={COLOR.rojo} stroke={COLOR.paper} strokeWidth="1" />
              )}
            </g>
          )
        })}
      </svg>
    </figure>
  )
}

/** Barras apiladas OSINT por competidor / audiencia + sentimiento. */
export function BarrasOsintCompetidor({ barras = [] }) {
  const [tip, setTip] = useState(null)
  const w = 520
  const rowH = 36
  const pad = { t: 8, r: 16, b: 28, l: 120 }
  const h = pad.t + pad.b + Math.max(1, barras.length) * rowH
  const innerW = w - pad.l - pad.r
  const maxT = Math.max(1, ...barras.map((b) => b.total || 0))

  return (
    <figure className="ci-grafico" data-testid="barras-osint" onMouseLeave={() => setTip(null)}>
      <figcaption>Señales OSINT: audiencia Fadwa y competencia (semana)</figcaption>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Volumen OSINT por origen" className="ci-svg">
        {barras.length === 0 && (
          <text x={w / 2} y={h / 2} textAnchor="middle" fontSize="12" fill={COLOR.muted}>Aún no hay señales OSINT registradas</text>
        )}
        {barras.map((b, i) => {
          const y = pad.t + i * rowH + 6
          const scale = (n) => (n / maxT) * innerW
          let x = pad.l
          const segs = [
            { n: b.posts || 0, c: COLOR.teal, k: 'posts' },
            { n: b.comentarios || 0, c: COLOR.gold, k: 'comentarios' },
            { n: b.promos || 0, c: COLOR.rojo, k: 'promos' },
            { n: b.cambios_precio || 0, c: COLOR.brown, k: 'precios' },
          ]
          const key = b.competidor_id || b.alcance || `fila-${i}`
          return (
            <g key={key}>
              <text x={pad.l - 8} y={y + 12} textAnchor="end" fontSize="11" fill={COLOR.brown}>{b.competidor}</text>
              {segs.map((s) => {
                const ww = scale(s.n)
                const etiqueta = `${b.competidor}: ${s.k} ${s.n}`
                const node = (
                  <rect key={s.k} x={x} y={y} width={Math.max(ww, s.n ? 2 : 0)} height={14} fill={s.c} opacity="0.85"
                    onMouseEnter={(e) => setTip({ ...posTooltip(e), text: etiqueta })}
                    onMouseMove={(e) => setTip({ ...posTooltip(e), text: etiqueta })}
                  >
                    <title>{etiqueta}</title>
                  </rect>
                )
                x += ww
                return node
              })}
              <text x={pad.l + scale(b.total) + 6} y={y + 12} fontSize="10" fill={COLOR.muted}>{b.total}</text>
              <text x={pad.l} y={y + 28} fontSize="9" fill={COLOR.muted}>
                sentimiento −{b.sentimiento?.negativo || 0} / ≈{b.sentimiento?.neutro || 0} / +{b.sentimiento?.positivo || 0}
              </text>
            </g>
          )
        })}
      </svg>
      <SvgTooltipFlotante tip={tip} />
      <div className="ci-leyenda-mini">
        <span><i style={{ background: COLOR.teal }} /> Posts</span>
        <span><i style={{ background: COLOR.gold }} /> Comentarios</span>
        <span><i style={{ background: COLOR.rojo }} /> Promos</span>
        <span><i style={{ background: COLOR.brown }} /> Precios</span>
      </div>
    </figure>
  )
}

/** Barra proporcional de distribución del semáforo. */
export function BarraDistribucionSemaforo({ dist = {} }) {
  const total = Math.max(1, (dist.rojo || 0) + (dist.amarillo || 0) + (dist.verde || 0) + (dist.sin_dato || 0))
  const segs = [
    { k: 'rojo', n: dist.rojo || 0, c: COLOR.rojo, label: 'Rojo' },
    { k: 'amarillo', n: dist.amarillo || 0, c: COLOR.amarillo, label: 'Amarillo' },
    { k: 'verde', n: dist.verde || 0, c: COLOR.verde, label: 'Verde' },
    { k: 'sin_dato', n: dist.sin_dato || 0, c: COLOR.muted, label: 'Sin cruce' },
  ]
  return (
    <div className="ci-dist-semaforo" data-testid="dist-semaforo">
      <div className="ci-dist-barra" role="img" aria-label="Distribución del semáforo">
        {segs.map((s) => (
          <div key={s.k} style={{ width: `${(s.n / total) * 100}%`, background: s.c }} title={`${s.label}: ${s.n}`} />
        ))}
      </div>
      <ul className="ci-dist-leyenda">
        {segs.map((s) => (
          <li key={s.k}><span className="ci-punto" style={{ background: s.c }} />{s.label}: <strong>{s.n}</strong></li>
        ))}
      </ul>
    </div>
  )
}
