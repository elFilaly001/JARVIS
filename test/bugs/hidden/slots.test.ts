import assert from "node:assert/strict";
import { test } from "node:test";
import { freeSlots } from "../src/slots.ts";

test("more cases", () => {
  assert.deepEqual(freeSlots("09:00", "12:00", 90, [{ start: "10:30", length: 30 }]), ["09:00"]);
  assert.deepEqual(freeSlots("09:00", "12:00", 120, [{ start: "10:00", length: 30 }]), []);
  assert.deepEqual(freeSlots("09:00", "10:30", 30, [{ start: "09:15", length: 30 }]), ["10:00"]);
  assert.deepEqual(freeSlots("09:00", "10:00", 90, []), []);
});
