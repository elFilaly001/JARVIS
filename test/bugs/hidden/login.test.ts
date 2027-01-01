import assert from "node:assert/strict";
import { test } from "node:test";
import { login, register } from "../src/accounts.ts";
import { hash, saltFor } from "../src/passwords.ts";
import { save } from "../src/store.ts";

test("capitals and spaces in the email", () => {
  register("Anna.Berg@Example.com", "a long password");
  register(" tom@example.com ", "a long password");
  for (const [typed, email] of [["Anna.Berg@Example.com", "anna.berg@example.com"], ["anna.berg@example.com", "anna.berg@example.com"], ["ANNA.BERG@example.com", "anna.berg@example.com"], ["tom@example.com", "tom@example.com"]]) assert.equal(login(typed, "a long password")?.email, email);
  assert.equal(login("anna.berg@example.com", "a wrong password"), null);
  assert.throws(() => register("ANNA.berg@example.com", "a long password"));
});
test("who had an account already still gets in", () => {
  save({ email: "old@example.com", salt: saltFor("old@example.com"), hash: hash("a long password", saltFor("old@example.com")) });
  assert.ok(login("old@example.com", "a long password"));
});
