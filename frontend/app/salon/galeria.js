'use client'

import { CATALOGO, MEDIDA_OBJETO, colorAmbiente } from '../../lib/salon.js'
import { DibujoObjeto, SillasAlrededor } from './dibujos.js'

function PreviewMesa({ item, size = 56 }) {
  const w = size
  const h = Math.round(size * (item.alto_cm / item.ancho_cm))
  const cx = w / 2
  const cy = h / 2
  return (
    <svg viewBox={`-12 -12 ${w + 24} ${h + 24}`} width={size} height={size} aria-hidden="true" className="salon-miniatura">
      <g transform={`translate(0 0)`}>
        <SillasAlrededor forma={item.forma} ancho={w} alto={h} asientos={Math.min(item.asientos, 4)} />
        {item.forma === 'redonda'
          ? <ellipse cx={cx} cy={cy} rx={cx - 1} ry={cy - 1} fill="var(--paper)" stroke="var(--teal)" strokeWidth="2" />
          : <rect x="1" y="1" width={w - 2} height={h - 2} rx={item.forma === 'rectangular' ? 6 : 8} fill="var(--paper)" stroke="var(--teal)" strokeWidth="2" />}
      </g>
    </svg>
  )
}

function PreviewZona({ item, size = 56 }) {
  const c = colorAmbiente(item.color)
  return (
    <svg viewBox="0 0 56 56" width={size} height={size} aria-hidden="true" className="salon-miniatura">
      <rect x="4" y="10" width="48" height="38" rx="6" fill={c.fill} stroke={c.stroke} strokeWidth="1.5" strokeDasharray="5 4" />
      <rect x="8" y="4" width="32" height="10" rx="4" fill="var(--paper)" stroke={c.stroke} strokeWidth="1.2" />
    </svg>
  )
}

function PreviewObjeto({ item, size = 56 }) {
  const [aw, ah] = MEDIDA_OBJETO[item.tipo] || [80, 80]
  const scale = 48 / Math.max(aw, ah)
  const w = Math.max(aw * scale, 18)
  const h = Math.max(ah * scale, 18)
  return (
    <svg viewBox={`0 0 ${w + 8} ${h + 8}`} width={size} height={size} aria-hidden="true" className="salon-miniatura">
      <g transform="translate(4 4)">
        <DibujoObjeto tipo={item.tipo} w={w} h={h} color={colorAmbiente((item.tipo === 'meson_l' || item.tipo === 'meson_barra' || item.tipo === 'meson') ? 'menta' : 'crema')} />
      </g>
    </svg>
  )
}

/**
 * Galería «Agregar» por categorías: Mesas, Espacios/zonas, Tradición y cultura, Operación, Arquitectura.
 * `categorias` limita a ids del catálogo; `ocultarTitulos` sirve cuando el filtro vive fuera (pestañas).
 */
export default function GaleriaAgregar({
  onElegir,
  disabled = false,
  categorias = null,
  ocultarTitulos = false,
  compacto = false,
}) {
  const cats = categorias
    ? CATALOGO.filter((c) => categorias.includes(c.id))
    : CATALOGO
  const size = compacto ? 44 : 56
  return (
    <div className={`salon-galeria${compacto ? ' salon-galeria-compacta' : ''}`} data-testid="galeria-agregar">
      {cats.map((cat) => (
        <div key={cat.id} className="salon-galeria-cat" data-categoria={cat.id}>
          {!ocultarTitulos && <h4>{cat.nombre}</h4>}
          <div className="salon-galeria-grid">
            {cat.items.map((item, i) => {
              const key = `${cat.id}-${item.tipo || item.forma || item.nombre}-${i}`
              return (
                <button key={key} type="button" className="salon-galeria-item" disabled={disabled}
                  onClick={() => onElegir(item)} title={item.nombre} data-testid={`galeria-${cat.id}-${i}`}>
                  {item.clase === 'mesa' && <PreviewMesa item={item} size={size} />}
                  {item.clase === 'zona' && <PreviewZona item={item} size={size} />}
                  {item.clase === 'objeto' && <PreviewObjeto item={item} size={size} />}
                  <span>{item.nombre}</span>
                </button>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )
}
