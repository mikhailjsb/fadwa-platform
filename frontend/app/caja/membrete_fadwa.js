'use client'

import { pesos } from '../../lib/formato.js'
import {
  AVISO_COMPROBANTE, AVISO_CUADRATURA, PIE_COMPROBANTE, lineasComprobante, pagosComprobante, resumenFiscalComprobante,
} from '../../lib/comprobante.js'
import {
  fechaHoraDocumento, formatearRut, normalizarRazonSocial, origenDocumento, timestampComprobante,
} from '../../lib/pos_rapido.js'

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
  const razon = normalizarRazonSocial(empresa?.razon_social)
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
  const fecha = fechaHoraDocumento(timestampComprobante(detalle))
  const descuentoClub = Math.max(0, Math.round(Number(detalle.descuento_fidelizacion_clp) || 0))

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
          {descuentoClub > 0 ? (
            <tr data-testid="linea-descuento-club">
              <td className="col-cant">—</td>
              <td className="col-glosa">Descuento Club Fadwa</td>
              <td className="col-sub">−{pesos(descuentoClub)}</td>
            </tr>
          ) : null}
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

/** Bloque imprimible de Corte X/Z con el mismo membrete (alineado al PDF). */
export function CorteImprimibleFadwa({ corte, empresa, sucursal, filas }) {
  const esCierre = Boolean(corte.cerrado_en) || corte.tipo_corte === 'z'
  const meta = {
    fecha: fechaHoraDocumento(corte.cerrado_en || corte.emitido_en || corte.abierto_en || undefined),
    folio: corte.turno_id
      ? String(corte.turno_id).slice(-8).toUpperCase()
      : (corte.caja || undefined),
    origen: corte.caja ? `Caja ${corte.caja}` : undefined,
  }
  const filasTurno = [
    ['N.º de turno', corte.turno_id ? String(corte.turno_id).slice(-10).toUpperCase() : '—'],
    ['Abierto por', corte.abierto_por || '—'],
    ['Apertura', fechaHoraDocumento(corte.abierto_en) || '—'],
    [
      esCierre ? 'Cierre' : 'Emisión (Corte X)',
      fechaHoraDocumento(corte.cerrado_en || corte.emitido_en || undefined) || '—',
    ],
    ...filas,
  ]
  return (
    <div className="corte-imprimible solo-imprimir" aria-hidden="true">
      <MembreteFadwa
        titulo={corte.etiqueta || 'CORTE DE CAJA'}
        empresa={empresa}
        sucursal={sucursal}
        meta={meta}
      />
      <table className="tabla-corte">
        <tbody>
          {filasTurno.map(([etiqueta, valor]) => (
            <tr key={etiqueta}>
              <td>{etiqueta}</td>
              <td>{valor}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="firmas-voucher" style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', marginTop: '1.2rem', fontSize: '.78rem' }}>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ borderTop: '1px solid #362114', marginTop: '1.4rem', paddingTop: '.3rem' }}>Cajero / Cajera</div>
        </div>
        <div style={{ flex: 1, textAlign: 'center' }}>
          <div style={{ borderTop: '1px solid #362114', marginTop: '1.4rem', paddingTop: '.3rem' }}>Supervisor / Gerencia</div>
        </div>
      </div>
      <p className="comprobante-pie">{AVISO_CUADRATURA}</p>
    </div>
  )
}

/** Vale genérico imprimible (turno, merma, anulación, etc.). */
export function VoucherImprimibleFadwa({
  titulo,
  empresa,
  sucursal,
  meta = {},
  filas = [],
  firmas = ['Responsable'],
  pie = AVISO_COMPROBANTE,
  testId = 'voucher-fadwa',
}) {
  return (
    <div className="comprobante comprobante-fadwa voucher-fadwa solo-imprimir" aria-hidden="true" data-testid={testId}>
      <MembreteFadwa titulo={titulo} empresa={empresa} sucursal={sucursal} meta={meta} />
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
      <div className="firmas-voucher" style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', marginTop: '1.2rem', fontSize: '.78rem' }}>
        {firmas.map((f) => (
          <div key={f} style={{ flex: 1, textAlign: 'center' }}>
            <div style={{ borderTop: '1px solid #362114', marginTop: '1.4rem', paddingTop: '.3rem' }}>{f}</div>
          </div>
        ))}
      </div>
      <p className="comprobante-pie">{pie}</p>
    </div>
  )
}
