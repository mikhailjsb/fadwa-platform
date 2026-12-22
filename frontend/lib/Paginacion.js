'use client'

// Botones «Anterior / Siguiente» con el rango visible. No se muestra si todo cabe en una página.
export function Paginacion({ info, onCambiar }) {
  if (info.paginas <= 1) return null
  return (
    <nav className="paginacion" aria-label="Paginación">
      <span className="chico">{info.desde}–{info.hasta} de {info.total}</span>
      <span className="botones">
        <button disabled={info.pagina <= 1} onClick={() => onCambiar(info.pagina - 1)}>Anterior</button>
        <span className="chico">Página {info.pagina} de {info.paginas}</span>
        <button disabled={info.pagina >= info.paginas} onClick={() => onCambiar(info.pagina + 1)}>Siguiente</button>
      </span>
    </nav>
  )
}
