import assert from "node:assert/strict";
import { test } from "node:test";
import { add, choose, open } from "../src/basket.ts";
import { total } from "../src/total.ts";

test("a basket with an extra", () => {
  const basket = open();
  choose(add(basket, "bike", 2), { name: "Basket", price: 2000 });
  assert.equal(total(basket), 85000);
});
