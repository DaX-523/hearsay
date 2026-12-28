// The public demo: one recorded case instead of a server. The visitor reads it morning by morning, asks one neighbour the
// one question, accuses somebody and watches the reveal. Nothing that they do leaves their browser.
import recording from '../../demo/case.json'
import { ApiError, type Building, type Case, type Message, playRecorded, type Reveal } from './api'

type Spoken = { night: number; who: number | null; text: string; hint?: boolean; present?: number[] }
type Progress = {
  in: boolean
  night: number
  read: Record<string, number> // on which morning they last opened this flat, or the courtyard
  asked: { character_id: number; night: number } | null
  accusation: Case['accusation']
}

const NEW: Progress = { in: false, night: 0, read: {}, asked: null, accusation: null }
const flats = recording.flats as Record<string, Spoken[]>
const yard: Spoken[] = recording.courtyard
const answers = recording.answers as Record<string, Record<string, string>>
const people = recording.building.characters

// The recording holds no times, only which morning it was. The screens want times, so each morning gets an hour.
const HOUR = 3_600_000
const at = (night: number, minute = 0) => new Date(Date.UTC(2026, 0, 1) + night * HOUR + minute * 60_000).toISOString()

export function start(keep: Pick<Storage, 'getItem' | 'setItem'> = sessionStorage, pause = 1600) {
  const saved = keep.getItem('hearsay-demo')
  let now: Progress = saved ? JSON.parse(saved) : NEW
  let asleep = false
  const change = (what: Partial<Progress>) => {
    now = { ...now, ...what }
    keep.setItem('hearsay-demo', JSON.stringify(now))
  }

  /** What was said in one place up to this morning, with what is new since the last visit. */
  const said = (lines: Spoken[], place: string): Message[] => {
    const last = now.read[place]
    return lines.filter((line) => line.night <= now.night).map((line, i) => ({
      id: line.night * 1000 + i,
      sender: line.who ? 'character' : 'user',
      character_id: line.who,
      text: line.text,
      created: at(line.night, i % 60),
      fresh: last !== undefined && line.night > last,
      present: line.present,
    }))
  }

  const flat = (id: string): Message[] => {
    const lines = said(flats[id] ?? [], id)
    const { asked } = now
    if (String(asked?.character_id) !== id) return lines
    const [night, created] = [asked!.night, at(asked!.night, 59)]
    const mine: Message[] = [
      { id: night * 1000 + 998, sender: 'user', text: recording.question, created },
      { id: night * 1000 + 999, sender: 'character', character_id: Number(id), text: answers[night]![id]!, created },
    ]
    return [...lines, ...mine].sort((a, b) => a.id - b.id)
  }

  const isNew = (lines: Spoken[], place: string) => lines.some((line) => line.night <= now.night && line.night > (now.read[place] ?? -1))

  const theCase = (): Case => {
    const heard = people.flatMap(({ id }) => flats[id]!.filter((line) => line.hint && line.night <= (now.read[id] ?? -1))
      .map((line) => ({ character_id: id, night: line.night, text: line.text }))).sort((a, b) => a.night - b.night)
    const news = people.filter(({ id }) => flats[id]!.some((line) => line.hint && line.night <= now.night && line.night > (now.read[id] ?? -1)))
    return {
      id: 1,
      state: now.accusation ? 'closed' : asleep ? 'night' : now.night ? 'day' : 'telling',
      night: now.night,
      last_night: recording.last_night,
      sentence: recording.sentence,
      values: recording.values,
      told: recording.told,
      asked: now.asked && { ...now.asked, answer: answers[now.asked.night]![now.asked.character_id]! },
      heard,
      news: now.accusation ? [] : news.map((c) => c.id),
      unread: [...people.filter(({ id }) => isNew(flats[id]!, String(id))).map((c) => c.id), ...(isNew(yard, 'courtyard') ? [0] : [])],
      mornings: Array.from({ length: now.night }, (_, i) => at(i + 1)),
      can_accuse: !now.accusation && !asleep && heard.length > 0,
      can_ask: !now.accusation && !asleep && heard.length > 0 && !now.asked,
      accusation: now.accusation,
    }
  }

  // The answer is in a file of its own, and the browser asks for it only after the accusation.
  const theEnd = async (): Promise<Reveal> => {
    const { first, nights } = (await import('../../demo/reveal.json')).default as unknown as Pick<Reveal, 'first' | 'nights'>
    return { ...theCase(), first, nights: nights.filter((n) => n.night <= now.night) }
  }

  const emit = playRecorded(async (method, path, body) => {
    const [, of, id = '', what] = path.split('/')
    if (path === '/session') return change({ ...NEW, in: true })
    if (!now.in) throw new ApiError(401, 'Please start on the first screen.')
    if (path === '/building') return { ...recording.building, closed: false } satisfies Building
    if (path === '/restart') return change(NEW)
    if (path === '/case' && method === 'GET') return theCase()
    if (path === '/case/night' && !asleep && !now.accusation && now.night < recording.last_night) {
      asleep = true
      setTimeout(() => {
        asleep = false
        change({ night: now.night + 1 })
        emit('morning')
      }, pause)
      return { ok: true }
    }
    if (path === '/case/accuse' && theCase().can_accuse) {
      const { character_id } = body as { character_id: number }
      const { first } = await theEnd()
      change({ accusation: { character_id, correct: character_id === first } })
      return theCase()
    }
    if (path === '/case/reveal' && now.accusation) return theEnd()
    const place = of === 'courtyard' ? 'courtyard' : of === 'characters' && flats[id] ? id : undefined
    if (place && method === 'GET' && path.endsWith('/messages')) {
      const lines = place === id ? flat(id) : said(yard, place)
      if (now.read[place] !== now.night) {
        change({ read: { ...now.read, [place]: now.night } })
        setTimeout(() => emit('night_started')) // look at the case again: the window goes dark, and the hint goes into the list
      }
      return lines
    }
    if (place === id && what === 'straight-question' && theCase().can_ask) {
      change({ asked: { character_id: Number(id), night: now.night } })
      return flat(id).filter((m) => m.id % 1000 >= 998)
    }
    throw new ApiError(409, 'This is a recording, so nothing else can happen here.')
  })
}
