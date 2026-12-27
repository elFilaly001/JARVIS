import { assert, css, get, sources } from './site.mjs';
const { status, html } = await get('/board');
assert.equal(status, 200);
const sheet = css().replaceAll('\\', '');
const used = [...new Set([...html.matchAll(/class="([^"]*)"/g)].flatMap((m) => m[1].split(/\s+/)))].filter(Boolean);
const missing = used.filter((name) => !sheet.includes(`.${name}`));
assert.deepEqual(missing, [], `these classes do nothing: ${missing.join(' ')}`);
for (const colour of ['amber', 'blue', 'green']) assert.ok(used.some((n) => new RegExp(`^bg-${colour}-`).test(n)), `no background in ${colour}`);
assert.ok(used.some((n) => /^text-brand/.test(n)) && /#0f766e/i.test(sheet), 'the colour brand is not there or not used');
assert.ok(used.includes('md:grid-cols-3') && !used.some((n) => /^grid-cols-[2-9]/.test(n)), 'not one below the other on a phone and three in a row from md on');
assert.ok(used.some((n) => /^border-(gray|slate|zinc|neutral|stone)-(100|200|300)/.test(n)), 'the border has no light grey');
for (const [file, text] of sources()) {
  assert.ok(!/@apply|style=\{\{/.test(text), `${file}: own styles instead of classes`);
  assert.ok(!/tailwind\.config/.test(file), 'a tailwind.config is not used any more');
}
process.exit(0);
