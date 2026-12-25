export type Character = { id: number; name: string; flat: string; about: string; traits: string[] }
export type Building = { name: string; closed: boolean; characters: Character[] }
export type Message = {
  id: number
  sender: 'user' | 'character' | 'app'
  character_id?: number | null
  text: string
  created: string
  forgotten?: boolean
}
export type Memory = { id: number; text: string; updated: string; sources: Message[] }
export type Notebook = { summary: string; summary_pending: boolean; memories: Memory[] }
export type LiveEvent = {
  number: string
  kind: string
  place?: 'private' | 'courtyard'
  character_id?: number
  text?: string
  count?: number
  problem?: string
}
export type Case = {
  id: number
  state: 'telling' | 'day' | 'night' | 'closed'
  night: number
  last_night: number
  sentence: string
  values: string[] // the real detail first, then the 3 false ones
  told: { character_id: number; version: number }[]
  asked: { character_id: number; night: number } | null
  news: number[] // people whose window is lit
  can_accuse: boolean
  accusation: { character_id: number; correct: boolean } | null
}
export type Idea = { sentence: string; values: string[]; key_nouns: string[] }
export type Visit = {
  guest_id: number
  host_id: number
  lines: { character_id: number; text: string }[]
  telling: { from: number; to: number; value: string; changed: boolean } | null
}
export type Reveal = Case & { first: number[]; nights: { night: number; visits: Visit[] }[] }

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public spoils = false, // the message would have given the secret away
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
    const message = typeof detail === 'string' ? detail : detail?.message
    throw new ApiError(response.status, message ?? 'Something went wrong. Please check what you wrote and try again.', detail?.spoils)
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
