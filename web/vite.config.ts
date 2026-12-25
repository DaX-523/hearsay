import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The demo may load its own files and nothing else. The browser refuses every other address.
const ONLY_ITS_OWN = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:"

export default defineConfig(({ mode }) => {
  const demo = mode === 'demo'
  return {
    // `make demo` builds the public demo: a folder of files that works from any address, with no server.
    base: demo ? './' : '/',
    build: demo ? { outDir: '../demo/site', emptyOutDir: true } : {},
    plugins: [
      react(),
      tailwindcss(),
      demo && {
        name: 'only-its-own-files',
        transformIndexHtml: () => [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: ONLY_ITS_OWN }, injectTo: 'head-prepend' as const }],
      },
    ],
    server: {
      port: 5180,
      strictPort: true,
      // Same origin for the page and the API, so the session cookie works.
      proxy: { '/api': { target: 'http://127.0.0.1:8010', ws: true } },
    },
    preview: { port: 5190, strictPort: true },
  }
})
