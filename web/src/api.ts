export type Character = { id: number; name: string; flat: string; about: string; traits: string[] }
export type Building = { name: string; closed: boolean; characters: Character[] }
export type Message = {
  id: number
  sender: 'user' | 'character' | 'app'
  text: string
  created: string
  forgotten?: boolean
}
export type Memory = { id: number; text: string; updated: string; sources: Message[] }
export type Notebook = { summary: string; summary_pending: boolean; memories: Memory[] }
export type LiveEvent = { number: string; kind: string; character_id?: number; text?: string; count?: number; problem?: string }

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => {
    throw new ApiError(0, 'Cannot reach the server. Is `make api` running?')
  })
  if (!response.ok) {
    const detail = await response.json().then((b) => b.detail).catch(() => null)
    throw new ApiError(response.status, typeof detail === 'string' ? detail : 'Something went wrong. Please try again.')
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

/** Live updates. After a drop it reconnects and asks for everything after the last number it saw. */
export function listen(onEvent: (event: LiveEvent) => void): () => void {
  let since = ''
  let socket: WebSocket
  let timer: ReturnType<typeof setTimeout>
  let stopped = false
  const open = () => {
    socket = new WebSocket(`${location.origin.replace('http', 'ws')}/api/live${since && `?since=${since}`}`)
    socket.onmessage = ({ data }) => {
      const event: LiveEvent = JSON.parse(data)
      since = event.number
      onEvent(event)
    }
    socket.onclose = () => {
      if (!stopped) timer = setTimeout(open, 2000)
    }
  }
  open()
  return () => {
    stopped = true
    clearTimeout(timer)
    socket.close()
  }
}
