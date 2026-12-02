import { useEffect, useState } from 'react'
import { api } from '../../api.js'
import DetallePedido from '../../components/DetallePedido.jsx'

const POR_PAGINA = 10

// Orden del flujo; Cancelado solo se alcanza cuando el cliente cancela.
const ESTADOS = [
  ['PENDIENTE', 'Pendiente'],
  ['EN_PREPARACION', 'En preparación'],
  ['LISTO', 'Listo'],
  ['ENTREGADO', 'Entregado'],
  ['CANCELADO', 'Cancelado'],
]
const NOMBRE = Object.fromEntries(ESTADOS)

export default function PedidosDia() {
  const [filtro, setFiltro] = useState('')
  const [pagina, setPagina] = useState(1)
  const [estado, setEstado] = useState({ cargando: true, error: '', datos: null })
  const [recarga, setRecarga] = useState(0)
  const [aviso, setAviso] = useState(null)
  const [avanzando, setAvanzando] = useState(null)

  useEffect(() => {
    let vigente = true
    const parametros = new URLSearchParams({ page: pagina })
    if (filtro) parametros.set('estado', filtro)
    setEstado((e) => ({ ...e, cargando: true, error: '' }))
    api(`/encargado/pedidos/?${parametros}`)
      .then((datos) => vigente && setEstado({ cargando: false, error: '', datos }))
      .catch((e) => vigente && setEstado({ cargando: false, error: e.message, datos: null }))
    return () => {
      vigente = false
    }
  }, [filtro, pagina, recarga])

  async function avanzar(pedido) {
    setAvanzando(pedido.id)
    try {
      // Se envía el estado esperado: si otro usuario ya lo cambió, la API responde 409.
      const actualizado = await api(`/encargado/pedidos/${pedido.id}/avanzar/`, {
        method: 'POST',
        body: { estado: pedido.siguiente_estado },
      })
      setAviso({ tipo: 'exito', texto: `Pedido #${pedido.id} ahora está: ${actualizado.estado_nombre}.` })
    } catch (e) {
      // 409: el pedido cambió mientras tanto (por ejemplo, el cliente lo canceló).
      const extra = e.status === 409 ? ' La lista se actualizó con su estado actual.' : ''
      setAviso({ tipo: 'error', texto: e.message + extra })
    } finally {
      setAvanzando(null)
      setRecarga((n) => n + 1)
    }
  }

  const { cargando, error, datos } = estado
  const paginas = datos ? Math.max(1, Math.ceil(datos.count / POR_PAGINA)) : 1

  return (
    <>
      <div className="titulo-con-accion">
        <h1>Pedidos del día</h1>
        <button className="secundario" disabled={cargando} onClick={() => setRecarga((n) => n + 1)}>
          Actualizar
        </button>
      </div>
      <div className="filtros">
        <select
          aria-label="Estado"
          value={filtro}
          onChange={(e) => {
            setFiltro(e.target.value)
            setPagina(1)
          }}
        >
          <option value="">Todos los estados</option>
          {ESTADOS.map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
        </select>
      </div>

      {aviso && (
        <p className={`mensaje ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>
          {aviso.texto}
        </p>
      )}
      {error && (
        <p className="mensaje error" role="alert">
          No se pudieron cargar los pedidos: {error}{' '}
          <button onClick={() => setRecarga((n) => n + 1)}>Reintentar</button>
        </p>
      )}
      {cargando && !datos && <p role="status">Cargando pedidos…</p>}
      {datos && datos.results.length === 0 && <p>No hay pedidos para mostrar.</p>}

      <div aria-busy={cargando}>
        {datos?.results.map((pedido) => (
          <article className="tarjeta pedido" key={pedido.id}>
            <h2>
              Pedido #{pedido.id}{' '}
              <span className={`estado estado-${pedido.estado.toLowerCase()}`}>{pedido.estado_nombre}</span>
            </h2>
            <p className="apagado">
              {pedido.cliente_nombre || pedido.cliente} · Retiro a las {pedido.hora_retiro.slice(0, 5)}
            </p>
            <DetallePedido pedido={pedido} />
            {pedido.siguiente_estado && (
              <button disabled={avanzando === pedido.id} onClick={() => avanzar(pedido)}>
                {avanzando === pedido.id ? 'Actualizando…' : `Pasar a ${NOMBRE[pedido.siguiente_estado]}`}
              </button>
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
