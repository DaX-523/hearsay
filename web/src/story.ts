// Turns the reveal into beats: small steps that play one after the other, and that also make the plain list.
import type { Reveal } from './api'

export type Beat =
  | { kind: 'you-told'; to: number; word: string }
  | { kind: 'night'; night: number }
  | { kind: 'visit'; night: number; guest: number; host: number }
  | { kind: 'telling'; night: number; guest: number; host: number; from: number; to: number; before: string; word: string; changed: boolean }

export function story(reveal: Pick<Reveal, 'told' | 'values' | 'nights'>): Beat[] {
  const heard = new Map(reveal.told.map((t) => [t.character_id, reveal.values[t.version]!]))
  const beats: Beat[] = reveal.told.map((t) => ({ kind: 'you-told', to: t.character_id, word: reveal.values[t.version]! }))
  for (const { night, visits } of reveal.nights) {
    beats.push({ kind: 'night', night })
    // Visits without news come first, so a night ends with what matters.
    for (const visit of [...visits].sort((a, b) => Number(!!a.telling) - Number(!!b.telling))) {
      const { guest_id: guest, host_id: host, telling } = visit
      if (!telling) beats.push({ kind: 'visit', night, guest, host })
      else {
        const { from, to, value: word, changed } = telling
        beats.push({ kind: 'telling', night, guest, host, from, to, before: heard.get(from) ?? word, word, changed })
        heard.set(to, word)
      }
    }
  }
  return beats
}

/** Adds new messages to a talk. Some can be there already, when the page has looked again in the meantime. */
export function withNew<T extends { id: number }>(old: T[], added: T[]): T[] {
  const all = new Map([...old, ...added].map((m) => [m.id, m]))
  return [...all.values()].sort((a, b) => a.id - b.id)
}

/** Did this person pass it on, up to and with this night? For the reveal of the straight question. */
export function toldBy(beats: Beat[], who: number, night: number): number[] {
  return beats.flatMap((b) => (b.kind === 'telling' && b.from === who && b.night <= night ? [b.to] : []))
}

/** Which messages are the first after a night: message id to night. */
export function firstAfterNight(messages: { id: number; created: string }[], mornings: string[]): Map<number, number> {
  const first = new Map<number, number>()
  const nightOf = (created: string) => mornings.filter((m) => Date.parse(m) <= Date.parse(created)).length
  let before = 0
  for (const { id, created } of messages) {
    const night = nightOf(created)
    if (night > before) first.set(id, night)
    before = night
  }
  return first
}

/** What each person has heard after these beats. These are the lit windows. */
export function heardAfter(beats: Beat[]): Map<number, string> {
  const heard = new Map<number, string>()
  for (const beat of beats) if (beat.kind === 'you-told' || beat.kind === 'telling') heard.set(beat.to, beat.word)
  return heard
}

/** A line cut at every mention of one of these words. Every second piece is a mention, so that it can be marked. */
export function cutAt(text: string, words: string[]): string[] {
  const any = words.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/['’]/g, "['’]")).join('|')
  return text.split(new RegExp(`(?<![\\p{L}\\p{N}])((?:${any})(?:['’]s|es|s)?)(?![\\p{L}\\p{N}])`, 'iu'))
}

/** The secret in one of its versions, cut in three so that the detail can be marked. */
export function versionOf(sentence: string, values: string[], version: number): [string, string, string] {
  const at = sentence.toLowerCase().indexOf(values[0]!.toLowerCase())
  if (at < 0) return [sentence, '', '']
  return [sentence.slice(0, at), values[version]!, sentence.slice(at + values[0]!.length)]
}
