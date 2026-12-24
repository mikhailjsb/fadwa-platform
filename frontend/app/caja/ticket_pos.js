'use client'

import { useEffect, useState } from 'react'
import { pesos, nombreEstado } from '../../lib/formato.js'
import { AVISO_COMPROBANTE, lineasComprobante, pagosComprobante, puedeImprimir } from '../../lib/comprobante.js'
import { avisoPuntosGanados, etiquetaClub } from '../../lib/clientes.js'
import { resolverReferencia, resumenTicketRapido, tituloTicket } from '../../lib/pos_rapido.js'
import { totalReferencia } from '../../lib/carrito.js'
import { ClienteClubDrawer } from './cliente_club.js'

const BILLETES_CLP = [5000, 10000, 20000]

/** Imprime solo el comprobante: el resto de la pantalla se oculta (ver globals.css). */
export function imprimirComprobante() {
  const quitar = () => { document.body.classList.remove('imprime-comprobante'); window.removeEventListener('afterprint', quitar) }
  window.addEventListener('afterprint', quitar)
  document.body.classList.add('imprime-comprobante')
  window.print()
}

function Comprobante({ detalle }) {
  const ahora = new Date().toLocaleString('es-CL', { timeZone: 'America/Santiago', dateStyle: 'short', timeStyle: 'short' })
  return (
    <div className="comprobante solo-imprimir" aria-hidden="true">
      <h2 style={{ textAlign: 'center' }}>Cafetería Fadwa</h2>
      <p className="chico" style={{ textAlign: 'center' }}>{ahora} · cuenta {String(detalle.cuenta_id || detalle.id || '').slice(-6)}</p>
      <div className="tabla-scroll"><table className="tabla">
        <tbody>
          {lineasComprobante(detalle).map((l) => (
            <tr key={`${l.producto}|${l.precio_clp}`}><td>{l.cantidad} × {l.producto}</td><td style={{ textAlign: 'right' }}>{pesos(l.subtotal_clp)}</td></tr>
          ))}
          <tr><td><strong>Total</strong></td><td style={{ textAlign: 'right' }}><strong>{pesos(detalle.total_clp)}</strong></td></tr>
          {pagosComprobante(detalle).map((p, i) => (
            <tr key={i}><td>Pagado con {p.medio}{p.cambio_clp ? ` (vuelto ${pesos(p.cambio_clp)})` : ''}</td><td style={{ textAlign: 'right' }}>{pesos(p.aplicado_clp)}</td></tr>
          ))}
        </tbody>
      </table></div>
      <p className="chico" style={{ textAlign: 'center', marginTop: '.6rem' }}><strong>{AVISO_COMPROBANTE}</strong></p>
    </div>
  )
}

/**
 * Columna derecha sticky: cabecera del ticket, líneas, total y cobro fijo al pie.
 * El cobro no exige «Agregar a la cuenta»: el orquestador crea/envía líneas al cobrar.
 */
export function TicketPos({
  pestana,
  detalle,
  carrito,
  ocupado,
  cuentaId,
  mesaNombre,
  pedidoCodigo,
  clienteLocal,
  onClienteLocal,
  onSumarLinea,
  onRestar,
  onQuitarLinea,
  onCancelar,
  onEnviar,
  onCobrarRapido,
  onRefrescar,
  onAviso,
  onNuevoTicket,
  ventaCobrada,
  destacarCobro,
  sheetAbierto,
  onCerrarSheet,
}) {
  const [clubAbierto, setClubAbierto] = useState(false)
  const [paraLlevar, setParaLlevar] = useState(true)
  const abierta = !detalle || detalle.estado === 'abierta'
  const esperaPagoWeb = detalle?.pedido_web === true && detalle?.pago_confirmado === false
  const resumen = resumenTicketRapido({
    carrito,
    unidades: detalle?.unidades || [],
    local: !!detalle?.local,
  })
  const titulo = tituloTicket({
    pestana,
    mesaNombre,
    pedidoCodigo,
    responsable: detalle?.responsable || clienteLocal?.nombre,
  })
  const saldo = detalle?.saldo_clp
  const totalMostrar = detalle
    ? (detalle.saldo_clp ?? detalle.total_clp)
    : totalReferencia(carrito)
  const porEnviar = resumen.pendientesCocina + resumen.itemsCarrito

  return (
    <section
      className={`panel ticket-pos ${sheetAbierto ? 'ticket-pos-sheet-abierto' : ''}`}
      id="panel-cobro"
      aria-label="Ticket y cobro"
    >
      {sheetAbierto && (
        <button type="button" className="ticket-sheet-cerrar" onClick={onCerrarSheet} aria-label="Cerrar ticket">✕</button>
      )}

      {ventaCobrada && (
        <div className="aviso ok banner-venta-cobrada" role="status" data-testid="venta-cobrada">
          <div>
            <strong>Venta cobrada</strong>
            {ventaCobrada.vuelto > 0 && <span> · Vuelto {pesos(ventaCobrada.vuelto)}</span>}
            {ventaCobrada.textoExtra ? <span className="chico"> · {ventaCobrada.textoExtra}</span> : null}
          </div>
          <div className="fila">
            {ventaCobrada.puedeImprimir && (
              <button type="button" className="no-imprimir" onClick={imprimirComprobante}>Imprimir comprobante</button>
            )}
            <button type="button" className="primario" onClick={onNuevoTicket}>Nueva venta</button>
          </div>
          {ventaCobrada.detalle && puedeImprimir(ventaCobrada.detalle) && <Comprobante detalle={ventaCobrada.detalle} />}
        </div>
      )}

      <div className="ticket-cabecera">
        <div>
          <h2 className="ticket-titulo">{titulo}</h2>
          {detalle?.estimado && <p className="chico alerta">Montos estimados (sin conexión).</p>}
        </div>
        <div className="ticket-cabecera-acciones">
          <button
            type="button"
            className={`chip-toggle ${paraLlevar ? 'activo' : ''}`}
            onClick={() => setParaLlevar((v) => !v)}
            aria-pressed={paraLlevar}
            title="Modalidad de entrega"
          >
            {paraLlevar ? 'Para llevar' : 'En local'}
          </button>
          <button type="button" className="chip-club" onClick={() => setClubAbierto(true)} data-testid="abrir-cliente-club">
            {detalle?.club
              ? etiquetaClub(detalle.club)
              : clienteLocal?.nombre
                ? clienteLocal.nombre
                : 'Cliente / Club'}
          </button>
        </div>
      </div>

      {esperaPagoWeb && (
        <p className="aviso" role="status" data-testid="espera-pago-web">
          Pedido de internet: espera pago confirmado antes de enviarlo a cocina.
        </p>
      )}

      <div className="ticket-lineas" data-testid="carrito-pedido">
        {resumen.vacio && !ventaCobrada && (
          <p className="chico ticket-vacio">Toca un producto para armar el ticket.</p>
        )}

        {carrito.map((x) => (
          <div key={x.clave || x.producto_id} className="ticket-linea">
            <span className="ticket-linea-nombre">{x.nombre}</span>
            <span className="ticket-linea-ctrl">
              <button type="button" className="btn-cant" onClick={() => onRestar(x.clave || x.producto_id)} aria-label={`Quitar ${x.nombre}`} disabled={ocupado}>−</button>
              <span className="ticket-cant">{x.cantidad}</span>
              <button type="button" className="btn-cant" onClick={() => onSumarLinea(x.clave || x.producto_id)} aria-label={`Sumar ${x.nombre}`} disabled={ocupado}>+</button>
              <span className="ticket-precio">{pesos(x.precio_clp * x.cantidad)}</span>
              <button type="button" className="btn-cant ticket-quitar" onClick={() => onQuitarLinea?.(x.clave || x.producto_id)} aria-label={`Eliminar ${x.nombre}`} disabled={ocupado}>✕</button>
            </span>
          </div>
        ))}

        {(detalle?.unidades || []).map((u) => (
          <div key={u.unidad_id} className={`ticket-linea ticket-linea-cuenta estado-${u.estado}`}>
            <span className="ticket-linea-nombre">
              {u.cantidad ? `${u.cantidad} × ` : ''}{u.producto}
              <span className="chico"> · {nombreEstado(u.estado)}</span>
            </span>
            <span className="ticket-linea-ctrl">
              <span className="ticket-precio">{pesos(u.precio_clp)}</span>
              {abierta && ['registrada', 'enviada'].includes(u.estado) && (
                <button type="button" className="btn-cant peligro-suave" onClick={() => onCancelar(u.unidad_id)} disabled={ocupado} title="Anular">✕</button>
              )}
            </span>
          </div>
        ))}
      </div>

      {(detalle?.pagos || []).length > 0 && !ventaCobrada && (
        <ul className="lista ticket-pagos">
          {detalle.pagos.map((p) => (
            <li key={p.pago_id}>
              <span>{p.medio}{p.revertido ? ' · revertido' : ''}</span>
              <span>{pesos(p.aplicado_clp)}{p.cambio_clp ? ` (vuelto ${pesos(p.cambio_clp)})` : ''}</span>
            </li>
          ))}
        </ul>
      )}

      <div className="ticket-cobro-fijo">
        <div className="ticket-total-bloque">
          <span className="chico">{resumen.totalItems} {resumen.totalItems === 1 ? 'ítem' : 'ítems'}</span>
          <span className="total" data-testid="ticket-total">{pesos(totalMostrar)}</span>
        </div>

        {abierta && porEnviar > 0 && !esperaPagoWeb && (
          <button type="button" className="secundario-cocina" onClick={onEnviar} disabled={ocupado} data-testid="enviar-cocina">
            Enviar a cocina{resumen.itemsCarrito ? ` (${porEnviar})` : resumen.pendientesCocina ? ` (${resumen.pendientesCocina})` : ''}
          </button>
        )}
        {abierta && porEnviar > 0 && esperaPagoWeb && (
          <button type="button" className="secundario-cocina" disabled data-testid="enviar-cocina-bloqueado">
            Enviar a cocina (pago pendiente)
          </button>
        )}

        {abierta && (saldo === null || saldo > 0 || carrito.length > 0) && (
          <CobroRapido
            saldo={saldo}
            totalCarrito={totalReferencia(carrito)}
            ocupado={ocupado}
            destacado={destacarCobro}
            onCobrar={onCobrarRapido}
            club={detalle?.club}
          />
        )}
      </div>

      <ClienteClubDrawer
        abierto={clubAbierto}
        onCerrar={() => setClubAbierto(false)}
        cuentaId={cuentaId}
        detalle={detalle}
        ocupado={ocupado}
        onRefrescar={onRefrescar}
        onAviso={onAviso}
        onClienteLocal={onClienteLocal}
      />
    </section>
  )
}

function CobroRapido({ saldo, totalCarrito, ocupado, destacado, onCobrar, club }) {
  const [medio, setMedio] = useState('efectivo')
  const [monto, setMonto] = useState('')
  const [voucher, setVoucher] = useState('')
  const [mostrarVoucher, setMostrarVoucher] = useState(false)
  const saldoEfectivo = saldo !== null && saldo !== undefined ? saldo : totalCarrito
  const valor = monto === '' ? saldoEfectivo : Number(monto)
  const vuelto = medio === 'efectivo' && saldoEfectivo !== null && valor > saldoEfectivo ? valor - saldoEfectivo : 0
  const puede = valor > 0 && (carritoOSaldo(saldo, totalCarrito))

  useEffect(() => {
    function onTecla(e) {
      if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) && e.key !== 'F8' && e.key !== 'F9') return
      if (e.key === 'F8') {
        e.preventDefault()
        if (!ocupado && puede) onCobrar('efectivo', saldoEfectivo, resolverReferencia('efectivo'))
      } else if (e.key === 'F9') {
        e.preventDefault()
        if (!ocupado && puede) onCobrar('tarjeta', saldoEfectivo, resolverReferencia('tarjeta', voucher))
      }
    }
    window.addEventListener('keydown', onTecla)
    return () => window.removeEventListener('keydown', onTecla)
  }, [ocupado, puede, saldoEfectivo, voucher, onCobrar])

  async function cobrarMedio(m, montoForzado) {
    const mto = montoForzado != null ? montoForzado : valor
    if (!(mto > 0)) return
    const ref = resolverReferencia(m, m === 'efectivo' ? '' : voucher)
    const ok = await onCobrar(m, mto, ref)
    if (ok) {
      setMonto('')
      setVoucher('')
      setMostrarVoucher(false)
    }
  }

  return (
    <div className={`cobro-rapido ${destacado ? 'cobro-destacado' : ''}`} data-testid="cobro-rapido">
      {club && <p className="chico">{etiquetaClub(club)}</p>}
      <div className="cobro-medios-primarios">
        <button type="button" className="primario cobro-grande" disabled={ocupado || !puede} onClick={() => cobrarMedio('tarjeta', saldoEfectivo)} data-testid="cobrar-tarjeta">
          Tarjeta
        </button>
        <button type="button" className="primario cobro-grande" disabled={ocupado || !puede} onClick={() => cobrarMedio('efectivo', saldoEfectivo)} data-testid="cobrar-efectivo">
          Efectivo
        </button>
      </div>
      <button type="button" className="cobro-secundario" disabled={ocupado || !puede} onClick={() => { setMedio('transferencia'); cobrarMedio('transferencia', saldoEfectivo) }} data-testid="cobrar-transferencia">
        Transferencia
      </button>

      <div className="billetes-rapidos" data-testid="billetes-rapidos">
        <button type="button" disabled={ocupado || !puede} onClick={() => cobrarMedio('efectivo', saldoEfectivo)}>Exacto</button>
        {BILLETES_CLP.filter((b) => b >= (saldoEfectivo || 0)).map((b) => (
          <button type="button" key={b} disabled={ocupado || !puede} onClick={() => { setMonto(String(b)); setMedio('efectivo') }}>{pesos(b)}</button>
        ))}
      </div>

      <label className="cobro-monto-label">
        Monto recibido
        <input
          inputMode="numeric"
          value={monto}
          onChange={(e) => setMonto(e.target.value.replace(/\D/g, ''))}
          placeholder={saldoEfectivo != null ? String(saldoEfectivo) : ''}
          data-testid="monto-cobro"
        />
      </label>
      {vuelto > 0 && <span className="chico" data-testid="vuelto-estimado">Vuelto {pesos(vuelto)}</span>}
      {monto && Number(monto) > 0 && (
        <button type="button" className="primario" disabled={ocupado} onClick={() => cobrarMedio(medio || 'efectivo', Number(monto))}>
          Registrar {pesos(Number(monto))}
        </button>
      )}

      <button type="button" className="enlace-voucher" onClick={() => setMostrarVoucher((v) => !v)}>
        {mostrarVoucher ? 'Ocultar n.º voucher' : 'Agregar n.º voucher'}
      </button>
      {mostrarVoucher && (
        <label>
          N.º de comprobante o voucher <span className="chico">(opcional)</span>
          <input value={voucher} onChange={(e) => setVoucher(e.target.value)} placeholder="Opcional" autoComplete="off" />
        </label>
      )}
    </div>
  )
}

function carritoOSaldo(saldo, totalCarrito) {
  if (saldo !== null && saldo !== undefined && saldo > 0) return true
  return totalCarrito > 0
}

/** Barra inferior fija en móvil: N ítems · $Total · Cobrar */
export function BarraMovilCobro({ resumen, total, onAbrir }) {
  if (typeof window === 'undefined') return null
  return (
    <button type="button" className="barra-movil-cobro" onClick={onAbrir} data-testid="barra-movil-cobro">
      <span>{resumen.totalItems} {resumen.totalItems === 1 ? 'ítem' : 'ítems'}</span>
      <span className="barra-movil-total">{pesos(total)}</span>
      <span className="barra-movil-cta">Cobrar</span>
    </button>
  )
}

export { avisoPuntosGanados, puedeImprimir }
