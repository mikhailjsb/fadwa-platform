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

function truncarEtiqueta(texto, max = 14) {
  const s = String(texto || '')
  if (s.length <= max) return s
  return `${s.slice(0, Math.max(1, max - 1))}…`
}

const ETIQUETA_TRAMO_CORTA = {
  lt_m15: '<−15%',
  m15_m5: '−15/−5',
  m5_p5: '±5%',
  p5_p15: '+5/+15',
  gt_p15: '>+15%',
}

export const COLOR = {
  teal: '#307f80',
  tealSoft: '#b9d8d7',
  tealDark: '#245f60',
  brown: '#362114',
  gold: '#b69143',
  goldSoft: '#f5ecd6',
  cream: '#f8f4eb',
  paper: '#fffdf9',
  rojo: '#c8523f',
  amarillo: '#c99a2e',
  verde: '#3f8a5c',
  muted: '#7a6a5a',
  line: '#eee4d1',
}

export function colorSemaforo(s) {
  if (s === 'rojo') return COLOR.rojo
  if (s === 'verde') return COLOR.verde
  if (s === 'amarillo') return COLOR.amarillo
  return COLOR.muted
}

/** Mini sparkline para KPIs. */
export function Sparkline({ puntos = [], color = COLOR.teal, testId }) {
  if (!puntos.length) return null
  const w = 200
  const h = 34
  const min = Math.min(...puntos)
  const max = Math.max(...puntos)
  const span = max - min || 1
  const coords = puntos.map((v, i) => {
    const x = puntos.length === 1 ? 0 : (i / (puntos.length - 1)) * w
    const y = h - 4 - ((v - min) / span) * (h - 10)
    return `${x},${y}`
  }).join(' ')
  return (
    <svg width="100%" height="34" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none"
      className="ci-spark" data-testid={testId || 'sparkline'} aria-hidden="true">
      <polyline fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={coords} />
    </svg>
  )
}

/** Histograma de brechas: clic en barra filtra la matriz. Marcador dorado en el tramo de paridad (Fadwa). */
export function HistogramaBrechas({ tramos = [], activo = null, onSeleccionar, marcadorFadwa = null }) {
  const [tip, setTip] = useState(null)
  const max = Math.max(1, ...tramos.map((t) => t.cantidad || 0))
  const w = 520
  const h = 230
  const pad = { t: 28, r: 12, b: 56, l: 34 }
  const innerW = w - pad.l - pad.r
  const innerH = h - pad.t - pad.b
  const gap = 11
  const barW = tramos.length ? (innerW - gap * (tramos.length - 1)) / tramos.length : innerW
  const idxParidad = Math.max(0, tramos.findIndex((t) => t.tramo === 'm5_p5' || t.color === 'amarillo'))
  const idxPeak = tramos.reduce((best, t, i) => ((t.cantidad || 0) > (tramos[best]?.cantidad || 0) ? i : best), 0)
  const idxMark = marcadorFadwa?.tramo
    ? Math.max(0, tramos.findIndex((t) => t.tramo === marcadorFadwa.tramo))
    : (idxParidad >= 0 ? idxParidad : idxPeak)
  const markX = pad.l + idxMark * (barW + gap) + barW / 2
  const ticks = [0, 0.33, 0.66, 1]

  return (
    <figure className="ci-grafico ci-card-inner" data-testid="histograma-brechas" onMouseLeave={() => setTip(null)}>
      <div className="ci-grafico-cab">
        <div>
          <figcaption>Distribución de precios / brechas</figcaption>
          <p className="ci-hint">Cuántos productos caen en cada tramo frente a la mediana del mercado</p>
        </div>
        <span className="ci-badge ci-b-teal">n = {tramos.reduce((s, t) => s + (t.cantidad || 0), 0)} productos</span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Histograma de brechas de precio" className="ci-svg">
        {ticks.map((f) => {
          const y = pad.t + innerH * (1 - f)
          return (
            <g key={f}>
              <line x1={pad.l} x2={w - pad.r} y1={y} y2={y} stroke={COLOR.line} strokeDasharray="3 4" />
              <text x={pad.l - 8} y={y + 3} textAnchor="end" fontSize="10" fill="#9a8a78">{Math.round(max * f)}</text>
            </g>
          )
        })}
        {tramos.map((t, i) => {
          const x = pad.l + i * (barW + gap)
          const bh = (t.cantidad / max) * innerH
          const y = pad.t + innerH - bh
          const selected = activo === t.tramo
          const peak = i === idxPeak
          const fill = peak ? COLOR.teal : COLOR.tealSoft
          return (
            <g key={t.tramo} style={{ cursor: onSeleccionar ? 'pointer' : 'default' }}
              onClick={() => onSeleccionar?.(activo === t.tramo ? null : t.tramo)}
              onMouseEnter={(e) => setTip({ ...posTooltip(e), text: `${t.etiqueta}: ${t.cantidad} productos` })}
              onMouseMove={(e) => setTip({ ...posTooltip(e), text: `${t.etiqueta}: ${t.cantidad} productos` })}
              data-testid={`histo-${t.tramo}`}>
              <rect x={x} y={y} width={barW} height={Math.max(bh, t.cantidad ? 2 : 0)}
                rx="6" fill={fill} opacity={selected || !activo ? 1 : 0.4}
                stroke={selected ? COLOR.brown : 'transparent'} strokeWidth="2">
                <title>{`${t.etiqueta}: ${t.cantidad} productos`}</title>
              </rect>
              {t.cantidad > 0 && peak && (
                <text x={x + barW / 2} y={y - 6} textAnchor="middle" fontSize="10.5" fontWeight="600" fill={COLOR.brown}>{t.cantidad}</text>
              )}
              <text
                x={x + barW / 2}
                y={pad.t + innerH + 18}
                textAnchor="end"
                fontSize="10"
                fill={COLOR.muted}
                transform={`rotate(-25 ${x + barW / 2} ${pad.t + innerH + 18})`}
              >
                {truncarEtiqueta(ETIQUETA_TRAMO_CORTA[t.tramo] || t.etiqueta, 12)}
              </text>
            </g>
          )
        })}
        {tramos.length > 0 && (
          <g>
            <line x1={markX} x2={markX} y1={14} y2={pad.t + innerH} stroke={COLOR.gold} strokeWidth="2" strokeDasharray="5 4" />
            <rect x={markX - 50} y={2} width="100" height="22" rx="11" fill={COLOR.gold} />
            <text x={markX} y={17} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#fff">
              {marcadorFadwa?.etiqueta || 'Fadwa'}
            </text>
          </g>
        )}
      </svg>
      <SvgTooltipFlotante tip={tip} />
    </figure>
  )
}

/** Predicción de precio medio con banda de confianza (histórico + proyección). */
export function PrediccionPrecioMedio({ serie = [], hoyClp = null, proyeccionClp = null, variacionPct = null }) {
  const w = 520
  const h = 240
  const pad = { t: 28, r: 16, b: 36, l: 44 }
  const puntos = serie.length >= 2 ? serie : null
  const vals = puntos ? puntos.map((p) => p.valor) : []
  const minV = vals.length ? Math.min(...vals) * 0.98 : 0
  const maxV = vals.length ? Math.max(...vals) * 1.02 : 1
  const span = maxV - minV || 1
  const sx = (i, n) => pad.l + (n <= 1 ? 0 : (i / (n - 1)) * (w - pad.l - pad.r))
  const sy = (v) => pad.t + (1 - (v - minV) / span) * (h - pad.t - pad.b)
  const corte = puntos ? Math.max(1, Math.floor(puntos.length * 0.55)) : 0
  const hist = puntos ? puntos.slice(0, corte + 1) : []
  const fut = puntos ? puntos.slice(corte) : []
  const banda = fut.length >= 2
    ? [
        ...fut.map((p, i) => `${sx(corte + i, puntos.length)},${sy(p.alta ?? p.valor * 1.03)}`),
        ...[...fut].reverse().map((p, i) => {
          const idx = fut.length - 1 - i
          return `${sx(corte + idx, puntos.length)},${sy(p.baja ?? p.valor * 0.97)}`
        }),
      ].join(' ')
    : ''
  const polyHist = hist.map((p, i) => `${sx(i, puntos?.length || 1)},${sy(p.valor)}`).join(' ')
  const polyFut = fut.map((p, i) => `${sx(corte + i, puntos?.length || 1)},${sy(p.valor)}`).join(' ')
  const ticksY = [0, 0.33, 0.66, 1]
  const ultimo = puntos?.[puntos.length - 1]

  return (
    <figure className="ci-grafico ci-card-inner" data-testid="prediccion-precio-medio">
      <div className="ci-grafico-cab">
        <div>
          <figcaption>Predicción de precio medio</figcaption>
          <p className="ci-hint">Histórico y proyección con banda de confianza</p>
        </div>
        <span className="ci-badge ci-b-gold">★ Tendencia al alza</span>
      </div>
      {!puntos && (
        <p className="chico">Aún no hay serie suficiente para proyectar el precio medio del mercado.</p>
      )}
      {puntos && (
        <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Predicción de precio medio" className="ci-svg">
          {ticksY.map((f) => {
            const y = pad.t + (h - pad.t - pad.b) * (1 - f)
            const v = minV + span * f
            return (
              <g key={f}>
                <line x1={pad.l} x2={w - pad.r} y1={y} y2={y} stroke={COLOR.line} strokeDasharray="3 4" />
                <text x={pad.l - 8} y={y + 3} textAnchor="end" fontSize="10" fill="#9a8a78">
                  {`$${(v / 1000).toLocaleString('es-CL', { maximumFractionDigits: 2 })}k`}
                </text>
              </g>
            )
          })}
          <rect x={sx(corte, puntos.length)} y={pad.t - 8} width={w - pad.r - sx(corte, puntos.length)}
            height={h - pad.t - pad.b + 16} fill={COLOR.goldSoft} opacity="0.45" rx="6" />
          <text x={sx(corte, puntos.length) + 12} y={pad.t + 8} fontSize="10.5" fontWeight="600" fill="#7f6422">
            PREDICCIÓN
          </text>
          {banda && <polygon points={banda} fill={COLOR.teal} opacity="0.16" />}
          <polyline points={polyHist} fill="none" stroke={COLOR.brown} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          <polyline points={polyFut} fill="none" stroke={COLOR.teal} strokeWidth="2.5" strokeDasharray="6 5" strokeLinecap="round" />
          {hist.map((p, i) => (
            <circle key={`h-${i}`} cx={sx(i, puntos.length)} cy={sy(p.valor)} r="3" fill={COLOR.paper} stroke={COLOR.brown} strokeWidth="2" />
          ))}
          {ultimo && (
            <>
              <circle cx={sx(puntos.length - 1, puntos.length)} cy={sy(ultimo.valor)} r="5" fill={COLOR.teal} />
              <text x={sx(puntos.length - 1, puntos.length) - 6} y={sy(ultimo.valor) - 12} textAnchor="end" fontSize="11" fontWeight="700" fill={COLOR.tealDark}>
                {`$${Number(ultimo.valor).toLocaleString('es-CL')}`}
              </text>
            </>
          )}
          {puntos.filter((_, i) => i % Math.max(1, Math.floor(puntos.length / 6)) === 0 || i === puntos.length - 1).map((p, i, arr) => {
            const idx = puntos.indexOf(p)
            return (
              <text key={`l-${i}`} x={sx(idx, puntos.length)} y={h - 10} textAnchor="middle" fontSize="10.5" fill={COLOR.muted}>
                {p.etiqueta || arr[i]?.etiqueta || ''}
              </text>
            )
          })}
        </svg>
      )}
      <div className="ci-chips-row">
        {hoyClp != null && <span className="ci-chip">Hoy <b>${Number(hoyClp).toLocaleString('es-CL')}</b></span>}
        {proyeccionClp != null && <span className="ci-chip">Proyección <b>${Number(proyeccionClp).toLocaleString('es-CL')}</b></span>}
        {variacionPct != null && (
          <span className="ci-chip">Variación <b>{variacionPct > 0 ? '+' : ''}{String(variacionPct).replace('.', ',')}%</b></span>
        )}
      </div>
    </figure>
  )
}

/** Barras horizontales: índice Fadwa vs mercado por categoría (100 = paridad). */
export function BarrasIndiceCategoria({ filas = [] }) {
  const [tip, setTip] = useState(null)
  const w = 520
  const rowH = 28
  const pad = { t: 8, r: 64, b: 24, l: 148 }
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
              <text x={pad.l - 12} y={y + 12} textAnchor="end" fontSize="11" fill={COLOR.brown}>
                {truncarEtiqueta(f.categoria, 14)}
                <title>{f.categoria}</title>
              </text>
              <rect x={left} y={y} width={Math.max(width, 2)} height={16} rx="3" fill={colorSemaforo(f.semaforo)} opacity="0.85">
                <title>{`${f.categoria}: índice ${f.indice} (${f.brecha_pct > 0 ? '+' : ''}${f.brecha_pct} %)`}</title>
              </rect>
              <text
                x={x >= x100 ? Math.max(x + 10, x100 + 10) : Math.min(x - 10, x100 - 10)}
                y={y + 12}
                textAnchor={x >= x100 ? 'start' : 'end'}
                fontSize="11"
                fontWeight="600"
                fill={COLOR.brown}
              >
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
  const pad = { t: 8, r: 28, b: 28, l: 148 }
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
              <text x={pad.l - 12} y={y + 12} textAnchor="end" fontSize="11" fill={COLOR.brown}>
                {truncarEtiqueta(b.competidor, 14)}
                <title>{b.competidor}</title>
              </text>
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
