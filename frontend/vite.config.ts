import { fileURLToPath, URL } from 'node:url';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';

const adapter = (mode: string) =>
  fileURLToPath(
    new URL(
      mode === 'test' ? './src/services/adapter.mock.ts' : './src/services/adapter.real.ts',
      import.meta.url,
    ),
  );

function assertProductionApiConfig(mode: string): void {
  const env = loadEnv(mode, process.cwd(), '');
  const raw = (process.env.VITE_API_BASE_URL ?? env.VITE_API_BASE_URL ?? '').trim();
  if (!raw) {
    throw new Error(
      'VITE_API_BASE_URL is required for production builds (for example ' +
        'https://your-backend.onrender.com). Set it in the build environment.',
    );
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error('VITE_API_BASE_URL must be an absolute http(s) URL.');
  }
  if (!['http:', 'https:'].includes(parsed.protocol)) {
    throw new Error('VITE_API_BASE_URL must use http:// or https://.');
  }
  if (parsed.pathname !== '/' && parsed.pathname !== '') {
    throw new Error('VITE_API_BASE_URL must be the server origin without a path.');
  }
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(parsed.hostname);
  if (parsed.protocol !== 'https:' && !local) {
    throw new Error(
      'VITE_API_BASE_URL must use https:// for hosted builds; only localhost may use http://.',
    );
  }
}

export default defineConfig(({ mode, command }) => {
  if (command === 'build') assertProductionApiConfig(mode);

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
        '@api-adapter': adapter(mode),
      },
    },
    server: {
      port: 5173,
    },
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./src/test/setup.ts'],
      css: true,
    },
  };
});
