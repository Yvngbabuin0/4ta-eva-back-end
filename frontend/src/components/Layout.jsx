import { NavLink, Outlet } from 'react-router'
import { useAuth } from '../auth.jsx'

const ENLACES = {
  cliente: [
    ['/catalogo', 'Catálogo'],
    ['/carrito', 'Carrito'],
    ['/mis-pedidos', 'Mis pedidos'],
  ],
  encargado: [
    ['/encargado/pedidos', 'Pedidos del día'],
    ['/encargado/productos', 'Productos'],
  ],
}

const ROL = { cliente: 'Cliente', encargado: 'Encargado' }

export default function Layout() {
  const { usuario, salir } = useAuth()

  return (
    <>
      <header className="cabecera">
        <strong className="marca">Cafetería Fiores</strong>
        <nav aria-label="Menú principal">
          {ENLACES[usuario.rol].map(([ruta, texto]) => (
            <NavLink key={ruta} to={ruta}>{texto}</NavLink>
          ))}
        </nav>
        <div className="sesion">
          <span>{usuario.nombre || usuario.username} · {ROL[usuario.rol]}</span>
          <button className="secundario" onClick={salir}>Cerrar sesión</button>
        </div>
      </header>
      <main className="contenido">
        <Outlet />
      </main>
    </>
  )
}
