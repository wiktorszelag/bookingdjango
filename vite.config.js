import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Adres backendu Django wykorzystywany przez proxy w trybie deweloperskim.
// W kontenerze Docker ruch /api obsługuje nginx (patrz nginx.conf).
const backendTarget = process.env.VITE_PROXY_TARGET || 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    strictPort: true,
    watch: {
      usePolling: true,
      interval: 300
    },
    proxy: {
      '/api': { target: backendTarget, changeOrigin: true },
      '/media': { target: backendTarget, changeOrigin: true }
    }
  }
});
