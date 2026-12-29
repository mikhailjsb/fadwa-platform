'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../lib/api.js'
import { olvidarAmbito } from '../../lib/ambito.js'
import { configurarFormato, FORMATO_CHILE, numero, pesos } from '../../lib/formato.js'
import { mensajeError } from '../../lib/mensajes.js'

const BASE = '/cafeteria/formato'

const PRESETS = [
  ['chile', 'Chile (recomendado)', 'Pesos sin decimales, coma decimal y punto de miles. Los archivos usan «;» y coma decimal: Excel en español los abre bien.', FORMATO_CHILE],
  ['internacional', 'Internacional (punto decimal)', 'Punto decimal y coma de miles. Los archivos usan «,» y punto decimal.',
    { ...FORMATO_CHILE, decimal_pantalla: '.', miles_pantalla: ',', archivo_separador: ',', archivo_decimal: '.' }],
]

const IGUALES = (a, b) => Object.keys(FORMATO_CHILE).every((k) => a[k] === b[k])
const NOMBRE_SEP = { ',': 'coma ( , )', '.': 'punto ( . )', ' ': 'espacio', '': 'ninguno', ';': 'punto y coma ( ; )', '\t': 'tabulación' }

/** Ejemplo de una línea de archivo con el formato elegido (lo que verá Excel). */
function lineaDeArchivo(f) {
  const dec = (n) => String(n).replace('.', f.archivo_decimal)
  const sep = f.archivo_separador === '\t' ? '→' : f.archivo_separador
  return ['Café latte', dec(1.5), dec(2500)].join(sep)
}

function Selector({ etiqueta, valor, opciones, onCambio, ayuda, desactivado, id }) {
  return (
    <label>{etiqueta}
      <select value={valor} disabled={desactivado} onChange={(e) => onCambio(e.target.value)} data-testid={id}>
        {opciones.map((o) => <option key={o} value={o}>{NOMBRE_SEP[o] ?? o}</option>)}
      </select>
      {ayuda && <span className="chico">{ayuda}</span>}
    </label>
  )
}

/**
 * Formato de números y moneda: cómo se ven los montos y las cantidades, y cómo salen los archivos descargables (CSV).
 * Cambiarlo no toca ningún monto guardado, solo cómo se escribe y se lee.
 */
export function PanelFormato({ puedeEditar }) {
  const [guardado, setGuardado] = useState(null)
  const [f, setF] = useState(null)
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  const [ocupado, setOcupado] = useState(false)

  const cargar = useCallback(async () => {
    try {
      const r = await api(BASE)
      if (r.estado === 200) { setGuardado(r.datos); setF(r.datos) } else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch { setAviso({ tipo: 'error', texto: 'Sin conexión con el sistema.' }) }
  }, [])
  useEffect(() => { cargar() }, [cargar])

  if (!f) return <section className="panel"><h2>Formato y moneda</h2>{aviso.texto ? <div className="aviso error" role="alert">{aviso.texto}</div> : <p className="chico">Cargando…</p>}</section>

  const cambiar = (clave) => (valor) => setF((x) => ({ ...x, [clave]: clave === 'moneda_decimales' ? Number(valor) : clave === 'simbolo_antes' ? valor === 'antes' : valor }))
  const conflicto = f.decimal_pantalla === f.miles_pantalla
    ? 'El separador decimal y el de miles no pueden ser el mismo.'
    : f.archivo_separador === f.archivo_decimal
      ? 'En los archivos, el separador de campos y el decimal no pueden ser el mismo: las cifras se partirían en dos columnas.'
      : /^[A-Za-z]{3}$/.test(f.moneda_codigo) ? (f.moneda_simbolo.trim() ? '' : 'Falta el símbolo de la moneda.') : 'El código de moneda son 3 letras (por ejemplo CLP).'
  const sucio = !IGUALES(f, guardado)

  async function guardar() {
    setOcupado(true)
    try {
      const r = await api(BASE, { metodo: 'PUT', cuerpo: { ...f, moneda_codigo: f.moneda_codigo.toUpperCase(), moneda_simbolo: f.moneda_simbolo.trim() } })
      if (r.estado === 200) {
        setGuardado(r.datos); setF(r.datos)
        configurarFormato(r.datos); olvidarAmbito()
        setAviso({ tipo: 'ok', texto: 'Formato guardado. Ya se ve así en toda la plataforma y en los archivos que descargues desde ahora.' })
      } else setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
    } catch { setAviso({ tipo: 'error', texto: 'Sin conexión: no se guardó.' }) }
    setOcupado(false)
  }

  const soloLectura = !puedeEditar
  return (
    <div className="bloque" data-testid="panel-formato">
      <section className="panel">
        <h2>Formato y moneda</h2>
        <p className="chico">Cómo se escriben los montos y las cantidades, y cómo salen los archivos que descargas (CSV). Cambiarlo <strong>no modifica ningún monto guardado</strong>: solo cómo se ven y se leen.
          {soloLectura && ' Solo administración y gerencia pueden cambiarlo.'}</p>
        {aviso.texto && <div className={`aviso ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {!soloLectura && (
          <div className="fila" role="group" aria-label="Configuraciones listas">
            {PRESETS.map(([id, nombre, ayuda, valores]) => (
              <button key={id} type="button" className={IGUALES(f, valores) ? 'primario' : ''} title={ayuda} onClick={() => setF({ ...valores })} data-testid={`preset-${id}`}>{nombre}</button>
            ))}
          </div>
        )}
      </section>

      <section className="panel">
        <h3>En pantalla</h3>
        <div className="fila-campos">
          <Selector id="decimal" etiqueta="Separador decimal" valor={f.decimal_pantalla} opciones={[',', '.']} onCambio={cambiar('decimal_pantalla')} desactivado={soloLectura} />
          <Selector id="miles" etiqueta="Separador de miles" valor={f.miles_pantalla} opciones={['.', ',', ' ', '']} onCambio={cambiar('miles_pantalla')} desactivado={soloLectura} />
          <label>Código de moneda
            <input value={f.moneda_codigo} maxLength={3} disabled={soloLectura} onChange={(e) => cambiar('moneda_codigo')(e.target.value.toUpperCase())} data-testid="moneda-codigo" />
          </label>
          <label>Símbolo
            <input value={f.moneda_simbolo} maxLength={4} disabled={soloLectura} onChange={(e) => cambiar('moneda_simbolo')(e.target.value)} data-testid="moneda-simbolo" />
          </label>
          <label>Decimales de la moneda
            <select value={f.moneda_decimales} disabled={soloLectura} onChange={(e) => cambiar('moneda_decimales')(e.target.value)} data-testid="moneda-decimales">
              <option value={0}>0 (pesos chilenos)</option><option value={1}>1</option><option value={2}>2</option>
            </select>
          </label>
          <label>Símbolo
            <select value={f.simbolo_antes ? 'antes' : 'despues'} disabled={soloLectura} onChange={(e) => cambiar('simbolo_antes')(e.target.value)} data-testid="simbolo-posicion">
              <option value="antes">Antes del monto ($1.500)</option><option value="despues">Después del monto (1.500 $)</option>
            </select>
          </label>
        </div>
        <p data-testid="ejemplo-pantalla">Así se verá: <strong>{pesos(1234567, f)}</strong> · <strong>{pesos(-4500, f)}</strong> · cantidades <strong>{numero(1234.5, 2, f)}</strong> kg</p>
      </section>

      <section className="panel">
        <h3>En los archivos descargables (CSV)</h3>
        <div className="fila-campos">
          <Selector id="archivo-separador" etiqueta="Separador de campos" valor={f.archivo_separador} opciones={[';', ',', '\t']} onCambio={cambiar('archivo_separador')} desactivado={soloLectura}
            ayuda="Excel en español de Chile espera punto y coma." />
          <Selector id="archivo-decimal" etiqueta="Separador decimal" valor={f.archivo_decimal} opciones={[',', '.']} onCambio={cambiar('archivo_decimal')} desactivado={soloLectura}
            ayuda="Sin separador de miles: así Excel lo toma como número." />
        </div>
        <p className="chico">Una línea del archivo quedará así: <code data-testid="ejemplo-archivo">{lineaDeArchivo(f)}</code></p>
        <p className="chico">Los archivos Excel (.xlsx) y PDF no dependen de esto: Excel muestra los números según la configuración regional del computador.</p>
      </section>

      {!soloLectura && (
        <div className="fila">
          <button type="button" className="primario" disabled={ocupado || !!conflicto || !sucio} onClick={guardar} data-testid="guardar-formato">Guardar formato</button>
          <button type="button" disabled={ocupado || !sucio} onClick={() => setF(guardado)}>Descartar cambios</button>
          {conflicto && <span className="alerta chico" role="alert">{conflicto}</span>}
        </div>
      )}
    </div>
  )
}
