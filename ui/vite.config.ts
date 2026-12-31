import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// The browser only talks to this origin. Dev and preview servers forward API traffic to the
// ch43 API: port 19043 on the host, or http://api:8000 inside docker compose (API_PROXY_TARGET).
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:19043';

const apiRoutes = ['/v1', '/health', '/openapi.json', '/docs'];

const proxy = Object.fromEntries(apiRoutes.map((route) => [route, { target: apiTarget, changeOrigin: true, ws: false }]));

export default defineConfig({
  plugins: [react()],
  server: { port: 18043, proxy },
  preview: { port: 18043, proxy },
  test: {
    environment: 'jsdom',
    setupFiles: ['src/test/setup.ts'],
    include: ['src/**/*.test.ts', 'src/**/*.test.tsx'],
  },
});
