'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { DEFAULTS_PLANTILLA, TEMAS, fusionarPlantilla } from '../../lib/plantilla_atril.js'
import { resolverQrResenasSvg, resolverQrSvg } from '../../lib/qr_mesa.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'
import { CartelMesaQr } from './cartel_mesa_qr.js'

const PREVIEW_MESA = { nombre: 'Mesa 1', pin: '4829', token: 'preview-atril' }

/**
 * Estudio compacto 2 columnas (controles + canvas WYSIWYG) para personalizar el atril QR.
 * Pensado para caber en 1440×900 sin scroll infinito.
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
  const [tab, setTab] = useState('frente')
  const [modoVista, setModoVista] = useState('ambas')
  const [plantilla, setPlantilla] = useState(() => fusionarPlantilla(DEFAULTS_PLANTILLA))
  const [qrResenas, setQrResenas] = useState('')
  const [qrPreviewMesa, setQrPreviewMesa] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [cargado, setCargado] = useState(false)

  const avisar = useCallback((tipo, texto) => {
    if (onAviso) onAviso({ tipo, texto })
  }, [onAviso])

  const patch = useCallback((parcial) => {
    setPlantilla((prev) => fusionarPlantilla({ ...prev, ...parcial }))
  }, [])

  const patchPaso = useCallback((cara, indice, valor) => {
    setPlantilla((prev) => {
      const clave = cara === 'frente' ? 'frente_pasos' : 'reverso_pasos'
      const pasos = [...(prev[clave] || [])]
      pasos[indice] = valor
      return fusionarPlantilla({ ...prev, [clave]: pasos })
    })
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
    try {
      const r = await api('/carta/plantilla-atril', {
        metodo: 'PUT',
        cuerpo: { sucursal_id: sucursalId, config: plantilla },
      })
      if (r.estado === 200) {
        setPlantilla(fusionarPlantilla(r.datos.config))
        avisar('ok', 'Plantilla del atril guardada. Se usará en todas las mesas de este local.')
      } else {
        avisar('error', r.datos?.detail || 'No se pudo guardar la plantilla.')
      }
    } catch {
      avisar('error', 'Sin conexión. No se guardó la plantilla.')
    } finally {
      setOcupado(false)
    }
  }

  function restaurar() {
    setPlantilla(fusionarPlantilla(DEFAULTS_PLANTILLA))
    avisar('ok', 'Se restauró el diseño original en pantalla. Pulsa Guardar plantilla para persistirlo.')
  }

  const mesaNombre = qrEmitido?.nombre || PREVIEW_MESA.nombre
  const mesaPin = qrEmitido?.pin || PREVIEW_MESA.pin
  const mesaQr = qrEmitido?.qr_svg || qrPreviewMesa
  const mesaToken = qrEmitido?.token || PREVIEW_MESA.token

  return (
    <div className="atril-editor no-imprimir" data-testid="editor-atril-qr">
      <div className="atril-editor-cab">
        <button type="button" className="atril-editor-toggle" aria-expanded={abierto}
          onClick={() => setAbierto((v) => !v)} data-testid="toggle-editor-atril">
          {abierto ? '▾' : '▸'} Personalizar atril QR
        </button>
        {cargado ? <span className="chico">Diseño vivo · se aplica a todas las mesas al guardar</span> : null}
      </div>
      {abierto && (
        <div className="atril-editor-grid" data-testid="atril-editor-canvas">
          <div className="atril-editor-controles">
            <div className="atril-editor-tabs" role="tablist">
              {[['frente', 'Frente'], ['reverso', 'Reverso'], ['estilo', 'Estilo']].map(([id, nom]) => (
                <button key={id} type="button" role="tab" aria-selected={tab === id}
                  className={tab === id ? 'primario' : ''} onClick={() => setTab(id)}>{nom}</button>
              ))}
            </div>

            {tab === 'frente' && (
              <div className="atril-editor-campos" data-testid="tab-frente">
                <label>Título<input value={plantilla.frente_titulo} onChange={(e) => patch({ frente_titulo: e.target.value })} maxLength={80} /></label>
                <label>Subtítulo<textarea rows={2} value={plantilla.frente_subtitulo} onChange={(e) => patch({ frente_subtitulo: e.target.value })} maxLength={240} /></label>
                <label>Mensaje especial / promo (opcional)
                  <input value={plantilla.frente_mensaje_especial} onChange={(e) => patch({ frente_mensaje_especial: e.target.value })}
                    placeholder="¡Pregunta por nuestro café turco del día!" maxLength={160} data-testid="promo-frente" />
                </label>
                {[0, 1, 2].map((i) => (
                  <label key={i}>Paso {i + 1}
                    <input value={plantilla.frente_pasos[i] || ''} onChange={(e) => patchPaso('frente', i, e.target.value)} maxLength={120} />
                  </label>
                ))}
                <label className="atril-check">
                  <input type="checkbox" checked={!!plantilla.frente_mostrar_arabe} onChange={(e) => patch({ frente_mostrar_arabe: e.target.checked })} />
                  Mostrar saludo árabe
                </label>
                <label>Saludo árabe<input dir="rtl" lang="ar" value={plantilla.frente_arabe} onChange={(e) => patch({ frente_arabe: e.target.value })} maxLength={80} /></label>
                <label>Bienvenida<input value={plantilla.frente_bienvenida} onChange={(e) => patch({ frente_bienvenida: e.target.value })} maxLength={80} /></label>
                <label>Texto pie URL<input value={plantilla.frente_pie_url} onChange={(e) => patch({ frente_pie_url: e.target.value })} maxLength={160} /></label>
              </div>
            )}

            {tab === 'reverso' && (
              <div className="atril-editor-campos" data-testid="tab-reverso">
                <label className="atril-check">
                  <input type="checkbox" checked={!!plantilla.incluir_reverso} onChange={(e) => patch({ incluir_reverso: e.target.checked })} data-testid="toggle-reverso" />
                  Incluir reverso en impresión
                </label>
                <label>Título<input value={plantilla.reverso_titulo} onChange={(e) => patch({ reverso_titulo: e.target.value })} maxLength={80} /></label>
                <label>Subtítulo<textarea rows={2} value={plantilla.reverso_subtitulo} onChange={(e) => patch({ reverso_subtitulo: e.target.value })} maxLength={240} /></label>
                <label>URL de evaluación / reseñas
                  <input value={plantilla.reverso_url} onChange={(e) => patch({ reverso_url: e.target.value })} maxLength={500} data-testid="url-resenas" />
                </label>
                <label>Etiqueta<input value={plantilla.reverso_etiqueta} onChange={(e) => patch({ reverso_etiqueta: e.target.value })} maxLength={40} /></label>
                {[0, 1, 2].map((i) => (
                  <label key={i}>Paso {i + 1}
                    <input value={plantilla.reverso_pasos[i] || ''} onChange={(e) => patchPaso('reverso', i, e.target.value)} maxLength={120} />
                  </label>
                ))}
                <label>Mensaje especial al pie
                  <input value={plantilla.reverso_mensaje_especial} onChange={(e) => patch({ reverso_mensaje_especial: e.target.value })} maxLength={160} />
                </label>
              </div>
            )}

            {tab === 'estilo' && (
              <div className="atril-editor-campos" data-testid="tab-estilo">
                <p className="chico" style={{ margin: 0 }}>Temas Fadwa</p>
                <div className="atril-temas">
                  {Object.values(TEMAS).map((t) => (
                    <button key={t.id} type="button" className={plantilla.tema === t.id ? 'primario' : ''}
                      onClick={() => patch({ tema: t.id })} data-testid={`tema-${t.id}`}>{t.nombre}</button>
                  ))}
                </div>
                <label className="atril-check">
                  <input type="checkbox" checked={!!plantilla.mostrar_rut} onChange={(e) => patch({ mostrar_rut: e.target.checked })} />
                  Mostrar RUT
                </label>
                <label className="atril-check">
                  <input type="checkbox" checked={!!plantilla.mostrar_sucursal} onChange={(e) => patch({ mostrar_sucursal: e.target.checked })} />
                  Mostrar sucursal
                </label>
                <div className="atril-editor-acciones">
                  <button type="button" className="primario" disabled={ocupado || !sucursalId} onClick={guardar} data-testid="guardar-plantilla">Guardar plantilla</button>
                  <button type="button" disabled={ocupado} onClick={restaurar} data-testid="restaurar-plantilla">Restaurar original</button>
                  <button type="button" disabled={!mesaQr} onClick={() => imprimirConClase('imprime-qr-mesa')} data-testid="imprimir-atril">Imprimir atril</button>
                </div>
              </div>
            )}
          </div>

          <div className="atril-editor-canvas-col">
            <div className="atril-vista-switch" role="group" aria-label="Vista previa">
              {[
                ['ambas', 'Frente y reverso (atril)'],
                ['frente', 'Solo frente'],
                ['reverso', 'Solo reverso'],
              ].map(([id, nom]) => (
                <button key={id} type="button" className={modoVista === id ? 'primario' : ''}
                  disabled={id === 'reverso' && !plantilla.incluir_reverso}
                  onClick={() => setModoVista(id)} data-testid={`vista-${id}`}>{nom}</button>
              ))}
            </div>
            <div className="atril-canvas-scroll">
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
              />
            </div>
          </div>
        </div>
      )}

      {/* Portal de impresión: siempre montado con la plantilla activa */}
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
