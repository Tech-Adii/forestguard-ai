import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const proxy = { '/api': process.env.FORESTGUARD_PROXY_TARGET || 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: 5173, strictPort: true, proxy },
  test: { environment: 'jsdom' },
})
