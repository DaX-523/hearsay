import { expect, test } from 'vitest'
import data from '../recorded/case.json'
import type { Reveal } from './api'
import { CURTAINS, clothName, fabric } from './fabric'
import { cutAt, firstAfterNight, heardAfter, story, toldBy, versionOf, withNew } from './story'

const values = ['Friday', 'Saturday', 'Sunday', 'Monday']
const visit = (guest_id: number, host_id: number, telling: Reveal['nights'][0]['visits'][0]['telling'] = null) => ({ guest_id, host_id, lines: [], telling })

test('the word travels, and a changed word shows what it was before', () => {
  const beats = story({
    told: [{ character_id: 1, version: 0 }, { character_id: 2, version: 1 }],
    values,
    nights: [
      { night: 1, visits: [visit(3, 1, { from: 1, to: 3, value: 'Sunday', changed: true }), visit(2, 4)] },
      { night: 2, visits: [visit(4, 3, { from: 3, to: 4, value: 'Sunday', changed: false })] },
    ],
  })
  expect(beats.map((b) => b.kind)).toEqual(['you-told', 'you-told', 'night', 'visit', 'telling', 'night', 'telling'])
  expect(beats[4]).toMatchObject({ from: 1, to: 3, before: 'Friday', word: 'Sunday', changed: true })
  expect(beats[6]).toMatchObject({ from: 3, to: 4, before: 'Sunday', word: 'Sunday', changed: false })
})

test('windows light up one by one, in the order people heard', () => {
  const beats = story({ ...data.reveal, can_ask: false } as Reveal)
  const lit = beats.map((_, i) => heardAfter(beats.slice(0, i + 1)).size)
  expect(lit).toEqual([...lit].sort((a, b) => a - b))
  const everyone = new Set([...data.reveal.told.map((t) => t.character_id), ...data.hearers.map((h) => h.character_id)])
  expect(new Set(heardAfter(beats).keys())).toEqual(everyone)
})

test('the detail is marked in the sentence, whatever its capitals', () => {
  expect(versionOf('The party is on friday night', values, 1)).toEqual(['The party is on ', 'Saturday', ' night'])
  expect(versionOf('No detail here', values, 1)).toEqual(['No detail here', '', ''])
})

test('every curtain has its own name and its own pattern, so colour is never the only sign', () => {
  expect(new Set(CURTAINS.map(clothName)).size).toBe(8)
  const shapes = CURTAINS.map((c) => String(fabric(c).backgroundImage).replace(/%23[0-9a-f]+/g, ''))
  expect(new Set(shapes).size).toBe(8)
})

test('the straight question is judged by what had happened by then', () => {
  const beats = story({
    told: [{ character_id: 1, version: 0 }],
    values,
    nights: [{ night: 1, visits: [visit(1, 2)] }, { night: 2, visits: [visit(1, 2, { from: 1, to: 2, value: 'Friday', changed: false })] }],
  })
  expect(toldBy(beats, 1, 1)).toEqual([])
  expect(toldBy(beats, 1, 2)).toEqual([2])
})

test('a talk shows where each night was, once', () => {
  const at = (id: number, hour: number) => ({ id, created: `2026-12-25T0${hour}:00:00+00:00` })
  const mornings = ['2026-12-25T02:30:00+00:00', '2026-12-25T04:30:00+00:00', '2026-12-25T05:30:00+00:00']
  expect([...firstAfterNight([at(1, 1), at(2, 2), at(3, 3), at(4, 4), at(5, 6)], mornings)]).toEqual([[3, 1], [5, 3]])
  expect(firstAfterNight([at(1, 1)], []).size).toBe(0)
})

test('a message that is there already is not added twice', () => {
  const [a, b, c] = [{ id: 1, text: 'Hi' }, { id: 2, text: 'Hello' }, { id: 3, text: 'And?' }]
  expect(withNew([a, b], [b, c])).toEqual([a, b, c])
  expect(withNew([a, c], [b])).toEqual([a, b, c])
})

test('the detail is marked in the exact words, whichever version it is', () => {
  const marked = (text: string, words = values) => cutAt(text, words).filter((_, i) => i % 2)
  expect(cutAt('On Saturday, was it?', values)).toEqual(['On ', 'Saturday', ', was it?'])
  expect(marked('FRIDAY or sunday')).toEqual(['FRIDAY', 'sunday'])
  expect(marked('Fridays, and the friday’s bread')).toEqual(['Fridays', 'friday’s'])
  expect(marked('Not a word about any day.')).toEqual([])
  expect(marked('A hen, then a cat', ['hen', 'cat'])).toEqual(['hen', 'cat']) // not inside another word
  expect(marked('It costs $5 (or so)', ['$5 (or so)', 'x'])).toEqual(['$5 (or so)'])
  const text = 'On Monday. On Monday?'
  expect(cutAt(text, values).join('')).toBe(text)
})
