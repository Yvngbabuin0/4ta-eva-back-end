import { Link } from 'react-router'

export default function NoEncontrada() {
  return (
    <>
      <h1>Página no encontrada</h1>
      <p>La dirección no existe.</p>
      <p><Link to="/">Volver al inicio</Link></p>
    </>
  )
}
