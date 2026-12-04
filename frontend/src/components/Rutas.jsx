import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from '../auth.jsx'
import AccesoDenegado from '../pages/AccesoDenegado.jsx'

/** Sin sesión, envía al inicio de sesión y recuerda la página pedida. */
export function RutaProtegida({ children }) {
  const { usuario, cargando, cerroSesion } = useAuth()
  const ubicacion = useLocation()
  if (cargando) return <p className="contenido">Cargando…</p>
  if (!usuario) {
    // Tras cerrar sesión no se recuerda la página: el próximo usuario empieza en su inicio.
    const estado = cerroSesion ? undefined : { desde: ubicacion.pathname + ubicacion.search }
    return <Navigate to="/ingresar" replace state={estado} />
  }
  return children
}

/** Muestra las rutas hijas solo al rol indicado (o a uno de la lista); a los demás, acceso denegado. */
export function SoloRol({ rol }) {
  const { usuario } = useAuth()
  const permitidos = Array.isArray(rol) ? rol : [rol]
  return permitidos.includes(usuario.rol) ? <Outlet /> : <AccesoDenegado />
}
