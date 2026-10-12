import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Same-origin /auth so the backend's httponly cookie works without CORS
  server: { proxy: { '/auth': 'http://localhost:8080', '/admin': 'http://localhost:8080' } },
})
