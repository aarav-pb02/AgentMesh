import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

const backend = process.env.AGENTMESH_BACKEND ?? 'http://127.0.0.1:8000'
export default defineConfig({
  plugins: [react(), tailwind()],
  server: { host: '127.0.0.1', proxy: { '/api': { target: backend, ws: true } } },
  build: { rollupOptions: { output: { manualChunks(id) {
    if (id.includes('/node_modules/@xyflow/')) return 'network'
    if (id.includes('/node_modules/recharts/') || id.includes('/node_modules/d3-')) return 'charts'
  } } } },
})
