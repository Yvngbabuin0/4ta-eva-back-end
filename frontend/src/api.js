// Cliente de la API: agrega el token a cada petición y lo renueva cuando vence.

const API_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/+$/, '')

const CLAVES = { access: 'fiores_access', refresh: 'fiores_refresh' }

export class ApiError extends Error {
  constructor(status, data) {
    super(data?.detail ?? `Error ${status}`)
    this.status = status // 0 si no hubo respuesta del servidor
    this.data = data // en un 400, los errores por campo: { campo: ['mensaje'] }
  }
}

export const tokens = {
  get access() {
    return localStorage.getItem(CLAVES.access)
  },
  get refresh() {
    return localStorage.getItem(CLAVES.refresh)
  },
  guardar({ access, refresh }) {
    if (access) localStorage.setItem(CLAVES.access, access)
    if (refresh) localStorage.setItem(CLAVES.refresh, refresh)
  },
  borrar() {
    localStorage.removeItem(CLAVES.access)
    localStorage.removeItem(CLAVES.refresh)
  },
}

// La aplicación registra aquí qué hacer cuando la sesión ya no se puede renovar.
let alExpirar = () => {}
export function alExpirarSesion(funcion) {
  alExpirar = funcion
}

async function pedir(ruta, { method = 'GET', body, token } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  let respuesta
  try {
    const url = /^https?:\/\//.test(ruta) ? ruta : `${API_URL}${ruta}`
    respuesta = await fetch(url, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, { detail: 'No se pudo conectar con el servidor.' })
  }
  const data = respuesta.status === 204 ? null : await respuesta.json().catch(() => null)
  return { respuesta, data }
}

// Si varias peticiones fallan a la vez, todas esperan la misma renovación.
let renovacion = null
function renovar() {
  const refresh = tokens.refresh
  if (!refresh) return Promise.resolve(false)
  renovacion ??= pedir('/auth/refresh/', { method: 'POST', body: { refresh } })
    .then(({ respuesta, data }) => {
      if (!respuesta.ok) return false
      tokens.guardar({ access: data.access })
      return true
    })
    .finally(() => {
      renovacion = null
    })
  return renovacion
}

function terminarSesion() {
  tokens.borrar()
  alExpirar()
  return new ApiError(401, { detail: 'Tu sesión expiró. Vuelve a iniciar sesión.' })
}

/** Petición autenticada. Devuelve el JSON de la respuesta o lanza un ApiError. */
export async function api(ruta, opciones = {}) {
  let { respuesta, data } = await pedir(ruta, { ...opciones, token: tokens.access })
  if (respuesta.status === 401) {
    if (!(await renovar())) throw terminarSesion()
    ;({ respuesta, data } = await pedir(ruta, { ...opciones, token: tokens.access }))
    if (respuesta.status === 401) throw terminarSesion()
  }
  if (!respuesta.ok) throw new ApiError(respuesta.status, data)
  return data
}

export async function iniciarSesion(username, password) {
  const { respuesta, data } = await pedir('/auth/login/', {
    method: 'POST',
    body: { username, password },
  })
  if (!respuesta.ok) throw new ApiError(respuesta.status, data)
  tokens.guardar(data)
}

/** Recorre todas las páginas de una lista y devuelve sus elementos juntos. */
export async function todasLasPaginas(ruta) {
  const elementos = []
  for (let siguiente = ruta; siguiente; ) {
    const pagina = await api(siguiente)
    elementos.push(...pagina.results)
    siguiente = pagina.next
  }
  return elementos
}

/** Junta en un texto los mensajes de un error de la API (lista u objeto anidado). */
export function textoDe(valor) {
  if (typeof valor === 'string') return valor
  if (Array.isArray(valor)) return valor.map(textoDe).join(' ')
  if (valor && typeof valor === 'object') return Object.values(valor).map(textoDe).join(' ')
  return ''
}
