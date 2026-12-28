'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api, ApiCaida, urlApi } from '../../lib/api.js'
import { AVISO_2FA_REQUERIDO, codigoValido } from '../../lib/cuenta.js'
import { mensajeError } from '../../lib/mensajes.js'
import { pantallaInicial } from '../../lib/roles.js'

export default function Cuenta() {
  const router = useRouter()
  const [alta, setAlta] = useState(null)
  const [codigo, setCodigo] = useState('')
  const [clave, setClave] = useState('')
  const [listo, setListo] = useState(false)
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [requerido, setRequerido] = useState(false)
  const [estado2fa, setEstado2fa] = useState(null)
  const [codigosRespaldo, setCodigosRespaldo] = useState(null)
  const [roles, setRoles] = useState([])
  const [claveActual, setClaveActual] = useState('')
  const [claveNueva, setClaveNueva] = useState('')
  const [claveConfirm, setClaveConfirm] = useState('')

  useEffect(() => { setRequerido(new URLSearchParams(window.location.search).get('requerido') === '1') }, [])

  async function cargarEstado() {
    const [e, yo] = await Promise.all([api('/cuenta/2fa/estado'), api('/cafeteria/yo')])
    if (e.estado === 200) setEstado2fa(e.datos)
    if (yo.estado === 200) setRoles(yo.datos.roles || [])
  }

  useEffect(() => { cargarEstado().catch(() => {}) }, [])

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
    setCodigosRespaldo(null)
    setListo(false)
  })

  const activar = (e) => { e.preventDefault(); ejecutar(async () => {
    const r = await api('/cuenta/2fa/activar', { metodo: 'POST', cuerpo: { codigo: codigo.trim() } })
    if (r.estado !== 200) return setAviso(r.datos.detail === 'código 2FA inválido' ? 'El código no coincide. Revisa la hora del teléfono y vuelve a intentar.' : mensajeError(r.estado, r.datos))
    setListo(true)
    setAlta(null)
    setCodigosRespaldo(r.datos.codigos_respaldo || [])
    await cargarEstado()
  }) }

  const regenerar = () => ejecutar(async () => {
    const r = await api('/cuenta/2fa/codigos-respaldo', { metodo: 'POST', cuerpo: { clave } })
    if (r.estado === 401) return setAviso('Escribe tu clave actual para regenerar los códigos.')
    if (r.estado !== 200) return setAviso(mensajeError(r.estado, r.datos))
    setCodigosRespaldo(r.datos.codigos_respaldo || [])
    await cargarEstado()
  })

  const desactivar = () => ejecutar(async () => {
    const r = await api('/cuenta/2fa', { metodo: 'DELETE', cuerpo: { clave } })
    if (r.estado === 401) return setAviso('Escribe tu clave actual para desactivar.')
    if (r.estado === 403) return setAviso('Tu rol exige 2FA: usa «Rotar dispositivo» en lugar de desactivar.')
    if (r.estado !== 200) return setAviso(mensajeError(r.estado, r.datos))
    setListo(false)
    setCodigosRespaldo(null)
    await cargarEstado()
  })

  const cambiarClave = (e) => { e.preventDefault(); ejecutar(async () => {
    if (claveNueva.length < 12) return setAviso('La clave nueva debe tener al menos 12 caracteres.')
    if (claveNueva !== claveConfirm) return setAviso('La confirmación no coincide con la clave nueva.')
    const r = await api('/cuenta/clave', {
      metodo: 'POST',
      cuerpo: { clave_actual: claveActual, clave_nueva: claveNueva },
    })
    if (r.estado !== 200) return setAviso(mensajeError(r.estado, r.datos))
    setClaveActual('')
    setClaveNueva('')
    setClaveConfirm('')
    setAviso('Clave actualizada. Se cerraron las demás sesiones.')
  }) }

  async function copiar(texto) {
    try {
      await navigator.clipboard.writeText(texto)
      setAviso('Copiado al portapapeles.')
    } catch {
      setAviso('No se pudo copiar automáticamente; selecciónalo a mano.')
    }
  }

  async function salir() {
    window.localStorage.removeItem('fadwa-ambito')
    await api('/sesion', { metodo: 'DELETE' }).catch(() => {})
    router.replace('/')
  }

  const activo = estado2fa?.activo === true
  const obligatorio = estado2fa?.obligatorio === true
  const destino = pantallaInicial(roles)

  return (
    <main className="ingreso panel cuenta-ancha" style={{ width: 'min(980px, calc(100% - 2rem))' }} data-testid="cuenta-panel">
      <img className="logo-ingreso" src="/logo-fadwa.png" alt="Cafetería Fadwa" width="110" height="122" />
      <h1>Mi cuenta</h1>
      <p className="chico centro" style={{ display: 'flex', justifyContent: 'center', gap: '.5rem', flexWrap: 'wrap' }}>
        Verificación en dos pasos
        {estado2fa && (
          <span className={`badge-2fa ${activo ? 'activo' : 'inactivo'}`} data-testid="badge-2fa">
            Google Authenticator: {activo ? 'Activo' : 'Inactivo'}
          </span>
        )}
      </p>
      <div className="cuenta-columnas">
      <div className="cuenta-col">
      {requerido && !activo && !listo && <div className="aviso" role="status" data-testid="aviso-2fa-requerido">{AVISO_2FA_REQUERIDO}</div>}
      {aviso && <div className={`aviso ${aviso.includes('actualizada') || aviso.includes('Copiado') ? '' : 'error'}`} role={aviso.includes('actualizada') || aviso.includes('Copiado') ? 'status' : 'alert'}>{aviso}</div>}
      {listo && !codigosRespaldo && <div className="aviso" role="status">Listo: la verificación en dos pasos quedó activa.</div>}

      {codigosRespaldo && (
        <div className="panel" style={{ padding: '1rem' }} data-testid="codigos-respaldo">
          <h2 style={{ fontSize: '1.1rem' }}>Códigos de respaldo</h2>
          <p className="chico alerta">Guárdalos ahora; no volverán a mostrarse.</p>
          <div className="codigos-respaldo">
            {codigosRespaldo.map((c) => <code key={c}>{c}</code>)}
          </div>
          <div className="fila" style={{ marginTop: '.7rem' }}>
            <button type="button" onClick={() => copiar(codigosRespaldo.join('\n'))}>Copiar códigos</button>
            <button type="button" onClick={() => setCodigosRespaldo(null)}>Ya los guardé</button>
          </div>
        </div>
      )}

      {!alta && !codigosRespaldo && (
        <div style={{ display: 'grid', gap: '.8rem' }}>
          {!activo && (
            <>
              <p>Necesitas Google Authenticator (u otra app TOTP). Los roles de administración, gerencia y finanzas la exigen para operar.</p>
              <ol className="pasos" data-testid="pasos-2fa">
                <li>Abre Google Authenticator en tu teléfono.</li>
                <li>Pulsa «Activar» y escanea el código QR.</li>
                <li>Escribe el código de 6 dígitos y confirma. Guarda los 8 códigos de respaldo.</li>
              </ol>
              <label>Clave actual <span className="chico">(solo si ya tienes un autenticador y lo vas a reemplazar)</span>
                <input type="password" value={clave} onChange={(e) => setClave(e.target.value)} autoComplete="current-password" />
              </label>
              <button className="primario" onClick={iniciar} disabled={ocupado}>Activar verificación en dos pasos</button>
            </>
          )}
          {activo && (
            <>
              <p className="chico">Códigos de respaldo restantes: <strong data-testid="respaldo-restantes">{estado2fa?.codigos_respaldo_restantes ?? 0}</strong></p>
              <label>Clave actual (para regenerar o desactivar)
                <input type="password" value={clave} onChange={(e) => setClave(e.target.value)} autoComplete="current-password" />
              </label>
              <div className="fila" style={{ flexWrap: 'wrap' }}>
                <button type="button" onClick={regenerar} disabled={ocupado || !clave} title={!clave ? 'Escribe tu clave actual para regenerar' : undefined}>Regenerar códigos</button>
                {obligatorio ? (
                  <button type="button" onClick={iniciar} disabled={ocupado}>Rotar dispositivo</button>
                ) : (
                  <button type="button" className="peligro" onClick={desactivar} disabled={ocupado || !clave}>Desactivar 2FA</button>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {alta && (
        <form onSubmit={activar} style={{ display: 'grid', gap: '.8rem' }} data-testid="enrolar-2fa">
          <p>1. Escanea este código con Google Authenticator.</p>
          <img src={urlApi('/cuenta/2fa/qr') + '?v=' + encodeURIComponent(alta.secreto.slice(0, 4))} alt="Código QR para Google Authenticator" width="220" height="220" style={{ background: '#fff', padding: '.5rem', justifySelf: 'center' }} />
          <p className="chico">2. ¿No puedes escanear? Clave secreta: <code data-testid="secreto-2fa">{alta.secreto}</code></p>
          <button type="button" onClick={() => copiar(alta.secreto)}>Copiar clave</button>
          <label>3. Escribe el código de 6 dígitos que muestra la app
            <input value={codigo} onChange={(e) => setCodigo(e.target.value.replace(/\s+/g, '').slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required autoFocus />
          </label>
          <button className="primario" disabled={ocupado || !codigoValido(codigo)}>Confirmar y activar</button>
        </form>
      )}

      </div>
      <div className="cuenta-col">
      <form onSubmit={cambiarClave} style={{ display: 'grid', gap: '.8rem' }} data-testid="cambiar-clave">
        <h2 style={{ fontSize: '1.1rem', margin: 0 }}>Cambiar mi contraseña</h2>
        <label>Clave actual<input type="password" value={claveActual} onChange={(e) => setClaveActual(e.target.value)} autoComplete="current-password" required /></label>
        <label>Nueva contraseña (≥ 12 caracteres)<input type="password" value={claveNueva} onChange={(e) => setClaveNueva(e.target.value)} autoComplete="new-password" minLength={12} required /></label>
        <label>Confirmar nueva contraseña<input type="password" value={claveConfirm} onChange={(e) => setClaveConfirm(e.target.value)} autoComplete="new-password" minLength={12} required /></label>
        <button className="primario" disabled={ocupado}>Guardar nueva clave</button>
      </form>
      </div>
      </div>

      <p style={{ marginTop: '1rem', display: 'flex', gap: '1rem', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap' }}>
        {(activo || listo || !requerido) && <a href={destino || '/caja'} data-testid="ir-inicio">Ir al inicio</a>}
        <button type="button" onClick={salir}>Salir</button>
      </p>
    </main>
  )
}
