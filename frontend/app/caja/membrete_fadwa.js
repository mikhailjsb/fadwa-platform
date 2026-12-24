'use client'

import { pesos } from '../../lib/formato.js'
import {
  AVISO_COMPROBANTE, PIE_COMPROBANTE, lineasComprobante, pagosComprobante, resumenFiscalComprobante,
} from '../../lib/comprobante.js'
import { fechaHoraDocumento, formatearRut, origenDocumento } from '../../lib/pos_rapido.js'

/**
 * Cabecera institucional Fadwa para impresión térmica 80 mm / PDF.
 * Usa insignia clara + Cormorant; sin bloques negros que manchen el térmico.
 */
export function MembreteFadwa({
  titulo = 'COMPROBANTE DE CONSUMO',
  empresa,
  sucursal,
  meta = {},
}) {
  const razon = empresa?.razon_social || 'Cafetería Fadwa'
  const rut = formatearRut(empresa?.rut) // '' si es relleno o inválido → se omite
  const localNombre = sucursal?.nombre || ''
  const localidad = sucursal?.localidad || ''
  const localLinea = [localNombre, localidad].filter(Boolean).join(' · ')

  return (
    <header className="membrete-fadwa">
      <div className="membrete-marca">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/insignia-96.png" alt="" width={48} height={48} className="membrete-insignia" />
        <div className="membrete-titulos">
          <p className="membrete-nombre">Cafetería Fadwa</p>
          <p className="membrete-sub">CAFÉ CULTURA</p>
        </div>
      </div>
      <div className="membrete-filete" aria-hidden="true" />
      <p className="membrete-razon">{razon}{rut ? ` · RUT ${rut}` : ''}</p>
      {localLinea ? <p className="membrete-local">{localLinea}</p> : null}
      <p className="membrete-doc-titulo">{titulo}</p>
      {(meta.fecha || meta.folio || meta.origen || meta.atendidoPor || meta.cliente) && (
        <dl className="membrete-meta">
          {meta.fecha ? <div><dt>Fecha</dt><dd>{meta.fecha}</dd></div> : null}
          {meta.folio ? <div><dt>N.º</dt><dd>{meta.folio}</dd></div> : null}
          {meta.origen ? <div><dt>Origen</dt><dd>{meta.origen}</dd></div> : null}
          {meta.atendidoPor ? <div><dt>Atendido por</dt><dd>{meta.atendidoPor}</dd></div> : null}
          {meta.cliente ? <div><dt>Cliente</dt><dd>{meta.cliente}</dd></div> : null}
        </dl>
      )}
    </header>
  )
}

/** Comprobante de consumo con membrete oficial Fadwa. */
export function ComprobanteFadwa({
  detalle,
  empresa,
  sucursal,
  atendidoPor,
  origen,
  paraLlevar,
}) {
  const lineas = lineasComprobante(detalle)
  const pagos = pagosComprobante(detalle)
  const fiscal = resumenFiscalComprobante(detalle)
  const folio = String(detalle.cuenta_id || detalle.id || '').slice(-8).toUpperCase()
  const origenTxt = origen || origenDocumento({
    mesaNombre: detalle.mesa_nombre,
    pedidoCodigo: detalle.pedido_codigo,
    paraLlevar,
    responsable: detalle.responsable,
  })
  const cliente = detalle.club?.nombre || null
  const fecha = fechaHoraDocumento()

  return (
    <div className="comprobante comprobante-fadwa solo-imprimir" aria-hidden="true" data-testid="comprobante-fadwa">
      <MembreteFadwa
        titulo="COMPROBANTE DE CONSUMO"
        empresa={empresa}
        sucursal={sucursal}
        meta={{
          fecha,
          folio,
          origen: origenTxt,
          atendidoPor: atendidoPor || null,
          cliente,
        }}
      />
      <table className="tabla-comprobante">
        <thead>
          <tr>
            <th className="col-cant">Cant.</th>
            <th className="col-glosa">Glosa</th>
            <th className="col-sub">Subtotal</th>
          </tr>
        </thead>
        <tbody>
          {lineas.map((l) => (
            <tr key={`${l.producto}|${l.precio_clp}`}>
              <td className="col-cant">{l.cantidad}</td>
              <td className="col-glosa">
                {l.producto}
                {l.cantidad > 1 ? <span className="chico-print"> · {pesos(l.precio_clp)} c/u</span> : null}
              </td>
              <td className="col-sub">{pesos(l.subtotal_clp)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="membrete-filete" aria-hidden="true" />
      <table className="tabla-comprobante tabla-resumen">
        <tbody>
          <tr><td>Neto</td><td className="col-sub">{pesos(fiscal.neto_clp)}</td></tr>
          <tr><td>IVA (19 % incluido)</td><td className="col-sub">{pesos(fiscal.iva_clp)}</td></tr>
          <tr><td><strong>Total</strong></td><td className="col-sub"><strong>{pesos(fiscal.total_clp)}</strong></td></tr>
          {pagos.map((p, i) => (
            <tr key={i}>
              <td>
                {p.medio}
                {p.cambio_clp ? ` · vuelto ${pesos(p.cambio_clp)}` : ''}
                {p.referencia_externa ? <span className="chico-print"> · ref. {p.referencia_externa}</span> : null}
              </td>
              <td className="col-sub">{pesos(p.monto_clp ?? p.aplicado_clp)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="comprobante-pie">{AVISO_COMPROBANTE}</p>
      <p className="comprobante-gracias">{PIE_COMPROBANTE}</p>
    </div>
  )
}

/** Bloque imprimible de Corte X/Z con el mismo membrete. */
export function CorteImprimibleFadwa({ corte, empresa, sucursal, filas }) {
  return (
    <div className="corte-imprimible solo-imprimir" aria-hidden="true">
      <MembreteFadwa
        titulo={corte.etiqueta || 'CORTE DE CAJA'}
        empresa={empresa}
        sucursal={sucursal}
        meta={{
          fecha: fechaHoraDocumento(corte.cerrado_en || corte.abierto_en || undefined),
          folio: corte.caja || undefined,
          origen: corte.abierto_por ? `Turno · ${corte.abierto_por}` : undefined,
          atendidoPor: corte.abierto_por || null,
        }}
      />
      <table className="tabla-corte">
        <tbody>
          {filas.map(([etiqueta, valor]) => (
            <tr key={etiqueta}>
              <td>{etiqueta}</td>
              <td>{valor}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="comprobante-pie">{AVISO_COMPROBANTE}</p>
      <p className="comprobante-gracias">{PIE_COMPROBANTE}</p>
    </div>
  )
}
