'use client'

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  fusionarPlantilla,
  fusionarTriptico,
  temaAtril,
  TRIPTICO_ORDEN_EXTERIOR,
  TRIPTICO_ORDEN_INTERIOR,
} from '../../lib/plantilla_atril.js'
import {
  Arabesco,
  BloqueTexto,
  Estrellas,
  FlorOcho,
  FondoArte,
  OrnamentoSuperior,
  TazaArabe,
} from './cartel_mesa_qr.js'

function GuiasPliegue() {
  return (
    <div className="triptico-guias" aria-hidden="true">
      <span className="triptico-guia triptico-guia-a" />
      <span className="triptico-guia triptico-guia-b" />
    </div>
  )
}

function PanelShell({ n, etiqueta, tema, children, className = '' }) {
  return (
    <section
      className={`triptico-panel ${className}`}
      data-panel={n}
      data-testid={`triptico-panel-${n}`}
      style={{
        background: tema.frenteBg,
        color: tema.charcoal,
        ['--triptico-gold']: tema.gold,
        ['--triptico-teal']: tema.teal,
        ['--triptico-accent']: tema.star,
      }}
    >
      <div className="triptico-panel-safe">
        <span className="triptico-panel-etiqueta no-imprimir">{etiqueta}</span>
        {children}
      </div>
    </section>
  )
}

function PanelPortada({ t, tema, plantilla, editable, onEditar }) {
  const sello = plantilla.imagen_frente_modo === 'sello' ? plantilla.imagen_frente_url : ''
  const fondo = plantilla.imagen_frente_modo === 'fondo' ? plantilla.imagen_frente_url : ''
  return (
    <PanelShell n={1} etiqueta="Portada" tema={tema} className="triptico-portada">
      <FondoArte url={fondo} opacidad={plantilla.imagen_frente_opacidad} />
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img className="triptico-logo" src="/logo-fadwa.png" alt="Fadwa" width={120} height={48} />
      <OrnamentoSuperior tipo={plantilla.ornamento} color={tema.gold} selloUrl={sello} />
      <BloqueTexto
        as="h2"
        className="triptico-titulo-serif"
        style={{ color: tema.teal }}
        bloqueId="portada_titulo"
        value={t.portada_titulo}
        editable={editable}
        onEditar={onEditar}
      />
      <BloqueTexto
        as="p"
        className="triptico-sub"
        bloqueId="portada_subtitulo"
        value={t.portada_subtitulo}
        editable={editable}
        onEditar={onEditar}
      />
      <BloqueTexto
        as="p"
        className="triptico-fecha"
        style={{ borderColor: tema.gold, color: tema.tealDeep }}
        bloqueId="portada_fecha"
        value={t.portada_fecha}
        editable={editable}
        onEditar={onEditar}
      />
      <p className="triptico-arabe" dir="rtl" lang="ar" style={{ color: tema.teal }}>
        <FlorOcho color={tema.gold} size={10} />
        <BloqueTexto
          as="span"
          bloqueId="portada_arabe"
          value={t.portada_arabe || 'أهلاً وسهلاً'}
          editable={editable}
          onEditar={onEditar}
          dir="rtl"
          lang="ar"
        />
        <FlorOcho color={tema.gold} size={10} />
      </p>
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </PanelShell>
  )
}

function PanelSolapa({ t, tema, editable, onEditar }) {
  return (
    <PanelShell n={5} etiqueta="Solapa interior" tema={tema} className="triptico-solapa">
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <BloqueTexto as="h3" className="triptico-h3" style={{ color: tema.teal }}
        bloqueId="solapa_titulo" value={t.solapa_titulo} editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-body" multiline
        bloqueId="solapa_texto" value={t.solapa_texto} editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-promo" style={{ borderColor: tema.gold, color: tema.tealDeep }} multiline
        bloqueId="solapa_promo" value={t.solapa_promo} editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-meta"
        bloqueId="solapa_wifi" value={t.solapa_wifi} editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-nota"
        bloqueId="solapa_nota" value={t.solapa_nota} editable={editable} onEditar={onEditar} />
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </PanelShell>
  )
}

function PanelContraportada({ t, tema, qrResenasSvg, editable, onEditar }) {
  return (
    <PanelShell n={6} etiqueta="Contraportada" tema={tema} className="triptico-contraportada">
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <BloqueTexto as="h3" className="triptico-h3" style={{ color: tema.teal }}
        bloqueId="contraportada_titulo" value={t.contraportada_titulo || '¿Te gustó?'}
        editable={editable} onEditar={onEditar} />
      <Estrellas color={tema.star} />
      <div className="triptico-qr-caja">
        {qrResenasSvg ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img className="triptico-qr" src={qrResenasSvg} alt="QR Google Maps Fadwa" width={140} height={140} />
        ) : (
          <p className="triptico-qr-faltante">QR de reseñas</p>
        )}
      </div>
      <BloqueTexto as="p" className="triptico-meta"
        bloqueId="contraportada_direccion" value={t.contraportada_direccion}
        editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-meta"
        bloqueId="contraportada_horario" value={t.contraportada_horario}
        editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-ig" style={{ color: tema.teal }}
        bloqueId="contraportada_instagram" value={t.contraportada_instagram}
        editable={editable} onEditar={onEditar} />
      <BloqueTexto as="p" className="triptico-pie"
        bloqueId="contraportada_pie" value={t.contraportada_pie}
        editable={editable} onEditar={onEditar} />
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </PanelShell>
  )
}

function PanelMenu({ t, tema, editable, onEditar, onPatchMenu }) {
  return (
    <PanelShell n={2} etiqueta="Menú del evento" tema={tema} className="triptico-menu">
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <BloqueTexto as="h3" className="triptico-h3" style={{ color: tema.teal }}
        bloqueId="menu_titulo" value={t.menu_titulo} editable={editable} onEditar={onEditar} />
      <ul className="triptico-lista" data-testid="triptico-menu-lista">
        {(t.menu_items || []).map((it, i) => (
          <li key={i} className="triptico-lista-item">
            <span
              className={`triptico-item-nombre atril-bloque${editable?.bloqueId === `menu_item_${i}_nombre` ? ' atril-bloque-activo' : ''}`}
              contentEditable={editable?.bloqueId === `menu_item_${i}_nombre` || undefined}
              suppressContentEditableWarning
              data-testid={`menu-item-${i}-nombre`}
              onClick={(e) => {
                e.stopPropagation()
                if (onEditar && editable?.bloqueId !== `menu_item_${i}_nombre`) {
                  onEditar(`menu_item_${i}_nombre`, it.nombre, { commit: false, menuIdx: i, campo: 'nombre' })
                }
              }}
              onBlur={(e) => {
                if (editable?.bloqueId === `menu_item_${i}_nombre` && onPatchMenu) {
                  onPatchMenu('set', i, 'nombre', (e.currentTarget.innerText || '').trim())
                  onEditar?.(null, null, { commit: true, cancel: true })
                }
              }}
            >{it.nombre}</span>
            <span className="triptico-dots" aria-hidden="true" />
            <span
              className={`triptico-item-precio atril-bloque${editable?.bloqueId === `menu_item_${i}_precio` ? ' atril-bloque-activo' : ''}`}
              contentEditable={editable?.bloqueId === `menu_item_${i}_precio` || undefined}
              suppressContentEditableWarning
              data-testid={`menu-item-${i}-precio`}
              onClick={(e) => {
                e.stopPropagation()
                if (onEditar && editable?.bloqueId !== `menu_item_${i}_precio`) {
                  onEditar(`menu_item_${i}_precio`, it.precio, { commit: false, menuIdx: i, campo: 'precio' })
                }
              }}
              onBlur={(e) => {
                if (editable?.bloqueId === `menu_item_${i}_precio` && onPatchMenu) {
                  onPatchMenu('set', i, 'precio', (e.currentTarget.innerText || '').trim())
                  onEditar?.(null, null, { commit: true, cancel: true })
                }
              }}
            >{it.precio}</span>
            {onPatchMenu && (t.menu_items || []).length > 1 ? (
              <button type="button" className="triptico-item-x no-imprimir" aria-label="Quitar ítem"
                onClick={() => onPatchMenu('remove', i)} data-testid={`menu-remove-${i}`}>×</button>
            ) : null}
          </li>
        ))}
      </ul>
      {onPatchMenu && (t.menu_items || []).length < 8 ? (
        <button type="button" className="triptico-add no-imprimir" onClick={() => onPatchMenu('add')}
          data-testid="menu-add">+ Agregar ítem</button>
      ) : null}
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </PanelShell>
  )
}

function PanelCombos({ t, tema, editable, onEditar, onPatchCombo }) {
  return (
    <PanelShell n={3} etiqueta="Experiencias y combos" tema={tema} className="triptico-combos">
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <BloqueTexto as="h3" className="triptico-h3" style={{ color: tema.teal }}
        bloqueId="combos_titulo" value={t.combos_titulo} editable={editable} onEditar={onEditar} />
      <div className="triptico-combos-lista" data-testid="triptico-combos-lista">
        {(t.combos || []).map((c, i) => (
          <article key={i} className="triptico-combo" style={{ borderColor: tema.gold }}>
            <div className="triptico-combo-cab">
              <span
                className={`triptico-combo-titulo atril-bloque${editable?.bloqueId === `combo_${i}_titulo` ? ' atril-bloque-activo' : ''}`}
                contentEditable={editable?.bloqueId === `combo_${i}_titulo` || undefined}
                suppressContentEditableWarning
                style={{ color: tema.teal }}
                data-testid={`combo-${i}-titulo`}
                onClick={(e) => {
                  e.stopPropagation()
                  if (onEditar && editable?.bloqueId !== `combo_${i}_titulo`) {
                    onEditar(`combo_${i}_titulo`, c.titulo, { commit: false, comboIdx: i, campo: 'titulo' })
                  }
                }}
                onBlur={(e) => {
                  if (editable?.bloqueId === `combo_${i}_titulo` && onPatchCombo) {
                    onPatchCombo('set', i, 'titulo', (e.currentTarget.innerText || '').trim())
                    onEditar?.(null, null, { commit: true, cancel: true })
                  }
                }}
              >{c.titulo}</span>
              <span
                className={`triptico-combo-precio atril-bloque${editable?.bloqueId === `combo_${i}_precio` ? ' atril-bloque-activo' : ''}`}
                contentEditable={editable?.bloqueId === `combo_${i}_precio` || undefined}
                suppressContentEditableWarning
                data-testid={`combo-${i}-precio`}
                onClick={(e) => {
                  e.stopPropagation()
                  if (onEditar && editable?.bloqueId !== `combo_${i}_precio`) {
                    onEditar(`combo_${i}_precio`, c.precio, { commit: false, comboIdx: i, campo: 'precio' })
                  }
                }}
                onBlur={(e) => {
                  if (editable?.bloqueId === `combo_${i}_precio` && onPatchCombo) {
                    onPatchCombo('set', i, 'precio', (e.currentTarget.innerText || '').trim())
                    onEditar?.(null, null, { commit: true, cancel: true })
                  }
                }}
              >{c.precio}</span>
            </div>
            <span
              className={`triptico-combo-desc atril-bloque${editable?.bloqueId === `combo_${i}_descripcion` ? ' atril-bloque-activo' : ''}`}
              contentEditable={editable?.bloqueId === `combo_${i}_descripcion` || undefined}
              suppressContentEditableWarning
              data-testid={`combo-${i}-descripcion`}
              onClick={(e) => {
                e.stopPropagation()
                if (onEditar && editable?.bloqueId !== `combo_${i}_descripcion`) {
                  onEditar(`combo_${i}_descripcion`, c.descripcion, { commit: false, comboIdx: i, campo: 'descripcion' })
                }
              }}
              onBlur={(e) => {
                if (editable?.bloqueId === `combo_${i}_descripcion` && onPatchCombo) {
                  onPatchCombo('set', i, 'descripcion', (e.currentTarget.innerText || '').trim())
                  onEditar?.(null, null, { commit: true, cancel: true })
                }
              }}
            >{c.descripcion}</span>
            {onPatchCombo && (t.combos || []).length > 1 ? (
              <button type="button" className="triptico-item-x no-imprimir" aria-label="Quitar combo"
                onClick={() => onPatchCombo('remove', i)} data-testid={`combo-remove-${i}`}>×</button>
            ) : null}
          </article>
        ))}
      </div>
      {onPatchCombo && (t.combos || []).length < 5 ? (
        <button type="button" className="triptico-add no-imprimir" onClick={() => onPatchCombo('add')}
          data-testid="combo-add">+ Agregar combo</button>
      ) : null}
      <BloqueTexto as="p" className="triptico-nota" style={{ borderColor: tema.gold }}
        bloqueId="combos_nota" value={t.combos_nota} editable={editable} onEditar={onEditar} />
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </PanelShell>
  )
}

function PanelPedido({ t, tema, qrCartaSvg, editable, onEditar }) {
  return (
    <PanelShell n={4} etiqueta="¿Qué pido? · Pedido QR" tema={tema} className="triptico-pedido">
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
      <div className="triptico-taza-fila" aria-hidden="true">
        <FlorOcho color={tema.gold} size={11} />
        <TazaArabe color={tema.gold} />
        <FlorOcho color={tema.gold} size={11} />
      </div>
      <BloqueTexto as="h3" className="triptico-h3" style={{ color: tema.teal }}
        bloqueId="pedido_titulo" value={t.pedido_titulo || '¿Qué pido?'}
        editable={editable} onEditar={onEditar} />
      <div className="triptico-qr-caja">
        {qrCartaSvg ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img className="triptico-qr" src={qrCartaSvg} alt="QR de la carta Fadwa" width={140} height={140} />
        ) : (
          <p className="triptico-qr-faltante">QR de la carta</p>
        )}
      </div>
      <ol className="triptico-pasos">
        {(t.pedido_pasos || []).map((paso, i) => (
          <li key={i} className="triptico-paso">
            <span className="triptico-paso-n" style={{ background: tema.teal, boxShadow: `0 0 0 1.5px ${tema.gold}` }}>{i + 1}</span>
            <BloqueTexto
              className="triptico-paso-t"
              bloqueId={`pedido_paso_${i}`}
              value={paso}
              editable={editable}
              onEditar={onEditar}
            />
          </li>
        ))}
      </ol>
      <BloqueTexto as="p" className="triptico-bienvenida"
        bloqueId="pedido_bienvenida" value={t.pedido_bienvenida || 'Bienvenido a Fadwa'}
        editable={editable} onEditar={onEditar} />
      <Arabesco color={tema.arabescoFrente} gold={tema.gold} />
    </PanelShell>
  )
}

function CaraHoja({
  cara,
  orden,
  t,
  tema,
  plantilla,
  qrCartaSvg,
  qrResenasSvg,
  editable,
  onEditar,
  onPatchMenu,
  onPatchCombo,
  className = '',
  pageBreak,
}) {
  const paneles = {
    1: <PanelPortada key={1} t={t} tema={tema} plantilla={plantilla} editable={editable} onEditar={onEditar} />,
    2: <PanelMenu key={2} t={t} tema={tema} editable={editable} onEditar={onEditar} onPatchMenu={onPatchMenu} />,
    3: <PanelCombos key={3} t={t} tema={tema} editable={editable} onEditar={onEditar} onPatchCombo={onPatchCombo} />,
    4: <PanelPedido key={4} t={t} tema={tema} qrCartaSvg={qrCartaSvg} editable={editable} onEditar={onEditar} />,
    5: <PanelSolapa key={5} t={t} tema={tema} editable={editable} onEditar={onEditar} />,
    6: <PanelContraportada key={6} t={t} tema={tema} qrResenasSvg={qrResenasSvg} editable={editable} onEditar={onEditar} />,
  }
  return (
    <div
      className={`triptico-hoja ${className}${pageBreak ? ' triptico-hoja-break' : ''}`}
      data-cara={cara}
      data-orden={orden.join('-')}
      data-testid={`triptico-cara-${cara}`}
    >
      <GuiasPliegue />
      {orden.map((n) => paneles[n])}
    </div>
  )
}

/**
 * Tríptico imprimible US Letter landscape (2 caras × 3 paneles).
 * Exterior L→R: 5 | 6 | 1 · Interior L→R: 2 | 3 | 4
 */
export function CartelTriptico({
  plantilla: plantillaProp,
  modoVista = 'ambas', // exterior | interior | ambas
  qrCartaSvg = '',
  qrResenasSvg = '',
  portal = true,
  preview = false,
  editable = null,
  onEditarBloque = null,
  onPatchMenu = null,
  onPatchCombo = null,
  hojaRef = null,
}) {
  const [montado, setMontado] = useState(false)
  useEffect(() => { setMontado(true) }, [])

  const plantilla = fusionarPlantilla(plantillaProp)
  const tema = temaAtril(plantilla)
  const t = fusionarTriptico(plantilla.triptico)
  const editar = preview ? onEditarBloque : null
  const patchMenu = preview ? onPatchMenu : null
  const patchCombo = preview ? onPatchCombo : null

  const verExterior = modoVista !== 'interior'
  const verInterior = modoVista !== 'exterior'

  const hojas = (
    <div
      ref={hojaRef}
      className={`triptico-cuaderno${preview ? ' triptico-cuaderno-preview' : ''}`}
      data-testid="cartel-triptico"
      data-modo={modoVista}
      aria-hidden={preview ? undefined : 'true'}
    >
      {verExterior ? (
        <CaraHoja
          cara="exterior"
          orden={[...TRIPTICO_ORDEN_EXTERIOR]}
          t={t}
          tema={tema}
          plantilla={plantilla}
          qrCartaSvg={qrCartaSvg}
          qrResenasSvg={qrResenasSvg}
          editable={editable}
          onEditar={editar}
          onPatchMenu={patchMenu}
          onPatchCombo={patchCombo}
          pageBreak={verInterior}
        />
      ) : null}
      {verInterior ? (
        <CaraHoja
          cara="interior"
          orden={[...TRIPTICO_ORDEN_INTERIOR]}
          t={t}
          tema={tema}
          plantilla={plantilla}
          qrCartaSvg={qrCartaSvg}
          qrResenasSvg={qrResenasSvg}
          editable={editable}
          onEditar={editar}
          onPatchMenu={patchMenu}
          onPatchCombo={patchCombo}
        />
      ) : null}
    </div>
  )

  if (preview) return hojas

  const zona = (
    <div className="zona-impresion-triptico solo-imprimir" data-testid="zona-impresion-triptico">
      {hojas}
    </div>
  )

  if (portal && montado) return createPortal(zona, document.body)
  if (portal) return null
  return zona
}
