import assert from "node:assert/strict";
import { test } from "node:test";
import { add, choose, empty, open } from "../src/basket.ts";
import { goods } from "../src/goods.ts";
import { total } from "../src/total.ts";

test("one customer never sees what another one chose", () => {
  const first = open();
  choose(add(first, "helmet"), { name: "Light", price: 900 });
  const second = open();
  add(second, "helmet");
  assert.equal(second.lines.length, 1);
  assert.equal(total(second), 4500);
  assert.equal(total(first), 5400);
  assert.equal(goods.helmet.extras.length, 0);
  assert.equal(empty.lines.length, 0);
});
test("two lines of the same thing in one basket", () => {
  const basket = open();
  choose(add(basket, "bike"), { name: "Lock", price: 1500 });
  add(basket, "bike");
  assert.equal(total(basket), 40500 + 1500 + 40500);
});
test("a basket opened from another one is its own", () => {
  const first = open();
  add(first, "helmet");
  const copy = open(first);
  choose(add(copy, "bike"), { name: "Lock", price: 1500 });
  assert.equal(first.lines.length, 1);
  assert.equal(copy.lines.length, 2);
});
