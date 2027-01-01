import assert from "node:assert/strict";
import { test } from "node:test";
import { sent } from "../src/mail.ts";
import { buy, fill, left } from "../src/tickets.ts";

test("twenty at once", async () => {
  await fill("ballet", 5);
  await fill("circus", 30);
  const [ballet, circus] = await Promise.all([Promise.all(Array.from({ length: 20 }, (_, n) => buy("ballet", `b${n}@example.com`))), Promise.all(Array.from({ length: 10 }, (_, n) => buy("circus", `c${n}@example.com`, 2)))]);
  assert.equal(ballet.filter(Boolean).length, 5);
  assert.equal(await left("ballet"), 0);
  assert.equal(circus.filter(Boolean).length, 10);
  assert.equal(await left("circus"), 10);
  assert.equal(sent.filter((line) => line.endsWith(": ballet")).length, 5);
});
test("one that fails takes nothing and stops nobody", async () => {
  await fill("jazz", 1);
  await assert.rejects(buy("jazz", "no address"));
  assert.equal(await left("jazz"), 1);
  assert.equal(await buy("jazz", "d@example.com"), true);
});
