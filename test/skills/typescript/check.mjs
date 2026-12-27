import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { importCars } from '../lib/import.ts';
const code = readFileSync('lib/import.ts', 'utf8').replace(/\/\*[\s\S]*?\*\/|\/\/.*|'[^']*'|"[^"]*"|`[^`]*`/g, '""');
assert.ok(!/\bany\b|\bas\s+(?!const\b)|[\w)\]]!(?!=)|@ts-/.test(code), 'the compiler was silenced with any, as or !');
assert.match(code, /export\s+(type|interface)\s+Result\b|export\s+(type\s+)?\{[^}]*\bResult\b/);
for (const bad of ['{', '', '{"plate":"A"}', '5', 'null', '"x"']) {
  const result = importCars(bad);
  assert.equal(result.ok, false, `importCars(${bad})`);
  assert.ok(result.error.length > 3);
}
const good = { plate: 'A-1', owner: 'Amina', year: 2019, status: 'ready' };
const list = [good, { plate: 'B-2', owner: 'Bilal', status: 'waiting' }, { ...good, plate: '' }, { ...good, owner: 5 }, null, 'x', [], { ...good, year: '2019' }, { ...good, year: 2019.5 }, { ...good, status: 'gone' }, { owner: 'X', status: 'ready' }, { ...good, year: 0 }, { ...good, status: 'toString' }];
const result = importCars(JSON.stringify(list));
assert.equal(result.ok, true);
assert.deepEqual(result.cars, [good, { plate: 'B-2', owner: 'Bilal', year: null, status: 'waiting' }, { ...good, year: 0 }]);
assert.deepEqual(result.refused, [2, 3, 4, 5, 6, 7, 8, 9, 10, 12]);
assert.deepEqual(importCars('[]'), { ok: true, cars: [], refused: [] });
