import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Puerto fijo: es el origen autorizado en CORS_ALLOWED_ORIGINS de la API.
  server: { port: 5173, strictPort: true },
})
