import { createContext, useContext, useEffect, useState } from 'react'
import { alExpirarSesion, api, iniciarSesion, tokens } from './api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null)
  // Si quedó una sesión guardada, primero se comprueba con /api/me/.
  const [cargando, setCargando] = useState(Boolean(tokens.refresh))
  const [aviso, setAviso] = useState('')
  // true si el usuario cerró sesión por su cuenta (no se recuerda la página en que estaba).
  const [cerroSesion, setCerroSesion] = useState(false)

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
    setCerroSesion(false)
    setUsuario(yo)
  }

  function salir() {
    tokens.borrar()
    setAviso('')
    setCerroSesion(true)
    setUsuario(null)
  }

  return (
    <AuthContext.Provider value={{ usuario, cargando, aviso, cerroSesion, ingresar, salir }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
