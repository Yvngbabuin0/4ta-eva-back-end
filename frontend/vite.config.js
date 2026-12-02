import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ command, mode }) => {
  // Sin la dirección de la API, la app publicada no podría conectarse: se detiene la compilación.
  if (command === 'build' && !loadEnv(mode, process.cwd()).VITE_API_URL) {
    throw new Error('Falta VITE_API_URL (dirección de la API, terminada en /api).')
  }
  return {
    plugins: [react()],
    // Puerto fijo: es el origen autorizado en CORS_ALLOWED_ORIGINS de la API.
    server: { port: 5173, strictPort: true },
  }
})
