'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api.js'
import { comprimirImagenAtril, exportarAtrilPng } from '../../lib/exportar_atril_png.js'
import {
  BLOQUES_EDITABLES,
  COLORES_DEFAULT,
  DEFAULTS_PLANTILLA,
  ESTILOS_IA,
  IDEAS_PROMO,
  ORNAMENTOS,
  PLANTILLAS_CAMPANA,
  aplicarPlantillaCampana,
  fusionarPlantilla,
  patchBloque,
  valorBloque,
} from '../../lib/plantilla_atril.js'
import { resolverQrResenasSvg, resolverQrSvg } from '../../lib/qr_mesa.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import { CartelMesaQr } from './cartel_mesa_qr.js'

const PREVIEW_MESA = { nombre: 'Mesa 1', pin: '4829', token: 'preview-atril' }

const RAIL_TABS = [
  { id: 'plantillas', icono: '▦', label: 'Plantillas' },
  { id: 'texto', icono: 'T', label: 'Texto' },
  { id: 'arte', icono: '✦', label: 'Arte e IA' },
  { id: 'qr', icono: '▣', label: 'QR y Links' },
]

const COLORES_UI = [
  { key: 'color_frente_fondo', label: 'Fondo frente' },
  { key: 'color_frente_primario', label: 'Primario frente' },
  { key: 'color_ornamento', label: 'Ornamento / oro' },
  { key: 'color_reverso_fondo', label: 'Fondo reverso' },
  { key: 'color_reverso_acento', label: 'Acento reverso' },
]

/**
 * Estudio visual tipo Canva: barra superior + rail de herramientas + canvas WYSIWYG.
 * Cabe en 1440×900 sin scroll infinito.
 */
export function EditorAtrilQr({
  sucursalId,
  empresa,
  sucursal,
  qrEmitido,
  abierto: abiertoProp,
  onAviso,
}) {
  const [abierto, setAbierto] = useState(!!abiertoProp)
  const [rail, setRail] = useState('plantillas')
  const [modoVista, setModoVista] = useState('ambas')
  const [plantilla, setPlantilla] = useState(() => fusionarPlantilla(DEFAULTS_PLANTILLA))
  const [bloqueActivo, setBloqueActivo] = useState(null)
  const [qrResenas, setQrResenas] = useState('')
  const [qrPreviewMesa, setQrPreviewMesa] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [toastGuardado, setToastGuardado] = useState(false)
  const [cargado, setCargado] = useState(false)
  const [promptIa, setPromptIa] = useState('')
  const [estiloIa, setEstiloIa] = useState('acuarela')
  const [caraIa, setCaraIa] = useState('frente')
  const [generando, setGenerando] = useState(false)
  const hojaRef = useRef(null)
  const fileRef = useRef(null)

  const avisar = useCallback((tipo, texto) => {
    if (onAviso) onAviso({ tipo, texto })
  }, [onAviso])

  const patch = useCallback((parcial) => {
    setPlantilla((prev) => fusionarPlantilla({ ...prev, ...parcial }))
  }, [])

  useEffect(() => {
    if (!sucursalId) return
    let cancel = false
    ;(async () => {
      try {
        const r = await api(`/carta/plantilla-atril?sucursal_id=${encodeURIComponent(sucursalId)}`)
        if (cancel) return
        if (r.estado === 200 && r.datos?.config) {
          setPlantilla(fusionarPlantilla(r.datos.config))
        }
        setCargado(true)
      } catch {
        if (!cancel) setCargado(true)
      }
    })()
    return () => { cancel = true }
  }, [sucursalId])

  useEffect(() => {
    let cancel = false
    ;(async () => {
      const r = await resolverQrResenasSvg(plantilla.reverso_url)
      if (!cancel) setQrResenas(r.qr_svg || '')
    })()
    return () => { cancel = true }
  }, [plantilla.reverso_url])

  useEffect(() => {
    if (qrEmitido?.qr_svg) return
    let cancel = false
    ;(async () => {
      const origenLanding = (typeof process !== 'undefined' && process.env.NEXT_PUBLIC_ORIGEN_LANDING) || 'https://cafeteriafadwa.com'
      const r = await resolverQrSvg({
        token: 'previewMesa1TokenDemo',
        origenLanding,
      })
      if (!cancel) setQrPreviewMesa(r.qr_svg || '')
    })()
    return () => { cancel = true }
  }, [qrEmitido?.qr_svg])

  async function guardar() {
    if (!sucursalId) return
    setOcupado(true)
    setGuardando(true)
    try {
      const r = await api('/carta/plantilla-atril', {
        metodo: 'PUT',
        cuerpo: { sucursal_id: sucursalId, config: plantilla },
      })
      if (r.estado === 200) {
        setPlantilla(fusionarPlantilla(r.datos.config))
        setToastGuardado(true)
        setTimeout(() => setToastGuardado(false), 2200)
        avisar('ok', 'Plantilla del atril guardada. Se usará en todas las mesas de este local.')
      } else {
        avisar('error', r.datos?.detail || 'No se pudo guardar la plantilla.')
      }
    } catch {
      avisar('error', 'Sin conexión. No se guardó la plantilla.')
    } finally {
      setOcupado(false)
      setGuardando(false)
    }
  }

  function restaurar() {
    setPlantilla(fusionarPlantilla(DEFAULTS_PLANTILLA))
    setBloqueActivo(null)
    avisar('ok', 'Se restauró el diseño original en pantalla. Pulsa Guardar para persistirlo.')
  }

  function aplicarCampana(id) {
    const p = aplicarPlantillaCampana(id)
    setPlantilla((prev) => fusionarPlantilla({ ...prev, ...p }))
    setRail('plantillas')
  }

  function onEditarBloque(bloqueId, valor, meta = {}) {
    if (meta.cancel) {
      setBloqueActivo(null)
      return
    }
    if (!bloqueId) {
      setBloqueActivo(null)
      return
    }
    if (!meta.commit) {
      setBloqueActivo(bloqueId)
      setRail('texto')
      return
    }
    setPlantilla((prev) => fusionarPlantilla(patchBloque(prev, bloqueId, valor)))
    setBloqueActivo(null)
  }

  async function onSubirImagen(ev) {
    const file = ev.target.files?.[0]
    ev.target.value = ''
    if (!file) return
    try {
      const dataUrl = await comprimirImagenAtril(file)
      if (caraIa === 'reverso') {
        patch({ imagen_reverso_url: dataUrl })
      } else {
        patch({ imagen_frente_url: dataUrl })
      }
      avisar('ok', 'Imagen lista en el atril.')
    } catch (err) {
      avisar('error', err?.message || 'No se pudo cargar la imagen.')
    }
  }

  async function generarArte() {
    if (!sucursalId) {
      avisar('error', 'Elige un local para generar arte.')
      return
    }
    setGenerando(true)
    try {
      const r = await api('/carta/plantilla-atril/generar-arte', {
        metodo: 'POST',
        cuerpo: {
          sucursal_id: sucursalId,
          prompt: promptIa,
          estilo: estiloIa,
          cara: caraIa,
        },
      })
      if (r.estado === 429) {
        avisar('error', r.datos?.detail || 'Tope diario de artes con IA alcanzado.')
        return
      }
      if (r.estado !== 200 || !r.datos?.imagen_data_url) {
        avisar('error', r.datos?.detail || 'No se pudo generar el arte.')
        return
      }
      if (caraIa === 'reverso') {
        patch({ imagen_reverso_url: r.datos.imagen_data_url, imagen_reverso_opacidad: 0.14 })
      } else {
        patch({
          imagen_frente_url: r.datos.imagen_data_url,
          imagen_frente_modo: 'fondo',
          imagen_frente_opacidad: 0.14,
        })
      }
      avisar('ok', r.datos.aviso || (r.datos.origen === 'gemini_ia' ? 'Arte generado con IA.' : 'Arte vectorial Fadwa listo.'))
    } catch {
      avisar('error', 'Sin conexión al generar arte.')
    } finally {
      setGenerando(false)
    }
  }

  async function descargarPng() {
    try {
      await exportarAtrilPng(hojaRef.current, { escala: 2.5, nombre: 'atril-fadwa-mesa-1.png' })
      avisar('ok', 'PNG descargado.')
    } catch (err) {
      avisar('error', err?.message || 'No se pudo exportar el PNG.')
    }
  }

  const mesaNombre = qrEmitido?.nombre || PREVIEW_MESA.nombre
  const mesaPin = qrEmitido?.pin || PREVIEW_MESA.pin
  const mesaQr = qrEmitido?.qr_svg || qrPreviewMesa
  const mesaToken = qrEmitido?.token || PREVIEW_MESA.token
  const metaBloque = bloqueActivo ? BLOQUES_EDITABLES[bloqueActivo] : null

  return (
    <div className="atril-editor atril-estudio no-imprimir" data-testid="editor-atril-qr">
      <div className="atril-editor-cab">
        <button type="button" className="atril-editor-toggle" aria-expanded={abierto}
          onClick={() => setAbierto((v) => !v)} data-testid="toggle-editor-atril">
          {abierto ? '▾' : '▸'} Estudio del atril QR
        </button>
        {cargado ? <span className="chico">Diseño vivo · se aplica a todas las mesas al guardar</span> : null}
        {toastGuardado ? <span className="atril-toast-ok" data-testid="toast-guardado">Guardado</span> : null}
      </div>

      {abierto && (
        <div className="atril-estudio-shell" data-testid="atril-editor-canvas">
          {/* Barra superior de acciones */}
          <div className="atril-action-bar" role="toolbar" aria-label="Acciones del atril">
            <div className="atril-action-izq">
              <div className="atril-pills" role="group" aria-label="Vista">
                {[
                  ['ambas', 'Frente y reverso'],
                  ['frente', 'Solo frente'],
                  ['reverso', 'Solo reverso'],
                ].map(([id, nom]) => (
                  <button
                    key={id}
                    type="button"
                    className={modoVista === id ? 'activo' : ''}
                    disabled={id === 'reverso' && !plantilla.incluir_reverso}
                    onClick={() => setModoVista(id)}
                    data-testid={`vista-${id}`}
                  >{nom}</button>
                ))}
              </div>
              <div className="atril-pills" role="group" aria-label="Tamaño QR">
                {[
                  ['normal', 'Normal'],
                  ['grande', 'Grande'],
                ].map(([id, nom]) => (
                  <button
                    key={id}
                    type="button"
                    className={plantilla.tamano_qr === id ? 'activo' : ''}
                    onClick={() => patch({ tamano_qr: id })}
                    data-testid={`qr-tamano-${id}`}
                  >{nom}</button>
                ))}
              </div>
            </div>
            <div className="atril-action-der">
              <button type="button" disabled={ocupado} onClick={restaurar} data-testid="restaurar-plantilla">Restaurar</button>
              <button type="button" className="secundario" disabled={ocupado || !sucursalId} onClick={guardar} data-testid="guardar-plantilla">
                {guardando ? 'Guardando…' : 'Guardar'}
              </button>
              <button type="button" disabled={!mesaQr} onClick={descargarPng} data-testid="descargar-png">Descargar PNG</button>
              <button type="button" className="primario atril-btn-imprimir" disabled={!mesaQr}
                onClick={() => imprimirConClase('imprime-qr-mesa')} data-testid="imprimir-atril">
                Imprimir (1 hoja A4)
              </button>
            </div>
          </div>

          <div className="atril-estudio-cuerpo">
            {/* Rail izquierdo */}
            <aside className="atril-rail" data-testid="atril-rail">
              <div className="atril-rail-tabs" role="tablist">
                {RAIL_TABS.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    role="tab"
                    aria-selected={rail === t.id}
                    className={rail === t.id ? 'activo' : ''}
                    onClick={() => setRail(t.id)}
                    data-testid={`rail-${t.id}`}
                  >
                    <span className="atril-rail-ico" aria-hidden="true">{t.icono}</span>
                    <span>{t.label}</span>
                  </button>
                ))}
              </div>

              <div className="atril-rail-panel">
                {rail === 'plantillas' && (
                  <div data-testid="tab-plantillas">
                    <p className="atril-hint">Un clic aplica colores, ornamento y mensaje.</p>
                    <div className="atril-plantillas-grid">
                      {PLANTILLAS_CAMPANA.map((p) => (
                        <button
                          key={p.id}
                          type="button"
                          className={`atril-plantilla-card${plantilla.plantilla_id === p.id ? ' activa' : ''}`}
                          onClick={() => aplicarCampana(p.id)}
                          data-testid={`plantilla-${p.id}`}
                        >
                          <span className="atril-swatches">
                            {p.swatches.map((c) => (
                              <span key={c} style={{ background: c }} />
                            ))}
                          </span>
                          <strong>{p.nombre}</strong>
                          <span className="chico">{p.descripcion}</span>
                        </button>
                      ))}
                    </div>
                    <p className="atril-seccion-lbl">Ideas rápidas de mensaje</p>
                    <div className="atril-chips">
                      {IDEAS_PROMO.map((idea) => (
                        <button
                          key={idea}
                          type="button"
                          className="atril-chip"
                          onClick={() => patch({ frente_mensaje_especial: idea })}
                          data-testid="chip-promo"
                        >{idea}</button>
                      ))}
                    </div>
                    <p className="atril-seccion-lbl">Colores de impresión</p>
                    <div className="atril-colores" data-testid="pickers-color">
                      {COLORES_UI.map((c) => (
                        <label key={c.key} className="atril-color-row">
                          <span>{c.label}</span>
                          <input
                            type="color"
                            value={plantilla[c.key] || COLORES_DEFAULT[c.key]}
                            onChange={(e) => patch({ [c.key]: e.target.value, plantilla_id: 'custom' })}
                            data-testid={`color-${c.key}`}
                          />
                          <input
                            className="atril-hex"
                            value={plantilla[c.key] || COLORES_DEFAULT[c.key]}
                            maxLength={7}
                            onChange={(e) => {
                              const v = e.target.value.trim()
                              if (/^#[0-9a-fA-F]{6}$/.test(v)) patch({ [c.key]: v.toLowerCase(), plantilla_id: 'custom' })
                              else if (v.startsWith('#')) setPlantilla((prev) => ({ ...prev, [c.key]: v }))
                            }}
                          />
                        </label>
                      ))}
                    </div>
                  </div>
                )}

                {rail === 'texto' && (
                  <div data-testid="tab-texto">
                    <p className="atril-hint-pill">Haz clic directo en cualquier texto del atril para editarlo.</p>
                    {metaBloque ? (
                      <div className="atril-inspector" data-testid="inspector-texto">
                        <p className="atril-seccion-lbl">Editando: {metaBloque.etiqueta}</p>
                        <textarea
                          rows={3}
                          value={valorBloque(plantilla, bloqueActivo)}
                          maxLength={metaBloque.max}
                          onChange={(e) => setPlantilla((prev) => fusionarPlantilla(patchBloque(prev, bloqueActivo, e.target.value)))}
                          data-testid="inspector-input"
                        />
                        <p className="atril-seccion-lbl">Tamaño del título</p>
                        <div className="atril-pills atril-pills-compact">
                          {[
                            ['pequeno', 'Pequeño'],
                            ['normal', 'Normal'],
                            ['grande', 'Grande'],
                          ].map(([id, nom]) => (
                            <button
                              key={id}
                              type="button"
                              className={plantilla.escala_titulo === id ? 'activo' : ''}
                              onClick={() => patch({ escala_titulo: id })}
                            >{nom}</button>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <p className="chico">Selecciona un texto en el canvas o elige un bloque abajo.</p>
                    )}
                    <div className="atril-toggles">
                      <label className="atril-check">
                        <input type="checkbox" checked={!!plantilla.frente_mostrar_arabe}
                          onChange={(e) => patch({ frente_mostrar_arabe: e.target.checked })} />
                        Mostrar saludo árabe
                      </label>
                      <label className="atril-check">
                        <input type="checkbox" checked={!!plantilla.frente_mensaje_especial}
                          onChange={(e) => {
                            if (e.target.checked && !plantilla.frente_mensaje_especial) {
                              patch({ frente_mensaje_especial: '¡Pregunta por nuestro café turco del día!' })
                            } else if (!e.target.checked) {
                              patch({ frente_mensaje_especial: '' })
                            }
                          }} />
                        Mostrar cinta promo
                      </label>
                      <label className="atril-check">
                        <input type="checkbox" checked={!!plantilla.mostrar_rut && !!plantilla.mostrar_sucursal}
                          onChange={(e) => patch({ mostrar_rut: e.target.checked, mostrar_sucursal: e.target.checked })} />
                        Mostrar RUT/sucursal
                      </label>
                      <label className="atril-check">
                        <input type="checkbox" checked={!!plantilla.incluir_reverso}
                          onChange={(e) => {
                            patch({ incluir_reverso: e.target.checked })
                            if (!e.target.checked && modoVista === 'reverso') setModoVista('frente')
                          }}
                          data-testid="toggle-reverso" />
                        Incluir reverso
                      </label>
                    </div>
                  </div>
                )}

                {rail === 'arte' && (
                  <div data-testid="tab-arte">
                    <p className="atril-seccion-lbl">Subir imagen / foto propia</p>
                    <div className="atril-dropzone">
                      <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml" hidden onChange={onSubirImagen} data-testid="input-imagen" />
                      <button type="button" onClick={() => fileRef.current?.click()} data-testid="subir-imagen">Elegir archivo</button>
                      <span className="chico">PNG · JPG · WebP · SVG · máx. 2 MB</span>
                    </div>
                    <div className="atril-pills atril-pills-compact" role="group" aria-label="Cara">
                      {[['frente', 'Frente'], ['reverso', 'Reverso']].map(([id, nom]) => (
                        <button key={id} type="button" className={caraIa === id ? 'activo' : ''}
                          onClick={() => setCaraIa(id)}>{nom}</button>
                      ))}
                    </div>
                    {caraIa === 'frente' && (
                      <>
                        <div className="atril-pills atril-pills-compact" role="group" aria-label="Colocación">
                          {[['fondo', 'Fondo sutil'], ['sello', 'Sello superior']].map(([id, nom]) => (
                            <button key={id} type="button" className={plantilla.imagen_frente_modo === id ? 'activo' : ''}
                              onClick={() => patch({ imagen_frente_modo: id })} data-testid={`modo-img-${id}`}>{nom}</button>
                          ))}
                        </div>
                        {plantilla.imagen_frente_modo === 'fondo' && plantilla.imagen_frente_url ? (
                          <label className="atril-slider">
                            Opacidad {Math.round(plantilla.imagen_frente_opacidad * 100)}%
                            <input type="range" min="5" max="35" value={Math.round(plantilla.imagen_frente_opacidad * 100)}
                              onChange={(e) => patch({ imagen_frente_opacidad: Number(e.target.value) / 100 })} />
                          </label>
                        ) : null}
                      </>
                    )}
                    <button
                      type="button"
                      disabled={!(caraIa === 'frente' ? plantilla.imagen_frente_url : plantilla.imagen_reverso_url)}
                      onClick={() => patch(caraIa === 'frente' ? { imagen_frente_url: '' } : { imagen_reverso_url: '' })}
                      data-testid="quitar-imagen"
                    >Quitar imagen</button>

                    <p className="atril-seccion-lbl">Ornamentos Fadwa</p>
                    <div className="atril-ornamentos" data-testid="ornamentos">
                      {ORNAMENTOS.map((o) => (
                        <button
                          key={o.id}
                          type="button"
                          className={plantilla.ornamento === o.id ? 'activo' : ''}
                          onClick={() => patch({ ornamento: o.id })}
                          data-testid={`ornamento-${o.id}`}
                        >{o.nombre}</button>
                      ))}
                    </div>

                    <p className="atril-seccion-lbl">Generar arte con IA</p>
                    <textarea
                      rows={2}
                      placeholder="Ej.: acuarela suave de café árabe, cardamomo y filigrana dorada"
                      value={promptIa}
                      onChange={(e) => setPromptIa(e.target.value)}
                      maxLength={400}
                      data-testid="prompt-ia"
                    />
                    <div className="atril-chips">
                      {ESTILOS_IA.map((e) => (
                        <button key={e.id} type="button" className={`atril-chip${estiloIa === e.id ? ' activo' : ''}`}
                          onClick={() => setEstiloIa(e.id)} data-testid={`estilo-ia-${e.id}`}>{e.nombre}</button>
                      ))}
                    </div>
                    <button type="button" className="primario" disabled={generando || !sucursalId}
                      onClick={generarArte} data-testid="generar-arte">
                      {generando ? 'Generando…' : '✨ Generar con IA'}
                    </button>
                  </div>
                )}

                {rail === 'qr' && (
                  <div data-testid="tab-qr">
                    <label className="atril-campo">
                      URL de reseñas / evaluación
                      <input
                        value={plantilla.reverso_url}
                        onChange={(e) => patch({ reverso_url: e.target.value })}
                        maxLength={500}
                        data-testid="url-resenas"
                      />
                    </label>
                    <a className="atril-link-test" href={plantilla.reverso_url} target="_blank" rel="noreferrer">
                      Probar enlace →
                    </a>
                    <label className="atril-campo">
                      Texto pie URL
                      <input
                        value={plantilla.frente_pie_url}
                        onChange={(e) => patch({ frente_pie_url: e.target.value })}
                        maxLength={160}
                        data-testid="pie-url"
                      />
                    </label>
                    <label className="atril-campo">
                      Etiqueta del QR reverso
                      <input
                        value={plantilla.reverso_etiqueta}
                        onChange={(e) => patch({ reverso_etiqueta: e.target.value })}
                        maxLength={40}
                      />
                    </label>
                  </div>
                )}
              </div>
            </aside>

            {/* Canvas central */}
            <div className="atril-canvas-stage" data-testid="atril-canvas-stage">
              <CartelMesaQr
                preview
                portal={false}
                nombreMesa={mesaNombre}
                pin={mesaPin}
                qrSvg={mesaQr}
                qrResenasSvg={qrResenas}
                token={mesaToken}
                empresa={empresa}
                sucursal={sucursal}
                plantilla={plantilla}
                modoVista={modoVista === 'ambas' && !plantilla.incluir_reverso ? 'frente' : modoVista}
                editable={bloqueActivo ? { bloqueId: bloqueActivo } : {}}
                onEditarBloque={onEditarBloque}
                hojaRef={hojaRef}
              />
            </div>
          </div>
        </div>
      )}

      <CartelMesaQr
        nombreMesa={mesaNombre}
        pin={mesaPin}
        qrSvg={mesaQr}
        qrResenasSvg={qrResenas}
        token={mesaToken}
        empresa={empresa}
        sucursal={sucursal}
        plantilla={plantilla}
        modoVista={plantilla.incluir_reverso ? 'ambas' : 'frente'}
      />
    </div>
  )
}
