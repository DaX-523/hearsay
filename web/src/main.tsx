import '@fontsource-variable/atkinson-hyperlegible-next'
import '@fontsource-variable/bricolage-grotesque/wdth.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import './index.css'

const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } })

// ?recorded=morning shows a recorded case, so the screens can be built and photographed without a server.
const state = new URLSearchParams(location.search).get('recorded')
if (import.meta.env.DEV && state) await import('./recorded').then(({ start }) => start(state))

// The public demo has no server at all.
if (import.meta.env.MODE === 'demo') await import('./demo').then(({ start }) => start())

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
)
