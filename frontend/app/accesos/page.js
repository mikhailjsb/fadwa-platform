'use client'

import { useCallback, useEffect, useState } from 'react'
import { api, ApiCaida } from '../../lib/api.js'
import { avisoSegundoFactor, textoAcceso } from '../../lib/cuenta.js'
import { mensajeError } from '../../lib/mensajes.js'

// Quién puede usar qué en la cafetería: un rol por local (o todos los locales). Solo administración de plataforma.
export default function Accesos() {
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
    <main className="panel" style={{ maxWidth: '60rem', margin: '1rem auto' }}>
      <header className="fila" style={{ justifyContent: 'space-between' }}>
        <h1>Accesos</h1>
        <span className="fila"><a href="/cuenta">Mi cuenta</a><a href="/caja">Volver</a></span>
      </header>
      {aviso.texto && <div className={aviso.tipo === 'error' ? 'aviso error' : 'aviso'} role={aviso.tipo === 'error' ? 'alert' : 'status'}>{aviso.texto}</div>}
      {datos && (
        <>
          <form onSubmit={(e) => { e.preventDefault(); enviar('/accesos', cuerpo(), 'Acceso concedido.') }} style={{ display: 'grid', gap: '.6rem', gridTemplateColumns: 'repeat(auto-fit, minmax(12rem, 1fr))', alignItems: 'end' }}>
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
            <button className="primario" disabled={ocupado || !form.usuario_id || !form.rol}>Conceder</button>
          </form>
          {advertencia && <div className="aviso" role="status">{advertencia}</div>}
          {datos.locales.length === 0 && <div className="aviso">Aún no hay locales creados: los accesos «Todos los locales» sí funcionan; para asignar un local concreto hay que crearlo primero.</div>}
          <table style={{ width: '100%', marginTop: '1rem' }}>
            <thead><tr><th>Cuenta</th><th>2 pasos</th><th>Google</th><th>Accesos</th></tr></thead>
            <tbody>
              {datos.cuentas.map((c) => (
                <tr key={c.id}>
                  <td><strong>{c.nombre}</strong><br /><span className="chico">{c.rol_cuenta}</span></td>
                  <td>{c.segundo_factor_activo ? 'Activo' : 'No'}</td>
                  <td>{c.google_vinculado ? 'Vinculado' : '—'}</td>
                  <td>
                    {c.accesos.length === 0 && <span className="chico">Sin accesos a la cafetería</span>}
                    {c.accesos.map((a) => (
                      <span key={`${a.rol}-${a.sucursal_id}`} className="fila" style={{ display: 'inline-flex', gap: '.3rem', margin: '.15rem .4rem .15rem 0' }}>
                        {textoAcceso(a, datos.locales)}
                        <button disabled={ocupado} onClick={() => enviar('/accesos/retirar', { usuario_id: c.id, rol: a.rol, sucursal_id: a.sucursal_id }, 'Acceso retirado.')} aria-label={`Quitar ${a.rol}`}>Quitar</button>
                      </span>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </main>
  )
}
