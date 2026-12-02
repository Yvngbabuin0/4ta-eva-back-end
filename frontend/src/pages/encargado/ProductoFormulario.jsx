import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { api, textoDe, todasLasPaginas } from '../../api.js'

const VACIO = { categoria: '', codigo: '', nombre: '', precio: '', stock: '', disponible: true }

const CAMPOS = [
  // [nombre, etiqueta, tipo, ayuda]
  ['codigo', 'Código', 'text', 'Formato CAF-000 (tres dígitos).'],
  ['nombre', 'Nombre', 'text', ''],
  ['precio', 'Precio', 'number', 'Entre $100 y $20.000.'],
  ['stock', 'Stock', 'number', 'No puede ser negativo.'],
]

/**
 * Crea o edita un producto. Las validaciones las hace la API y sus errores se muestran
 * bajo cada campo; por eso el formulario no bloquea valores antes de enviarlos.
 */
export default function ProductoFormulario() {
  const { id } = useParams() // sin id: producto nuevo
  const navegar = useNavigate()
  const [datos, setDatos] = useState(VACIO)
  const [categorias, setCategorias] = useState([])
  const [cargando, setCargando] = useState(Boolean(id))
  const [errorCarga, setErrorCarga] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [errores, setErrores] = useState({})

  useEffect(() => {
    todasLasPaginas('/categorias/').then(setCategorias).catch(() => setCategorias([]))
    if (!id) return
    api(`/productos/${id}/`)
      .then((p) => setDatos({
        categoria: String(p.categoria), codigo: p.codigo, nombre: p.nombre,
        precio: String(p.precio), stock: String(p.stock), disponible: p.disponible,
      }))
      .catch((e) => setErrorCarga(e.status === 404 ? 'El producto no existe.' : e.message))
      .finally(() => setCargando(false))
  }, [id])

  function cambiar(nombre, valor) {
    setDatos((d) => ({ ...d, [nombre]: valor }))
  }

  async function enviar(evento) {
    evento.preventDefault()
    setEnviando(true)
    setErrores({})
    try {
      const producto = await api(id ? `/productos/${id}/` : '/productos/', {
        method: id ? 'PUT' : 'POST',
        body: { ...datos, codigo: datos.codigo.trim(), nombre: datos.nombre.trim() },
      })
      const accion = id ? 'actualizado' : 'creado'
      navegar('/encargado/productos', {
        state: { aviso: { tipo: 'exito', texto: `Producto «${producto.nombre}» ${accion}.` } },
      })
    } catch (e) {
      if (e.status === 400 && e.data) {
        // { campo: ['mensaje'] }; lo que no es de un campo va arriba del formulario.
        const porCampo = Object.fromEntries(Object.entries(e.data).map(([k, v]) => [k, textoDe(v)]))
        const { categoria, codigo, nombre, precio, stock, disponible, ...resto } = porCampo
        setErrores({ categoria, codigo, nombre, precio, stock, disponible, general: textoDe(resto) })
      } else {
        setErrores({ general: e.message })
      }
      setEnviando(false)
    }
  }

  const titulo = id ? 'Editar producto' : 'Nuevo producto'
  if (cargando) return <p role="status">Cargando producto…</p>
  if (errorCarga) {
    return (
      <>
        <h1>{titulo}</h1>
        <p className="mensaje error" role="alert">{errorCarga}</p>
        <Link to="/encargado/productos">Volver a productos</Link>
      </>
    )
  }

  function Error({ campo }) {
    return errores[campo] ? <small id={`error-${campo}`} className="error-campo">{errores[campo]}</small> : null
  }

  return (
    <>
      <h1>{titulo}</h1>
      <form className="tarjeta formulario angosto-form" onSubmit={enviar} noValidate>
        {Object.values(errores).some(Boolean) && (
          <p className="mensaje error" role="alert">
            {errores.general || 'No se guardó. Revisa los errores de cada campo.'}
          </p>
        )}
        <label>
          Categoría
          <select
            value={datos.categoria}
            onChange={(e) => cambiar('categoria', e.target.value)}
            aria-invalid={Boolean(errores.categoria)}
            aria-describedby="error-categoria"
          >
            <option value="">Elige una categoría</option>
            {categorias.map((c) => (
              <option key={c.id} value={c.id}>{c.nombre}{c.activa ? '' : ' (inactiva)'}</option>
            ))}
          </select>
          <Error campo="categoria" />
        </label>
        {CAMPOS.map(([nombre, etiqueta, tipo, ayuda]) => (
          <label key={nombre}>
            {etiqueta}
            <input
              type={tipo}
              inputMode={tipo === 'number' ? 'numeric' : undefined}
              value={datos[nombre]}
              onChange={(e) => cambiar(nombre, e.target.value)}
              aria-invalid={Boolean(errores[nombre])}
              aria-describedby={`ayuda-${nombre} error-${nombre}`}
            />
            {ayuda && <small id={`ayuda-${nombre}`} className="apagado">{ayuda}</small>}
            <Error campo={nombre} />
          </label>
        ))}
        <label className="casilla">
          <input
            type="checkbox"
            checked={datos.disponible}
            onChange={(e) => cambiar('disponible', e.target.checked)}
          />
          Disponible para la venta
        </label>
        <Error campo="disponible" />
        <div className="acciones">
          <button disabled={enviando}>{enviando ? 'Guardando…' : 'Guardar'}</button>
          <Link to="/encargado/productos">Cancelar</Link>
        </div>
      </form>
    </>
  )
}
