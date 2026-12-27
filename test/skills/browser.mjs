// A real browser without a window, driven directly: open a page, type, click, read.
import { spawn } from 'node:child_process';

const chrome = spawn('/opt/chrome/chrome', ['--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--remote-debugging-port=9222', '--user-data-dir=/tmp/chrome', 'about:blank'], { stdio: 'ignore' });
process.on('exit', () => chrome.kill());
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
let pages;
for (let i = 0; i < 100 && !pages?.length; i++) {
  pages = await fetch('http://127.0.0.1:9222/json/list').then((r) => r.json(), () => null);
  if (!pages?.length) await wait(100);
}
const line = new WebSocket(pages.find((p) => p.type === 'page').webSocketDebuggerUrl);
await new Promise((done) => (line.onopen = done));
let number = 0;
const open = new Map();
line.onmessage = ({ data }) => {
  const { id, result, error } = JSON.parse(data);
  open.get(id)?.(result ?? error);
  open.delete(id);
};
const tell = (method, params = {}) => new Promise((done) => (open.set(++number, done), line.send(JSON.stringify({ id: number, method, params }))));
export const run = async (code) => (await tell('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true })).result?.value;
export async function go(url) {
  await tell('Page.navigate', { url });
  for (let i = 0; i < 100 && (await run('document.readyState')) !== 'complete'; i++) await wait(50);
  await wait(500); // until React has taken over the page
}
export const text = () => run('document.body.innerText');
export const value = (field) => run(`document.querySelector(${JSON.stringify(field)})?.value`);
export async function type(field, words) {
  await run(`(() => { const f = document.querySelector(${JSON.stringify(field)}); f.focus(); f.select(); })()`);
  await tell('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 });
  await tell('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 });
  if (words) await tell('Input.insertText', { text: words });
}
export async function click(what) {
  await run(`document.querySelector(${JSON.stringify(what)}).click()`);
  await wait(900);
}
