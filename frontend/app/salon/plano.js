'use client'

import { useEffect, useId, useRef, useState } from 'react'
import {
  ALTO_ETIQUETA_ZONA, colorAmbiente, esPiso, esZona, estadoOperativo, etiquetaLegible, etiquetaOperativo,
  insigniaFidelizacion, mesaDelGarzon, mesasEnChoque, mover, ajustar, limitar, nivelCalorMesa,
  redimensionar, textoMinutos, valorCalorMesa,
} from '../../lib/salon.js'
import { DibujoObjeto, SillasAlrededor } from './dibujos.js'

function detalleMesa(m, estado) {
  if (estado === 'por_limpiar') return 'por limpiar'
  if (estado !== 'libre' && estado !== 'guardada') {
    const mins = textoMinutos(m.minutos_abierta)
    if (mins) return mins
    return etiquetaOperativo(estado).toLowerCase()
  }
  if (m.fusion_de && m.fusion_de.length) return `junta · ${m.asientos}`
  return `${m.asientos} asientos`
}

function colorDe(e) {
  if (e.color) return colorAmbiente(e.color)
  if (e.tipo === 'zona_espera') return colorAmbiente('teal_claro')
  if (esZona(e.tipo)) return colorAmbiente('salvia')
  return null
}

/** Etiqueta de objeto: tipografía proporcional, 1–2 líneas o abreviatura; nombre completo en <title>. */
function EtiquetaObjeto({ nombre, ancho, alto }) {
  const { texto, lineas, fs, rotar } = etiquetaLegible(nombre, ancho, alto)
  const cx = ancho / 2
  const cy = alto / 2
  const step = fs * 1.15
  const startY = cy - ((lineas.length - 1) * step) / 2
  return (
    <g className="plano-etiqueta-wrap" pointerEvents="none">
      <title>{texto}</title>
      <g transform={rotar ? `rotate(-90 ${cx} ${cy})` : undefined}>
        {lineas.map((ln, i) => (
          <text key={i} x={cx} y={startY + i * step} textAnchor="middle" dominantBaseline="middle"
            className="plano-etiqueta-fija" fontSize={fs}>{ln}</text>
        ))}
      </g>
    </g>
  )
}

/** Tirador de esquina inferior-derecha para redimensionar (snap 10 cm). */
function Tirador({ w, h, onPointerDown }) {
  const s = Math.min(14, Math.max(10, Math.min(w, h) * 0.12))
  return (
    <rect className="plano-tirador" x={w - s} y={h - s} width={s} height={s} rx="2"
      data-testid="tirador-resize"
      onPointerDown={onPointerDown} />
  )
}

/**
 * Dibuja el local a escala (1 unidad = 1 cm).
 * Arrastre / redimensión con mouse o dedo cuando `editable`; mobiliario si `editarFijos`.
 */
export default function PlanoSalon({
  plano, mesas, elementos = [], seleccionadas = [], seleccionElemento = null,
  onSeleccionar, onSeleccionarElemento, editable = false, editarFijos = false,
  onMoverMesa, onMoverElemento, onRedimensionarMesa, onRedimensionarElemento, grilla,
  modoPlano = 'operacion', garzonId = '', rankingPorId = {},
}) {
  const svg = useRef(null)
  const arrastreRef = useRef(null)
  const uid = useId().replace(/:/g, '')
  const [arrastre, setArrastre] = useState(null)
  const choque = mesasEnChoque(mesas, elementos)
  const W = plano.ancho_cm
  const H = plano.alto_cm
  const verGrilla = grilla ?? editable
  const pisos = elementos.map((e, i) => ({ e, i })).filter(({ e }) => esPiso(e.tipo))
  const zonas = elementos.map((e, i) => ({ e, i })).filter(({ e }) => esZona(e.tipo))
  const fijos = elementos.map((e, i) => ({ e, i })).filter(({ e }) => !esZona(e.tipo) && !esPiso(e.tipo))
  const calorActivo = modoPlano && modoPlano !== 'operacion'
  const maxCalor = calorActivo
    ? Math.max(0, ...mesas.map((m) => valorCalorMesa(m, modoPlano, rankingPorId)))
    : 0

  function cmPorPx() {
    const r = svg.current.getBoundingClientRect()
    return W / r.width
  }

  function ponerArrastre(valor) {
    arrastreRef.current = valor
    setArrastre(valor)
  }

  function empezar(e, tipo, id, pieza, modo = 'mover') {
    if (tipo === 'mesa' && !editable) return
    if (tipo === 'elemento' && !editarFijos && modo === 'mover') return
    if (tipo === 'elemento' && !editable && modo === 'resize') return
    // Clic corto = seleccionar (sin captura). La captura solo al moverse o al redimensionar.
    e.stopPropagation()
    const alvo = e.currentTarget
    const pointerId = e.pointerId
    let capturado = false
    if (modo === 'resize') {
      try { alvo.setPointerCapture?.(pointerId); capturado = true } catch { /* ok */ }
    }
    ponerArrastre({
      tipo, id, modo, x0: e.clientX, y0: e.clientY, pieza,
      dx: 0, dy: 0, capturado, alvo, pointerId,
      ancho0: pieza.ancho_cm ?? pieza.ancho,
      alto0: pieza.alto_cm ?? pieza.alto,
    })
  }

  function arrastrarCon(ev, actual) {
    if (!actual || !svg.current) return actual
    const k = cmPorPx()
    const dx = (ev.clientX - actual.x0) * k
    const dy = (ev.clientY - actual.y0) * k
    let capturado = actual.capturado
    if (!capturado && (Math.abs(dx) >= 3 || Math.abs(dy) >= 3 || actual.modo === 'resize')) {
      try { actual.alvo?.setPointerCapture?.(actual.pointerId); capturado = true } catch { /* ya soltó */ }
    }
    return { ...actual, dx, dy, capturado }
  }

  function soltarDesdeRef(e) {
    const actual = arrastreRef.current
    if (!actual) return
    if (actual.capturado) {
      try { actual.alvo?.releasePointerCapture?.(actual.pointerId) } catch { /* ya liberado */ }
    }
    ponerArrastre(null)
    if (e && e.stopPropagation) e.stopPropagation()
    const { tipo, id, pieza, dx, dy, modo } = actual
    if (Math.abs(dx) < 3 && Math.abs(dy) < 3 && modo !== 'resize') return
    if (modo === 'resize') {
      if (tipo === 'mesa') onRedimensionarMesa && onRedimensionarMesa(id, redimensionar(pieza, dx, dy, plano, { esMesa: true }))
      else onRedimensionarElemento && onRedimensionarElemento(id, redimensionar(pieza, dx, dy, plano, { esMesa: false }))
      return
    }
    if (tipo === 'mesa') onMoverMesa && onMoverMesa(id, mover(pieza, dx, dy, plano))
    else {
      const l = limitar(ajustar(pieza.x + dx), ajustar(pieza.y + dy), pieza.ancho, pieza.alto, plano)
      onMoverElemento && onMoverElemento(id, { x: l.x, y: l.y })
    }
  }

  // Listeners en ventana mientras hay gesto: el basurero fuera del SVG no queda atrapado.
  const gestoActivo = !!arrastre
  useEffect(() => {
    if (!gestoActivo) return undefined
    const move = (ev) => {
      const next = arrastrarCon(ev, arrastreRef.current)
      if (next) ponerArrastre(next)
    }
    const fin = (ev) => soltarDesdeRef(ev)
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', fin)
    window.addEventListener('pointercancel', fin)
    return () => {
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', fin)
      window.removeEventListener('pointercancel', fin)
    }
  }, [gestoActivo]) // eslint-disable-line react-hooks/exhaustive-deps -- ref + callbacks estables vía arrastreRef

  const posicion = (tipo, id, base) => {
    if (!(arrastre && arrastre.tipo === tipo && arrastre.id === id && arrastre.modo === 'mover')) return base
    return { x: base.x + arrastre.dx, y: base.y + arrastre.dy }
  }

  const tamanoLive = (tipo, id, ancho, alto) => {
    if (!(arrastre && arrastre.tipo === tipo && arrastre.id === id && arrastre.modo === 'resize')) return { ancho, alto }
    const r = redimensionar(
      { ...(tipo === 'mesa' ? { ancho_cm: ancho, alto_cm: alto, pos_x: 0, pos_y: 0 } : { ancho, alto, x: 0, y: 0 }) },
      arrastre.dx, arrastre.dy, plano, { esMesa: tipo === 'mesa' },
    )
    return tipo === 'mesa' ? { ancho: r.ancho_cm, alto: r.alto_cm } : { ancho: r.ancho, alto: r.alto }
  }

  return (
    <svg ref={svg} className={`plano-salon ${editable ? 'plano-editando' : 'plano-vista'}`}
      viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Plano del salón, ${W / 100} por ${H / 100} metros`}
    >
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

      <g className="plano-escala" transform={`translate(16 ${H - 36})`} pointerEvents="none">
        <line x1="0" y1="0" x2="100" y2="0" stroke="var(--brown)" strokeWidth="2.5" />
        <line x1="0" y1="-6" x2="0" y2="6" stroke="var(--brown)" strokeWidth="2" />
        <line x1="100" y1="-6" x2="100" y2="6" stroke="var(--brown)" strokeWidth="2" />
        <text x="50" y="16" textAnchor="middle" className="plano-escala-texto" fontSize="12">1 m</text>
      </g>

      {/* Alfombras / piso: capa inferior, nunca chocan. */}
      {pisos.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const t = tamanoLive('elemento', i, e.ancho, e.alto)
        const col = colorDe(e)
        const elegida = seleccionElemento === i
        return (
          <g key={`piso${i}`} transform={`translate(${p.x} ${p.y}) rotate(${e.rotacion || 0} ${t.ancho / 2} ${t.alto / 2})`}
            className={`plano-fijo plano-piso plano-${e.tipo} ${editarFijos ? 'editable' : ''} ${elegida ? 'fijo-elegido' : ''}`}
            onPointerDown={(ev) => {
              if (editarFijos) empezar(ev, 'elemento', i, { ...e, ancho: t.ancho, alto: t.alto })
              else if (editable && onSeleccionarElemento) onSeleccionarElemento(i)
            }}
            onClick={(ev) => { if (editable && onSeleccionarElemento) { ev.stopPropagation(); onSeleccionarElemento(i) } }}
            data-testid={`fijo-${i}`}>
            <title>{e.nombre}</title>
            <DibujoObjeto tipo={e.tipo} w={t.ancho} h={t.alto} color={col} />
            <EtiquetaObjeto nombre={e.nombre} ancho={t.ancho} alto={t.alto} />
            {editable && elegida && (
              <Tirador w={t.ancho} h={t.alto} onPointerDown={(ev) => empezar(ev, 'elemento', i, { ...e, ancho: t.ancho, alto: t.alto }, 'resize')} />
            )}
          </g>
        )
      })}

      {zonas.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const t = tamanoLive('elemento', i, e.ancho, e.alto)
        const col = colorDe(e) || colorAmbiente('salvia')
        const elegida = seleccionElemento === i
        return (
          <g key={`z${i}`} transform={`translate(${p.x} ${p.y})`}
            className={`plano-fijo plano-zona ${editarFijos ? 'editable' : ''} ${elegida ? 'fijo-elegido' : ''}`}
            onPointerDown={(ev) => {
              if (editarFijos) empezar(ev, 'elemento', i, { ...e, ancho: t.ancho, alto: t.alto })
              else if (editable && onSeleccionarElemento) onSeleccionarElemento(i)
            }}
            onClick={(ev) => { if (editable && onSeleccionarElemento) { ev.stopPropagation(); onSeleccionarElemento(i) } }}
            data-testid={`fijo-${i}`}>
            <rect width={t.ancho} height={t.alto} rx="16" fill={col.fill} stroke={col.stroke}
              strokeWidth={elegida ? 4 : 2} strokeDasharray="12 9" />
            {editable && elegida && (
              <Tirador w={t.ancho} h={t.alto} onPointerDown={(ev) => empezar(ev, 'elemento', i, { ...e, ancho: t.ancho, alto: t.alto }, 'resize')} />
            )}
          </g>
        )
      })}

      {fijos.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const t = tamanoLive('elemento', i, e.ancho, e.alto)
        const rot = e.rotacion || 0
        const cx = t.ancho / 2
        const cy = t.alto / 2
        const elegida = seleccionElemento === i
        const col = colorDe(e)
        return (
          <g key={`e${i}`} transform={`translate(${p.x} ${p.y}) rotate(${rot} ${cx} ${cy})`}
            className={`plano-fijo plano-${e.tipo} ${editarFijos ? 'editable' : ''} ${elegida ? 'fijo-elegido' : ''}`}
            onPointerDown={(ev) => {
              if (editarFijos) empezar(ev, 'elemento', i, { ...e, ancho: t.ancho, alto: t.alto })
              else if (editable && onSeleccionarElemento) onSeleccionarElemento(i)
            }}
            onClick={(ev) => { if (editable && onSeleccionarElemento) { ev.stopPropagation(); onSeleccionarElemento(i) } }}
            data-testid={`fijo-${i}`}>
            <DibujoObjeto tipo={e.tipo} w={t.ancho} h={t.alto} color={col} />
            <g transform={`rotate(${-rot} ${cx} ${cy})`}>
              <EtiquetaObjeto nombre={e.nombre} ancho={t.ancho} alto={t.alto} />
            </g>
            {editable && elegida && (
              <Tirador w={t.ancho} h={t.alto} onPointerDown={(ev) => empezar(ev, 'elemento', i, { ...e, ancho: t.ancho, alto: t.alto }, 'resize')} />
            )}
          </g>
        )
      })}

      {mesas.filter((m) => m.activa !== false && m.pos_x !== null && m.pos_y !== undefined).map((m) => {
        const p = posicion('mesa', m.mesa_id, { x: m.pos_x, y: m.pos_y })
        const t = tamanoLive('mesa', m.mesa_id, m.ancho_cm, m.alto_cm)
        const cx = t.ancho / 2
        const cy = t.alto / 2
        const estado = estadoOperativo(m)
        const junta = !!(m.fusion_de && m.fusion_de.length)
        const et = etiquetaLegible(m.nombre, t.ancho, Math.max(t.alto * 0.55, 40))
        const fsDet = Math.max(Math.min(t.ancho, t.alto) / 6.2, 11)
        const elegida = seleccionadas.includes(m.mesa_id)
        const alerta = m.alerta_permanencia || (estado === 'libre' || estado === 'guardada' ? '' : 'normal')
        const badge = insigniaFidelizacion(m)
        const ocupada = estado !== 'libre' && estado !== 'guardada'
        const sla = m.alerta_sla === 'espera_pedido' || m.alerta_sla === 'cocina' ? m.alerta_sla : ''
        const calorN = calorActivo ? nivelCalorMesa(valorCalorMesa(m, modoPlano, rankingPorId), maxCalor) : 0
        const delGarzon = mesaDelGarzon(m, garzonId)
        const filtroGarzon = !!garzonId
        return (
          <g key={m.mesa_id} transform={`translate(${p.x} ${p.y}) rotate(${m.rotacion || 0} ${cx} ${cy})`}
            className={`plano-mesa ${ocupada ? 'ocupada' : estado} op-${estado} perm-${alerta}${junta ? ' junta' : ''} ${elegida ? 'elegida' : ''} ${choque.has(m.mesa_id) ? 'choque' : ''} ${editable ? 'movible' : ''}${sla ? ` sla-${sla}` : ''}${calorActivo ? ` modo-calor calor-${calorN}` : ''}${filtroGarzon ? (delGarzon ? ' del-garzon' : ' fuera-garzon') : ''}`}
            onPointerDown={(ev) => empezar(ev, 'mesa', m.mesa_id, { ...m, ancho_cm: t.ancho, alto_cm: t.alto })}
            onClick={(ev) => onSeleccionar && onSeleccionar(m.mesa_id, ev.shiftKey || ev.ctrlKey || ev.metaKey)}
            tabIndex={0} role="button"
            aria-label={`${m.nombre}: ${etiquetaOperativo(estado)}, ${m.asientos} asientos${m.minutos_abierta != null ? `, ${m.minutos_abierta} minutos` : ''}${sla ? `, ${sla === 'cocina' ? 'demora en cocina' : 'espera de pedido'}` : ''}`}
            onKeyDown={(ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); onSeleccionar && onSeleccionar(m.mesa_id) } }}
            data-testid={`mesa-${m.mesa_id}`}>
            <title>{m.nombre}</title>
            <SillasAlrededor forma={m.forma} ancho={t.ancho} alto={t.alto} asientos={m.asientos} />
            {m.forma === 'redonda'
              ? <ellipse cx={cx} cy={cy} rx={cx - 1} ry={cy - 1} />
              : <rect x="1" y="1" width={t.ancho - 2} height={t.alto - 2} rx={m.forma === 'rectangular' ? 10 : 14} />}
            <g transform={`rotate(${-(m.rotacion || 0)} ${cx} ${cy})`}>
              {et.lineas.map((ln, i) => (
                <text key={i} x={cx} y={cy - fsDet * 0.45 + i * et.fs * 1.05} textAnchor="middle"
                  className="plano-nombre" fontSize={et.fs}>{ln}</text>
              ))}
              <text x={cx} y={cy + et.fs * 0.85 + (et.lineas.length > 1 ? et.fs * 0.4 : 0)}
                textAnchor="middle" className={`plano-detalle${alerta === 'ambar' || alerta === 'alerta' ? ' plano-detalle-alerta' : ''}`} fontSize={fsDet}>
                {detalleMesa(m, estado)}
              </text>
              {badge && (
                <g className="plano-club" transform={`translate(${t.ancho - 22}, 6)`} pointerEvents="none">
                  <circle r="9" className={badge === 'Club' ? 'plano-club-fondo' : 'plano-nuevo-fondo'} />
                  <text textAnchor="middle" dominantBaseline="central" className="plano-club-texto" fontSize="8">
                    {badge === 'Club' ? 'C' : 'N'}
                  </text>
                </g>
              )}
              {sla && (
                <g className={`plano-sla plano-sla-${sla}`} transform="translate(12, 12)" pointerEvents="none">
                  <circle r="8" />
                  <text textAnchor="middle" dominantBaseline="central" fontSize="11">!</text>
                </g>
              )}
            </g>
            {editable && elegida && (
              <Tirador w={t.ancho} h={t.alto}
                onPointerDown={(ev) => empezar(ev, 'mesa', m.mesa_id, { ...m, ancho_cm: t.ancho, alto_cm: t.alto }, 'resize')} />
            )}
          </g>
        )
      })}

      {/* Badges de zona montados sobre el borde superior exterior: nunca pisan mesas. */}
      {zonas.map(({ e, i }) => {
        const p = posicion('elemento', i, { x: e.x, y: e.y })
        const t = tamanoLive('elemento', i, e.ancho, e.alto)
        const col = colorDe(e) || colorAmbiente('salvia')
        const { texto, lineas, fs } = etiquetaLegible(e.nombre, Math.max(t.ancho - 16, 80), ALTO_ETIQUETA_ZONA)
        const bw = Math.min(Math.max(t.ancho - 12, 90), Math.max(lineas.join(' ').length * fs * 0.62 + 24, 100), 300)
        const bh = Math.min(ALTO_ETIQUETA_ZONA - 4, 32)
        const by = Math.max(p.y - bh - 4, 2)
        return (
          <g key={`badge-${i}`} transform={`translate(${p.x + 6} ${by})`} className="plano-zona-badge" pointerEvents="none">
            <title>{texto}</title>
            <rect width={bw} height={bh} rx="10" fill="var(--paper)" stroke={col.stroke} strokeWidth="1.8" />
            <foreignObject x={0} y={0} width={bw} height={bh}>
              <div className="plano-zona-badge-texto" style={{ color: col.stroke, fontSize: `${fs}px` }} title={texto}>{e.nombre}</div>
            </foreignObject>
          </g>
        )
      })}
    </svg>
  )
}
