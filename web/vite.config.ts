import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// base relativo: funziona su GitHub Pages in qualsiasi sottocartella (utente.github.io/place-finder/)
export default defineConfig({
  base: './',
  plugins: [react()],
})
