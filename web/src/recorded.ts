// Only for building the screens: a recorded case instead of the server. Open /?recorded=morning and so on.
// It never ships: main.tsx loads it only in development.
import recording from '../recorded/case.json'
import { ApiError, type Building, type Case, type Cast, playRecorded, type Resident } from './api'

export const STATES = ['first', 'loading', 'broken', 'new', 'telling', 'morning', 'heard', 'night', 'over', 'closed', 'full', 'ended', 'long', 'long-closed'] as const
type State = (typeof STATES)[number]

const ida: Omit<Resident, 'closeness'> = {
  id: 6, name: 'Ida Quill', flat: '4A', curtain: 'zigzag', about: 'Mends umbrellas. Speaks very softly.', gossip: 6, loyalty: 2, honesty: 9,
  samples: ['It only leaks when it rains.', 'Hush, the glue is drying.', 'I had a parrot once.'],
}

export function start(state: string) {
  const is = (...states: State[]) => states.includes(state as State)
  const data = is('long', 'long-closed') ? longest(recording) : recording
  const { hearers, reveal } = data
  const people = is('full') ? [...data.characters, ida] : data.characters
  const building: Building = {
    name: 'Juniper House',
    closed: is('ended'),
    characters: people.map(({ id, name, flat, curtain, about }) => ({
      id, name, flat, curtain, about, traits: (data.traits as Record<string, string[]>)[id] ?? ['Likes a chat', 'Easily swayed', 'Very honest'],
    })),
  }
  const closed = { ...reveal, can_ask: false } as Case
  const until = (night: number): Case => ({ ...closed, accusation: null, asked: null, heard: [], night, mornings: closed.mornings.slice(0, night) })
  const news = hearers.map((h) => h.character_id)
  const now: Case | null = is('closed', 'long-closed') ? closed
    : is('telling') ? { ...until(0), state: 'telling', told: closed.told.slice(0, 1) }
    : is('morning', 'full') ? { ...until(4), state: 'day', news, can_accuse: false }
    : is('heard', 'long') ? { ...until(4), state: 'day', can_accuse: true, can_ask: true, heard: closed.heard }
    : is('night') ? { ...until(3), state: 'night' }
    : is('over') ? { ...until(5), state: 'day', can_accuse: true, asked: closed.asked, heard: closed.heard }
    : null
  const cast: Cast = {
    locked: now !== null && now.state !== 'closed',
    fewest: 4, most: 6, notes: data.notes,
    characters: people.map((p) => ({
      ...p,
      closeness: Object.fromEntries(people.filter((o) => o.id !== p.id).map((o) => [
        o.id, (data.closeness.find(([a, b]) => (a === p.id && b === o.id) || (a === o.id && b === p.id))?.[2] as number) ?? 5])),
    })),
  }
  const quiet = is('new', 'telling')
  // Nothing that was said after the moment that this state shows.
  // Whoever still has something new to say has not been visited since the last night.
  const next = now && closed.mornings[now.night]
  const last = now && closed.mornings[now.night - 1]
  const soFar = <T extends { created: string }>(said: T[]) => said.filter((m) => !next || Date.parse(m.created) < Date.parse(next))
  // The player had everything forgotten in the end, so these are written by hand: this one from what they told Odile, and
  // the one from the courtyard below from what Bram said there.
  const memories = [{ character_id: 3, text: 'The neighbour would love to come up for tea.' }]

  playRecorded(async (method, path) => {
    await new Promise((done) => setTimeout(done, 60))
    if (is('loading')) return new Promise(() => {})
    if (path === '/building') {
      if (is('first')) throw new ApiError(401, 'Please start on the first screen.')
      if (is('broken') && !location.hash.replace('#/', '')) throw new ApiError(0, 'Cannot reach the building. Check your connection and try again.')
      return building
    }
    if (path === '/case' && method === 'GET') return is('broken') ? closed : now
    if (is('broken')) throw new ApiError(500, 'Something went wrong. Please try again.')
    if (path === '/cast') return cast
    if (path === '/cast/sample') return { asked: 'Good morning. I just moved into 2B. What should I know about this place?', reply: 'Mind the drip by the stairs. It is mine, I am mending it.' }
    if (path === '/case/reveal') return reveal
    if (path === '/courtyard/messages' && method === 'GET') return quiet ? [] : soFar(data.courtyard)
    const [, of, id = '', what] = path.split('/')
    if (method === 'GET' && of === 'characters') {
      const said = quiet ? [] : soFar((data.messages as Record<string, { sender: string; text: string; created: string }[]>)[id] ?? [])
        .filter((m) => !last || !now.news.includes(Number(id)) || Date.parse(m.created) < Date.parse(last))
      if (what === 'messages') return said
      const mine = quiet ? [] : memories.filter((m) => String(m.character_id) === id)
      const from = said.filter((m) => m.sender === 'user' && /\btea\b/i.test(m.text))
      return { summary: mine.length ? 'You talked about the neighbour’s day and about the building.' : '', summary_pending: false,
        memories: mine.map((m, i) => ({ id: i, text: m.text, updated: '', sources: from })),
        courtyard: id === '2' && !quiet ? [{ text: 'Bram Kessler offered cardamom buns to everyone in the courtyard.', sources: soFar(data.courtyard).filter((m) => m.text.includes('buns still warm')) }] : [],
        courtyard_pending: false }
    }
    throw new ApiError(409, 'This is a recording, so nothing can change here.')
  })
}

/** The longest names, secret and details that the app allows, to see that nothing breaks the layout. */
function longest(from: typeof recording): typeof recording {
  const to = structuredClone(from)
  const values = ['the third-floor laundry of Mr Fitzwilliam', 'the old orangery behind the fig tree now', 'the subbasement', 'Llanfairpwllgwyngyllgogerychwyrndrobwll'].map((v) => v.slice(0, 40))
  const old = to.reveal.values
  to.characters.forEach((c, i) => { if (i % 2) c.name = 'Maximiliana-Bartholomea Quill-Hawthorne'.slice(0, 30) })
  to.reveal.sentence = `The person who used to look after the building for all those years has hidden every spare key, and the good silver, inside ${values[0]}`
  to.reveal.values = values
  for (const { visits } of to.reveal.nights) for (const { telling } of visits) if (telling) Object.assign(telling, { value: values[(old.indexOf(telling.value) + 3) % 4], changed: true })
  return to
}
