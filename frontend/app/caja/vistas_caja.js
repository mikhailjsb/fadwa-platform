'use client'

import { useEffect, useRef, useState } from 'react'
import { pesos } from '../../lib/formato.js'
import { estadoPedidoWebLegible } from '../../lib/pos_rapido.js'
import { compararMesasNatural, mesasUnicas } from '../../lib/salon.js'
import PlanoSalon from '../salon/plano.js'

const AVISO_ESTADO = { pendiente: 'pendiente', enviado: 'enviado', manual: 'manual' }

/** Vista Mesas: plano/lista + cuentas abiertas sin mesa. */
export function VistaMesas({
  mesas, salon, abiertas, pedidosWeb, cuentaId, ocupado, vistaMesas, setVistaMesas,
  cuentaDeMesa, localDeMesa, onAbrirMesa, onSeleccionarCuenta, onAmpliarPlano, puedeOrdenarSalon, sinMesa,
}) {
  const mesasSalon = mesasUnicas(salon?.mesas)
  const mesasCaja = mesasUnicas(mesas)
  const conPlano = !!salon && !!salon.plano && mesasSalon.some((m) => m.activa !== false && m.pos_x !== null && m.pos_x !== undefined)
  const mesasOrdenadas = [...mesasCaja].sort(compararMesasNatural)
  const mesasSinUbicar = conPlano
    ? mesasSalon.filter((m) => m.activa !== false && (m.pos_x === null || m.pos_x === undefined)).sort(compararMesasNatural)
    : []
  const mesasPlano = conPlano ? mesasSalon.map((m) => {
    const lista = mesas.find((x) => x.mesa_id === m.mesa_id)
    const cuenta = lista ? cuentaDeMesa(lista) : m.cuenta_id
    return {
      ...m,
      cuenta_id: cuenta || null,
      saldo_clp: lista && lista.cuenta_id ? lista.saldo_clp : m.saldo_clp,
    }
  }) : []

  return (
    <section className="panel vista-mesas" aria-label="Mesas">
      <div className="fila" style={{ justifyContent: 'space-between' }}>
        <h2 style={{ margin: 0 }}>Mesas</h2>
        {conPlano && (
          <span className="fila" role="group" aria-label="Cómo ver las mesas">
            <button type="button" className={vistaMesas === 'plano' ? 'primario' : ''} onClick={() => setVistaMesas('plano')} data-testid="vista-plano">Plano</button>
            <button type="button" className={vistaMesas === 'lista' ? 'primario' : ''} onClick={() => setVistaMesas('lista')}>Lista</button>
          </span>
        )}
      </div>

      {conPlano && vistaMesas === 'plano' && (
        <div className="plano-contenedor plano-caja" data-testid="plano-caja">
          <PlanoSalon
            plano={salon.plano}
            mesas={mesasPlano}
            elementos={salon.plano.elementos}
            seleccionadas={mesasCaja.filter((m) => cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId).map((m) => m.mesa_id)}
            onSeleccionar={(id) => {
              const m = mesasCaja.find((x) => x.mesa_id === id)
              if (m && !ocupado) onAbrirMesa(m)
            }}
          />
          <div className="plano-caja-acciones">
            <button type="button" className="primario" onClick={onAmpliarPlano} data-testid="ampliar-plano-btn">
              {puedeOrdenarSalon ? 'Ordenar salón' : 'Ampliar plano'}
            </button>
            <span className="chico">{mesasPlano.filter((m) => m.activa !== false && m.pos_x != null).length} en el plano</span>
          </div>
        </div>
      )}

      {conPlano && vistaMesas === 'plano' && mesasSinUbicar.length > 0 && (
        <div className="bandeja-mesas" data-testid="bandeja-caja-sin-ubicar">
          <h3>Mesas sin ubicar</h3>
          <div className="grilla">
            {mesasSinUbicar.map((sm) => {
              const m = mesasCaja.find((x) => x.mesa_id === sm.mesa_id) || sm
              return (
                <button
                  key={m.mesa_id}
                  type="button"
                  className={`mesa ${cuentaDeMesa(m) ? 'ocupada' : ''} ${cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId ? 'activa' : ''}`}
                  disabled={ocupado}
                  onClick={() => onAbrirMesa(m)}
                >
                  <strong>{m.nombre}</strong>
                  <span className="chico">{cuentaDeMesa(m) ? (m.cuenta_id ? `Saldo ${pesos(m.saldo_clp)}` : 'Sin conexión') : 'Libre · abrir'}</span>
                </button>
              )
            })}
          </div>
        </div>
      )}

      <div className="grilla" hidden={conPlano && vistaMesas === 'plano'}>
        {mesasOrdenadas.map((m) => (
          <button
            key={m.cuenta_id || m.mesa_id}
            type="button"
            className={`mesa ${cuentaDeMesa(m) ? 'ocupada' : ''} ${cuentaDeMesa(m) && cuentaDeMesa(m) === cuentaId ? 'activa' : ''}`}
            disabled={ocupado}
            onClick={() => onAbrirMesa(m)}
          >
            <strong>{m.nombre}</strong>
            <span className="chico">
              {m.cuenta_id ? `Saldo ${pesos(m.saldo_clp)}` : localDeMesa(m) ? 'Guardada sin conexión' : 'Libre · abrir'}
            </span>
          </button>
        ))}
      </div>

      {sinMesa.length > 0 && (
        <>
          <h3 style={{ marginTop: '1rem' }}>Sin mesa</h3>
          <ul className="lista">
            {sinMesa.map((a) => (
              <li key={a.cuenta_id}>
                <button type="button" className={a.cuenta_id === cuentaId ? 'primario' : ''} onClick={() => onSeleccionarCuenta(a.cuenta_id)}>
                  {a.responsable || 'Cliente'} · {a.modalidad === 'virtual' ? 'en línea' : 'mostrador'}
                </button>
                <span className="chico">{pesos(a.total_clp === null ? null : a.total_clp - a.pagado_clp)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

/** Vista Pedidos web: buscador por código + bandeja unificada. */
export function VistaPedidosWeb({
  codigoRetiro, setCodigoRetiro, onBuscar, ocupado, sucursal,
  pedidos, cuentaId, onAbrir, pedidoWeb,
}) {
  return (
    <section className="panel vista-pedidos-web" aria-label="Pedidos web">
      <form onSubmit={onBuscar} className="retiro-busqueda" aria-label="Retiro de pedidos por internet">
        <label>Código de retiro
          <input
            value={codigoRetiro}
            onChange={(e) => setCodigoRetiro(e.target.value)}
            placeholder="Escanea el QR o escribe el código"
            autoComplete="off"
            disabled={!sucursal}
            autoCapitalize="characters"
            spellCheck={false}
            maxLength={14}
            data-testid="codigo-retiro"
          />
        </label>
        <button className="primario" disabled={ocupado || !sucursal || !codigoRetiro.trim()} data-testid="buscar-retiro">
          Buscar
        </button>
      </form>

      <PanelPedidosWeb pedidos={pedidos} cuentaId={cuentaId} onAbrir={onAbrir} />

      {pedidoWeb && (
        <ul className="lista" data-testid="pedido-web">
          {pedidoWeb.items.map((i, k) => (
            <li key={k}><span>{i.quantity} × {i.title}</span></li>
          ))}
        </ul>
      )}
    </section>
  )
}

function PanelPedidosWeb({ pedidos, cuentaId, onAbrir }) {
  if (!pedidos.length) {
    return <p className="chico" id="pedidos-web" data-testid="pedidos-web-vacio">No hay pedidos de internet pendientes.</p>
  }
  return (
    <section id="pedidos-web" aria-label="Pedidos de internet" data-testid="pedidos-web">
      <h3>Pedidos ({pedidos.length})</h3>
      <ul className="pedidos-web">
        {pedidos.map((p) => (
          <li key={p.cuenta_id} className={`pedido-web ${p.estado} ${p.cuenta_id === cuentaId ? 'activo' : ''}`}>
            <button type="button" onClick={() => onAbrir(p.cuenta_id)} aria-label={`Abrir el pedido ${p.codigo || p.cuenta_id}`}>
              <strong className="pedido-codigo">{p.pago_confirmado === false ? 'pago…' : (p.codigo || '·····')}</strong>
              <span className="pedido-nombre">{String(p.nombre || '').replace(/^Pedido web\s*/i, '') || 'Cliente'}</span>
              <span className="insignia">{estadoPedidoWebLegible(p)}</span>
              <span className="chico">{p.por_cobrar_clp > 0 ? `por cobrar ${pesos(p.por_cobrar_clp)}` : 'pagado'}</span>
              {p.aviso && (
                <span className="chico" data-testid={`aviso-${p.cuenta_id}`}>
                  Aviso: {AVISO_ESTADO[p.aviso.estado] || p.aviso.estado}
                </span>
              )}
            </button>
            {p.aviso?.wa_me && (
              <a
                className="chico"
                href={p.aviso.wa_me}
                target="_blank"
                rel="noopener noreferrer"
                data-testid={`wa-listo-${p.cuenta_id}`}
                onClick={(e) => e.stopPropagation()}
              >
                Avisar por WhatsApp
              </a>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Menú «Más ⋯»: QR, ordenar salón, atajos a turno (movimientos / cortes). */
export function MenuMas({
  abierto, onCerrar, mesas, mesaQr, setMesaQr, onCanalQr, ocupado,
  puedeOrdenarSalon, onOrdenarSalon, onIrTurno,
}) {
  const ref = useRef(null)
  useEffect(() => {
    if (!abierto) return
    function onDoc(e) {
      if (ref.current && !ref.current.contains(e.target)) onCerrar()
    }
    function onTecla(e) {
      if (e.key === 'Escape') onCerrar()
    }
    document.addEventListener('mousedown', onDoc)
    window.addEventListener('keydown', onTecla)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      window.removeEventListener('keydown', onTecla)
    }
  }, [abierto, onCerrar])

  if (!abierto) return null
  return (
    <div className="menu-mas-panel" ref={ref} role="menu" data-testid="menu-mas">
      <h3 className="chico" style={{ margin: '0 0 .5rem' }}>Más opciones</h3>
      <div className="menu-mas-bloque">
        <p className="chico">Pedidos por QR de mesa</p>
        <div className="fila">
          <select aria-label="Mesa del QR" value={mesaQr} onChange={(e) => setMesaQr(e.target.value)}>
            <option value="">Mesa…</option>
            {[...new Map(mesas.map((m) => [m.mesa_id, m])).values()].sort(compararMesasNatural).map((m) => (
              <option key={m.mesa_id} value={m.mesa_id}>{m.nombre}</option>
            ))}
          </select>
          <button type="button" onClick={() => onCanalQr(false)} disabled={ocupado}>Cerrar QR</button>
          <button type="button" onClick={() => onCanalQr(true)} disabled={ocupado}>Abrir QR</button>
        </div>
      </div>
      <button type="button" className="menu-mas-item" onClick={() => { onOrdenarSalon(); onCerrar() }}>
        {puedeOrdenarSalon ? 'Ordenar salón' : 'Ampliar plano'}
      </button>
      <button type="button" className="menu-mas-item" onClick={() => { onIrTurno(); onCerrar() }}>
        Movimientos rápidos
      </button>
      <button type="button" className="menu-mas-item" onClick={() => { onIrTurno(); onCerrar() }}>
        Cortes X / Z
      </button>
    </div>
  )
}

/** Chip discreto de conexión: solo visible con cola pendiente o sin red. */
export function ChipConexion({ sinRed, enCola, onSincronizar, onDescartar }) {
  const n = enCola.pendientes.length
  if (!sinRed && n === 0 && enCola.conflictos.length === 0) return null
  return (
    <div className="chip-conexion" role="status" data-testid="chip-conexion">
      {sinRed && <span className="chip-conexion-off">Sin conexión</span>}
      {!sinRed && n > 0 && <span className="chip-conexion-cola">{n} pendiente{n === 1 ? '' : 's'}</span>}
      {n > 0 && <button type="button" className="btn-cant" onClick={onSincronizar}>Enviar</button>}
      {enCola.conflictos.length > 0 && (
        <div className="chip-conexion-conflictos">
          {enCola.conflictos.map((c) => (
            <span key={c.id} className="fila">
              <span className="chico">{c.motivo || 'Conflicto'}</span>
              <button type="button" className="btn-cant" onClick={() => onDescartar(c.id)}>Entendido</button>
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
