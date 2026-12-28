'use client'

/** Paginación común para tablas largas de gestión (evita el scroll infinito). `info` viene de lib/paginar.js. */
export function Paginacion({ info, onCambiar, testId }) {
  if (!info || info.total <= 0 || info.paginas <= 1) return null
  return (
    <nav className="ci-paginacion" aria-label="Paginación" data-testid={testId || 'paginacion'}>
      <span className="chico">{info.desde}–{info.hasta} de {info.total}</span>
      <span className="ci-paginacion-ctrl">
        <button type="button" disabled={info.pagina <= 1} onClick={() => onCambiar(info.pagina - 1)}>← Anterior</button>
        <span className="chico">Página {info.pagina} de {info.paginas}</span>
        <button type="button" disabled={info.pagina >= info.paginas} onClick={() => onCambiar(info.pagina + 1)}>Siguiente →</button>
      </span>
    </nav>
  )
}
