// Films the reveal for the README: `npm run film`, with `make web` running. Needs Chrome and ffmpeg.
// It films the older recorded case, so that it does not give away the answer of the public demo.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { chromium } from 'playwright-core'

const [out = '../docs/reveal.gif', address = 'http://localhost:5180'] = process.argv.slice(2)
const folder = mkdtempSync(join(tmpdir(), 'hearsay-film-'))
const browser = await chromium.launch({ channel: 'chrome' })
const page = await browser.newPage({ viewport: { width: 1180, height: 900 } })
await page.goto(`${address}/?recorded=closed#/`)
await page.getByRole('heading', { name: 'Juniper House' }).waitFor()

const frames = []
const camera = await page.context().newCDPSession(page)
camera.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
  const file = join(folder, `${String(frames.length).padStart(5, '0')}.jpg`)
  writeFileSync(file, Buffer.from(data, 'base64'))
  frames.push([file, metadata.timestamp])
  camera.send('Page.screencastFrameAck', { sessionId })
})
await camera.send('Page.startScreencast', { format: 'jpeg', quality: 90 })
await page.goto(`${address}/?recorded=closed#/reveal`)
await page.getByRole('button', { name: 'Watch the nights again' }).waitFor({ timeout: 60_000 })
await page.waitForTimeout(1500)
await camera.send('Page.stopScreencast')
await browser.close()

// Each picture stays until the next one, and the last one for 3 seconds. One and a half times as fast as in the app.
const list = frames.map(([file, at], i) => `file '${file}'\nduration ${(i + 1 < frames.length ? (frames[i + 1][1] - at) / 1.5 : 3).toFixed(3)}`)
writeFileSync(join(folder, 'list.txt'), `${list.join('\n')}\nfile '${frames.at(-1)[0]}'\n`)
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(folder, 'list.txt'), '-filter_complex',
  'fps=10,scale=820:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none:diff_mode=rectangle', out])
console.log(`${frames.length} pictures, saved as ${out}`)
