'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { MOTIVO_MAXIMO, motivoLimpio, motivoValido } from '../../lib/motivo.js'

/**
 * Pide un motivo con un diálogo propio (reemplaza a `window.prompt`, que se bloquea en el modo quiosco de la tablet y no se puede teclear bien).
 * Uso: const [pedirMotivo, dialogoMotivo] = useDialogoMotivo();  const motivo = await pedirMotivo('Motivo de la anulación');  …  {dialogoMotivo}
 * Devuelve el motivo limpio o `null` si se cancela.
 */
export function useDialogoMotivo() {
  const [peticion, setPeticion] = useState(null)
  const pedirMotivo = useCallback((titulo, ayuda = '', { minimo } = {}) => new Promise((resolver) => setPeticion({ titulo, ayuda, minimo, resolver })), [])
  const cerrar = useCallback((valor) => { setPeticion((p) => { p?.resolver(valor); return null }) }, [])
  return [pedirMotivo, peticion ? <DialogoMotivo peticion={peticion} onCerrar={cerrar} /> : null]
}

function DialogoMotivo({ peticion, onCerrar }) {
  const [texto, setTexto] = useState('')
  const campo = useRef(null)
  useEffect(() => { campo.current?.focus() }, [])
  const valido = motivoValido(texto, peticion.minimo)

  function enviar(e) {
    e.preventDefault()
    if (valido) onCerrar(motivoLimpio(texto))
  }

  return (
    <div className="ci-modal-fondo" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onCerrar(null) }}>
      <form className="ci-modal" role="dialog" aria-modal="true" aria-labelledby="titulo-motivo" onSubmit={enviar}
        onKeyDown={(e) => { if (e.key === 'Escape') onCerrar(null) }} data-testid="dialogo-motivo">
        <h3 id="titulo-motivo">{peticion.titulo}</h3>
        {peticion.ayuda && <p className="chico">{peticion.ayuda}</p>}
        <label>Motivo
          <input ref={campo} value={texto} onChange={(e) => setTexto(e.target.value)} maxLength={MOTIVO_MAXIMO} required autoComplete="off" data-testid="motivo-texto" />
        </label>
        <div className="fila" style={{ flexWrap: 'wrap' }}>
          <button type="submit" className="primario" disabled={!valido} data-testid="motivo-confirmar">Confirmar</button>
          <button type="button" onClick={() => onCerrar(null)} data-testid="motivo-cancelar">Cancelar</button>
        </div>
      </form>
    </div>
  )
}
