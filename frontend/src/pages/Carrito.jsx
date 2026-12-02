import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api } from '../api.js'
import ConfirmarPedido from '../components/ConfirmarPedido.jsx'
import { MAXIMO_UNIDADES, useCarrito } from '../carrito.jsx'
import { clp } from '../formato.js'

export default function Carrito() {
  const { lineas, unidades, total, fijar, quitar, vaciar, actualizar } = useCarrito()
  const [aviso, setAviso] = useState(null) // { tipo: 'exito' | 'error', texto }
  const [actualizando, setActualizando] = useState(lineas.length > 0)
  const navegar = useNavigate()

  // Trae el precio y el stock vigentes de cada producto del carrito.
  const refrescar = useCallback(() => {
    const ids = lineas.map((l) => l.id)
    if (ids.length === 0) return
    setActualizando(true)
    Promise.all(ids.map((id) => api(`/productos/${id}/`).catch((e) => (e.status === 404 ? null : Promise.reject(e)))))
      .then((productos) => {
        const vigentes = Object.fromEntries(productos.filter(Boolean).map((p) => [p.id, p]))
        const retirados = ids.length - Object.keys(vigentes).length
        actualizar(vigentes)
        if (retirados) {
          setAviso({ tipo: 'error', texto: 'Se quitaron productos que ya no están disponibles.' })
        }
      })
      .catch((e) => setAviso({ tipo: 'error', texto: `No se pudieron actualizar los precios: ${e.message}` }))
      .finally(() => setActualizando(false))
  }, [lineas, actualizar])

  // Al entrar a la página.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(refrescar, [])

  function alConfirmar(pedido) {
    navegar('/mis-pedidos', {
      state: {
        aviso: {
          tipo: 'exito',
          texto: `Pedido #${pedido.id} confirmado: total ${clp(pedido.total)}, retiro a las ${pedido.hora_retiro.slice(0, 5)}.`,
        },
      },
    })
  }

  function cambiar(linea, cantidad) {
    const error = fijar(linea, cantidad)
    setAviso(error ? { tipo: 'error', texto: error } : null)
  }

  function quitarLinea(linea) {
    quitar(linea.id)
    setAviso({ tipo: 'exito', texto: `Se quitó «${linea.nombre}» del carrito.` })
  }

  function vaciarCarrito() {
    vaciar()
    setAviso({ tipo: 'exito', texto: 'Carrito vaciado.' })
  }

  return (
    <>
      <h1>Carrito</h1>
      {aviso && (
        <p className={`mensaje ${aviso.tipo}`} role={aviso.tipo === 'error' ? 'alert' : 'status'}>
          {aviso.texto}
        </p>
      )}

      {lineas.length === 0 ? (
        <p>Tu carrito está vacío. <Link to="/catalogo">Ver catálogo</Link></p>
      ) : (
        <>
          {actualizando && <p role="status">Actualizando precios y stock…</p>}
          <div className="tabla" aria-busy={actualizando}>
            <table>
              <thead>
                <tr><th>Producto</th><th>Precio</th><th>Cantidad</th><th>Subtotal</th><th></th></tr>
              </thead>
              <tbody>
                {lineas.map((l) => (
                  <tr key={l.id}>
                    <td>{l.nombre}</td>
                    <td>{clp(l.precio)}</td>
                    <td>
                      <div className="cantidad">
                        <button
                          aria-label={`Quitar una unidad de ${l.nombre}`}
                          disabled={l.cantidad <= 1}
                          onClick={() => cambiar(l, l.cantidad - 1)}
                        >−</button>
                        <span aria-live="polite">{l.cantidad}</span>
                        <button
                          aria-label={`Agregar una unidad de ${l.nombre}`}
                          onClick={() => cambiar(l, l.cantidad + 1)}
                        >+</button>
                      </div>
                    </td>
                    <td>{clp(l.precio * l.cantidad)}</td>
                    <td><button className="secundario" onClick={() => quitarLinea(l)}>Quitar</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="precio">Total: {clp(total)}</p>
          <p className="apagado">{unidades} de {MAXIMO_UNIDADES} unidades permitidas por pedido.</p>
          <button className="secundario" onClick={vaciarCarrito}>Vaciar carrito</button>
          <ConfirmarPedido alConfirmar={alConfirmar} alFallarStock={refrescar} />
        </>
      )}
    </>
  )
}
