'use client'

import { useEffect, useRef, useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { mensajeError } from '../../lib/mensajes.js'

const TIPOS = [
  { id: 'stock', etiqueta: 'Stock inicial' },
  { id: 'proveedores', etiqueta: 'Proveedores y precios' },
  { id: 'recetas', etiqueta: 'Recetas (BOM)' },
]

const MAX_VISTA = 10

/** Modal compacto de carga masiva CSV (sin menú nuevo ni scroll infinito). */
export function ImportarCsv({ abierto, onCerrar, sucursal, onImportado }) {
  const [tipo, setTipo] = useState('stock')
  const [texto, setTexto] = useState('')
  const [previa, setPrevia] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [aviso, setAviso] = useState('')
  const archivoRef = useRef(null)

  useEffect(() => {
    if (!abierto) return
    setTexto('')
    setPrevia(null)
    setAviso('')
    setOcupado(false)
    if (archivoRef.current) archivoRef.current.value = ''
  }, [abierto, tipo])

  if (!abierto) return null

  async function leerArchivo(file) {
    if (!file) return
    const raw = await file.text()
    setTexto(raw)
    await correrDryRun(raw)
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

  const erroresPorFila = new Map((previa?.errores || []).map((e) => [e.fila, e.motivo]))
  const filasVista = (previa?.resumen_cambios || []).slice(0, MAX_VISTA)
  const filasError = (previa?.errores || []).slice(0, MAX_VISTA)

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
          <h3 id="titulo-carga-masiva">Carga masiva CSV</h3>
          <button type="button" onClick={onCerrar} aria-label="Cerrar">Cerrar</button>
        </div>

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

        <ol className="carga-masiva-pasos">
          <li>
            <a
              className="boton"
              href={urlApi(`/bodega/plantilla-csv/${tipo}?sucursal_id=${encodeURIComponent(sucursal || '')}`)}
              data-testid="descargar-plantilla-csv"
            >
              Descargar plantilla pre-rellenada (.csv)
            </a>
          </li>
          <li>
            <label className="chico">Sube el .csv o pégalo desde Excel</label>
            <input
              ref={archivoRef}
              type="file"
              accept=".csv,text/csv"
              data-testid="archivo-csv"
              onChange={(e) => leerArchivo(e.target.files && e.target.files[0])}
            />
            <textarea
              rows={4}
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

        {aviso && <div className={`aviso ${/lista|aplicados/i.test(aviso) ? 'ok' : 'error'}`} role="status">{aviso}</div>}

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
      </div>
    </div>
  )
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
