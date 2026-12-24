'use client'

import { useState } from 'react'
import { api, urlApi } from '../../lib/api.js'
import { useAmbito } from '../../lib/ambito.js'
import { pesos } from '../../lib/formato.js'
import { abonoCreditoValido, enteroPositivo, periodoValido } from '../../lib/gestion.js'
import { fechaHoraDocumento, formatearRut, normalizarRazonSocial } from '../../lib/pos_rapido.js'
import { imprimirConClase } from '../../lib/voucher_imprimible.js'

const BASE = '/cafeteria/credito'
const LEYENDA_UI = 'Documento simulado — sin validez tributaria SII'

function periodoActual() {
  return new Date().toISOString().slice(0, 7)
}

function idFactura(f) {
  return f?.factura_id || f?.id || ''
}

function totalFactura(f) {
  return f?.total_clp ?? f?.monto_clp ?? 0
}

function saldoCuenta(cc) {
  return cc?.saldo_clp ?? cc?.saldo_pendiente_clp ?? 0
}

function nombreProducto(l) {
  return l?.producto || l?.nombre || l?.producto_id || '—'
}

// Crédito empresarial y facturación mensual simulada (sin validez tributaria).
export function PanelCredito({ sucursal, puedeOperar, ejecutar }) {
  const { ambito } = useAmbito()
  const sucInfo = (ambito?.sucursales || []).find((s) => s.sucursal_id === sucursal) || {}
  const [clienteId, setClienteId] = useState('')
  const [periodo, setPeriodo] = useState(periodoActual())
  const [plazoDias, setPlazoDias] = useState('30')
  const [guias, setGuias] = useState(null)
  const [cuentaCorriente, setCuentaCorriente] = useState(null)
  const [abono, setAbono] = useState({ factura_id: '', monto_clp: '', medio: 'transferencia', referencia: '' })
  const [motivoAnulacion, setMotivoAnulacion] = useState('')
  const [docVista, setDocVista] = useState(null)

  async function consultar(e) {
    if (e) e.preventDefault()
    if (!sucursal || !clienteId.trim() || !periodoValido(periodo)) return
    const cid = encodeURIComponent(clienteId.trim())
    const [rGuias, rCc] = await Promise.all([
      api(`${BASE}/${sucursal}/clientes/${cid}/guias-elegibles?periodo=${periodo}`).catch(() => null),
      api(`${BASE}/${sucursal}/clientes/${cid}/cuenta-corriente`).catch(() => null),
    ])
    if (rGuias && rGuias.estado === 200) setGuias(rGuias.datos)
    if (rCc && rCc.estado === 200) setCuentaCorriente(rCc.datos)
  }

  async function facturar() {
    if (!sucursal || !clienteId.trim() || !periodoValido(periodo)) return
    const plazo = enteroPositivo(plazoDias, true)
    if (plazo === null || plazo > 120) return
    const ok = await ejecutar(
      `cred-fact:${sucursal}:${clienteId.trim()}:${periodo}:${Date.now()}`,
      `${BASE}/${sucursal}/clientes/${encodeURIComponent(clienteId.trim())}/facturas`,
      { periodo, plazo_dias: plazo, modo: 'simulado' },
      (d) => `Factura simulada ${d.factura_id || ''} emitida (${pesos(d.total_clp ?? d.monto_clp)}). Sin validez tributaria.`,
    )
    if (ok) consultar()
  }

  async function registrarAbono(e) {
    e.preventDefault()
    if (!abonoCreditoValido(abono)) return
    const ok = await ejecutar(
      `cred-abono:${abono.factura_id.trim()}:${abono.referencia.trim()}:${Date.now()}`,
      `${BASE}/facturas/${encodeURIComponent(abono.factura_id.trim())}/abonos`,
      {
        monto_clp: enteroPositivo(abono.monto_clp),
        medio: abono.medio,
        referencia: abono.referencia.trim(),
      },
      () => `Abono registrado en factura ${abono.factura_id.trim()}.`,
    )
    if (ok) {
      setAbono({ factura_id: '', monto_clp: '', medio: 'transferencia', referencia: '' })
      consultar()
    }
  }

  async function anularFactura(facturaId) {
    const motivo = motivoAnulacion.trim() || 'Anulación solicitada desde Gestión'
    const ok = await ejecutar(
      `cred-anular:${facturaId}:${Date.now()}`,
      `${BASE}/facturas/${encodeURIComponent(facturaId)}/anulacion`,
      { motivo },
      () => `Factura ${facturaId} anulada.`,
    )
    if (ok) { setMotivoAnulacion(''); consultar() }
  }

  async function verDocumento(facturaId) {
    const r = await api(`${BASE}/facturas/${encodeURIComponent(facturaId)}/documento`).catch(() => null)
    if (r && r.estado === 200) setDocVista(r.datos)
  }

  async function verGuia(guiaId) {
    const r = await api(`${BASE}/guias/${encodeURIComponent(guiaId)}/documento`).catch(() => null)
    if (r && r.estado === 200) setDocVista(r.datos)
  }

  const facturas = cuentaCorriente?.facturas || []
  const listaGuias = guias?.guias || []
  const emisorRazon = normalizarRazonSocial(docVista?.emisor?.razon_social)
  const emisorRut = formatearRut(docVista?.emisor?.rut)
  const receptorRazon = normalizarRazonSocial(docVista?.receptor?.razon_social)
  const receptorRut = formatearRut(docVista?.receptor?.rut)
  const localLinea = [
    docVista?.sucursal_nombre || sucInfo.nombre,
    docVista?.localidad || sucInfo.localidad,
  ].filter(Boolean).join(' · ')
  const pdfHref = docVista?.tipo === 'factura_mensual' && idFactura(docVista)
    ? urlApi(`${BASE}/facturas/${encodeURIComponent(idFactura(docVista))}/documento.pdf`)
    : (docVista?.tipo === 'guia_de_despacho' && docVista.guia_id
      ? urlApi(`${BASE}/guias/${encodeURIComponent(docVista.guia_id)}/documento.pdf`)
      : null)

  return (
    <div className="bloque">
      <div className="aviso" role="note">
        <strong>Modo simulación:</strong> el crédito empresarial y la facturación mensual
        generan documentos simulados sin validez tributaria hasta conectar el emisor real.
      </div>

      <section className="panel bloque">
        <h2>Crédito empresarial y facturación mensual</h2>
        <form className="fila" onSubmit={consultar}>
          <input placeholder="ID cliente empresa" value={clienteId} onChange={(e) => setClienteId(e.target.value)} />
          <input placeholder="Periodo YYYY-MM" value={periodo} onChange={(e) => setPeriodo(e.target.value)} />
          <input placeholder="Plazo días (0-120)" value={plazoDias} onChange={(e) => setPlazoDias(e.target.value)} />
          <button className="primario" type="submit" disabled={!clienteId.trim() || !periodoValido(periodo)}>Consultar cliente</button>
          {puedeOperar && (
            <button type="button" onClick={facturar} disabled={!clienteId.trim() || !periodoValido(periodo)}>
              Facturar período (simulado)
            </button>
          )}
        </form>

        {guias && (
          <div>
            <h3>Guías elegibles ({listaGuias.length}) · Total {pesos(guias.total_clp ?? 0)}</h3>
            {listaGuias.length === 0 ? <p className="chico">Sin guías elegibles para este período.</p> : (
              <div className="tabla-scroll"><table className="tabla">
                <thead><tr><th>Guía</th><th>Folio</th><th>Monto</th><th /></tr></thead>
                <tbody>
                  {listaGuias.map((g) => (
                    <tr key={g.guia_id || g.id}>
                      <td>{g.guia_id || g.id}</td>
                      <td>{g.folio || '—'}</td>
                      <td>{pesos(g.monto_clp)}</td>
                      <td><button type="button" onClick={() => verGuia(g.guia_id || g.id)}>Ver guía</button></td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            )}
          </div>
        )}

        {cuentaCorriente && (
          <div className="bloque">
            <h3>Cuenta corriente · Saldo pendiente: {pesos(saldoCuenta(cuentaCorriente))}</h3>
            {puedeOperar && facturas.length > 0 && (
              <input placeholder="Motivo para anulación de factura" value={motivoAnulacion} onChange={(e) => setMotivoAnulacion(e.target.value)} />
            )}
            {facturas.length === 0 ? <p className="chico">Sin facturas registradas para este cliente.</p> : (
              <div className="tabla-scroll"><table className="tabla">
                <thead><tr><th>Factura</th><th>Período</th><th>Total / Saldo</th><th>Estado</th><th /></tr></thead>
                <tbody>
                  {facturas.map((f) => {
                    const fid = idFactura(f)
                    return (
                      <tr key={fid}>
                        <td><strong>{fid}</strong></td>
                        <td>{f.periodo}</td>
                        <td>{pesos(totalFactura(f))} · saldo {pesos(f.saldo_clp ?? 0)}</td>
                        <td>{f.estado}</td>
                        <td className="fila">
                          <button onClick={() => verDocumento(fid)}>Ver doc.</button>
                          <a className="boton" href={urlApi(`${BASE}/facturas/${encodeURIComponent(fid)}/documento.pdf`)} download>
                            PDF
                          </a>
                          {puedeOperar && f.estado !== 'anulada' && (
                            <button onClick={() => anularFactura(fid)}>Anular</button>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table></div>
            )}
          </div>
        )}

        {puedeOperar && (
          <form className="fila" onSubmit={registrarAbono}>
            <input placeholder="Factura ID" value={abono.factura_id} onChange={(e) => setAbono({ ...abono, factura_id: e.target.value })} />
            <input placeholder="Monto abono CLP" value={abono.monto_clp} onChange={(e) => setAbono({ ...abono, monto_clp: e.target.value })} />
            <select value={abono.medio} onChange={(e) => setAbono({ ...abono, medio: e.target.value })}>
              <option value="transferencia">Transferencia</option>
              <option value="cheque">Cheque</option>
              <option value="efectivo">Efectivo</option>
              <option value="otro">Otro</option>
            </select>
            <input placeholder="Referencia (mín. 3)" value={abono.referencia} onChange={(e) => setAbono({ ...abono, referencia: e.target.value })} />
            <button className="primario" type="submit" disabled={!abonoCreditoValido(abono)}>Registrar abono</button>
          </form>
        )}

        {docVista && (
          <div className="panel bloque imprimible" role="region" aria-label="Documento simulado" data-testid="doc-credito">
            <div className="fila no-imprimir">
              <h3 style={{ flex: 1 }}>
                {docVista.tipo === 'factura_mensual' ? 'Factura mensual (simulada)' : 'Guía de despacho (simulada)'}
              </h3>
              {pdfHref && <a className="boton" href={pdfHref} download>Descargar PDF</a>}
              <button type="button" onClick={() => imprimirConClase('imprime-doc-a4')}>Imprimir</button>
              <button type="button" onClick={() => setDocVista(null)}>Cerrar documento</button>
            </div>
            <div className="membrete-fadwa-doc solo-imprimir">
              <div className="membrete-cabecera">
                <img src="/insignia-96.png" alt="" width={56} height={56} />
                <div>
                  <strong>Cafetería Fadwa · Café Cultura</strong>
                  <div>{emisorRazon}{emisorRut ? ` · RUT ${emisorRut}` : ''}</div>
                  {localLinea ? <div>Local: {localLinea}</div> : null}
                </div>
              </div>
            </div>
            <p className="aviso chico">{docVista.leyenda || LEYENDA_UI}</p>
            <dl className="chico">
              {docVista.folio != null && <><dt>Folio</dt><dd>{docVista.folio}</dd></>}
              {docVista.periodo != null && <><dt>Período</dt><dd>{docVista.periodo}</dd></>}
              {docVista.estado != null && <><dt>Estado</dt><dd>{docVista.estado}</dd></>}
              {docVista.emitida_en != null && (
                <><dt>Emitida</dt><dd>{/CLT|\//.test(String(docVista.emitida_en)) ? docVista.emitida_en : fechaHoraDocumento(docVista.emitida_en)}</dd></>
              )}
              {docVista.vence_en != null && <><dt>Vence</dt><dd>{docVista.vence_en}</dd></>}
              <><dt>Emisor</dt><dd>{emisorRazon}{emisorRut ? ` · ${emisorRut}` : ''}</dd></>
              <><dt>Receptor</dt><dd>{receptorRazon}{receptorRut ? ` · ${receptorRut}` : ''}</dd></>
              {localLinea ? <><dt>Sucursal / Local</dt><dd>{localLinea}</dd></> : null}
              {(docVista.total_clp != null || docVista.monto_clp != null) && (
                <><dt>Total</dt><dd>{pesos(docVista.total_clp ?? docVista.monto_clp)}</dd></>
              )}
              {docVista.abonado_clp != null && <><dt>Abonado</dt><dd>{pesos(docVista.abonado_clp)}</dd></>}
              {docVista.saldo_clp != null && <><dt>Saldo</dt><dd>{pesos(docVista.saldo_clp)}</dd></>}
              {docVista.cobranza != null && <><dt>Cobranza</dt><dd>{docVista.cobranza}</dd></>}
              <dt>Validez tributaria</dt>
              <dd>{docVista.valido_tributariamente ? 'Sí' : 'No (documento simulado)'}</dd>
            </dl>
            {Array.isArray(docVista.guias) && docVista.guias.length > 0 && (
              <div className="tabla-scroll"><table className="tabla">
                <thead><tr><th>Guía</th><th>Folio</th><th>Monto</th></tr></thead>
                <tbody>
                  {docVista.guias.map((g) => (
                    <tr key={g.guia_id || g.folio}>
                      <td>{g.guia_id || '—'}</td>
                      <td>{g.folio || '—'}</td>
                      <td>{pesos(g.monto_clp)}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            )}
            {Array.isArray(docVista.lineas) && docVista.lineas.length > 0 && (
              <div className="tabla-scroll"><table className="tabla">
                <thead><tr><th>Producto</th><th>Cantidad</th><th>Precio</th><th>Subtotal</th></tr></thead>
                <tbody>
                  {docVista.lineas.map((l, i) => (
                    <tr key={`${nombreProducto(l)}-${i}`}>
                      <td>{nombreProducto(l)}</td>
                      <td>{l.cantidad ?? '—'}</td>
                      <td>{l.precio_unitario_clp != null ? pesos(l.precio_unitario_clp) : '—'}</td>
                      <td>{l.subtotal_clp != null ? pesos(l.subtotal_clp) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            )}
          </div>
        )}
      </section>
    </div>
  )
}
