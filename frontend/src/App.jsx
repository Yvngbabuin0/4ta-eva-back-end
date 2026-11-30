import { useAuth } from './auth.jsx'
import Login from './pages/Login.jsx'

export default function App() {
  const { usuario, cargando } = useAuth()

  if (cargando) return <p className="contenido">Cargando…</p>
  if (!usuario) return <Login />

  // Las rutas por rol, el menú y el cierre de sesión se agregan en el siguiente paso.
  return (
    <main className="contenido">
      <h1>Cafetería Fiores</h1>
      <p>
        Iniciaste sesión como <strong>{usuario.nombre || usuario.username}</strong> ({usuario.rol}).
      </p>
    </main>
  )
}
