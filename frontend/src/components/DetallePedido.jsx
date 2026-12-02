import { clp } from '../formato.js'

export function fechaHora(iso) {
  return new Date(iso).toLocaleString('es-CL', { dateStyle: 'short', timeStyle: 'short' })
}

/** Productos, total y observación de un pedido. */
export default function DetallePedido({ pedido }) {
  return (
    <>
      <div className="tabla">
        <table>
          <thead>
            <tr><th>Producto</th><th>Cantidad</th><th>Precio unitario</th><th>Subtotal</th></tr>
          </thead>
          <tbody>
            {pedido.detalles.map((d) => (
              <tr key={d.producto}>
                <td>{d.producto_nombre}</td>
                <td>{d.cantidad}</td>
                <td>{clp(d.precio_unitario)}</td>
                <td>{clp(d.subtotal)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="precio">Total: {clp(pedido.total)}</p>
      {pedido.observacion && <p>Observación: {pedido.observacion}</p>}
    </>
  )
}
