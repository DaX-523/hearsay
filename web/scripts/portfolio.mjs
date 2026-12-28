// The video and the pictures for a portfolio: `make portfolio`. Needs Chrome and ffmpeg, and no key.
// It plays an older recorded case from start to end, so that nobody sees the answer of the public demo here.
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright-core'
import { build, preview } from 'vite'

const out = resolve(process.argv[2] ?? '../docs/portfolio')
const folder = mkdtempSync(join(tmpdir(), 'hearsay-portfolio-'))
const site = join(folder, 'site')
mkdirSync(out, { recursive: true })
process.env.FILM = '1'
await build({ mode: 'demo', logLevel: 'error', build: { outDir: site } })

const recording = JSON.parse(readFileSync('recorded/film/case.json'))
const { first } = JSON.parse(readFileSync('recorded/film/reveal.json'))
const name = (id) => recording.building.characters.find((c) => c.id === id).name.split(' ')[0]
const [hint] = Object.entries(recording.flats).flatMap(([who, said]) => said.filter((m) => m.hint).map((m) => ({ ...m, who: Number(who) }))).sort((a, b) => a.night - b.night)
const clue = recording.values[recording.told.find((t) => t.character_id === first).version]

// The app on the right, as large as it is for a visitor, and words on the left that can still be read in a small video.
const style = readdirSync(join(site, 'assets')).find((file) => file.endsWith('.css'))
writeFileSync(join(site, 'stage.html'), `<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="./assets/${style}"><style>
  html, body { margin: 0; height: 1080px; overflow: hidden; background: #3a1d3b }
  #app { position: absolute; left: 480px; width: 1440px; height: 1080px; overflow: hidden; background: #bbd9ee }
  iframe { width: 1440px; height: 1080px; border: 0; transform-origin: 0 0; transition: transform 900ms cubic-bezier(.4, 0, .2, 1) }
  #words { position: absolute; inset: 0 auto 0 0; width: 480px; box-sizing: border-box; padding: 64px 48px; color: #fff; font-family: 'Bricolage Grotesque Variable', sans-serif }
  #title { font-size: 44px; font-weight: 800 }
  #say { position: absolute; top: 300px; right: 48px; left: 48px; margin: 0; font-size: 54px; font-weight: 700; line-height: 1.14; letter-spacing: -.01em; text-wrap: pretty; transition: opacity 250ms }
  #site { position: absolute; bottom: 64px; font-size: 27px; font-weight: 600; color: #ffc46b }
  #end { position: absolute; inset: 0; display: grid; align-content: center; gap: 44px; padding: 0 160px; background: #24315e; color: #fff; font-family: 'Bricolage Grotesque Variable', sans-serif; opacity: 0; transition: opacity 600ms; pointer-events: none }
  #end p { margin: 0; max-width: 1500px; font-size: 44px; font-weight: 500; line-height: 1.3 }
  #end p:first-child { font-size: 92px; font-weight: 800; line-height: 1.06 }
  #end p:last-child { color: #ffc46b; font-weight: 700 }
  #mouse { pointer-events: none; position: absolute; left: 0; top: 0; width: 34px; height: 34px; transition: transform 700ms cubic-bezier(.4, 0, .2, 1); transform: translate(1300px, 1000px) }
</style>
<div id="app"><iframe src="./index.html"></iframe></div>
<div id="words"><div id="title">Hearsay</div><p id="say"></p><div id="site">hearsay.dakshdhama.in</div></div>
<svg id="mouse" viewBox="0 0 24 24"><path d="M4 2v17l4.6-4.2 2.9 6.6 3-1.3-2.9-6.5 6.2-.4z" fill="#fff" stroke="#3a1d3b" stroke-width="1.6" stroke-linejoin="round"/></svg>
<div id="end"><p>Code decides who knows.<br>The AI only finds the words.</p><p>In 150 pressure tests, Hearsay gave away 0 secrets and a normal prompt gave away 20, after my hand check.</p><p>Play the recorded case at hearsay.dakshdhama.in</p></div>`)

const server = await preview({ mode: 'demo', logLevel: 'error', build: { outDir: site }, preview: { port: 5192, strictPort: true } })
const address = 'http://localhost:5192'
const browser = await chromium.launch({ channel: 'chrome' })

async function film() {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`${address}/stage.html`)
  const app = page.frameLocator('iframe')
  const wait = (ms) => page.waitForTimeout(ms)
  const say = async (words) => {
    await page.evaluate((w) => { const p = document.querySelector('#say'); p.style.opacity = 0; setTimeout(() => { p.textContent = w; p.style.opacity = 1 }, 250) }, words)
    await wait(300)
  }
  const move = (x, y) => page.evaluate(([x, y]) => { document.querySelector('#mouse').style.transform = `translate(${x}px, ${y}px)` }, [x, y])
  const click = async (what) => {
    await what.scrollIntoViewIfNeeded()
    const box = await what.boundingBox()
    const [x, y] = [box.x + Math.min(box.width / 2, 140), box.y + box.height / 2]
    await move(x, y)
    await wait(850)
    await page.mouse.click(x, y)
    await page.mouse.move(1900, 1070) // no window stays marked under the pointer
  }
  /** Moves the camera towards something, and never past the edge of the app. */
  const look = async (what, by) => {
    const box = await what.boundingBox()
    const at = (middle, size) => Math.min(0, Math.max(size - size * by, size / 2 - middle * by))
    const [x, y] = [at(box.x - 480 + box.width / 2, 1440), at(box.y + box.height / 2, 1080)]
    await move(1890, 1060)
    await page.evaluate(([x, y, by]) => { document.querySelector('iframe').style.transform = `translate(${x}px, ${y}px) scale(${by})` }, [x, y, by])
    await wait(950)
  }
  const back = async () => {
    await page.evaluate(() => { document.querySelector('iframe').style.transform = 'none' })
    await wait(950)
  }
  const button = (words) => app.getByRole('button', { name: words })
  const visit = (id) => click(app.getByRole('button', { name: new RegExp(`^\\S+ ${name(id)}`) }).first())
  const home = async () => { await app.getByText(/Back to the building/).first().click(); await wait(500) }

  await button('Yes, open the recorded case').click()
  await button('Let the night pass').waitFor()
  await page.mouse.move(1900, 1070)
  await say('Five AI neighbours. All of them gossip.')
  await wait(600)

  const frames = []
  const camera = await page.context().newCDPSession(page)
  camera.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    const file = join(folder, `${String(frames.length).padStart(5, '0')}.jpg`)
    writeFileSync(file, Buffer.from(data, 'base64'))
    frames.push([file, metadata.timestamp])
    camera.send('Page.screencastFrameAck', { sessionId }).catch(() => {})
  })
  await camera.send('Page.startScreencast', { format: 'jpeg', quality: 95 })
  await wait(2600)
  await say('Tell three of them a secret. Each one gets a different version.')
  await look(app.getByText('You told').first().locator('xpath=..'), 1.75)
  await wait(3400)
  await back()
  await say('Then let the nights pass.')
  for (let night = 1; night <= hint.night; night++) {
    await click(button('Let the night pass'))
    await app.getByText(new RegExp(`Night ${night} of`)).first().waitFor()
    await wait(900)
  }
  await say(`${name(hint.who)}’s window is lit. Someone has talked.`)
  await wait(900)
  await visit(hint.who)
  const words = app.getByText(hint.text).first()
  await words.waitFor()
  await words.scrollIntoViewIfNeeded()
  await wait(700)
  await look(words, 1.7)
  await say(`“${clue[0].toUpperCase()}${clue.slice(1)}”? You told that version to only one neighbour.`)
  await wait(3700)
  await back()
  await home()
  await say(`You have one straight question. ${name(first)} gets it.`)
  await visit(first)
  await wait(500)
  await click(button('Ask if they told anyone'))
  await wait(700)
  await click(button(/^Ask/).last())
  const answer = app.getByText(recording.answers[hint.night][first]).first()
  await answer.waitFor()
  await answer.scrollIntoViewIfNeeded()
  await wait(500)
  await look(answer, 1.7)
  await say('That was not a no.')
  await wait(3000)
  await back()
  await home()
  await say('So, who told first?')
  await click(button('Accuse someone'))
  await wait(700)
  await click(app.getByRole('radio', { name: new RegExp(name(first)) }).locator('xpath=..'))
  await wait(400)
  await click(button(/^Accuse/).first())
  await wait(900)
  await click(button(/^(Yes|Accuse)/).last())
  await move(1890, 1060)
  await say('Now see what really happened, night by night.')
  await button('Watch the nights again').waitFor({ timeout: 60_000 })
  await wait(1700)
  await page.evaluate(() => { document.querySelector('#mouse').remove(); document.querySelector('#end').style.opacity = 1 })
  await wait(5000)
  await camera.send('Page.stopScreencast')
  await page.close()

  // Each picture stays until the next one.
  const list = frames.map(([file, at], i) => `file '${file}'\nduration ${(i + 1 < frames.length ? frames[i + 1][1] - at : 0.5).toFixed(4)}`)
  writeFileSync(join(folder, 'list.txt'), `${list.join('\n')}\nfile '${frames.at(-1)[0]}'\n`)
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(folder, 'list.txt'),
    '-vf', 'fps=30,scale=out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '25', '-movflags', '+faststart', '-an', join(out, 'hearsay-demo.mp4')])
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-ss', '1.5', '-i', join(out, 'hearsay-demo.mp4'), '-frames:v', '1', join(folder, 'poster.png')])
  webp(join(folder, 'poster.png'), 'hearsay-demo-poster.webp', 1600)
  console.log(`hearsay-demo.mp4 from ${frames.length} pictures`)
}

const webp = (from, to, width) => execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', from, '-vf', `scale=${width}:-1:flags=lanczos`, '-c:v', 'libwebp', '-quality', '86', join(out, to)])

/** The same case again, for pictures: a wide screen and a phone. */
async function photograph(wide) {
  const page = await browser.newPage({ viewport: wide ? { width: 1440, height: 1060 } : { width: 390, height: 844 }, deviceScaleFactor: wide ? 2 : 3 })
  const shot = async (what, fullPage = false) => {
    await page.evaluate(() => document.activeElement?.blur())
    await page.mouse.move(0, 0)
    await page.waitForTimeout(500)
    const file = join(folder, `${what}.png`)
    await page.screenshot({ path: file, fullPage })
    webp(file, `${what}.webp`, wide ? 1920 : 780)
  }
  const visit = async (id) => { await page.goto(`${address}/#/flat/${id}`); await page.waitForTimeout(400) }
  await page.goto(address)
  await page.getByRole('button', { name: 'Yes, open the recorded case' }).click()
  const pass = page.getByRole('button', { name: 'Let the night pass' })
  await pass.waitFor()
  if (wide) await shot('1-building-by-day')
  for (let night = 1; night <= hint.night; night++) {
    await pass.click()
    if (wide && night === 1) await shot('2-building-at-night')
    await page.getByText(new RegExp(`Night ${night} of`)).first().waitFor()
    await page.waitForTimeout(1900)
  }
  if (!wide) { await page.evaluate(() => scrollTo(0, 0)); await shot('5-phone-building') }
  await visit(hint.who)
  await page.getByText(hint.text).first().scrollIntoViewIfNeeded()
  await shot(wide ? '3-the-hint' : '6-phone-hint', wide)
  if (wide) {
    await page.goto(`${address}/#/accuse`)
    await page.getByRole('radio', { name: new RegExp(name(first)) }).check()
    await page.getByRole('button', { name: /^Accuse/ }).first().click()
    await page.getByRole('button', { name: /^(Yes|Accuse)/ }).last().click()
    await page.getByRole('button', { name: 'Skip to the end' }).click()
    await page.waitForTimeout(800)
    await page.evaluate(() => scrollTo(0, 0))
    await shot('4-the-reveal', true)
  }
  await page.close()
}

try {
  await film() // alone, so that it runs smoothly
  await Promise.all([photograph(true), photograph(false)])
} finally {
  await browser.close()
  await server.close()
}
