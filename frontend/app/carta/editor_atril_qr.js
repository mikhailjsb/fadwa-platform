'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api.js'
import {
  FORMATOS_PAPEL_ATRIL,
  comprimirImagenAtril,
  exportarImpresionPng,
  resolverFormatoPapel,
} from '../../lib/exportar_atril_png.js'
import {
  BLOQUES_EDITABLES,
  BLOQUES_TRIPTICO,
  COLORES_DEFAULT,
  DEFAULTS_PLANTILLA,
  ESTILOS_IA,
  IDEAS_PROMO,
  ORNAMENTOS,
  PLANTILLAS_CAMPANA,
  aplicarPlantillaCampana,
  fusionarPlantilla,
  patchBloque,
  patchComboTriptico,
  patchMenuTriptico,
  valorBloque,
} from '../../lib/plantilla_atril.js'
import { resolverQrResenasSvg, resolverQrSvg } from '../../lib/qr_mesa.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import { CartelMesaQr } from './cartel_mesa_qr.js'
import { CartelTriptico } from './cartel_triptico.js'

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
 * Estudio de impresión unificado: Atril de mesa (A4) | Tríptico de eventos (Carta).
 * Cabe en 1440×900 sin scroll infinito.
 */
export function EditorAtrilQr({
  sucursalId,
  empresa,
  sucursal,
  qrEmitido,
  abierto: abiertoProp,
  siempreAbierto = false,
  onAviso,
}) {
  const [abierto, setAbierto] = useState(!!abiertoProp || !!siempreAbierto)
  const [rail, setRail] = useState('plantillas')
  const [modoVista, setModoVista] = useState('ambas')
  const [plantilla, setPlantilla] = useState(() => fusionarPlantilla(DEFAULTS_PLANTILLA))
  const [bloqueActivo, setBloqueActivo] = useState(null)
  const [qrResenas, setQrResenas] = useState('')
  const [qrPreviewMesa, setQrPreviewMesa] = useState('')
  const [qrCarta, setQrCarta] = useState('')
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

  const esTriptico = plantilla.estudio_modo === 'triptico'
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
          const cfg = fusionarPlantilla(r.datos.config)
          setPlantilla(cfg)
          setModoVista(cfg.estudio_modo === 'triptico' ? 'ambas' : 'ambas')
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

  useEffect(() => {
    let cancel = false
    ;(async () => {
      const origenLanding = (typeof process !== 'undefined' && process.env.NEXT_PUBLIC_ORIGEN_LANDING) || 'https://cafeteriafadwa.com'
      const r = await resolverQrSvg({
        token: qrEmitido?.token || '',
        enlace: qrEmitido?.enlace || `${origenLanding}/carta.html`,
        origenLanding,
      })
      if (!cancel) setQrCarta(r.qr_svg || '')
    })()
    return () => { cancel = true }
  }, [qrEmitido?.token, qrEmitido?.enlace])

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
        avisar('ok', esTriptico
          ? 'Tríptico guardado. Colores, textos y menú quedan en la plantilla del local.'
          : 'Plantilla del atril guardada. Se usará en todas las mesas de este local.')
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
    setPlantilla(fusionarPlantilla({
      ...DEFAULTS_PLANTILLA,
      estudio_modo: esTriptico ? 'triptico' : 'atril',
    }))
    setBloqueActivo(null)
    avisar('ok', 'Se restauró el diseño original en pantalla. Pulsa Guardar para persistirlo.')
  }

  function aplicarCampana(id) {
    const p = aplicarPlantillaCampana(id)
    setPlantilla((prev) => {
      const next = fusionarPlantilla({ ...prev, ...p })
      if (prev.estudio_modo === 'triptico' && id === 'dia_madre') {
        next.triptico = {
          ...next.triptico,
          portada_titulo: 'Especial Día de la Madre',
        }
      }
      return next
    })
    setRail('plantillas')
  }

  function cambiarModoEstudio(modo) {
    patch({ estudio_modo: modo })
    setModoVista('ambas')
    setBloqueActivo(null)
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
    if (String(bloqueId).startsWith('menu_item_') || String(bloqueId).startsWith('combo_')) {
      if (!meta.commit) {
        setBloqueActivo(bloqueId)
        setRail('texto')
      } else {
        setBloqueActivo(null)
      }
      return
    }
    if (!meta.commit) {
      setBloqueActivo(bloqueId)
      setRail('texto')
      if (meta.live && valor != null) {
        setPlantilla((prev) => fusionarPlantilla(patchBloque(prev, bloqueId, valor)))
      }
      return
    }
    setPlantilla((prev) => fusionarPlantilla(patchBloque(prev, bloqueId, valor)))
    setBloqueActivo(null)
  }

  function onPatchMenu(accion, idx, campo, valor) {
    setPlantilla((prev) => fusionarPlantilla(patchMenuTriptico(prev, accion, idx, campo, valor)))
  }

  function onPatchCombo(accion, idx, campo, valor) {
    setPlantilla((prev) => fusionarPlantilla(patchComboTriptico(prev, accion, idx, campo, valor)))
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
      avisar('ok', 'Imagen lista en el estudio.')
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

  function cambiarFormatoPapel(id) {
    const fmt = resolverFormatoPapel(id)
    patch({ formato_papel: fmt.id })
    if (!esTriptico) setModoVista(fmt.modoVista)
  }

  const mesaNombre = qrEmitido?.nombre || PREVIEW_MESA.nombre
  const mesaPin = qrEmitido?.pin || PREVIEW_MESA.pin
  const mesaQr = qrEmitido?.qr_svg || qrPreviewMesa
  const mesaToken = qrEmitido?.token || PREVIEW_MESA.token

  async function descargarPng() {
    try {
      const pieMarca = [
        empresa?.razon_social || 'Cafetería Fadwa',
        empresa?.rut ? `RUT ${empresa.rut}` : '',
      ].filter(Boolean).join(' · ')
      if (esTriptico) {
        const nombre = modoVista === 'exterior' ? 'triptico-fadwa-exterior.png'
          : modoVista === 'interior' ? 'triptico-fadwa-interior.png'
            : 'triptico-fadwa-ambas.png'
        await exportarImpresionPng({
          tipo: 'triptico',
          plantilla,
          qrCarta: qrCarta || mesaQr,
          qrResenas,
          modoVista: modoVista === 'ambas' ? 'ambas' : modoVista,
          nombre,
        })
      } else {
        const fmt = resolverFormatoPapel(plantilla.formato_papel)
        await exportarImpresionPng({
          tipo: 'atril',
          plantilla,
          formatoPapel: fmt.id,
          mesa: mesaNombre,
          pin: mesaPin,
          qrFrente: mesaQr,
          qrReverso: qrResenas,
          pieMarca,
          nombre: `atril-fadwa-${fmt.id}.png`,
        })
      }
      avisar('ok', 'PNG descargado.')
    } catch (err) {
      avisar('error', err?.message || 'No se pudo exportar el PNG.')
    }
  }

  function imprimirAtril() {
    if (esTriptico) {
      imprimirConClase('imprime-triptico-carta')
      return
    }
    const fmt = resolverFormatoPapel(plantilla.formato_papel)
    imprimirConClase(fmt.clasePrint)
  }
  const metaBloque = bloqueActivo
    ? (BLOQUES_TRIPTICO[bloqueActivo] || BLOQUES_EDITABLES[bloqueActivo])
    : null
  const qrListo = esTriptico ? !!(qrCarta || qrResenas) : !!mesaQr

  const vistasAtril = [
    ['ambas', 'Frente y reverso'],
    ['frente', 'Solo frente'],
    ['reverso', 'Solo reverso'],
  ]
  const vistasTriptico = [
    ['exterior', 'Cara exterior (Portada)'],
    ['interior', 'Cara interior (Menú)'],
    ['ambas', 'Ambas caras'],
  ]

  const mostrarEstudio = siempreAbierto || abierto

  return (
    <div className="atril-editor atril-estudio no-imprimir" data-testid="editor-atril-qr">
      <div className="atril-editor-cab">
        {siempreAbierto ? (
          <h2 className="atril-editor-titulo">Estudio de impresión</h2>
        ) : (
          <button type="button" className="atril-editor-toggle" aria-expanded={abierto}
            onClick={() => setAbierto((v) => !v)} data-testid="toggle-editor-atril">
            {abierto ? '▾' : '▸'} Estudio de impresión
          </button>
        )}
        {cargado ? <span className="chico">Diseño vivo · se aplica al local al guardar</span> : null}
        {toastGuardado ? <span className="atril-toast-ok" data-testid="toast-guardado">Guardado</span> : null}
      </div>

      {mostrarEstudio && (
        <div className="atril-estudio-shell" data-testid="atril-editor-canvas">
          <div className="atril-action-bar" role="toolbar" aria-label="Acciones del estudio">
            <div className="atril-action-izq">
              <div className="atril-pills atril-modo-estudio" role="group" aria-label="Modo de impresión">
                {[
                  ['atril', 'Atril de mesa (A4)'],
                  ['triptico', 'Tríptico de eventos (Carta)'],
                ].map(([id, nom]) => (
                  <button
                    key={id}
                    type="button"
                    className={plantilla.estudio_modo === id ? 'activo' : ''}
                    onClick={() => cambiarModoEstudio(id)}
                    data-testid={`modo-${id}`}
                  >{nom}</button>
                ))}
              </div>
              <div className="atril-pills" role="group" aria-label="Vista">
                {(esTriptico ? vistasTriptico : vistasAtril).map(([id, nom]) => (
                  <button
                    key={id}
                    type="button"
                    className={modoVista === id ? 'activo' : ''}
                    disabled={!esTriptico && id === 'reverso' && !plantilla.incluir_reverso}
                    onClick={() => setModoVista(id)}
                    data-testid={`vista-${id}`}
                  >{nom}</button>
                ))}
              </div>
              {!esTriptico ? (
                <>
                  <div className="atril-pills" role="group" aria-label="Formato de papel" data-testid="formato-papel">
                    {Object.values(FORMATOS_PAPEL_ATRIL).map((f) => (
                      <button
                        key={f.id}
                        type="button"
                        className={plantilla.formato_papel === f.id ? 'activo' : ''}
                        onClick={() => cambiarFormatoPapel(f.id)}
                        data-testid={`papel-${f.id}`}
                        title={f.label}
                      >{f.id === 'a4_doble' ? 'A4' : f.id === 'carta_doble' ? 'Carta' : 'A6'}</button>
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
                </>
              ) : (
                <span className="triptico-print-badge no-imprimir" data-testid="triptico-print-guide">
                  Hoja Carta horizontal · 2 caras · Voltear por borde corto
                </span>
              )}
            </div>
            <div className="atril-action-der">
              <button type="button" disabled={ocupado} onClick={restaurar} data-testid="restaurar-plantilla">Restaurar</button>
              <button type="button" className="secundario" disabled={ocupado || !sucursalId} onClick={guardar} data-testid="guardar-plantilla">
                {guardando ? 'Guardando…' : 'Guardar'}
              </button>
              <button type="button" disabled={!qrListo} onClick={descargarPng} data-testid="descargar-png">Descargar PNG</button>
              <button
                type="button"
                className="primario atril-btn-imprimir"
                disabled={!qrListo}
                onClick={imprimirAtril}
                data-testid="imprimir-atril"
              >
                {esTriptico
                  ? 'Imprimir (2 hojas Carta)'
                  : `Imprimir (${resolverFormatoPapel(plantilla.formato_papel).id === 'a6_frente' ? 'A6' : resolverFormatoPapel(plantilla.formato_papel).id === 'carta_doble' ? 'Carta' : 'A4'})`}
              </button>
            </div>
          </div>

          <div className="atril-estudio-cuerpo">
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
                          onClick={() => {
                            if (esTriptico) {
                              setPlantilla((prev) => fusionarPlantilla({
                                ...prev,
                                triptico: { ...prev.triptico, solapa_promo: idea.replace(/^[^\wÁÉÍÓÚáéíóúñÑ]+/, '') },
                              }))
                            } else {
                              patch({ frente_mensaje_especial: idea })
                            }
                          }}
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
                    <p className="atril-hint-pill">
                      {esTriptico
                        ? 'Haz clic en cualquier texto del tríptico para editarlo. Menú y combos se agregan o quitan en el canvas.'
                        : 'Haz clic directo en cualquier texto del atril para editarlo.'}
                    </p>
                    {metaBloque && !String(bloqueActivo || '').startsWith('menu_item_') && !String(bloqueActivo || '').startsWith('combo_') ? (
                      <div className="atril-inspector" data-testid="inspector-texto">
                        <p className="atril-seccion-lbl">Editando: {metaBloque.etiqueta}</p>
                        <textarea
                          rows={3}
                          value={valorBloque(plantilla, bloqueActivo)}
                          maxLength={metaBloque.max}
                          onChange={(e) => setPlantilla((prev) => fusionarPlantilla(patchBloque(prev, bloqueActivo, e.target.value)))}
                          data-testid="inspector-input"
                        />
                      </div>
                    ) : (
                      <p className="chico">Selecciona un texto en el canvas.</p>
                    )}
                    {esTriptico ? (
                      <div className="atril-toggles">
                        <p className="atril-seccion-lbl">Menú ({(plantilla.triptico?.menu_items || []).length}/8)</p>
                        <button type="button" onClick={() => onPatchMenu('add')} data-testid="rail-menu-add">+ Ítem menú</button>
                        <p className="atril-seccion-lbl">Combos ({(plantilla.triptico?.combos || []).length}/5)</p>
                        <button type="button" onClick={() => onPatchCombo('add')} data-testid="rail-combo-add">+ Combo</button>
                      </div>
                    ) : (
                      <>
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
                      </>
                    )}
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
                      {[['frente', 'Frente / Portada'], ['reverso', 'Reverso']].map(([id, nom]) => (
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
                    {!esTriptico ? (
                      <>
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
                      </>
                    ) : (
                      <p className="chico">
                        El panel ¿Qué pido? usa el QR de la carta (`/carta.html`).
                        La contraportada usa el QR de Google Maps de arriba.
                      </p>
                    )}
                  </div>
                )}
              </div>
            </aside>

            <div className={`atril-canvas-stage${esTriptico ? ' atril-canvas-triptico' : ''}`} data-testid="atril-canvas-stage">
              {esTriptico ? (
                <CartelTriptico
                  preview
                  portal={false}
                  plantilla={plantilla}
                  modoVista={modoVista}
                  qrCartaSvg={qrCarta || mesaQr}
                  qrResenasSvg={qrResenas}
                  editable={bloqueActivo ? { bloqueId: bloqueActivo } : {}}
                  onEditarBloque={onEditarBloque}
                  onPatchMenu={onPatchMenu}
                  onPatchCombo={onPatchCombo}
                  hojaRef={hojaRef}
                />
              ) : (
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
              )}
            </div>
          </div>
        </div>
      )}

      {esTriptico ? (
        <CartelTriptico
          plantilla={plantilla}
          modoVista="ambas"
          qrCartaSvg={qrCarta || mesaQr}
          qrResenasSvg={qrResenas}
        />
      ) : (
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
      )}
    </div>
  )
}
