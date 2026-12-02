import { createContext, useContext, useEffect, useRef, useState } from 'react'

// La API vuelve a validar estas reglas al crear el pedido; aquí solo guían al cliente.
export const MAXIMO_UNIDADES = 10

const CarritoContext = createContext(null)

function leer(clave) {
  try {
    const guardado = JSON.parse(localStorage.getItem(clave))
    return Array.isArray(guardado) ? guardado : []
  } catch {
    return []
  }
}

/** Carrito del usuario, guardado en este navegador. `usuarioId` separa el de cada cliente. */
export function CarritoProvider({ usuarioId, children }) {
  const clave = `fiores_carrito_${usuarioId}`
  // Cada línea: { id, nombre, precio, stock, categoria_nombre, cantidad }.
  const [lineas, setLineas] = useState(() => leer(clave))
  // Copia siempre al día: dos clics seguidos no deben leer un carrito desactualizado.
  const actual = useRef(lineas)

  function guardar(nuevas) {
    actual.current = nuevas
    setLineas(nuevas)
  }

  useEffect(() => {
    localStorage.setItem(clave, JSON.stringify(lineas))
  }, [clave, lineas])

  const unidades = lineas.reduce((suma, l) => suma + l.cantidad, 0)
  const total = lineas.reduce((suma, l) => suma + l.precio * l.cantidad, 0)

  /** Devuelve un mensaje de error si la cantidad no es posible; si lo es, null. */
  function revisar(producto, cantidad) {
    if (producto.stock === 0) return `«${producto.nombre}» está agotado.`
    if (cantidad > producto.stock) {
      return `Solo quedan ${producto.stock} unidades de «${producto.nombre}».`
    }
    const otras = actual.current.filter((l) => l.id !== producto.id).reduce((s, l) => s + l.cantidad, 0)
    if (otras + cantidad > MAXIMO_UNIDADES) {
      return `Un pedido no puede tener más de ${MAXIMO_UNIDADES} unidades.`
    }
    return null
  }

  function fijar(producto, cantidad) {
    const error = revisar(producto, cantidad)
    if (error) return error
    const datos = {
      id: producto.id, nombre: producto.nombre, precio: producto.precio,
      stock: producto.stock, categoria_nombre: producto.categoria_nombre, cantidad,
    }
    const actuales = actual.current
    guardar(
      actuales.some((l) => l.id === producto.id)
        ? actuales.map((l) => (l.id === producto.id ? datos : l))
        : [...actuales, datos],
    )
    return null
  }

  function agregar(producto) {
    return fijar(producto, cantidadDe(producto.id) + 1)
  }

  function cantidadDe(id) {
    return actual.current.find((l) => l.id === id)?.cantidad ?? 0
  }

  function quitar(id) {
    guardar(actual.current.filter((l) => l.id !== id))
  }

  function vaciar() {
    localStorage.removeItem(clave)
    guardar([])
  }

  /** Reemplaza los datos guardados por los vigentes; quita los productos que ya no se venden. */
  function actualizar(vigentes) {
    guardar(actual.current.flatMap((l) => {
      const p = vigentes[l.id]
      return p ? [{ ...l, nombre: p.nombre, precio: p.precio, stock: p.stock }] : []
    }))
  }

  const valor = {
    lineas, unidades, total, revisar, fijar, agregar, cantidadDe, quitar, vaciar, actualizar,
  }
  return <CarritoContext.Provider value={valor}>{children}</CarritoContext.Provider>
}

export function useCarrito() {
  return useContext(CarritoContext)
}
