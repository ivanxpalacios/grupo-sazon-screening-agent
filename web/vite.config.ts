/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The Python server (`uv run sazi serve`) listens on this port.
const SERVER = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    // In development the browser asks Vite, and Vite forwards /api/... to Python without the
    // /api prefix: same origin, so no CORS.
    proxy: {
      '/api': { target: SERVER, rewrite: (path) => path.replace(/^\/api/, '') },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.ts'],
  },
})
