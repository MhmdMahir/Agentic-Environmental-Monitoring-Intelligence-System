import path from 'node:path'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(__dirname, './src') } },
  // Same-origin /auth so the backend's httponly cookie works without CORS
  server: { proxy: { 
    '/auth': 'http://localhost:8001', 
    '/admin': 'http://localhost:8001', 
    '/chat': 'http://localhost:8001', 
    '/inventory': 'http://localhost:8001', 
    '/monitoring': 'http://localhost:8001', } },
})
