// Cliente HTTP del front: solo habla con API_BASE_URL y jamás calcula negocio.
import { ClavesPendientes } from './claves.js'

const BASE = (process.env.API_BASE_URL || '/api').replace(/\/$/, '')

export class ApiCaida extends Error {}

/** Dirección completa de una ruta del servicio (para descargas con enlace). */
export function urlApi(ruta) {
  return BASE + ruta
}

const pendientes = new ClavesPendientes()

/** ocurrido: hora ISO en que se hizo la acción, si se guardó sin conexión y se envía después (RF-062, ADR-0018). */
export async function api(ruta, { metodo = 'GET', cuerpo, clave, ocurrido, multipart = false } = {}) {
  const cabeceras = {}
  // Con FormData el navegador pone el boundary; no forzar application/json.
  if (cuerpo !== undefined && !multipart) cabeceras['Content-Type'] = 'application/json'
  if (clave) cabeceras['Idempotency-Key'] = clave
  if (ocurrido) cabeceras['X-Ocurrido-En'] = ocurrido
  let respuesta
  try {
    respuesta = await fetch(BASE + ruta, {
      method: metodo,
      headers: cabeceras,
      body: cuerpo === undefined ? undefined : (multipart ? cuerpo : JSON.stringify(cuerpo)),
      credentials: 'include',
      cache: 'no-store',
    })
  } catch {
    throw new ApiCaida('sin conexión con el sistema')
  }
  // El proxy (Vercel → Railway) responde 502-504 cuando el servicio no está alcanzable: es caída, no rechazo.
  // En lectura de documentos un 502 con JSON legible (visión fallida) no es caída de red.
  if ([502, 503, 504].includes(respuesta.status) && !multipart) throw new ApiCaida(`servicio no alcanzable (${respuesta.status})`)
  const texto = await respuesta.text()
  let datos = {}
  try {
    datos = texto ? JSON.parse(texto) : {}
  } catch {
    datos = { detail: texto }
  }
  if ([502, 503, 504].includes(respuesta.status) && multipart && !(datos && (datos.aviso || datos.error || datos.detail))) {
    throw new ApiCaida(`servicio no alcanzable (${respuesta.status})`)
  }
  return { estado: respuesta.status, datos }
}

/** Sube un archivo multipart (`archivo`) a una ruta POST del servicio. */
export async function subirArchivo(ruta, archivo) {
  const cuerpo = new FormData()
  cuerpo.append('archivo', archivo)
  return api(ruta, { metodo: 'POST', cuerpo, multipart: true })
}

/** Mutación idempotente: reintentar la misma intención reusa su clave. */
export async function accion(intencion, ruta, cuerpo = {}) {
  const clave = pendientes.para(intencion)
  let r
  try {
    r = await api(ruta, { metodo: 'POST', cuerpo, clave })
  } catch (e) {
    // La petición pudo llegar al servicio: quien la encole debe usar esta misma clave.
    if (e instanceof ApiCaida) e.clave = clave
    throw e
  }
  pendientes.liberar(intencion) // el servicio respondió: la intención terminó
  return r
}
