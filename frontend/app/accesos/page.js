'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, ApiCaida } from '../../lib/api.js'
import { avisoSegundoFactor, textoAcceso } from '../../lib/cuenta.js'
import { mensajeError } from '../../lib/mensajes.js'
import { Barra, useAmbito } from '../../lib/ambito.js'

// Quién puede usar qué en la cafetería: un rol por local (o todos los locales). Solo administración de plataforma.
export default function Accesos() {
  const { ambito, salir } = useAmbito()
  const [datos, setDatos] = useState(null)
  const [aviso, setAviso] = useState({ tipo: '', texto: '' })
  const [form, setForm] = useState({ usuario_id: '', rol: '', sucursal_id: '' })
  const [ocupado, setOcupado] = useState(false)

  const cargar = useCallback(async () => {
    try {
      const r = await api('/accesos')
      if (r.estado === 401) return (window.location.href = '/')
      if (r.estado === 403) return setAviso({ tipo: 'error', texto: 'Solo la administración de plataforma puede ver y cambiar los accesos.' })
      if (r.estado !== 200) return setAviso({ tipo: 'error', texto: mensajeError(r.estado, r.datos) })
      setDatos(r.datos)
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
    }
  }, [])
  useEffect(() => { cargar() }, [cargar])

  async function enviar(ruta, cuerpo, ok) {
    setOcupado(true)
    setAviso({ tipo: '', texto: '' })
    try {
      const r = await api(ruta, { metodo: 'POST', cuerpo })
      if (r.estado !== 200) return setAviso({ tipo: 'error', texto: typeof r.datos.detail === 'string' ? r.datos.detail : mensajeError(r.estado, r.datos) })
      setAviso({ tipo: 'ok', texto: r.datos.cambio ? ok : 'Ya estaba así: no hubo cambios.' })
      await cargar()
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.' })
    } finally {
      setOcupado(false)
    }
  }

  const cuerpo = () => ({ usuario_id: form.usuario_id, rol: form.rol, sucursal_id: form.sucursal_id || null })
  const cuentaElegida = datos && datos.cuentas.find((c) => c.id === form.usuario_id)
  const advertencia = datos ? avisoSegundoFactor(cuentaElegida, form.rol, datos.roles) : ''

  return (
    <>
      <Barra titulo="Accesos" ambito={ambito} salir={salir} />
      <main className="pagina">
        <h1 className="titulo-pantalla">Accesos</h1>
        <p className="chico" style={{ margin: '0 0 1rem' }}>Quién puede usar cada pantalla de la cafetería: un rol por local, o en todos los locales. Solo la administración de plataforma puede cambiarlo.</p>
        {aviso.texto && <div className={aviso.tipo === 'error' ? 'aviso error' : 'aviso'} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
        {datos && (
          <>
            <section className="panel" aria-labelledby="conceder">
              <h2 id="conceder">Dar un acceso</h2>
              <form onSubmit={(e) => { e.preventDefault(); enviar('/accesos', cuerpo(), 'Acceso concedido.') }} className="form-acceso">
                <label>Cuenta
                  <select value={form.usuario_id} onChange={(e) => setForm({ ...form, usuario_id: e.target.value })} required>
                    <option value="">Elegir…</option>
                    {datos.cuentas.map((c) => <option key={c.id} value={c.id}>{c.nombre} ({c.rol_cuenta})</option>)}
                  </select>
                </label>
                <label>Rol
                  <select value={form.rol} onChange={(e) => setForm({ ...form, rol: e.target.value })} required>
                    <option value="">Elegir…</option>
                    {datos.roles.map((r) => <option key={r.rol} value={r.rol}>{r.rol}{r.exige_segundo_factor ? ' · exige 2 pasos' : ''}</option>)}
                  </select>
                </label>
                <label>Local
                  <select value={form.sucursal_id} onChange={(e) => setForm({ ...form, sucursal_id: e.target.value })}>
                    <option value="">Todos los locales</option>
                    {datos.locales.map((l) => <option key={l.id} value={l.id}>{l.nombre}</option>)}
                  </select>
                </label>
                <button className="primario" disabled={ocupado || !form.usuario_id || !form.rol}>Conceder acceso</button>
              </form>
              {advertencia && <div className="aviso" role="status" style={{ marginTop: '.75rem', marginBottom: 0 }}>{advertencia}</div>}
              {datos.locales.length === 0 && <div className="aviso" style={{ marginTop: '.75rem', marginBottom: 0 }}>Aún no hay locales creados: «Todos los locales» funciona; para asignar uno concreto hay que crearlo primero.</div>}
            </section>
            <h2 style={{ margin: '1.5rem 0 .75rem' }}>Cuentas ({datos.cuentas.length})</h2>
            <div className="tarjetas">
              {datos.cuentas.map((c) => (
                <article key={c.id} className="tarjeta-cuenta" data-testid="cuenta">
                  <header>
                    <div><strong className="nombre-cuenta">{c.nombre}</strong><span className="chico">{c.rol_cuenta}</span></div>
                    <span className="insignias">
                      <span className={`insignia ${c.segundo_factor_activo ? 'ok' : 'pendiente'}`}>{c.segundo_factor_activo ? '2 pasos activo' : 'Sin 2 pasos'}</span>
                      {c.google_vinculado && <span className="insignia ok">Google</span>}
                    </span>
                  </header>
                  <div className="etiquetas">
                    {c.accesos.length === 0 && <span className="chico">Sin accesos a la cafetería</span>}
                    {c.accesos.map((a) => (
                      <span key={`${a.rol}-${a.sucursal_id}`} className="etiqueta" title={textoAcceso(a, datos.locales)}>
                        <span>{a.rol}{a.sucursal_id ? ` · ${(datos.locales.find((l) => l.id === a.sucursal_id) || { nombre: a.sucursal_id }).nombre}` : ''}</span>
                        <button className="quitar" disabled={ocupado} aria-label={`Quitar ${a.rol} a ${c.nombre}`} title="Quitar este acceso"
                          onClick={() => enviar('/accesos/retirar', { usuario_id: c.id, rol: a.rol, sucursal_id: a.sucursal_id }, 'Acceso retirado.')}>×</button>
                      </span>
                    ))}
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </main>
    </>
  )
}
