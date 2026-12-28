'use client'

import { useEffect, useRef, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { mensajeError } from '../../lib/mensajes.js'

const TIPOS = [
  { id: 'stock', etiqueta: 'Stock inicial' },
  { id: 'proveedores', etiqueta: 'Proveedores y precios' },
  { id: 'recetas', etiqueta: 'Recetas (BOM)' },
]

const MODOS = [
  { id: 'excel', etiqueta: 'Excel / CSV (Fadwa)' },
  { id: 'manual', etiqueta: 'Carga manual rápida' },
  { id: 'ocr', etiqueta: 'Factura / Guía (IA)' },
]

const MAX_VISTA = 10
const UNIDADES = ['u', 'g', 'ml', 'kg', 'l', 'porcion', 'caja']

const FILAS_VACIAS = {
  stock: () => ({ nombre: '', unidad: 'u', stock_actual: '', stock_minimo: '' }),
  proveedores: () => ({
    proveedor: '', rut: '', telefono: '', rubro: '', insumo_nombre: '', precio_unitario: '', unidad_compra: 'u',
  }),
  recetas: () => ({ producto_nombre: '', insumo_nombre: '', cantidad: '', unidad: 'u' }),
}

function filasIniciales(tipo) {
  return [1, 2, 3].map(() => FILAS_VACIAS[tipo]())
}

/** Modal 3-en-1: Excel/CSV Fadwa, grilla manual e IA de documentos. */
export function ImportarCsv({ abierto, onCerrar, sucursal, onImportado, existencias }) {
  const [modo, setModo] = useState('excel')
  const [tipo, setTipo] = useState('stock')
  const [texto, setTexto] = useState('')
  const [previa, setPrevia] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [aviso, setAviso] = useState('')
  const [filasManual, setFilasManual] = useState(() => filasIniciales('stock'))
  const [catalogo, setCatalogo] = useState({ insumos: [], productos: [] })
  const [ocrDoc, setOcrDoc] = useState(null)
  const archivoRef = useRef(null)
  const ocrRef = useRef(null)

  useEffect(() => {
    if (!abierto) return
    setTexto('')
    setPrevia(null)
    setAviso('')
    setOcupado(false)
    setOcrDoc(null)
    setFilasManual(filasIniciales(tipo))
    if (archivoRef.current) archivoRef.current.value = ''
    if (ocrRef.current) ocrRef.current.value = ''
  }, [abierto, tipo, modo])

  useEffect(() => {
    if (!abierto || !sucursal) return
    let vivo = true
    ;(async () => {
      try {
        const r = await api(`/bodega/catalogo-carga?sucursal_id=${encodeURIComponent(sucursal)}`)
        if (vivo && r.estado === 200) setCatalogo(r.datos)
      } catch {
        /* sin catálogo: la grilla igual funciona a mano */
      }
    })()
    return () => { vivo = false }
  }, [abierto, sucursal])

  if (!abierto) return null

  const insumosLista = (catalogo.insumos && catalogo.insumos.length)
    ? catalogo.insumos
    : (existencias || []).map((e) => ({ id: e.insumo_id, nombre: e.nombre, unidad: e.unidad }))

  async function leerArchivo(file) {
    if (!file) return
    const nombre = file.name || ''
    if (/\.xlsx$/i.test(nombre) || file.type.includes('sheet')) {
      await correrMultipart(file, true)
      return
    }
    const raw = await file.text()
    setTexto(raw)
    await correrDryRun(raw)
  }

  async function correrMultipart(file, dry) {
    if (!sucursal || !file) return
    setOcupado(true)
    setAviso('')
    try {
      const fd = new FormData()
      fd.append('archivo', file)
      fd.append('sucursal_id', sucursal)
      fd.append('dry_run', dry ? 'true' : 'false')
      const r = await api(`/bodega/importar-csv/${tipo}`, { metodo: 'POST', cuerpo: fd, multipart: true })
      if (r.estado === 200) {
        setPrevia(r.datos)
        if (!dry && r.datos.aplicados > 0) {
          setAviso(`Importación lista: ${r.datos.aplicados} cambio(s) aplicados.`)
          if (onImportado) onImportado(r.datos)
        }
      } else {
        setPrevia(null)
        setAviso(mensajeError(r.estado, r.datos))
      }
    } catch {
      setAviso('Sin conexión: no se pudo validar el archivo.')
    } finally {
      setOcupado(false)
    }
  }

  async function correrDryRun(csvTexto) {
    const cuerpo = csvTexto ?? texto
    if (!cuerpo.trim() || !sucursal) return
    setOcupado(true)
    setAviso('')
    try {
      const r = await api(`/bodega/importar-csv/${tipo}`, {
        metodo: 'POST',
        cuerpo: { csv_texto: cuerpo, dry_run: true, sucursal_id: sucursal },
      })
      if (r.estado === 200) setPrevia(r.datos)
      else {
        setPrevia(null)
        setAviso(mensajeError(r.estado, r.datos))
      }
    } catch {
      setAviso('Sin conexión: no se pudo validar el archivo.')
    } finally {
      setOcupado(false)
    }
  }

  async function confirmar() {
    if (!previa || previa.validas < 1 || !sucursal) return
    setOcupado(true)
    setAviso('')
    try {
      const r = await api(`/bodega/importar-csv/${tipo}`, {
        metodo: 'POST',
        cuerpo: { csv_texto: texto, dry_run: false, sucursal_id: sucursal },
      })
      if (r.estado === 200 && r.datos.aplicados > 0) {
        setPrevia(r.datos)
        setAviso(`Importación lista: ${r.datos.aplicados} cambio(s) aplicados.`)
        if (onImportado) onImportado(r.datos)
      } else if (r.estado === 200) {
        setPrevia(r.datos)
        setAviso('No quedó nada por aplicar.')
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } catch {
      setAviso('Sin conexión: no se registró la importación.')
    } finally {
      setOcupado(false)
    }
  }

  function filasACsv() {
    const cab = {
      stock: ['insumo_id', 'nombre', 'unidad', 'stock_actual', 'stock_minimo'],
      proveedores: ['proveedor', 'rut', 'telefono', 'rubro', 'insumo_nombre', 'precio_unitario', 'unidad_compra'],
      recetas: ['producto_nombre', 'insumo_nombre', 'cantidad', 'unidad'],
    }[tipo]
    const lineas = [cab.join(';')]
    for (const f of filasManual) {
      const vals = cab.map((k) => {
        if (k === 'insumo_id') {
          const hit = insumosLista.find((i) => i.nombre === f.nombre)
          return hit ? hit.id : ''
        }
        return (f[k] ?? '').toString().replaceAll(';', ',')
      })
      if (vals.every((v) => !String(v).trim())) continue
      lineas.push(vals.join(';'))
    }
    return lineas.join('\n')
  }

  async function validarManual() {
    const csv = filasACsv()
    setTexto(csv)
    await correrDryRun(csv)
  }

  async function guardarManual() {
    const csv = filasACsv()
    setTexto(csv)
    setOcupado(true)
    setAviso('')
    try {
      const r = await api(`/bodega/importar-csv/${tipo}`, {
        metodo: 'POST',
        cuerpo: { csv_texto: csv, dry_run: false, sucursal_id: sucursal },
      })
      if (r.estado === 200 && r.datos.aplicados > 0) {
        setPrevia(r.datos)
        setAviso(`Guardado: ${r.datos.aplicados} cambio(s) aplicados.`)
        if (onImportado) onImportado(r.datos)
      } else if (r.estado === 200) {
        setPrevia(r.datos)
        setAviso(r.datos.validas < 1 ? 'Revisa las filas: no hay datos válidos.' : 'No quedó nada por aplicar.')
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } catch {
      setAviso('Sin conexión: no se guardó la carga manual.')
    } finally {
      setOcupado(false)
    }
  }

  async function reconocerArchivo(file) {
    if (!file || !sucursal) return
    setOcupado(true)
    setAviso('')
    setOcrDoc(null)
    try {
      const fd = new FormData()
      fd.append('archivo', file)
      fd.append('sucursal_id', sucursal)
      const r = await api('/bodega/reconocer-documento', { metodo: 'POST', cuerpo: fd, multipart: true })
      if (r.estado === 200) {
        const items = (r.datos.items || []).map((it) => ({
          ...it,
          insumo_id: it.insumo_sugerido_id || '',
          insumo_nombre: it.insumo_sugerido_nombre || '',
          incluir: true,
          crear_si_no_existe: false,
        }))
        setOcrDoc({
          tipo_documento: r.datos.tipo_documento || 'otro',
          proveedor: { ...(r.datos.proveedor || {}) },
          documento: { ...(r.datos.documento || {}) },
          items,
          escaneos_restantes_hoy: r.datos.escaneos_restantes_hoy,
        })
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } catch {
      setAviso('Sin conexión: no se pudo leer el documento.')
    } finally {
      setOcupado(false)
    }
  }

  async function confirmarOcr() {
    if (!ocrDoc || !sucursal) return
    setOcupado(true)
    setAviso('')
    try {
      const r = await api('/bodega/confirmar-documento', {
        metodo: 'POST',
        cuerpo: {
          sucursal_id: sucursal,
          tipo_documento: ocrDoc.tipo_documento,
          proveedor: ocrDoc.proveedor,
          documento: ocrDoc.documento,
          items: ocrDoc.items.filter((i) => i.incluir).map((i) => ({
            insumo_id: i.insumo_id || null,
            insumo_nombre: i.insumo_nombre || i.descripcion_doc,
            cantidad: i.cantidad,
            unidad: i.unidad,
            precio_unitario: i.precio_unitario,
            crear_si_no_existe: !!i.crear_si_no_existe,
            incluir: true,
            descripcion_doc: i.descripcion_doc,
          })),
        },
      })
      if (r.estado === 200 && r.datos.ok) {
        setAviso(`Ingreso listo: ${r.datos.lineas} línea(s) a bodega.`)
        if (onImportado) onImportado(r.datos)
      } else {
        setAviso(mensajeError(r.estado, r.datos))
      }
    } catch {
      setAviso('Sin conexión: no se confirmó el documento.')
    } finally {
      setOcupado(false)
    }
  }

  const erroresPorFila = new Map((previa?.errores || []).map((e) => [e.fila, e.motivo]))
  const filasVista = (previa?.resumen_cambios || []).slice(0, MAX_VISTA)
  const filasError = (previa?.errores || []).slice(0, MAX_VISTA)

  function actualizarManual(i, patch) {
    setFilasManual((prev) => {
      const next = [...prev]
      next[i] = { ...next[i], ...patch }
      return next
    })
  }

  return (
    <div className="pos-modal-fondo" role="presentation" onClick={onCerrar} data-testid="modal-carga-masiva-fondo">
      <div
        className="pos-modal carga-masiva-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="titulo-carga-masiva"
        data-testid="modal-carga-masiva"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="pos-modal-cabecera">
          <h3 id="titulo-carga-masiva">Carga de datos · Bodega</h3>
          <button type="button" onClick={onCerrar} aria-label="Cerrar">Cerrar</button>
        </div>

        <div className="pestanas pestanas-sub" role="tablist" aria-label="Modo de carga" data-testid="modos-carga-bodega">
          {MODOS.map((m) => (
            <button
              key={m.id}
              type="button"
              role="tab"
              aria-selected={modo === m.id}
              className={modo === m.id ? 'primario' : ''}
              data-testid={`modo-carga-${m.id}`}
              onClick={() => setModo(m.id)}
            >
              {m.etiqueta}
            </button>
          ))}
        </div>

        {modo !== 'ocr' && (
          <div className="pestanas pestanas-sub" role="tablist" aria-label="Tipo de carga">
            {TIPOS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tipo === t.id}
                className={tipo === t.id ? 'primario' : ''}
                data-testid={`tab-csv-${t.id}`}
                onClick={() => setTipo(t.id)}
              >
                {t.etiqueta}
              </button>
            ))}
          </div>
        )}

        {modo === 'excel' && (
          <ol className="carga-masiva-pasos">
            <li className="carga-descargas">
              <a
                className="boton primario"
                href={urlApi(`/bodega/plantilla-xlsx/${tipo}?sucursal_id=${encodeURIComponent(sucursal || '')}`)}
                data-testid="descargar-plantilla-xlsx"
              >
                Descargar Excel con sello Fadwa (.xlsx)
              </a>
              <a
                className="boton"
                href={urlApi(`/bodega/plantilla-csv/${tipo}?sucursal_id=${encodeURIComponent(sucursal || '')}`)}
                data-testid="descargar-plantilla-csv"
              >
                Descargar CSV
              </a>
            </li>
            <li>
              <label className="chico">Sube el .xlsx o .csv (o pégalo desde Excel)</label>
              <input
                ref={archivoRef}
                type="file"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                data-testid="archivo-csv"
                onChange={(e) => leerArchivo(e.target.files && e.target.files[0])}
              />
              <textarea
                rows={3}
                value={texto}
                placeholder="Pega aquí el CSV…"
                data-testid="texto-csv"
                onChange={(e) => setTexto(e.target.value)}
                onBlur={() => { if (texto.trim()) correrDryRun() }}
              />
              <button type="button" disabled={ocupado || !texto.trim()} onClick={() => correrDryRun()} data-testid="validar-csv">
                Validar
              </button>
            </li>
            <li>
              {previa && (
                <p className="chico" data-testid="resumen-dry-run">
                  {previa.validas} filas válidas · {(previa.errores || []).length} errores
                  {previa.dry_run === false ? ` · ${previa.aplicados} aplicados` : ''}
                </p>
              )}
              {filasVista.length > 0 && (
                <div className="tabla-scroll-corta">
                  <table className="tabla-densa" data-testid="preview-csv">
                    <thead>
                      <tr>
                        <th>Fila</th>
                        <th>Detalle</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filasVista.map((f) => (
                        <tr key={`ok-${f.fila}`} className={erroresPorFila.has(f.fila) ? 'fila-error' : ''}>
                          <td>{f.fila}</td>
                          <td className="chico">{resumenFila(tipo, f)}</td>
                        </tr>
                      ))}
                      {filasError.map((e) => (
                        <tr key={`err-${e.fila}`} className="fila-error">
                          <td>{e.fila}</td>
                          <td className="chico">{e.motivo}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </li>
          </ol>
        )}

        {modo === 'manual' && (
          <div className="carga-manual" data-testid="carga-manual-rapida">
            <p className="chico">Escribe directo en la grilla. Los nombres salen del catálogo del local.</p>
            <div className="tabla-scroll-corta">
              <table className="tabla-densa carga-grilla">
                <thead>
                  <tr>
                    {tipo === 'stock' && (
                      <>
                        <th>Insumo</th><th>Unidad</th><th>Stock</th><th>Mínimo</th><th />
                      </>
                    )}
                    {tipo === 'proveedores' && (
                      <>
                        <th>Proveedor</th><th>RUT</th><th>Insumo</th><th>Precio</th><th>Unidad</th><th />
                      </>
                    )}
                    {tipo === 'recetas' && (
                      <>
                        <th>Producto</th><th>Insumo</th><th>Cantidad</th><th>Unidad</th><th />
                      </>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {filasManual.map((f, i) => (
                    <tr key={`m-${i}`}>
                      {tipo === 'stock' && (
                        <>
                          <td>
                            <input list="dl-insumos" value={f.nombre} data-testid={`manual-stock-nombre-${i}`}
                              onChange={(e) => actualizarManual(i, { nombre: e.target.value, unidad: unidadDeNombre(e.target.value, insumosLista) || f.unidad })} />
                          </td>
                          <td>
                            <input list="dl-unidades" value={f.unidad} onChange={(e) => actualizarManual(i, { unidad: e.target.value })} />
                          </td>
                          <td>
                            <input inputMode="decimal" value={f.stock_actual} onChange={(e) => actualizarManual(i, { stock_actual: e.target.value })} />
                          </td>
                          <td>
                            <input inputMode="decimal" value={f.stock_minimo} onChange={(e) => actualizarManual(i, { stock_minimo: e.target.value })} />
                          </td>
                        </>
                      )}
                      {tipo === 'proveedores' && (
                        <>
                          <td><input value={f.proveedor} onChange={(e) => actualizarManual(i, { proveedor: e.target.value })} /></td>
                          <td><input value={f.rut} onChange={(e) => actualizarManual(i, { rut: e.target.value })} /></td>
                          <td>
                            <input list="dl-insumos" value={f.insumo_nombre}
                              onChange={(e) => actualizarManual(i, { insumo_nombre: e.target.value })} />
                          </td>
                          <td>
                            <input inputMode="decimal" value={f.precio_unitario}
                              onChange={(e) => actualizarManual(i, { precio_unitario: e.target.value })} />
                          </td>
                          <td>
                            <input list="dl-unidades" value={f.unidad_compra}
                              onChange={(e) => actualizarManual(i, { unidad_compra: e.target.value })} />
                          </td>
                        </>
                      )}
                      {tipo === 'recetas' && (
                        <>
                          <td>
                            <input list="dl-productos" value={f.producto_nombre}
                              onChange={(e) => actualizarManual(i, { producto_nombre: e.target.value })} />
                          </td>
                          <td>
                            <input list="dl-insumos" value={f.insumo_nombre}
                              onChange={(e) => actualizarManual(i, {
                                insumo_nombre: e.target.value,
                                unidad: unidadDeNombre(e.target.value, insumosLista) || f.unidad,
                              })} />
                          </td>
                          <td>
                            <input inputMode="decimal" value={f.cantidad}
                              onChange={(e) => actualizarManual(i, { cantidad: e.target.value })} />
                          </td>
                          <td>
                            <input list="dl-unidades" value={f.unidad}
                              onChange={(e) => actualizarManual(i, { unidad: e.target.value })} />
                          </td>
                        </>
                      )}
                      <td>
                        <button type="button" className="boton-icono" aria-label="Quitar fila"
                          onClick={() => setFilasManual((prev) => prev.filter((_, j) => j !== i))}>×</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <datalist id="dl-insumos">
              {insumosLista.map((i) => <option key={i.id} value={i.nombre} />)}
            </datalist>
            <datalist id="dl-productos">
              {(catalogo.productos || []).map((p) => <option key={p.id} value={p.nombre} />)}
            </datalist>
            <datalist id="dl-unidades">
              {UNIDADES.map((u) => <option key={u} value={u} />)}
            </datalist>
            <div className="fila-acciones">
              <button type="button" data-testid="manual-agregar-fila"
                onClick={() => setFilasManual((prev) => [...prev, FILAS_VACIAS[tipo]()])}>
                + Agregar fila
              </button>
              <button type="button" disabled={ocupado} onClick={validarManual} data-testid="manual-validar">
                Validar y previsualizar
              </button>
              <button type="button" className="primario" disabled={ocupado} onClick={guardarManual} data-testid="manual-guardar">
                Guardar todo
              </button>
            </div>
            {previa && (
              <p className="chico" data-testid="resumen-dry-run">
                {previa.validas} filas válidas · {(previa.errores || []).length} errores
              </p>
            )}
          </div>
        )}

        {modo === 'ocr' && (
          <div className="carga-ocr" data-testid="carga-ocr-documento">
            {!ocrDoc && (
              <label className="carga-ocr-dropzone" data-testid="ocr-dropzone">
                <span>Sube o fotografía una Factura, Guía de despacho, Boleta o PDF</span>
                <input
                  ref={ocrRef}
                  type="file"
                  accept="image/*,application/pdf"
                  capture="environment"
                  data-testid="archivo-ocr"
                  onChange={(e) => reconocerArchivo(e.target.files && e.target.files[0])}
                />
              </label>
            )}
            {ocupado && !ocrDoc && <p className="chico" data-testid="ocr-cargando">Leyendo documento con IA…</p>}
            {ocrDoc && (
              <div className="carga-ocr-revision" data-testid="ocr-revision">
                <div className="carga-ocr-resumen">
                  <label>Tipo
                    <select value={ocrDoc.tipo_documento}
                      onChange={(e) => setOcrDoc((d) => ({ ...d, tipo_documento: e.target.value }))}>
                      <option value="factura">Factura</option>
                      <option value="guia_despacho">Guía de despacho</option>
                      <option value="boleta">Boleta</option>
                      <option value="cotizacion">Cotización</option>
                      <option value="otro">Otro</option>
                    </select>
                  </label>
                  <label>Proveedor
                    <input value={ocrDoc.proveedor.nombre || ''}
                      onChange={(e) => setOcrDoc((d) => ({ ...d, proveedor: { ...d.proveedor, nombre: e.target.value } }))} />
                  </label>
                  <label>RUT
                    <input value={ocrDoc.proveedor.rut || ''}
                      onChange={(e) => setOcrDoc((d) => ({ ...d, proveedor: { ...d.proveedor, rut: e.target.value } }))} />
                  </label>
                  <label>Folio
                    <input value={ocrDoc.documento.folio || ''}
                      onChange={(e) => setOcrDoc((d) => ({ ...d, documento: { ...d.documento, folio: e.target.value } }))} />
                  </label>
                  <label>Fecha
                    <input value={ocrDoc.documento.fecha || ''}
                      onChange={(e) => setOcrDoc((d) => ({ ...d, documento: { ...d.documento, fecha: e.target.value } }))} />
                  </label>
                  <label>Total CLP
                    <input inputMode="decimal" value={ocrDoc.documento.total ?? ''}
                      onChange={(e) => setOcrDoc((d) => ({
                        ...d,
                        documento: { ...d.documento, total: e.target.value },
                      }))} />
                  </label>
                </div>
                <div className="tabla-scroll-corta">
                  <table className="tabla-densa">
                    <thead>
                      <tr>
                        <th>Detectado</th>
                        <th>Insumo en Bodega</th>
                        <th>Conf.</th>
                        <th>Cant.</th>
                        <th>Unidad</th>
                        <th>Precio</th>
                        <th>Incluir</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ocrDoc.items.map((it, i) => (
                        <tr key={`ocr-${i}`}>
                          <td className="chico">{it.descripcion_doc}</td>
                          <td>
                            <input
                              list="dl-insumos-ocr"
                              value={it.insumo_nombre || ''}
                              onChange={(e) => {
                                const hit = insumosLista.find((x) => x.nombre === e.target.value)
                                setOcrDoc((d) => {
                                  const items = [...d.items]
                                  items[i] = {
                                    ...items[i],
                                    insumo_nombre: e.target.value,
                                    insumo_id: hit ? hit.id : '',
                                  }
                                  return { ...d, items }
                                })
                              }}
                            />
                          </td>
                          <td>
                            <span className={`pill-confianza ${confianzaClase(it.confianza)}`}>
                              {Math.round((it.confianza || 0) * 100)}%
                            </span>
                          </td>
                          <td>
                            <input inputMode="decimal" value={it.cantidad}
                              onChange={(e) => setOcrDoc((d) => {
                                const items = [...d.items]
                                items[i] = { ...items[i], cantidad: e.target.value }
                                return { ...d, items }
                              })} />
                          </td>
                          <td>
                            <input list="dl-unidades" value={it.unidad || 'u'}
                              onChange={(e) => setOcrDoc((d) => {
                                const items = [...d.items]
                                items[i] = { ...items[i], unidad: e.target.value }
                                return { ...d, items }
                              })} />
                          </td>
                          <td>
                            <input inputMode="decimal" value={it.precio_unitario}
                              onChange={(e) => setOcrDoc((d) => {
                                const items = [...d.items]
                                items[i] = { ...items[i], precio_unitario: e.target.value }
                                return { ...d, items }
                              })} />
                          </td>
                          <td>
                            <input type="checkbox" checked={!!it.incluir}
                              onChange={(e) => setOcrDoc((d) => {
                                const items = [...d.items]
                                items[i] = { ...items[i], incluir: e.target.checked }
                                return { ...d, items }
                              })} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <datalist id="dl-insumos-ocr">
                  {insumosLista.map((i) => <option key={i.id} value={i.nombre} />)}
                </datalist>
                <div className="fila-acciones">
                  <button type="button" onClick={() => { setOcrDoc(null); if (ocrRef.current) ocrRef.current.value = '' }}>
                    Otro documento
                  </button>
                  <button type="button" className="primario" disabled={ocupado} onClick={confirmarOcr} data-testid="ocr-confirmar">
                    Confirmar e ingresar a Bodega
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {aviso && <div className={`aviso ${/lista|aplicados|Guardado|Ingreso/i.test(aviso) ? 'ok' : 'error'}`} role="status">{aviso}</div>}

        {modo === 'excel' && (
          <div className="fila-acciones">
            <button type="button" onClick={onCerrar}>Cancelar</button>
            <button
              type="button"
              className="primario"
              disabled={ocupado || !previa || previa.validas < 1 || previa.dry_run === false}
              onClick={confirmar}
              data-testid="confirmar-importacion-csv"
            >
              Confirmar importación ({previa ? previa.validas : 0} filas)
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

function unidadDeNombre(nombre, insumos) {
  const hit = (insumos || []).find((i) => i.nombre === nombre)
  return hit ? hit.unidad : ''
}

function confianzaClase(c) {
  const n = Number(c) || 0
  if (n >= 0.85) return 'alta'
  if (n >= 0.55) return 'media'
  return 'baja'
}

function resumenFila(tipo, f) {
  if (tipo === 'stock') {
    return `${f.nombre || f.insumo_id}: stock ${f.stock_actual ?? '—'} (sistema ${f.stock_sistema ?? '—'}) · mín. ${f.stock_minimo ?? '—'}`
  }
  if (tipo === 'proveedores') {
    return `${f.proveedor} → ${f.insumo_nombre} · $${f.precio_unitario}`
  }
  return `${f.producto_nombre}: ${f.insumo_nombre} × ${f.cantidad} ${f.unidad || ''}`
}
