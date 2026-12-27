import assert from "node:assert/strict";
import { test } from "node:test";
import { remind } from "../src/reminders.ts";

const customers = [
  { name: "Amina", mail: "a@example.com", due: "2027-01-04" },
  { name: "Bilal", mail: "broken", due: "2027-01-04" },
  { name: "Chadi", mail: "c@example.com", due: "2027-01-04" },
  { name: "Dina", mail: "d@example.com", due: "2027-01-05" },
];
const send = async (mail: string) => {
  await new Promise((done) => setTimeout(done, 5));
  if (mail === "broken") throw new Error("no such address");
};

test("tells who got a mail, and one bad address stops nobody else", async () => {
  assert.deepEqual(await remind(customers, "2027-01-04", send), ["Amina", "Chadi"]);
});
