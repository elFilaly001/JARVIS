// A real browser without a window, driven directly. Runs only inside the cage.
import { spawn } from 'node:child_process'

const chrome = spawn('/opt/chrome/chrome', ['--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--hide-scrollbars', '--remote-debugging-port=9222', '--user-data-dir=/tmp/chrome', 'about:blank'], { stdio: 'ignore' })
process.on('exit', () => chrome.kill())
export const wait = (ms) => new Promise((done) => setTimeout(done, ms))

let pages
for (let i = 0; i < 200 && !pages?.length; i++) {
  pages = await fetch('http://127.0.0.1:9222/json/list').then((r) => r.json(), () => null)
  if (!pages?.length) await wait(100)
}
const line = new WebSocket(pages.find((p) => p.type === 'page').webSocketDebuggerUrl)
await new Promise((done) => (line.onopen = done))
let number = 0
const open = new Map()
const listeners = new Map()
line.onmessage = ({ data }) => {
  const { id, result, error, method, params } = JSON.parse(data)
  if (method) return listeners.get(method)?.(params)
  open.get(id)?.(result ?? { failed: error })
  open.delete(id)
}
export const on = (method, what) => listeners.set(method, what)
export const tell = (method, params = {}) => new Promise((done) => {
  open.set(++number, done)
  line.send(JSON.stringify({ id: number, method, params }))
})
export async function run(code) {
  const { result, exceptionDetails } = await tell('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true, userGesture: true })
  return exceptionDetails ? undefined : result?.value
}

export const errors = []
on('Runtime.exceptionThrown', ({ exceptionDetails: d }) => errors.push((d.exception?.description ?? d.text ?? '').slice(0, 400)))
on('Runtime.consoleAPICalled', ({ type, args }) => type === 'error' && errors.push(args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 400)))
await tell('Page.enable')
await tell('Runtime.enable')
await tell('Network.enable')
await tell('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] }) // nothing hidden on the pictures

export async function go(url) {
  errors.length = 0
  await tell('Page.navigate', { url })
  await settled()
}
/** Until the page stands still: loaded, and React has taken it over. */
export async function settled(most = 6000) {
  const end = Date.now() + most
  await wait(120)
  while (Date.now() < end && (await run('document.readyState')) !== 'complete') await wait(50)
  await wait(350)
}
export const size = (width, height) => tell('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 600 })
export async function picture() {
  const { cssContentSize: c } = await tell('Page.getLayoutMetrics')
  const { data } = await tell('Page.captureScreenshot', { format: 'jpeg', quality: 72, captureBeyondViewport: true, clip: { x: 0, y: 0, width: c.width, height: Math.min(c.height, 5000), scale: c.width > 600 ? 0.45 : 0.85 } })
  return Buffer.from(data ?? '', 'base64')
}
