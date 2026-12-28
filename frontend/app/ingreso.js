'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api, ApiCaida, urlApi } from '../lib/api.js'
import { mensajeError } from '../lib/mensajes.js'
import { leerRetornoGoogle } from '../lib/google.js'
import { destinoTrasIngreso } from '../lib/cuenta.js'
import { pantallaInicial } from '../lib/roles.js'

const SITIO = (typeof process !== 'undefined' && process.env.NEXT_PUBLIC_SITE_URL) || 'https://cafeteriafadwa.com'

function normalizarTotp(texto) {
  return String(texto || '').replace(/\s+/g, '')
}

function normalizarRespaldo(texto) {
  const limpio = String(texto || '').toUpperCase().replace(/[^A-Z0-9]/g, '')
  if (limpio.length <= 4) return limpio
  return `${limpio.slice(0, 4)}-${limpio.slice(4, 8)}`
}

export default function Ingreso() {
  const router = useRouter()
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [verClave, setVerClave] = useState(false)
  const [totp, setTotp] = useState('')
  const [pideCodigo, setPideCodigo] = useState(false)
  const [pasoGoogle, setPasoGoogle] = useState(false)
  const [usarRespaldo, setUsarRespaldo] = useState(false)
  const [googleListo, setGoogleListo] = useState(false)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [lista, setLista] = useState(false)

  const pasoTotp = pideCodigo || pasoGoogle

  async function irAlInicio(sesion) {
    const yo = await api('/cafeteria/yo')
    if (!sesion && yo.estado !== 200) sesion = (await api('/sesion')).datos
    router.push(destinoTrasIngreso(sesion, pantallaInicial(yo.estado === 200 ? yo.datos.roles : [])))
  }

  useEffect(() => {
    setLista(true)
    const retorno = leerRetornoGoogle(window.location.search)
    const params = new URLSearchParams(window.location.search)
    setPasoGoogle(retorno.pideTotp || params.get('paso') === 'totp_google')
    if (retorno.aviso) setError(retorno.aviso)
    api('/auth/google/estado').then((r) => setGoogleListo(r.estado === 200 && r.datos.configurado === true)).catch(() => {})
    if (!retorno.aviso && !retorno.pideTotp && params.get('paso') !== 'totp_google') {
      api('/cafeteria/yo').then(async (r) => {
        if (r.estado === 200) return router.push(pantallaInicial(r.datos.roles))
        const s = await api('/sesion')
        if (s.estado === 200 && s.datos.mfa_pendiente === true) router.replace('/cuenta?requerido=1')
      }).catch(() => {})
    }
  }, [router])

  function cambiarTotp(valor) {
    setTotp(usarRespaldo ? normalizarRespaldo(valor) : normalizarTotp(valor).replace(/\D/g, '').slice(0, 6))
  }

  async function entrar(e) {
    e.preventDefault()
    setOcupado(true)
    setError('')
    try {
      const codigo = usarRespaldo ? normalizarRespaldo(totp) : normalizarTotp(totp)
      if (pasoGoogle) {
        const r = await api('/auth/google/totp', { metodo: 'POST', cuerpo: { codigo } })
        if (r.estado === 200) return await irAlInicio()
        setError(r.estado === 401 && r.datos.detail === 'login_google_expirado' ? 'El intento venció. Vuelve a entrar con Google.' : mensajeError(r.estado, r.datos))
        return
      }
      const cuerpo = { usuario, clave }
      if (pideCodigo) cuerpo.totp = codigo
      const r = await api('/sesion', { metodo: 'POST', cuerpo })
      if (r.estado === 200) return await irAlInicio(r.datos)
      if (r.estado === 401 && r.datos.detail === 'codigo_totp_requerido') {
        setPideCodigo(true)
        setUsarRespaldo(false)
        setTotp('')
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

  function otraCuenta() {
    setPideCodigo(false)
    setPasoGoogle(false)
    setUsarRespaldo(false)
    setTotp('')
    setClave('')
    setError('')
    if (typeof window !== 'undefined' && window.location.search) {
      router.replace('/login')
    }
  }

  return (
    <main className={`ingreso panel${pasoTotp ? ' ingreso-totp' : ''}`} data-testid="login-panel">
      <img className="logo-ingreso" src="/logo-fadwa.png" alt="" width="150" height="166" />
      <h1>Cafetería Fadwa</h1>
      {!pasoTotp && <p className="chico centro">Plataforma del equipo · caja, cocina, bodega y gestión</p>}
      {error && <div className="aviso error" role="alert">{error}</div>}

      {pasoTotp ? (
        <form onSubmit={entrar} style={{ display: 'grid', gap: '.8rem' }} data-testid="paso-totp-google">
          <div className="totp-icono" aria-hidden="true">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6l7-3z" stroke="currentColor" strokeWidth="1.8" fill="currentColor" fillOpacity=".12"/>
              <path d="M9.5 12.2l1.8 1.8 3.4-3.6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </div>
          <h2 style={{ textAlign: 'center', fontSize: '1.25rem', margin: 0 }}>Google Authenticator</h2>
          <p className="chico centro">
            {usarRespaldo
              ? 'Ingresa uno de tus códigos de respaldo (XXXX-XXXX). Cada código solo sirve una vez.'
              : 'Abre Google Authenticator e ingresa el código de 6 dígitos'}
          </p>
          <label>
            {usarRespaldo ? 'Código de respaldo' : 'Código de 6 dígitos'}
            <input
              className={usarRespaldo ? '' : 'totp-digitos'}
              value={totp}
              onChange={(e) => cambiarTotp(e.target.value)}
              onPaste={(e) => {
                e.preventDefault()
                cambiarTotp(e.clipboardData.getData('text'))
              }}
              inputMode={usarRespaldo ? 'text' : 'numeric'}
              autoComplete="one-time-code"
              pattern={usarRespaldo ? '[A-Za-z0-9]{4}-?[A-Za-z0-9]{4}' : '[0-9]{6}'}
              maxLength={usarRespaldo ? 9 : 6}
              required
              autoFocus
              data-testid="input-totp"
            />
          </label>
          <button className="primario" disabled={ocupado || !lista} data-testid="confirmar-totp">
            {ocupado ? 'Verificando…' : 'Confirmar'}
          </button>
          <button type="button" onClick={() => { setUsarRespaldo((v) => !v); setTotp('') }} data-testid="toggle-respaldo">
            {usarRespaldo ? 'Usar código de Authenticator' : 'Usar código de respaldo'}
          </button>
          <button type="button" onClick={otraCuenta} data-testid="usar-otra-cuenta">← Usar otra cuenta</button>
        </form>
      ) : (
        <form onSubmit={entrar} style={{ display: 'grid', gap: '.8rem' }}>
          <label>Usuario<input value={usuario} onChange={(e) => setUsuario(e.target.value)} autoComplete="username" required /></label>
          {/* El botón queda fuera de la etiqueta: si no, el campo se llama «Clave Mostrar clave» para un lector de pantalla y para las pruebas. */}
          <div className="campo-clave">
            <label>Clave
              <input
                type={verClave ? 'text' : 'password'}
                value={clave}
                onChange={(e) => setClave(e.target.value)}
                autoComplete="current-password"
                required
              />
            </label>
            <button type="button" className="ojo" onClick={() => setVerClave((v) => !v)} aria-label={verClave ? 'Ocultar clave' : 'Mostrar clave'} data-testid="toggle-clave">
              {verClave ? 'Ocultar' : 'Ver'}
            </button>
          </div>
          <button className="primario" disabled={ocupado || !lista}>{ocupado ? 'Ingresando…' : 'Ingresar'}</button>
        </form>
      )}

      {googleListo && !pasoTotp && (
        <>
          <div className="separador"><span>o</span></div>
          <a className="boton boton-google" href={urlApi('/auth/google')} data-testid="entrar-con-google">Entrar con Google</a>
        </>
      )}
      <a className="volver-sitio" href={SITIO.endsWith('/') ? SITIO : `${SITIO}/`}>← Volver al sitio de la cafetería</a>
    </main>
  )
}
