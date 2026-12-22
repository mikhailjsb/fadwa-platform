'use client'

/** Íconos SVG mínimos (lápiz / basurero) para el modo edición del plano. */
export function IconoLapiz({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" fill="none"
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12.5 5.5 18.5 11.5" />
      <path d="M4 20 5.2 15.2 15.8 4.6a2.1 2.1 0 0 1 3 3L8.8 18.8 4 20Z" />
    </svg>
  )
}

export function IconoBasura({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" fill="none"
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 7h16" />
      <path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
      <path d="M7 7l1 13h8l1-13" />
      <path d="M10 11v6M14 11v6" />
    </svg>
  )
}

/**
 * Barra de acciones rápidas al seleccionar mesa, zona u objeto en edición.
 * Lápiz: abre el detalle. Basurero: quita de inmediato (sin confirm), deteniendo
 * la propagación para que el arrastre/pointer capture del SVG no se coma el clic.
 */
export default function AccionesRapidas({
  titulo, onEditar, onBorrar, editando = false,
  borrarTitulo, borrarLabel, disabled = false,
}) {
  function disparar(e, fn) {
    e.preventDefault()
    e.stopPropagation()
    if (!disabled && fn) fn()
  }

  return (
    <div className="salon-acciones-rapidas" role="toolbar" aria-label={`Acciones de ${titulo}`} data-testid="acciones-rapidas"
      onPointerDown={(e) => e.stopPropagation()}>
      <span className="salon-acciones-nombre">{titulo}</span>
      <span className="esp" />
      <button type="button" className={`salon-accion ${editando ? 'activo' : ''}`}
        onPointerDown={(e) => e.stopPropagation()}
        onClick={(e) => disparar(e, onEditar)} disabled={disabled}
        title="Editar nombre, medidas y estilo"
        aria-label={`Editar ${titulo}`}
        aria-pressed={editando}
        data-testid="accion-editar">
        <IconoLapiz />
      </button>
      <button type="button" className="salon-accion peligro"
        onPointerDown={(e) => e.stopPropagation()}
        onClick={(e) => disparar(e, onBorrar)} disabled={disabled}
        title={borrarTitulo}
        aria-label={borrarLabel || borrarTitulo}
        data-testid="accion-borrar">
        <IconoBasura />
      </button>
    </div>
  )
}
