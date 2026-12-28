// Plays the built demo from the first screen to the reveal, at both sizes, and photographs it on the way.
// Usage: node scripts/demo.mjs [folder] [address], with `make demo` already running. Ends with an error if the page asks
// for anything that is not its own file.
import { mkdirSync, readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const [folder = '../docs/screens/demo', address = 'http://localhost:5190/'] = process.argv.slice(2)
const recording = JSON.parse(readFileSync(new URL('../../demo/case.json', import.meta.url)))
const { first } = JSON.parse(readFileSync(new URL('../../demo/reveal.json', import.meta.url)))
const name = (id) => recording.building.characters.find((c) => c.id === id).name
const hints = Object.entries(recording.flats).flatMap(([who, said]) => said.filter((m) => m.hint).map((m) => ({ ...m, who: Number(who) }))).sort((a, b) => a.night - b.night)

mkdirSync(folder, { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })
const problems = []
await Promise.all([1440, 390].map(async (width) => {
  const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 900 } })
  const asked = []
  page.on('request', (r) => asked.push(r.url()))
  page.on('pageerror', (error) => problems.push(`${width}: ${error.message}`))
  page.on('console', (m) => m.type() === 'error' && problems.push(`${width}: ${m.text()}`))
  const shot = async (what) => {
    await page.waitForTimeout(250)
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    if (wide > 0) problems.push(`${width}: ${what} is ${wide} px too wide`)
    await page.screenshot({ path: `${folder}/${what}-${width}.png`, fullPage: true })
  }
  const visit = (id) => page.getByRole('button', { name: new RegExp(`^(${name(id)}|.*${name(id).split(' ')[0]})`) }).first().click()
  const home = () => page.getByRole('button', { name: /Juniper House|Back/ }).first().click()

  await page.goto(address)
  await shot('1-first-screen')
  await page.getByRole('button', { name: 'Yes, open the recorded case' }).click()
  await page.getByRole('button', { name: 'Let the night pass' }).waitFor()
  await shot('2-start')
  await visit(first)
  await shot('3-a-source')
  await page.goto(`${address}#/`)
  for (let night = 1; night <= hints[0].night; night++) {
    await page.getByRole('button', { name: 'Let the night pass' }).click()
    if (night === 1) await shot('4-night')
    await page.getByText(new RegExp(`Night ${night} of 5`)).first().waitFor()
    await page.waitForTimeout(1900)
  }
  await shot('5-morning-with-a-lit-window')
  await visit(hints[0].who)
  await page.getByText(hints[0].text).waitFor()
  await shot('6-the-hint')
  await page.goto(`${address}#/courtyard`)
  await shot('7-courtyard')
  await page.goto(`${address}#/flat/${first}`)
  await page.getByRole('button', { name: 'Ask if they told anyone' }).click()
  await shot('8-the-one-question')
  await page.getByRole('button', { name: /^Ask/ }).last().click()
  await page.waitForTimeout(1200)
  await shot('9-the-answer')
  await page.goto(`${address}#/notebook`)
  await page.getByText(recording.answers[hints[0].night][first]).waitFor() // the answer is kept
  await shot('10-notebook')
  await page.goto(`${address}#/`)
  await shot('11-ready-to-accuse')
  if (asked.some((url) => url.includes('/reveal-'))) problems.push(`${width}: the answer was loaded before the accusation`)
  await page.goto(`${address}#/accuse`)
  await page.getByRole('radio', { name: new RegExp(name(first).split(' ')[0]) }).check()
  await page.getByRole('button', { name: /^Accuse/ }).click()
  await shot('12-accuse')
  await page.getByRole('button', { name: /^(Yes|Accuse)/ }).last().click()
  await page.waitForTimeout(7000)
  await shot('13-reveal')
  await page.getByRole('button', { name: 'Skip to the end' }).click()
  await page.getByText('Built by Daksh Dhama').waitFor()
  await shot('14-the-end')
  const elsewhere = asked.filter((url) => !url.startsWith(address) && !url.startsWith('data:'))
  if (elsewhere.length) problems.push(`${width}: asked for ${elsewhere.join(', ')}`)
  console.log(`${width}: ${asked.length} files, all its own: ${!elsewhere.length}`)
}))
await browser.close()
console.log(problems.length ? problems.join('\n') : 'No problems.')
process.exit(problems.length ? 1 : 0)
