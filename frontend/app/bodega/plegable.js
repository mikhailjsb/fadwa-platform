'use client'

/** Sección que se abre solo cuando hace falta: lo que se usa una vez (configurar, cargar archivos) no debe estorbar lo de todos los días. */
export function Plegable({ titulo, ayuda, abierto = false, children, id }) {
  return (
    <details className="panel plegable" open={abierto} data-testid={id ? `plegable-${id}` : undefined}>
      <summary><strong>{titulo}</strong>{ayuda && <span className="chico"> · {ayuda}</span>}</summary>
      <div className="bloque">{children}</div>
    </details>
  )
}
