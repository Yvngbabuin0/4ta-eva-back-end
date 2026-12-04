import { NavLink, Outlet } from 'react-router'
import { useAuth } from '../auth.jsx'
import { CarritoProvider, useCarrito } from '../carrito.jsx'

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
  barista: [['/encargado/pedidos', 'Pedidos del día']],
}

const ROL = { cliente: 'Cliente', encargado: 'Encargado', barista: 'Barista' }

export default function Layout() {
  const { usuario } = useAuth()
  // key: al cambiar de usuario se carga el carrito de ese usuario.
  return (
    <CarritoProvider key={usuario.id} usuarioId={usuario.id}>
      <Marco />
    </CarritoProvider>
  )
}

function Marco() {
  const { usuario, salir } = useAuth()
  const { unidades, vaciar } = useCarrito()

  function cerrarSesion() {
    vaciar() // el carrito no queda guardado en el navegador
    salir()
  }

  return (
    <>
      <header className="cabecera">
        <strong className="marca">Cafetería Fiores</strong>
        <nav aria-label="Menú principal">
          {ENLACES[usuario.rol].map(([ruta, texto]) => (
            <NavLink key={ruta} to={ruta}>
              {ruta === '/carrito' ? `${texto} (${unidades})` : texto}
            </NavLink>
          ))}
        </nav>
        <div className="sesion">
          <span>{usuario.nombre || usuario.username} · {ROL[usuario.rol]}</span>
          <button className="secundario" onClick={cerrarSesion}>Cerrar sesión</button>
        </div>
      </header>
      <main className="contenido">
        <Outlet />
      </main>
    </>
  )
}
