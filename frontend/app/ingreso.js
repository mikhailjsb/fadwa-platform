'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api, ApiCaida, urlApi } from '../lib/api.js'
import { mensajeError } from '../lib/mensajes.js'
import { leerRetornoGoogle } from '../lib/google.js'
import { destinoTrasIngreso } from '../lib/cuenta.js'
import { pantallaInicial } from '../lib/roles.js'

export default function Ingreso() {
  const router = useRouter()
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [totp, setTotp] = useState('')
  const [pideCodigo, setPideCodigo] = useState(false)
  const [pasoGoogle, setPasoGoogle] = useState(false)
  const [googleListo, setGoogleListo] = useState(false)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  // Hasta que la página termina de cargar el botón está desactivado: un envío antes de tiempo sería un GET nativo con la clave en la URL.
  const [lista, setLista] = useState(false)

  async function irAlInicio(sesion) {
    const yo = await api('/cafeteria/yo')
    // Ingreso con Google: no hay cuerpo de sesión; si falta activar el 2FA, GET /sesion lo declara (mfa_pendiente).
    if (!sesion && yo.estado !== 200) sesion = (await api('/sesion')).datos
    router.push(destinoTrasIngreso(sesion, pantallaInicial(yo.estado === 200 ? yo.datos.roles : [])))
  }

  useEffect(() => {
    setLista(true)
    const retorno = leerRetornoGoogle(window.location.search)
    setPasoGoogle(retorno.pideTotp)
    if (retorno.aviso) setError(retorno.aviso)
    api('/auth/google/estado').then((r) => setGoogleListo(r.estado === 200 && r.datos.configurado === true)).catch(() => {})
    // Al volver de Google con sesión ya abierta, se entra directo a la pantalla del rol.
    if (!retorno.aviso && !retorno.pideTotp) {
      // Sesión abierta (p. ej. recién llegado de Google): a su pantalla, o a activar el 2FA si lo exige y aún no lo tiene.
      api('/cafeteria/yo').then(async (r) => {
        if (r.estado === 200) return router.push(pantallaInicial(r.datos.roles))
        const s = await api('/sesion')
        if (s.estado === 200 && s.datos.mfa_pendiente === true) router.replace('/cuenta?requerido=1')
      }).catch(() => {})
    }
  }, [router])

  async function entrar(e) {
    e.preventDefault()
    setOcupado(true)
    setError('')
    try {
      if (pasoGoogle) {
        const r = await api('/auth/google/totp', { metodo: 'POST', cuerpo: { codigo: totp } })
        if (r.estado === 200) return await irAlInicio()
        setError(r.estado === 401 && r.datos.detail === 'login_google_expirado' ? 'El intento venció. Vuelve a entrar con Google.' : mensajeError(r.estado, r.datos))
        return
      }
      const cuerpo = { usuario, clave }
      if (pideCodigo) cuerpo.totp = totp
      const r = await api('/sesion', { metodo: 'POST', cuerpo })
      if (r.estado === 200) return await irAlInicio(r.datos)
      if (r.estado === 401 && r.datos.detail === 'codigo_totp_requerido') {
        setPideCodigo(true)
        setError('')
        return
      }
      setError(mensajeError(r.estado, r.datos))
    } catch (err) {
      setError(err instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.')
    } finally {
      setOcupado(false)
    }
  }

  return (
    <main className="ingreso panel">
      <img className="logo-ingreso" src="/logo-fadwa.png" alt="" width="150" height="166" />
      <h1>Cafetería Fadwa</h1>
      <p className="chico centro">Plataforma del equipo · caja, cocina, bodega y gestión</p>
      {error && <div className="aviso error" role="alert">{error}</div>}
      <form onSubmit={entrar} style={{ display: 'grid', gap: '.8rem' }}>
        {pasoGoogle ? (
          <label>Código de verificación (6 dígitos) para tu cuenta de Google
            <input value={totp} onChange={(e) => setTotp(e.target.value)} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required autoFocus />
          </label>
        ) : (
          <>
            <label>Usuario<input value={usuario} onChange={(e) => setUsuario(e.target.value)} autoComplete="username" required /></label>
            <label>Clave<input type="password" value={clave} onChange={(e) => setClave(e.target.value)} autoComplete="current-password" required /></label>
            {pideCodigo && (
              <label>Código de verificación (6 dígitos)
                <input value={totp} onChange={(e) => setTotp(e.target.value)} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required autoFocus />
              </label>
            )}
          </>
        )}
        <button className="primario" disabled={ocupado || !lista}>{ocupado ? 'Ingresando…' : 'Ingresar'}</button>
      </form>
      {googleListo && !pasoGoogle && (
        <>
          <div className="separador"><span>o</span></div>
          <a className="boton boton-google" href={urlApi('/auth/google')} data-testid="entrar-con-google">Entrar con Google</a>
        </>
      )}
      <a className="volver-sitio" href="https://web-staging-91bf4c90.up.railway.app/">← Volver al sitio de la cafetería</a>
    </main>
  )
}
