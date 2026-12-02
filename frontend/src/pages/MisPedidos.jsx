import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { api } from '../api.js'
import DetallePedido, { fechaHora } from '../components/DetallePedido.jsx'

const POR_PAGINA = 10

export default function MisPedidos() {
  const ubicacion = useLocation()
  const navegar = useNavigate()
  // Al llegar desde el carrito trae el aviso del pedido confirmado.
  const [aviso, setAviso] = useState(ubicacion.state?.aviso ?? null)
  const [pagina, setPagina] = useState(1)
  const [estado, setEstado] = useState({ cargando: true, error: '', datos: null })
  const [recarga, setRecarga] = useState(0)
  const [porCancelar, setPorCancelar] = useState(null) // id del pedido que pide confirmación
  const [cancelando, setCancelando] = useState(null)

  // Quita el aviso del historial del navegador para que no reaparezca al recargar.
  useEffect(() => {
    if (ubicacion.state?.aviso) navegar(ubicacion.pathname, { replace: true })
  }, [ubicacion, navegar])

  useEffect(() => {
    let vigente = true
    setEstado((e) => ({ ...e, cargando: true, error: '' }))
    api(`/pedidos/?page=${pagina}`)
      .then((datos) => vigente && setEstado({ cargando: false, error: '', datos }))
      .catch((e) => vigente && setEstado({ cargando: false, error: e.message, datos: null }))
    return () => {
      vigente = false
    }
  }, [pagina, recarga])

  async function cancelar(pedido) {
    setPorCancelar(null)
    setCancelando(pedido.id)
    try {
      const actualizado = await api(`/pedidos/${pedido.id}/cancelar/`, { method: 'POST' })
      setEstado((e) => ({
        ...e,
        datos: {
          ...e.datos,
          results: e.datos.results.map((p) => (p.id === actualizado.id ? actualizado : p)),
        },
      }))
      setAviso({ tipo: 'exito', texto: `Pedido #${pedido.id} cancelado. El stock fue repuesto.` })
    } catch (e) {
      // Por ejemplo, el encargado ya lo pasó a En preparación: se recarga la lista.
      setAviso({ tipo: 'error', texto: e.message })
      setRecarga((n) => n + 1)
    } finally {
      setCancelando(null)
    }
  }

  const { cargando, error, datos } = estado
  const paginas = datos ? Math.max(1, Math.ceil(datos.count / POR_PAGINA)) : 1

  return (
    <>
      <h1>Mis pedidos</h1>
      {aviso && (
        <p className={`mensaje ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>
          {aviso.texto}
        </p>
      )}
      {error && (
        <p className="mensaje error" role="alert">
          No se pudo cargar el historial: {error}{' '}
          <button onClick={() => setRecarga((n) => n + 1)}>Reintentar</button>
        </p>
      )}
      {cargando && !datos && <p role="status">Cargando pedidos…</p>}
      {datos && datos.results.length === 0 && <p>Todavía no tienes pedidos.</p>}

      <div aria-busy={cargando}>
        {datos?.results.map((pedido) => (
          <article className="tarjeta pedido" key={pedido.id}>
            <h2>
              Pedido #{pedido.id}{' '}
              <span className={`estado estado-${pedido.estado.toLowerCase()}`}>{pedido.estado_nombre}</span>
            </h2>
            <p className="apagado">
              {fechaHora(pedido.fecha)} · Retiro a las {pedido.hora_retiro.slice(0, 5)}
            </p>
            <DetallePedido pedido={pedido} />
            {pedido.estado === 'PENDIENTE' && (
              porCancelar === pedido.id ? (
                <div className="acciones" role="group" aria-label="Confirmar cancelación">
                  <span>¿Cancelar el pedido #{pedido.id}?</span>
                  <button className="peligro" onClick={() => cancelar(pedido)}>Sí, cancelar</button>
                  <button className="secundario" onClick={() => setPorCancelar(null)}>No</button>
                </div>
              ) : (
                <button
                  className="secundario"
                  disabled={cancelando === pedido.id}
                  onClick={() => setPorCancelar(pedido.id)}
                >
                  {cancelando === pedido.id ? 'Cancelando…' : 'Cancelar pedido'}
                </button>
              )
            )}
          </article>
        ))}
      </div>

      {datos && paginas > 1 && (
        <nav className="paginacion" aria-label="Páginas">
          <button disabled={!datos.previous || cargando} onClick={() => setPagina((n) => n - 1)}>
            Anterior
          </button>
          <span>Página {pagina} de {paginas}</span>
          <button disabled={!datos.next || cargando} onClick={() => setPagina((n) => n + 1)}>
            Siguiente
          </button>
        </nav>
      )}
    </>
  )
}
