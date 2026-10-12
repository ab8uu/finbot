import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const BACKEND_URL = process.env.FINBOT_BACKEND_URL ?? 'http://localhost:8000';

// The dev server proxies /api to the backend, so the browser sees one origin
// and the same relative base URL works in development and behind a gateway.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: BACKEND_URL, changeOrigin: true } },
  },
});
