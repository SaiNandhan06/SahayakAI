import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // The security policy only allows fonts served as files, so never embed them in the CSS.
  build: { assetsInlineLimit: 0 },
  // The browser only talks to Vite in development, so no CORS setup is needed.
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
