import { readFileSync } from 'node:fs';
import { click, go, text, type, value } from './browser.mjs';
import { assert, get, sources } from './site.mjs';
const amount = () => JSON.parse(readFileSync('data/cars.json', 'utf8')).length;
const plate = 'input[name="plate"], input#plate', owner = 'input[name="owner"], input#owner', button = 'form button:not([type="button"]), form input[type="submit"]';
assert.equal((await get('/new')).status, 200);
async function save(p, o) {
  await go('http://localhost:3100/new');
  assert.equal(typeof (await value(plate)), 'string', 'there is no field called plate');
  assert.equal(typeof (await value(owner)), 'string', 'there is no field called owner');
  await type(plate, p);
  await type(owner, o);
  await click(button);
  return text();
}
let after = await save('', 'Dina');
assert.ok(after.includes('Enter a plate') && !after.includes('Enter an owner'), 'an empty plate does not show its error, and only that');
assert.equal(await value(owner), 'Dina', 'after an error the owner that was typed is gone');
after = await save('D-3456', '');
assert.ok(after.includes('Enter an owner') && !after.includes('Enter a plate'), 'an empty owner does not show its error, and only that');
assert.equal(await value(plate), 'D-3456', 'after an error the plate that was typed is gone');
assert.equal(amount(), 3, 'something was saved although a field was empty');
after = await save('D-3456', 'Dina');
assert.match(after, /Saved\s*D-3456/, 'it does not say Saved D-3456');
assert.equal(`${await value(plate)}${await value(owner)}`, '', 'the fields are not empty after saving');
assert.equal(amount(), 4, 'the car was not saved once');
assert.ok(sources().some(([, code]) => /disabled=\{/.test(code)), 'the button can be pressed twice');
process.exit(0);
