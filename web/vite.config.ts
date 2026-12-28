import { readFileSync } from 'node:fs'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The demo may load its own files and nothing else. The browser refuses every other address.
const ONLY_ITS_OWN = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:"

// What a chat or a social site shows when somebody shares the link. They need the whole address of the picture.
// `make share` draws it.
const DEMO_AT = 'https://hearsay.dakshdhama.in'
const [title, text] = ['Hearsay: who told your secret first?', 'You told three neighbours a secret, each in a slightly different version. One of them passed it on. Read what they say, and work out who.']
const PREVIEW = [
  ['og:type', 'website'],
  ['og:site_name', 'Hearsay'],
  ['og:url', `${DEMO_AT}/`],
  ['og:title', title],
  ['og:description', text],
  ['og:image', `${DEMO_AT}/share.png`],
  ['og:image:width', '1200'],
  ['og:image:height', '630'],
  ['og:image:alt', 'The front of Juniper House, with a curtain in every window. One window is lit.'],
  ['twitter:card', 'summary_large_image'],
].map(([name, content]) => ({ tag: 'meta', attrs: { [name!.startsWith('og:') ? 'property' : 'name']: name, content }, injectTo: 'head' as const }))

export default defineConfig(({ mode }) => {
  const demo = mode === 'demo'
  return {
    // `make demo` builds the public demo: a folder of files that works from any address, with no server.
    base: demo ? './' : '/',
    // The video for the portfolio shows an older recording, so that it does not give away the answer of the public demo.
    resolve: { alias: process.env.FILM ? [{ find: /^.*\/demo\/(case|reveal)\.json$/, replacement: `${import.meta.dirname}/recorded/film/$1.json` }] : [] },
    build: demo ? { outDir: '../demo/site', emptyOutDir: true } : {},
    plugins: [
      react(),
      tailwindcss(),
      demo && {
        name: 'only-its-own-files',
        transformIndexHtml: () => [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: ONLY_ITS_OWN }, injectTo: 'head-prepend' as const }],
      },
      demo && {
        name: 'preview-of-a-shared-link',
        transformIndexHtml: () => PREVIEW,
        generateBundle() {
          this.emitFile({ type: 'asset', fileName: 'share.png', source: readFileSync('../demo/share.png') })
        },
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
