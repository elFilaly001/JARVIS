import assert from "node:assert/strict";
import { test } from "node:test";
import { freeSlots } from "../src/slots.ts";

test("a repair must be finished before the garage closes", () => {
  assert.deepEqual(freeSlots("09:00", "11:00", 60, []), ["09:00", "09:30", "10:00"]);
});

test("a repair may not run into the next booking", () => {
  assert.deepEqual(freeSlots("09:00", "12:00", 60, [{ start: "10:00", length: 60 }]), ["09:00", "11:00"]);
});
