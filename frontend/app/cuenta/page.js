'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api, ApiCaida, urlApi } from '../../lib/api.js'
import { AVISO_2FA_REQUERIDO, codigoValido } from '../../lib/cuenta.js'
import { mensajeError } from '../../lib/mensajes.js'

// Verificación en dos pasos (TOTP). Los roles con privilegio (administración, gerencia, finanzas…) no operan sin ella.
export default function Cuenta() {
  const router = useRouter()
  const [alta, setAlta] = useState(null)
  const [codigo, setCodigo] = useState('')
  const [clave, setClave] = useState('')
  const [listo, setListo] = useState(false)
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [requerido, setRequerido] = useState(false)
  useEffect(() => { setRequerido(new URLSearchParams(window.location.search).get('requerido') === '1') }, [])

  async function ejecutar(fn) {
    setOcupado(true)
    setAviso('')
    try {
      await fn()
    } catch (e) {
      setAviso(e instanceof ApiCaida ? 'No hay conexión con el sistema.' : 'Error inesperado.')
    } finally {
      setOcupado(false)
    }
  }

  const iniciar = () => ejecutar(async () => {
    const r = await api('/cuenta/2fa', { metodo: 'POST', cuerpo: clave ? { clave } : undefined })
    if (r.estado === 401 && String(r.datos.detail || '').includes('clave actual')) return setAviso('Ya tienes un autenticador activo. Para reemplazarlo escribe tu clave actual.')
    if (r.estado !== 200) return setAviso(mensajeError(r.estado, r.datos))
    setAlta(r.datos)
  })

  const activar = (e) => { e.preventDefault(); ejecutar(async () => {
    const r = await api('/cuenta/2fa/activar', { metodo: 'POST', cuerpo: { codigo: codigo.trim() } })
    if (r.estado !== 200) return setAviso(r.datos.detail === 'código 2FA inválido' ? 'El código no coincide. Revisa la hora del teléfono y vuelve a intentar.' : mensajeError(r.estado, r.datos))
    setListo(true)
    setAlta(null)
  }) }

  async function salir() {
    window.localStorage.removeItem('fadwa-ambito')
    await api('/sesion', { metodo: 'DELETE' }).catch(() => {})
    router.replace('/')
  }

  return (
    <main className="ingreso panel">
      <img className="logo-ingreso" src="/logo-fadwa.png" alt="Cafetería Fadwa" width="110" height="122" />
      <h1>Mi cuenta</h1>
      <p className="chico">Verificación en dos pasos</p>
      {requerido && !listo && <div className="aviso" role="status" data-testid="aviso-2fa-requerido">{AVISO_2FA_REQUERIDO}</div>}
      {aviso && <div className="aviso error" role="alert">{aviso}</div>}
      {listo && <div className="aviso" role="status">Listo: la verificación en dos pasos quedó activa. Ya puedes operar con tus roles.</div>}
      {!alta && !listo && (
        <div style={{ display: 'grid', gap: '.8rem' }}>
          <p>Necesitas una app de autenticación (Google Authenticator, Microsoft Authenticator, Authy). Los roles de administración, gerencia y finanzas la exigen para operar.</p>
          <ol className="pasos" data-testid="pasos-2fa">
            <li>Abre la app de autenticación en tu teléfono.</li>
            <li>Pulsa «Activar» y escanea el código QR que aparece.</li>
            <li>Escribe el código de 6 dígitos y confirma. Después podrás entrar a todas tus pantallas.</li>
          </ol>
          <label>Clave actual <span className="chico">(solo si ya tienes un autenticador y lo vas a reemplazar)</span>
            <input type="password" value={clave} onChange={(e) => setClave(e.target.value)} autoComplete="current-password" />
          </label>
          <button className="primario" onClick={iniciar} disabled={ocupado}>Activar verificación en dos pasos</button>
        </div>
      )}
      {alta && (
        <form onSubmit={activar} style={{ display: 'grid', gap: '.8rem' }}>
          <p>1. Escanea este código con la app.</p>
          <img src={urlApi('/cuenta/2fa/qr') + '?v=' + encodeURIComponent(alta.secreto.slice(0, 4))} alt="Código QR para tu app de autenticación" width="220" height="220" style={{ background: '#fff', padding: '.5rem', justifySelf: 'center' }} />
          <p className="chico">¿No puedes escanear? Escribe esta clave en la app: <code data-testid="secreto-2fa">{alta.secreto}</code></p>
          <label>2. Escribe el código de 6 dígitos que muestra la app
            <input value={codigo} onChange={(e) => setCodigo(e.target.value)} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required autoFocus />
          </label>
          <button className="primario" disabled={ocupado || !codigoValido(codigo)}>Confirmar y activar</button>
        </form>
      )}
      <p style={{ marginTop: '1rem', display: 'flex', gap: '1rem', justifyContent: 'space-between', alignItems: 'center' }}>
        {/* Mientras el 2FA sea obligatorio y no esté activo, el servidor responde 403 en el resto: no se ofrecen enlaces que fallan. */}
        {(listo || !requerido) && <><a href="/caja">Ir a la caja</a><a href="/accesos">Accesos</a></>}
        <button onClick={salir}>Salir</button>
      </p>
    </main>
  )
}
