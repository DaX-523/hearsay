import { expect, test, vi } from 'vitest'
import { api } from './api'

test('a double click sends one request, and both clicks get its answer', async () => {
  const fetch = vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 200 }))
  vi.stubGlobal('fetch', fetch)
  const [one, two] = await Promise.all([api('POST', '/case/accuse', { character_id: 1 }), api('POST', '/case/accuse', { character_id: 1 })])
  expect(one).toEqual({ ok: true })
  expect(two).toBe(one)
  expect(fetch).toHaveBeenCalledTimes(1)
  await api('POST', '/case/accuse', { character_id: 1 }) // the first one is over, so this is a new request
  await Promise.all([api('POST', '/x', { a: 1 }), api('POST', '/x', { a: 2 })])
  expect(fetch).toHaveBeenCalledTimes(4)
})
