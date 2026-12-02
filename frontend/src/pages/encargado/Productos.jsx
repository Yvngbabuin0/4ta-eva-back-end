import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { api, todasLasPaginas } from '../../api.js'
import { clp } from '../../formato.js'

const POR_PAGINA = 10

export default function Productos() {
  const ubicacion = useLocation()
  const navegar = useNavigate()
  // Al volver del formulario trae el resultado de la operación.
  const [aviso, setAviso] = useState(ubicacion.state?.aviso ?? null)
  const [categorias, setCategorias] = useState([])
  const [texto, setTexto] = useState('')
  const [consulta, setConsulta] = useState({ q: '', categoria: '', disponible: '', pagina: 1 })
  const [estado, setEstado] = useState({ cargando: true, error: '', datos: null })
  const [recarga, setRecarga] = useState(0)
  const [porEliminar, setPorEliminar] = useState(null) // id del producto que pide confirmación
  const [eliminando, setEliminando] = useState(null)

  useEffect(() => {
    if (ubicacion.state?.aviso) navegar(ubicacion.pathname, { replace: true })
  }, [ubicacion, navegar])

  // El encargado ve todas las categorías, también las inactivas.
  useEffect(() => {
    todasLasPaginas('/categorias/').then(setCategorias).catch(() => setCategorias([]))
  }, [])

  useEffect(() => {
    const espera = setTimeout(() => {
      const q = texto.trim()
      setConsulta((c) => (c.q === q ? c : { ...c, q, pagina: 1 }))
    }, 300)
    return () => clearTimeout(espera)
  }, [texto])

  useEffect(() => {
    let vigente = true
    const parametros = new URLSearchParams({ page: consulta.pagina })
    for (const nombre of ['q', 'categoria', 'disponible']) {
      if (consulta[nombre]) parametros.set(nombre, consulta[nombre])
    }
    setEstado((e) => ({ ...e, cargando: true, error: '' }))
    api(`/productos/?${parametros}`)
      .then((datos) => vigente && setEstado({ cargando: false, error: '', datos }))
      .catch((e) => vigente && setEstado({ cargando: false, error: e.message, datos: null }))
    return () => {
      vigente = false
    }
  }, [consulta, recarga])

  function filtrar(nombre, valor) {
    setConsulta((c) => ({ ...c, [nombre]: valor, pagina: 1 }))
  }

  async function eliminar(producto) {
    setPorEliminar(null)
    setEliminando(producto.id)
    try {
      await api(`/productos/${producto.id}/`, { method: 'DELETE' })
      setAviso({ tipo: 'exito', texto: `Se eliminó «${producto.nombre}».` })
      // Si era el último de la página, vuelve a la anterior.
      if (estado.datos.results.length === 1 && consulta.pagina > 1) {
        setConsulta((c) => ({ ...c, pagina: c.pagina - 1 }))
      } else {
        setRecarga((n) => n + 1)
      }
    } catch (e) {
      // 409: el producto figura en algún pedido.
      setAviso({ tipo: 'error', texto: e.message })
    } finally {
      setEliminando(null)
    }
  }

  const { cargando, error, datos } = estado
  const paginas = datos ? Math.max(1, Math.ceil(datos.count / POR_PAGINA)) : 1

  return (
    <>
      <div className="titulo-con-accion">
        <h1>Productos</h1>
        <Link className="boton" to="/encargado/productos/nuevo">Nuevo producto</Link>
      </div>

      <div className="filtros" role="search">
        <input
          type="search"
          placeholder="Buscar por nombre o código"
          aria-label="Buscar por nombre o código"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
        />
        <select aria-label="Categoría" value={consulta.categoria}
          onChange={(e) => filtrar('categoria', e.target.value)}>
          <option value="">Todas las categorías</option>
          {categorias.map((c) => (
            <option key={c.id} value={c.id}>{c.nombre}{c.activa ? '' : ' (inactiva)'}</option>
          ))}
        </select>
        <select aria-label="Disponibilidad" value={consulta.disponible}
          onChange={(e) => filtrar('disponible', e.target.value)}>
          <option value="">Cualquier disponibilidad</option>
          <option value="true">Disponibles</option>
          <option value="false">No disponibles</option>
        </select>
      </div>

      {aviso && (
        <p className={`mensaje ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>
          {aviso.texto}
        </p>
      )}
      {error && (
        <p className="mensaje error" role="alert">
          No se pudieron cargar los productos: {error}{' '}
          <button onClick={() => setRecarga((n) => n + 1)}>Reintentar</button>
        </p>
      )}
      {cargando && !datos && <p role="status">Cargando productos…</p>}
      {datos && datos.results.length === 0 && <p>No hay productos que coincidan.</p>}

      {datos && datos.results.length > 0 && (
        <div className="tabla" aria-busy={cargando}>
          <table>
            <thead>
              <tr>
                <th>Código</th><th>Nombre</th><th>Categoría</th><th>Precio</th>
                <th>Stock</th><th>Disponible</th><th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {datos.results.map((p) => (
                <tr key={p.id}>
                  <td>{p.codigo}</td>
                  <td>{p.nombre}</td>
                  <td>{p.categoria_nombre}</td>
                  <td>{clp(p.precio)}</td>
                  <td>{p.stock}</td>
                  <td>{p.disponible ? 'Sí' : 'No'}</td>
                  <td>
                    {porEliminar === p.id ? (
                      <div className="acciones" role="group" aria-label={`Confirmar eliminación de ${p.nombre}`}>
                        <span>¿Eliminar?</span>
                        <button className="peligro" onClick={() => eliminar(p)}>Sí, eliminar</button>
                        <button className="secundario" onClick={() => setPorEliminar(null)}>No</button>
                      </div>
                    ) : (
                      <div className="acciones">
                        <Link to={`/encargado/productos/${p.id}/editar`}>Editar</Link>
                        <button
                          className="secundario"
                          disabled={eliminando === p.id}
                          onClick={() => setPorEliminar(p.id)}
                          aria-label={`Eliminar ${p.nombre}`}
                        >
                          {eliminando === p.id ? 'Eliminando…' : 'Eliminar'}
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {datos && paginas > 1 && (
        <nav className="paginacion" aria-label="Páginas">
          <button disabled={!datos.previous || cargando}
            onClick={() => setConsulta((c) => ({ ...c, pagina: c.pagina - 1 }))}>
            Anterior
          </button>
          <span>Página {consulta.pagina} de {paginas}</span>
          <button disabled={!datos.next || cargando}
            onClick={() => setConsulta((c) => ({ ...c, pagina: c.pagina + 1 }))}>
            Siguiente
          </button>
        </nav>
      )}
    </>
  )
}
