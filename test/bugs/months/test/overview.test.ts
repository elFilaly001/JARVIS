import assert from "node:assert/strict";
import { test } from "node:test";
import { paymentDays, perMonth } from "../src/overview.ts";

test("a subscription from the middle of a month", () => {
  assert.deepEqual(paymentDays("2026-01-15", 3), ["2026-01-15", "2026-02-15", "2026-03-15"]);
});
test("what came in", () => {
  assert.deepEqual(perMonth([{ day: "2026-03-10", cents: 1500 }, { day: "2026-03-20", cents: 3000 }]), { "2026-03": 4500 });
});
