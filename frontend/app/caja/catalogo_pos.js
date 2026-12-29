'use client'

import { useEffect, useRef, useState } from 'react'
import {
  cantidadEnCarrito, cantidadEnCarritoVariante, categoriasCarta, claveLinea,
  filtrarCarta, menusCarta, precioDesde,
} from '../../lib/carrito.js'
import { pesos } from '../../lib/formato.js'
import { requiereSelector } from '../../lib/pos_rapido.js'

const ETIQUETA_MENU = { carta: 'Carta', interludio: 'Interludio' }

/**
 * Columna izquierda del POS: buscador (F2), más vendidos con selector de tamaño/extras,
 * selector de menú (Carta | Interludio), chips de categoría y grilla táctil abierta.
 */
export function CatalogoPos({
  carta, carrito, sucursal, ocupado, onSumar, onRestar, busqueda, setBusqueda, buscarRef,
}) {
  const [menu, setMenu] = useState('carta')
  const [categoria, setCategoria] = useState('')
  const [favoritos, setFavoritos] = useState([])
  const [selector, setSelector] = useState(null) // producto pendiente de tamaño/extras

  useEffect(() => {
    if (!sucursal) return
    import('../../lib/api.js').then(({ api }) => {
      api(`/cafeteria/caja/${sucursal}/productos-rapidos`).then((r) => {
        if (r.estado === 200) setFavoritos(r.datos.productos || [])
      }).catch(() => {})
    })
  }, [sucursal])

  const menus = menusCarta(carta)
  const menusClave = menus.join(',')
  useEffect(() => {
    if (!menusClave) return
    const disponibles = menusClave.split(',')
    if (!disponibles.includes(menu)) {
      setMenu(disponibles[0])
      setCategoria('')
    }
  }, [menusClave, menu])

  function elegirMenu(id) {
    if (id === menu) return
    setMenu(id)
    setCategoria('')
  }

  const categorias = categoriasCarta(carta, { menu })
  const buscando = busqueda.trim().length > 0
  const base = buscando
    ? filtrarCarta(carta, { texto: busqueda, menu }).filter((p) => p.disponible)
    : filtrarCarta(carta, { categoria, menu }).filter((p) => p.disponible)
  const mapaCarta = new Map(carta.map((p) => [p.producto_id, p]))
  const favoritosVisibles = favoritos
    .map((f) => mapaCarta.get(f.producto_id) || f)
    .filter((p) => p.disponible !== false && (p.menu || 'carta') === menu)
    .slice(0, 10)

  function tocarProducto(p) {
    if (requiereSelector(p)) setSelector(p)
    else onSumar(p, null, [])
  }

  return (
    <section className="panel catalogo-pos" aria-label="Carta">
      <label className="filtro-buscar catalogo-buscar">
        Buscar producto
        <input
          ref={buscarRef}
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
          placeholder="Nombre o categoría…"
          autoComplete="off"
          data-testid="buscar-producto"
        />
      </label>

      {favoritosVisibles.length > 0 && !buscando && (
        <div className="favoritos-pos" data-testid="favoritos-pos">
          <h3 className="catalogo-seccion-titulo">Más vendidos</h3>
          <div className="grilla-favoritos">
            {favoritosVisibles.map((p) => (
              <button
                key={p.producto_id}
                type="button"
                className="fav-pos"
                disabled={ocupado}
                title={requiereSelector(p) ? `Elegir tamaño de ${p.nombre}` : `Agregar ${p.nombre}`}
                onClick={() => tocarProducto(p)}
              >
                <strong>{p.nombre}</strong>
                <span className="chico">
                  {requiereSelector(p) && (p.variantes || []).length
                    ? `desde ${pesos(precioDesde(p) ?? p.precio_clp)}`
                    : pesos(p.precio_clp)}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="carta-caja" data-testid="carta-caja">
        {menus.length > 1 && (
          <div className="chips-menu" role="tablist" aria-label="Menú" data-testid="chips-menu">
            {menus.map((id) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={menu === id}
                className={menu === id ? 'primario' : ''}
                onClick={() => elegirMenu(id)}
                data-testid={`menu-${id}`}
              >
                {ETIQUETA_MENU[id] || id}
              </button>
            ))}
          </div>
        )}

        {!buscando && (
          <div className="chips-categoria" role="tablist" aria-label="Categorías" data-testid="chips-categoria">
            <button
              type="button"
              role="tab"
              aria-selected={!categoria}
              className={!categoria ? 'primario' : ''}
              onClick={() => setCategoria('')}
            >
              Todas
            </button>
            {categorias.map((cat) => (
              <button
                key={cat.id}
                type="button"
                role="tab"
                aria-selected={categoria === cat.id}
                className={categoria === cat.id ? 'primario' : ''}
                onClick={() => setCategoria(cat.id)}
              >
                {cat.titulo}
              </button>
            ))}
          </div>
        )}

        {buscando && (
          <p className="chico">
            {base.length === 0 ? 'Ningún producto coincide.' : `${base.length} coincidencia${base.length === 1 ? '' : 's'}`}
          </p>
        )}

        <div className="grilla-carta grilla-carta-abierta" data-testid={buscando ? 'resultados-busqueda' : 'grilla-productos'}>
          {base.map((p) => (
            <TarjetaProducto
              key={p.producto_id}
              producto={p}
              carrito={carrito}
              onSumar={onSumar}
              onRestar={onRestar}
              onAbrirSelector={() => setSelector(p)}
            />
          ))}
          {base.length === 0 && !buscando && (
            <p className="chico">Este local no tiene productos en su carta.</p>
          )}
        </div>
      </div>

      {selector && (
        <SelectorProducto
          producto={selector}
          carrito={carrito}
          onSumar={onSumar}
          onRestar={onRestar}
          onCerrar={() => setSelector(null)}
        />
      )}
    </section>
  )
}

function TarjetaProducto({ producto, carrito, onSumar, onRestar, onAbrirSelector }) {
  const n = cantidadEnCarrito(carrito, producto.producto_id)
  const necesita = requiereSelector(producto)
  const extras = producto.modificadores || []
  const variantes = producto.variantes || []

  // Productos con solo extras (sin tamaños): se pueden sumar en 1 toque con extras vacíos,
  // o abrir selector. Si hay tamaños, siempre abrir selector.
  if (variantes.length > 0) {
    return (
      <div className={`producto-carta ${n > 0 ? 'ocupada' : ''}`} data-testid={`producto-${producto.producto_id}`}>
        <button
          type="button"
          className="producto-sumar"
          onClick={onAbrirSelector}
          aria-label={`Elegir el tamaño de ${producto.nombre}`}
        >
          <strong>{producto.nombre}</strong>
          <span className="chico">desde {pesos(precioDesde(producto))}</span>
          {n > 0 && <span className="badge-cant" aria-live="polite">{n}</span>}
        </button>
      </div>
    )
  }

  return (
    <div className={`producto-carta ${n > 0 ? 'ocupada' : ''}`} data-testid={`producto-${producto.producto_id}`}>
      <button
        type="button"
        className="producto-sumar"
        onClick={() => (necesita && extras.length > 0 ? onAbrirSelector() : onSumar(producto, null, []))}
        aria-label={`Agregar ${producto.nombre}`}
      >
        <strong>{producto.nombre}</strong>
        <span className="chico">{pesos(producto.precio_clp)}</span>
        {n > 0 && <span className="badge-cant" aria-live="polite">{n}</span>}
      </button>
      {n > 0 && !necesita && (
        <div className="cantidad-producto">
          <button type="button" className="btn-cant" onClick={() => onRestar(claveLinea(producto.producto_id))} aria-label={`Restar ${producto.nombre}`}>−</button>
          <span className="chico" aria-hidden="true">{n}</span>
          <button type="button" className="btn-cant" onClick={() => onSumar(producto, null, [])} aria-label={`Sumar ${producto.nombre}`}>+</button>
        </div>
      )}
    </div>
  )
}

/** Popover compacto: elegir tamaño y extras en 1–2 toques. */
export function SelectorProducto({ producto, carrito, onSumar, onRestar, onCerrar }) {
  const [elegidos, setElegidos] = useState([])
  const dialogoRef = useRef(null)
  const variantes = producto.variantes || []
  const extras = producto.modificadores || []
  const marcados = extras.filter((e) => elegidos.includes(e.modificador_id))
  const alternar = (id) => setElegidos((xs) => (xs.includes(id) ? xs.filter((x) => x !== id) : [...xs, id]))

  useEffect(() => {
    function onTecla(e) {
      if (e.key === 'Escape') {
        e.preventDefault()
        onCerrar()
      }
    }
    window.addEventListener('keydown', onTecla)
    return () => window.removeEventListener('keydown', onTecla)
  }, [onCerrar])

  function sumarVariante(v) {
    onSumar(producto, v, marcados)
    onCerrar()
  }

  function sumarSimple() {
    onSumar(producto, null, marcados)
    onCerrar()
  }

  return (
    <div className="pos-modal-fondo" role="presentation" onClick={onCerrar}>
      <div
        className="pos-modal"
        role="dialog"
        aria-modal="true"
        aria-label={`Opciones de ${producto.nombre}`}
        ref={dialogoRef}
        data-testid={`selector-${producto.producto_id}`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="pos-modal-cabecera">
          <h3>{producto.nombre}</h3>
          <button type="button" className="btn-cant" onClick={onCerrar} aria-label="Cerrar">✕</button>
        </div>
        {variantes.length > 0 ? (
          <div className="tamanos" role="group" aria-label={`Tamaños de ${producto.nombre}`} data-testid={`tamanos-${producto.producto_id}`}>
            {variantes.map((v) => {
              const nv = cantidadEnCarritoVariante(carrito, producto.producto_id, v.variante_id, marcados)
              const precio = v.precio_clp + marcados.reduce((s, e) => s + e.precio_extra_clp, 0)
              return (
                <button
                  key={v.variante_id}
                  type="button"
                  className="primario pos-opcion-toque"
                  onClick={() => sumarVariante(v)}
                  data-testid={`tamano-${producto.producto_id}-${v.variante_id}`}
                >
                  {v.nombre} · {pesos(precio)}{nv > 0 ? ` (${nv})` : ''}
                </button>
              )
            })}
          </div>
        ) : (
          <button type="button" className="primario pos-opcion-toque" onClick={sumarSimple}>
            Agregar · {pesos(producto.precio_clp + marcados.reduce((s, e) => s + e.precio_extra_clp, 0))}
          </button>
        )}
        {extras.length > 0 && (
          <div className="fila" role="group" aria-label={`Extras de ${producto.nombre}`} style={{ flexWrap: 'wrap', gap: '.3rem' }} data-testid={`extras-${producto.producto_id}`}>
            {extras.map((e) => (
              <button
                key={e.modificador_id}
                type="button"
                className="btn-cant"
                aria-pressed={elegidos.includes(e.modificador_id)}
                style={elegidos.includes(e.modificador_id) ? { fontWeight: 700, outline: '2px solid currentColor' } : undefined}
                onClick={() => alternar(e.modificador_id)}
                data-testid={`extra-${producto.producto_id}-${e.modificador_id}`}
              >
                {e.nombre}{e.precio_extra_clp > 0 ? ` +${pesos(e.precio_extra_clp)}` : ''}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
