import { Navigate, Route, Routes } from 'react-router'
import { useAuth } from './auth.jsx'
import Layout from './components/Layout.jsx'
import { RutaProtegida, SoloRol } from './components/Rutas.jsx'
import Carrito from './pages/Carrito.jsx'
import Catalogo from './pages/Catalogo.jsx'
import Login from './pages/Login.jsx'
import MisPedidos from './pages/MisPedidos.jsx'
import NoEncontrada from './pages/NoEncontrada.jsx'
import PedidosDia from './pages/encargado/PedidosDia.jsx'
import ProductoFormulario from './pages/encargado/ProductoFormulario.jsx'
import Productos from './pages/encargado/Productos.jsx'

// Página de inicio de cada rol.
export const INICIO = {
  cliente: '/catalogo',
  encargado: '/encargado/pedidos',
  barista: '/encargado/pedidos',
}

function Inicio() {
  const { usuario } = useAuth()
  return <Navigate to={INICIO[usuario.rol]} replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/ingresar" element={<Login />} />
      <Route element={<RutaProtegida><Layout /></RutaProtegida>}>
        <Route index element={<Inicio />} />
        <Route element={<SoloRol rol="cliente" />}>
          <Route path="catalogo" element={<Catalogo />} />
          <Route path="carrito" element={<Carrito />} />
          <Route path="mis-pedidos" element={<MisPedidos />} />
        </Route>
        <Route element={<SoloRol rol={['encargado', 'barista']} />}>
          <Route path="encargado/pedidos" element={<PedidosDia />} />
        </Route>
        <Route element={<SoloRol rol="encargado" />}>
          <Route path="encargado/productos" element={<Productos />} />
          <Route path="encargado/productos/nuevo" element={<ProductoFormulario />} />
          <Route path="encargado/productos/:id/editar" element={<ProductoFormulario />} />
        </Route>
        <Route path="*" element={<NoEncontrada />} />
      </Route>
    </Routes>
  )
}
