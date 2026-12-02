import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth.jsx'

function mensajeDeError(error) {
  if (error.status === 401) return 'Usuario o contraseña incorrectos.'
  if (error.status === 400) return 'Ingresa tu usuario y tu contraseña.'
  return error.message
}

export default function Login() {
  const { usuario, ingresar, aviso } = useAuth()
  const navegar = useNavigate()
  // Página que se quería abrir antes de ingresar; si no hay, el inicio del rol.
  const desde = useLocation().state?.desde ?? '/'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')

  async function enviar(evento) {
    evento.preventDefault()
    setCargando(true)
    setError('')
    try {
      await ingresar(username.trim(), password)
      navegar(desde, { replace: true })
    } catch (e) {
      setError(mensajeDeError(e))
      setCargando(false)
    }
  }

  if (usuario) return <Navigate to={desde} replace />

  return (
    <main className="contenido angosto">
      <h1>Iniciar sesión</h1>
      {aviso && !error && <p className="mensaje info" role="status">{aviso}</p>}
      {error && <p className="mensaje error" role="alert">{error}</p>}
      <form className="tarjeta formulario" onSubmit={enviar}>
        <label>
          Usuario
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            autoCapitalize="none"
            required
          />
        </label>
        <label>
          Contraseña
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        <button disabled={cargando}>{cargando ? 'Ingresando…' : 'Ingresar'}</button>
      </form>
    </main>
  )
}
