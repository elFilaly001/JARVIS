import assert from "node:assert/strict";
import { test } from "node:test";
import { total } from "../src/bill.ts";

test("more cases", () => {
  assert.equal(total("A;1.10;3\nB;2.20;1\nC;0.05;10", 0), "6.00");
  assert.equal(total("A;100.00;1", 10), "110.00");
  assert.equal(total("A;5.00;0\n\nB;5.00;2\n", 0), "10.00");
});
