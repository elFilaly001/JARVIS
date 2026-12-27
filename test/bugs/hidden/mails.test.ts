import assert from "node:assert/strict";
import { test } from "node:test";
import { remind } from "../src/reminders.ts";

test("more cases", async () => {
  const sent: string[] = [];
  const people = ["X", "Y", "Z"].map((name) => ({ name, mail: name, due: "1" }));
  assert.deepEqual(await remind(people, "1", async (mail, text) => { if (mail === "X") throw new Error("no"); sent.push(text); }), ["Y", "Z"]);
  assert.equal(sent.length, 2);
  assert.match(sent[0], /Y/);
  assert.deepEqual(await remind(people, "2", async () => {}), []);
});
