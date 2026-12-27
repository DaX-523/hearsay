// Photographs every screen from the recorded case: `npm run shots`, with `npm run dev` already running.
// Usage: node scripts/shots.mjs [folder] [address] [only these names]
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright-core'

const [folder = '../docs/screens', address = 'http://localhost:5180', only] = process.argv.slice(2)
const SHOTS = [
  // name, recorded state, screen, what to do first
  ['first-screen', 'first', ''],
  ['loading', 'loading', ''],
  ['cannot-connect', 'broken', ''],
  ['building-start', 'new', ''],
  ['building-telling', 'telling', ''],
  ['building-day', 'morning', ''],
  ['building-night', 'night', ''],
  ['building-heard', 'heard', ''],
  ['building-full', 'full', ''],
  ['new-case', 'new', 'new'],
  ['flat', 'heard', 'flat/4'],
  ['flat-something-new', 'morning', 'flat/4'],
  ['flat-empty', 'new', 'flat/2'],
  ['flat-version-picker', 'telling', 'flat/5', (page) => page.getByRole('button', { name: 'Tell a secret' }).click()],
  ['flat-question-locked', 'morning', 'flat/2'],
  ['flat-straight-question', 'heard', 'flat/2', (page) => page.getByRole('button', { name: 'Ask if they told anyone' }).click()],
  ['flat-error', 'broken', 'flat/2'],
  ['courtyard', 'morning', 'courtyard'],
  ['notebook-heard', 'heard', 'notebook'],
  ['notebook', 'closed', 'notebook/3'],
  ['notebook-courtyard', 'closed', 'notebook/2'],
  ['notebook-empty', 'closed', 'notebook/5'],
  ['accuse', 'heard', 'accuse', (page) => page.getByRole('radio').first().check()],
  ['accuse-confirm', 'heard', 'accuse', async (page) => { await page.getByRole('radio').first().check(); await page.getByRole('button', { name: /^Accuse/ }).click() }],
  ['reveal-playing', 'closed', 'reveal', (page) => page.waitForTimeout(6800)],
  ['reveal-end', 'closed', 'reveal', (page) => page.getByRole('button', { name: 'Skip to the end' }).click()],
  ['reveal-seen-before', 'closed', 'reveal/end'],
  ['reveal-reduced-motion', 'closed', 'reveal', null, { reducedMotion: 'reduce' }],
  ['cast', 'closed', 'cast'],
  ['cast-builder', 'closed', 'cast/new'],
  ['cast-change', 'closed', 'cast/4', (page) => page.getByRole('button', { name: /^Hear how/ }).click()],
  ['cast-locked', 'morning', 'cast'],
  // The longest texts the app allows. Only taken when you ask for them by name.
  ['long-building', 'long', ''],
  ['long-accuse', 'long', 'accuse', (page) => page.getByRole('radio').first().check()],
  ['long-flat', 'long', 'flat/2'],
  ['long-reveal', 'long-closed', 'reveal', (page) => page.waitForTimeout(6200)],
  ['long-reveal-end', 'long-closed', 'reveal', (page) => page.getByRole('button', { name: 'Skip to the end' }).click()],
]

mkdirSync(folder, { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })
const problems = []
const jobs = SHOTS.filter(([name]) => (only ? only.split(',').includes(name) : !name.startsWith('long-'))).flatMap((shot) => [1440, 390].map((width) => [width, ...shot]))
await Promise.all([1, 2, 3, 4].map(async () => { // four at a time
  for (let job = jobs.shift(); job; job = jobs.shift()) {
    const [width, name, state, screen, prepare, more] = job
    const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 900 }, ...more })
    page.on('pageerror', (error) => problems.push(`${name} ${width}: ${error.message}`))
    page.on('console', (m) => m.type() === 'error' && problems.push(`${name} ${width}: ${m.text()}`))
    await page.goto(`${address}/?recorded=${state}#/${screen}`)
    await page.waitForTimeout(350)
    await prepare?.(page)
    await page.waitForTimeout(150)
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
    if (wide > 0) problems.push(`${name} ${width}: ${wide}px too wide`)
    await page.screenshot({ path: `${folder}/${name}-${width}.png`, fullPage: true })
    await page.close()
  }
}))
await browser.close()
console.log(problems.length ? problems.join('\n') : 'No errors, and nothing is wider than the screen.')
