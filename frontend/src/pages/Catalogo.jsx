import { useEffect, useState } from 'react'
import { api, todasLasPaginas } from '../api.js'
import { useCarrito } from '../carrito.jsx'
import { clp } from '../formato.js'

const POR_PAGINA = 10

export default function Catalogo() {
  const [categorias, setCategorias] = useState([])
  const [texto, setTexto] = useState('')
  const [consulta, setConsulta] = useState({ q: '', categoria: '', pagina: 1 })
  const [estado, setEstado] = useState({ cargando: true, error: '', datos: null })
  const [intento, setIntento] = useState(0)
  const { agregar, cantidadDe } = useCarrito()
  const [aviso, setAviso] = useState(null) // resultado de la última vez que se agregó

  // La API solo entrega al cliente las categorías activas.
  useEffect(() => {
    todasLasPaginas('/categorias/').then(setCategorias).catch(() => setCategorias([]))
  }, [])

  // Busca 300 ms después de la última tecla, volviendo a la primera página.
  useEffect(() => {
    const espera = setTimeout(() => {
      const q = texto.trim()
      setConsulta((c) => (c.q === q ? c : { ...c, q, pagina: 1 }))
    }, 300)
    return () => clearTimeout(espera)
  }, [texto])

  useEffect(() => {
    let vigente = true // descarta respuestas de una consulta anterior
    const parametros = new URLSearchParams({ page: consulta.pagina })
    if (consulta.q) parametros.set('q', consulta.q)
    if (consulta.categoria) parametros.set('categoria', consulta.categoria)
    setEstado((e) => ({ ...e, cargando: true, error: '' }))
    api(`/productos/?${parametros}`)
      .then((datos) => vigente && setEstado({ cargando: false, error: '', datos }))
      .catch((e) => vigente && setEstado({ cargando: false, error: e.message, datos: null }))
    return () => {
      vigente = false
    }
  }, [consulta, intento])

  function agregarAlCarrito(producto) {
    const problema = agregar(producto)
    setAviso(problema
      ? { tipo: 'error', texto: problema }
      : { tipo: 'exito', texto: `«${producto.nombre}» se agregó al carrito.` })
  }

  const { cargando, error, datos } = estado
  const paginas = datos ? Math.max(1, Math.ceil(datos.count / POR_PAGINA)) : 1

  return (
    <>
      <h1>Catálogo</h1>
      <div className="filtros" role="search">
        <input
          type="search"
          placeholder="Buscar por nombre o código"
          aria-label="Buscar por nombre o código"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
        />
        <select
          aria-label="Categoría"
          value={consulta.categoria}
          onChange={(e) => setConsulta((c) => ({ ...c, categoria: e.target.value, pagina: 1 }))}
        >
          <option value="">Todas las categorías</option>
          {categorias.map((c) => (
            <option key={c.id} value={c.id}>{c.nombre}</option>
          ))}
        </select>
      </div>

      {aviso && (
        <p className={`mensaje ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>
          {aviso.texto}
        </p>
      )}
      {error && (
        <p className="mensaje error" role="alert">
          No se pudo cargar el catálogo: {error}{' '}
          <button onClick={() => setIntento((n) => n + 1)}>Reintentar</button>
        </p>
      )}
      {cargando && !datos && <p role="status">Cargando productos…</p>}
      {datos && datos.results.length === 0 && <p>No hay productos que coincidan.</p>}

      {datos && datos.results.length > 0 && (
        <div className="grilla" aria-busy={cargando}>
          {datos.results.map((p) => (
            <article className="tarjeta" key={p.id}>
              <h2>{p.nombre}</h2>
              <p className="apagado">{p.categoria_nombre}</p>
              <p className="precio">{clp(p.precio)}</p>
              {p.stock === 0 ? (
                <p className="agotado">Agotado</p>
              ) : (
                <div className="acciones">
                  <button onClick={() => agregarAlCarrito(p)}>Agregar</button>
                  {cantidadDe(p.id) > 0 && (
                    <span className="apagado">En el carrito: {cantidadDe(p.id)}</span>
                  )}
                </div>
              )}
            </article>
          ))}
        </div>
      )}

      {datos && paginas > 1 && (
        <nav className="paginacion" aria-label="Páginas">
          <button
            disabled={!datos.previous || cargando}
            onClick={() => setConsulta((c) => ({ ...c, pagina: c.pagina - 1 }))}
          >
            Anterior
          </button>
          <span>Página {consulta.pagina} de {paginas}</span>
          <button
            disabled={!datos.next || cargando}
            onClick={() => setConsulta((c) => ({ ...c, pagina: c.pagina + 1 }))}
          >
            Siguiente
          </button>
        </nav>
      )}
    </>
  )
}
