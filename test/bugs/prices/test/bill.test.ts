import assert from "node:assert/strict";
import { test } from "node:test";
import { total } from "../src/bill.ts";

test("adds up all parts with their amount and the tax", () => {
  assert.equal(total("Oil filter;12.50;2\nBrake pads;40.00;1"), "78.00");
});

test("an empty line at the end changes nothing", () => {
  assert.equal(total("Oil filter;10.00;1\n"), "12.00");
});
