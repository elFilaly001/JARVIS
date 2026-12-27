// Starts the built site inside the cage and reads its pages.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const home = 'http://localhost:3100';
const server = spawn('next', ['start', '-p', '3100'], { stdio: 'ignore' });
process.on('exit', () => server.kill());
for (let i = 0; i < 100; i++) {
  if (await fetch(home).then(() => true, () => false)) break;
  await new Promise((done) => setTimeout(done, 100));
}
const plain = (html) => html.replace(/<script[\s\S]*?<\/script>/g, '').replace(/<!--.*?-->/g, '');
export const get = async (path) => {
  const answer = await fetch(home + path);
  return { status: answer.status, html: plain(await answer.text()) };
};
export const sources = (folder = '.') => readdirSync(folder, { withFileTypes: true }).filter((e) => !['node_modules', '.next', 'hidden'].includes(e.name) && !e.name.startsWith('next-env'))
  .flatMap((e) => e.isDirectory() ? sources(join(folder, e.name)) : /\.(tsx?|css|mjs|js)$/.test(e.name) ? [[join(folder, e.name), readFileSync(join(folder, e.name), 'utf8')]] : []);
export const css = () => readdirSync('.next/static', { recursive: true }).filter((f) => f.endsWith('.css')).map((f) => readFileSync(join('.next/static', f), 'utf8')).join('\n');
export { assert };
