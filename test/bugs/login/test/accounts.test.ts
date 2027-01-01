import assert from "node:assert/strict";
import { test } from "node:test";
import { login, register } from "../src/accounts.ts";

test("who has an account can log in", () => {
  register("sam@example.com", "a long password");
  assert.equal(login("sam@example.com", "a long password")?.email, "sam@example.com");
  assert.equal(login("sam@example.com", "another password"), null);
});
