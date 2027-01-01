import assert from "node:assert/strict";
import { test } from "node:test";
import { buy, fill, left } from "../src/tickets.ts";

test("one after the other", async () => {
  await fill("opera", 2);
  assert.equal(await buy("opera", "a@example.com"), true);
  assert.equal(await buy("opera", "b@example.com"), true);
  assert.equal(await buy("opera", "c@example.com"), false);
  assert.equal(await left("opera"), 0);
});
