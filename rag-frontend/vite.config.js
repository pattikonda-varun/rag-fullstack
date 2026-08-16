import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Standard Vite + React setup. No extra config needed for a project this size.
export default defineConfig({
  plugins: [react()],
})
