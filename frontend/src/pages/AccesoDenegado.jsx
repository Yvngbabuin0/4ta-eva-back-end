import { Link } from 'react-router'

export default function AccesoDenegado() {
  return (
    <>
      <h1>Acceso denegado</h1>
      <p className="mensaje error" role="alert">Tu rol no tiene permiso para ver esta página.</p>
      <p><Link to="/">Volver al inicio</Link></p>
    </>
  )
}
