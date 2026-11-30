import { createContext, useContext, useEffect, useState } from 'react'
import { alExpirarSesion, api, iniciarSesion, tokens } from './api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null)
  // Si quedó una sesión guardada, primero se comprueba con /api/me/.
  const [cargando, setCargando] = useState(Boolean(tokens.refresh))
  const [aviso, setAviso] = useState('')

  useEffect(() => {
    alExpirarSesion(() => {
      setUsuario(null)
      setAviso('Tu sesión expiró. Vuelve a iniciar sesión.')
    })
    if (!tokens.refresh) return
    api('/me/')
      .then(setUsuario)
      .catch(() => setUsuario(null))
      .finally(() => setCargando(false))
  }, [])

  async function ingresar(username, password) {
    await iniciarSesion(username, password)
    const yo = await api('/me/')
    setAviso('')
    setUsuario(yo)
  }

  return (
    <AuthContext.Provider value={{ usuario, cargando, aviso, ingresar }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
