import { DEMO } from './mode'

export type Character = { id: number; name: string; flat: string; curtain: string; about: string; traits: string[] }
export type Resident = Omit<Character, 'traits'> & {
  samples: string[]
  gossip: number
  loyalty: number
  honesty: number
  closeness: Record<string, number>
}
export type WorldNote = { id: number; text: string; triggers: string[] }
export type Cast = { locked: boolean; fewest: number; most: number; characters: Resident[]; notes: WorldNote[] }
export type Building = { name: string; closed: boolean; characters: Character[] }
export type Message = {
  id: number
  sender: 'user' | 'character' | 'app'
  character_id?: number | null
  text: string
  created: string
  forgotten?: boolean
  fresh?: boolean // only in the demo: new since the last visit
  present?: number[] // only in the demo: who was in the courtyard
}
export type Memory = { id: number; text: string; updated: string; sources: Message[] }
export type Notebook = {
  summary: string
  summary_pending: boolean
  memories: Memory[]
  courtyard: { text: string; sources: Message[] }[]
  courtyard_pending: boolean
}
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
  asked: { character_id: number; night: number; answer: string | null } | null // the one straight question, and what they said
  heard: { character_id: number; night: number; text: string }[] // every hint so far, word for word
  news: number[] // people whose window is lit
  unread?: number[] // only in the demo: who has recorded lines that the visitor has not read. 0 is the courtyard
  mornings: string[] // when each night was over
  can_accuse: boolean
  can_ask: boolean // the one straight question: from the first hint on, until it is used
  accusation: { character_id: number; correct: boolean } | null
}
export type Idea = { sentence: string; values: string[]; key_nouns: string[] }
export type Visit = {
  guest_id: number
  host_id: number
  lines: { character_id: number; text: string }[]
  telling: { from: number; to: number; value: string; changed: boolean } | null
}
export type Reveal = Case & { first: number | null; nights: { night: number; visits: Visit[] }[] }

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public spoils = false, // the message would have given the secret away
  ) {
    super(message)
  }
}

type Send = (method: string, path: string, body?: unknown) => Promise<unknown>
let recorded: { send: Send } | undefined
/** Answers come from a recorded case and not from the server: in the demo, and while building the screens. Returns a way
 *  to say that something has happened. */
export const playRecorded = (send: Send) => {
  recorded = { send }
  return (kind: string) => {
    for (const handle of [...handlers]) handle({ number: '', kind })
  }
}

/** FastAPI sends a list when a field is wrong. Turn the first one into a sentence. */
function sentenceFrom(detail: unknown): string | undefined {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const { loc, msg } = detail[0] as { loc: (string | number)[]; msg: string }
    const field = String(loc.findLast((part) => typeof part === 'string') ?? '').replace('_', ' ')
    return `Please check "${field}": ${msg.replace('Value error, ', '')}`
  }
  return (detail as { message?: string } | null)?.message
}

const running = new Map<string, Promise<unknown>>()

/** Asks the server. A second click on the same button gets the answer to the first one, and sends nothing. */
export function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  if (method === 'GET') return ask<T>(method, path)
  const key = `${method} ${path} ${JSON.stringify(body)}`
  const same = running.get(key) as Promise<T> | undefined
  if (same) return same
  const answer = ask<T>(method, path, body).finally(() => running.delete(key))
  running.set(key, answer)
  return answer
}

async function ask<T>(method: string, path: string, body?: unknown): Promise<T> {
  if (DEMO || recorded) return recorded!.send(method, path, body) as Promise<T>
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => {
    throw new ApiError(0, 'Cannot reach the building. Check your connection and try again.')
  })
  if (!response.ok) {
    const detail = await response.json().then((b) => b.detail).catch(() => null)
    throw new ApiError(response.status, sentenceFrom(detail) ?? 'Something went wrong. Please try again.', detail?.spoils)
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

type Handler = (event: LiveEvent) => void
const handlers = new Set<Handler>()
let socket: WebSocket | undefined
let since = ''
let pause = 2000

function connect() {
  const mine = new WebSocket(`${location.origin.replace('http', 'ws')}/api/live${since && `?since=${since}`}`)
  socket = mine
  mine.onopen = () => {
    pause = 2000
    // Nobody can say what happened while the page was loading, so everyone looks again.
    if (!since) for (const handle of [...handlers]) handle({ number: '', kind: 'connected' })
  }
  mine.onmessage = ({ data }) => {
    const event: LiveEvent = JSON.parse(data)
    since = event.number
    for (const handle of [...handlers]) handle(event)
  }
  mine.onclose = () => {
    if (socket !== mine) return
    socket = undefined
    // After a drop, ask for everything after the last number we saw. A server that keeps saying no is asked less often.
    setTimeout(() => handlers.size && !socket && connect(), pause)
    pause = Math.min(pause * 2, 60_000)
  }
}

/** Live updates. Every screen shares one connection. */
export function listen(onEvent: Handler): () => void {
  handlers.add(onEvent)
  if (!DEMO && !socket && !recorded) connect()
  return () => {
    handlers.delete(onEvent)
    // React may take a handler away and put it back at once, so wait a moment before hanging up.
    setTimeout(() => {
      if (handlers.size || !socket) return
      const old = socket
      socket = undefined
      since = ''
      old.close()
    }, 500)
  }
}
