import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // O .env é um só, na raiz do repo (D19).
  envDir: '..',
  // O redirect_uri do Keycloak é fixo: porta ocupada falha em vez de trocar de porta.
  server: { port: 5173, strictPort: true },
})
