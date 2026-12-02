import { useState } from 'react'
import { api } from '../api.js'
import { useCarrito } from '../carrito.jsx'

/** Junta en un texto los mensajes de un error anidado de la API. */
function textoDe(valor) {
  if (typeof valor === 'string') return valor
  if (Array.isArray(valor)) return valor.map(textoDe).join(' ')
  if (valor && typeof valor === 'object') return Object.values(valor).map(textoDe).join(' ')
  return ''
}

/**
 * Formulario de hora de retiro y observación. Las reglas (horario, anticipación, stock y
 * 10 unidades) las valida la API; aquí se muestran sus errores.
 */
export default function ConfirmarPedido({ alConfirmar, alFallarStock }) {
  const { lineas, vaciar } = useCarrito()
  const [hora, setHora] = useState('')
  const [observacion, setObservacion] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [errores, setErrores] = useState({}) // { hora_retiro, observacion, general }

  async function enviar(evento) {
    evento.preventDefault()
    // Aviso inmediato; la API rechaza igual un pedido sin hora.
    if (!hora) return setErrores({ hora_retiro: 'Indica la hora de retiro.' })
    setEnviando(true)
    setErrores({})
    try {
      const pedido = await api('/pedidos/', {
        method: 'POST',
        body: {
          hora_retiro: hora,
          observacion: observacion.trim(),
          productos: lineas.map((l) => ({ producto: l.id, cantidad: l.cantidad })),
        },
      })
      vaciar()
      alConfirmar(pedido)
    } catch (e) {
      const datos = e.data ?? {}
      if (e.status === 400 && (datos.hora_retiro || datos.observacion || datos.productos)) {
        setErrores({
          hora_retiro: textoDe(datos.hora_retiro),
          observacion: textoDe(datos.observacion),
          general: textoDe(datos.productos),
        })
      } else {
        setErrores({ general: e.message })
        // Por ejemplo, falta de stock: se actualiza el carrito con los datos vigentes.
        if (e.status === 400) alFallarStock()
      }
      setEnviando(false)
    }
  }

  return (
    <form className="tarjeta formulario confirmar" onSubmit={enviar} noValidate>
      <h2>Confirmar pedido</h2>
      {errores.general && <p className="mensaje error" role="alert">{errores.general}</p>}
      <label>
        Hora de retiro
        <input
          type="time"
          value={hora}
          onChange={(e) => setHora(e.target.value)}
          aria-invalid={Boolean(errores.hora_retiro)}
          aria-describedby="ayuda-hora error-hora"
        />
        <small id="ayuda-hora" className="apagado">
          Entre las 08:00 y las 18:00, con al menos 20 minutos de anticipación.
        </small>
        {errores.hora_retiro && <small id="error-hora" className="error-campo">{errores.hora_retiro}</small>}
      </label>
      <label>
        Observación (opcional)
        <textarea
          rows={2}
          maxLength={500}
          value={observacion}
          onChange={(e) => setObservacion(e.target.value)}
          aria-invalid={Boolean(errores.observacion)}
        />
        {errores.observacion && <small className="error-campo">{errores.observacion}</small>}
      </label>
      <button disabled={enviando || lineas.length === 0}>
        {enviando ? 'Confirmando…' : 'Confirmar pedido'}
      </button>
    </form>
  )
}
