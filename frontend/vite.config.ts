import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'VITE_');
  if (mode === 'production') {
    const configuredApi = env.VITE_API_BASE_URL;
    if (!configuredApi) {
      throw new Error('VITE_API_BASE_URL must be set for a production build.');
    }
    let apiUrl: URL;
    try { apiUrl = new URL(configuredApi); }
    catch { throw new Error('VITE_API_BASE_URL must be an absolute HTTPS URL in production.'); }
    const hostname = apiUrl.hostname.toLowerCase();
    const isLocalhost = hostname === 'localhost' || hostname.endsWith('.localhost') || hostname === '[::1]' || /^(127(?:\.\d{1,3}){3}|0\.0\.0\.0)$/.test(hostname);
    if (apiUrl.protocol !== 'https:' || isLocalhost) {
      throw new Error('Production VITE_API_BASE_URL must use HTTPS and must not point to localhost.');
    }
  }

  return {
    plugins: [react()],
    server: { host: 'localhost', port: 5173 },
  };
});
