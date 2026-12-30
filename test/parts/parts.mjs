// Runs in the cage: do the ready parts sort, page, search, slide, and fit a phone and Arabic? Says what is wrong, or ALL WELL.
import { spawn, spawnSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'

const wrong = []
const expect = (what, holds) => holds || wrong.push(what)
const env = { ...process.env, DATABASE_FILE: '/tmp/t.db' }
for (const [program, ...rest] of [['tsc', '--noEmit'], ['next', 'build']]) {
  const done = spawnSync(program, rest, { env, encoding: 'utf8' })
  if (done.status) {
    console.log(done.stdout.slice(-2000), done.stderr.slice(-1000))
    process.exit(1)
  }
}
const server = spawn('next', ['start', '-p', '3100'], { env })
process.on('exit', () => server.kill())
const { errors, go, picture, run, size, wait } = await import('/opt/trial/browser.mjs')
const at = 'http://localhost:3100/'
for (let i = 0; i < 100 && !(await fetch(at + 'en').then(() => 1, () => 0)); i++) await wait(100)

await size(1440, 900)
await go(at + 'en')
await wait(700)
expect(`errors: ${errors}`, !errors.length)
expect('four charts are drawn', (await run("[...document.querySelectorAll('svg.recharts-surface')].filter((e) => e.getBoundingClientRect().height > 100).length")) === 4)
const axis = await run("[...document.querySelectorAll('.recharts-cartesian-axis-tick-value')].map((e) => e.textContent).join()")
expect(`months have names: ${axis}`, axis.includes('Feb 2027'))
const rows = () => run("[...document.querySelectorAll('[role=region] tbody tr td:first-child')].map((e) => e.innerText).slice(0, 2).join()")
const press = (what) => run(`${what}.click()`).then(() => wait(250))
const price = "document.querySelectorAll('[role=region] thead button')[2]"
expect(`first rows ${await rows()}`, (await rows()) === 'Row 0,Row 1')
await press(price)
if ((await rows()).startsWith('Row 0,')) await press(price)
expect(`sorted by price, high first: ${await rows()}`, (await rows()) === 'Row 22,Row 21')
await press("[...document.querySelectorAll('button')].find((b) => b.innerText === 'Next' && b.parentElement.innerText.includes('Page'))")
expect(`second page ${await rows()}`, (await rows()) === 'Row 12,Row 11')
await run("(() => { const e = document.querySelector('input[type=search]'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, 'Row 21'); e.dispatchEvent(new Event('input', { bubbles: true })) })()")
await wait(300)
expect(`search ${await rows()}`, (await rows()) === 'Row 21')
const slide = "document.querySelectorAll('[aria-roledescription=carousel] button')"
expect('the gallery begins at its start', await run(`${slide}[0].disabled`))
await press(`${slide}[1]`)
await wait(500)
expect('the gallery slides', !(await run(`${slide}[0].disabled`)))
// the window with a form: opens, keeps what was typed after a refusal, sends the id, says what happened, closes
await go(at + 'en')
await wait(500)
const say = () => run("[...document.querySelectorAll('[data-said]')].map((e) => e.innerText).filter((t) => /Kept|Removed/.test(t)).join()")
const type = (what, text) => run(`(() => { const e = document.querySelector('[role=dialog] ${what}'); Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), 'value').set.call(e, ${JSON.stringify(text)}); e.dispatchEvent(new Event('input', { bubbles: true })) })()`)
const button = (text) => `[...document.querySelectorAll('button')].filter((b) => b.innerText.trim() === '${text}' && b.offsetParent)`
const send = "document.querySelector('[role=dialog] form button:not([type=button])')"
await press(`${button('Change')}[2]`)
expect('the window opens with what is there', (await run("document.querySelector('[role=dialog] input[name=name]')?.value")) === 'Person 3' && (await run("document.querySelector('[role=dialog] input[name=kind]:checked')?.value")) === 'b')
await type('input[name=name]', 'Taken')
await type('textarea', 'a note')
await press(send)
await wait(700)
expect('refused: the error stands there and nothing typed is lost', (await run("document.querySelector('[role=dialog]')?.innerText"))?.includes('That name is taken') && (await run("document.querySelector('[role=dialog] textarea')?.value")) === 'a note' && (await run("document.querySelector('[role=dialog] input[name=kind]:checked')?.value")) === 'b')
await type('input[name=name]', 'Anna')
await press(send)
await wait(700)
expect(`kept, closed and said: ${await say()}`, (await say()).includes('Kept Anna b 3') && !(await run("!!document.querySelector('[role=dialog] form')")))
await press(`${button('Remove')}[1]`)
await press(send)
await wait(700)
expect(`removed: ${await say()}`, (await say()).includes('Removed 2'))
expect('the page he is on is marked', (await run("document.querySelector('nav a[aria-current=page]')?.innerText")) === 'First')
expect('minutes and money are written out', /6.5 min/.test(await run("document.querySelector('dl').innerText")) && /1,250/.test(await run("document.querySelector('dl').innerText")))
for (const [language, width] of [['ar', 1440], ['en', 390], ['ar', 390]]) {
  await size(width, 900)
  await go(at + language)
  await wait(500)
  expect(`${language} at ${width}: ${errors}`, !errors.length)
  expect(`${language} at ${width} is wider than the screen`, (await run('document.documentElement.scrollWidth')) <= width)
  writeFileSync(`.trial/${language}-${width}.jpg`, await picture())
}
console.log(wrong.length ? `WRONG: ${wrong.join(' | ')}` : 'ALL WELL')
process.exit(0)
