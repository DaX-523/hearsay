// Draws the picture that a shared link shows: `npm run share`, with `make demo` running. 1200 x 630, from the real building.
import { chromium } from 'playwright-core'

const [file = '../demo/share.png', address = 'http://localhost:5190/'] = process.argv.slice(2)
const browser = await chromium.launch({ channel: 'chrome' })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto(address)
await page.getByRole('button', { name: /^Yes/ }).click()
for (let night = 1; !(await page.getByText('Has something new to say').count()); night++) {
  await page.getByRole('button', { name: 'Let the night pass' }).click()
  await page.getByText(new RegExp(`after night ${night} of`)).first().waitFor()
}
await page.mouse.move(0, 0) // a window under the mouse has a white outline
await page.setViewportSize({ width: 1200, height: 630 })
await page.evaluate(() => {
  const front = document.querySelector('nav[aria-label="The building"] > div').cloneNode(true)
  front.querySelectorAll('.place > span:not(.window, .arch)').forEach((words) => words.remove()) // too small to read in a preview
  front.querySelector('.arch').closest('.floor').remove()
  document.body.innerHTML = `<main class="sky" style="height:630px;min-height:0;overflow:hidden;position:relative">
    <div style="position:absolute;left:64px;top:0;bottom:0;width:520px;display:flex;flex-direction:column;justify-content:center">
      <p style="font:800 118px/0.9 var(--font-sign);font-stretch:80%;letter-spacing:-0.035em">Hearsay</p>
      <p style="font:700 45px/1.12 var(--font-sign);margin-top:30px;text-wrap:balance">You told three neighbours a secret. Who told first?</p>
    </div>
    <div id="front" style="position:absolute;left:640px;top:44px;width:520px"></div>
  </main>`
  document.querySelector('#front').append(front)
})
await page.evaluate(() => document.fonts.ready)
await page.screenshot({ path: file })
await browser.close()
