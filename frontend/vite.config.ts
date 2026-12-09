import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Las llamadas a /api se reenvían al backend (FastAPI). API_TARGET permite usar otro.
    proxy: { '/api': process.env.API_TARGET ?? 'http://localhost:8000' },
    port: Number(process.env.PORT ?? 5173),
  },
})
