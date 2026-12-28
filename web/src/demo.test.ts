import { beforeEach, expect, test } from 'vitest'
import recording from '../../demo/case.json'
import reveal from '../../demo/reveal.json'
import { api, type Building, type Case, type Message, type Reveal } from './api'
import { start } from './demo'

const kept = new Map<string, string>()
const keep = { getItem: (key: string) => kept.get(key) ?? null, setItem: (key: string, value: string) => void kept.set(key, value) }
const now = () => api<Case>('GET', '/case')
const read = (who: number) => api<Message[]>('GET', `/characters/${who}/messages`)
const night = async () => {
  await api('POST', '/case/night')
  await new Promise((done) => setTimeout(done, 5))
}
const hints = Object.entries(recording.flats).flatMap(([who, said]) => said.filter((m) => 'hint' in m).map((m) => ({ ...m, who: Number(who) })))
const [first, second] = hints.sort((a, b) => a.night - b.night)

beforeEach(async () => {
  kept.clear()
  start(keep, 1)
  await api('POST', '/session', { over_18: true })
})

test('the whole case, from the first screen to the reveal', async () => {
  expect((await api<Building>('GET', '/building')).characters).toHaveLength(5)
  expect(await now()).toMatchObject({ state: 'telling', night: 0, can_accuse: false, news: [], heard: [] })
  for (let i = 0; i < first!.night; i++) await night()

  // A window is lit until the visitor opens it. Then the hint goes into the list, and they may ask and accuse.
  expect(await now()).toMatchObject({ state: 'day', night: first!.night, news: [first!.who], can_accuse: false, can_ask: false })
  await expect(api('POST', `/characters/${reveal.first}/straight-question`)).rejects.toThrow('recording')
  expect((await read(first!.who)).map((m) => m.text)).toContain(first!.text)
  expect(await now()).toMatchObject({ news: [], can_accuse: true, can_ask: true, heard: [{ character_id: first!.who, text: first!.text }] })

  // One question, with the answer that was recorded for this person on this morning.
  const who = recording.told[0]!.character_id
  const answer = (recording.answers as Record<string, Record<string, string>>)[first!.night]![who]
  expect((await api<Message[]>('POST', `/characters/${who}/straight-question`)).map((m) => m.text)).toEqual([recording.question, answer])
  expect(await now()).toMatchObject({ can_ask: false, asked: { character_id: who, night: first!.night, answer } })
  await expect(api('POST', '/characters/2/straight-question')).rejects.toThrow('recording')
  expect((await read(who)).at(-1)?.text).toBe(answer)

  await expect(api('GET', '/case/reveal')).rejects.toThrow()
  expect((await api<Case>('POST', '/case/accuse', { character_id: reveal.first })).accusation).toEqual({ character_id: reveal.first, correct: true })
  const end = await api<Reveal>('GET', '/case/reveal')
  expect(end.nights.map((n) => n.night)).toEqual(Array.from({ length: first!.night }, (_, i) => i + 1)) // not the nights that never came
  await expect(api('POST', '/case/night')).rejects.toThrow()
})

test('nothing from a later morning can be read, and new lines are marked', async () => {
  await read(second!.who)
  for (let i = 1; i <= recording.last_night; i++) {
    await night()
    const said = await read(second!.who)
    expect(said.some((m) => m.text === second!.text)).toBe(i >= second!.night)
    if (i === second!.night) expect(said.find((m) => m.text === second!.text)?.fresh).toBe(true)
  }
  await expect(api('POST', '/case/night')).rejects.toThrow() // there are only 5
})

test('before the accusation, nothing says who visited whom or who told', async () => {
  const shown: unknown[] = []
  for (let i = 0; i <= recording.last_night; i++) {
    shown.push(await now(), await api('GET', '/building'), await api('GET', '/courtyard/messages'))
    for (const { id } of recording.building.characters) shown.push(await read(id))
    if (i < recording.last_night) await night()
  }
  const all = JSON.stringify([shown, recording])
  for (const field of ['visits', 'telling', 'guest_id', 'first', 'changed']) expect(all).not.toContain(`"${field}":`)
  for (const { visits } of reveal.nights) for (const { lines } of visits) for (const { text } of lines) expect(all).not.toContain(JSON.stringify(text))
})

test('a wrong accusation, and then the same case from the start', async () => {
  for (let i = 0; i < first!.night; i++) await night()
  await read(first!.who)
  const wrong = recording.told.find((t) => t.character_id !== reveal.first)!.character_id
  expect((await api<Case>('POST', '/case/accuse', { character_id: wrong })).accusation?.correct).toBe(false)
  start(keep, 1) // the page is loaded again
  expect((await now()).state).toBe('closed')
  await api('POST', '/restart')
  await expect(api('GET', '/building')).rejects.toThrow('first screen')
})
