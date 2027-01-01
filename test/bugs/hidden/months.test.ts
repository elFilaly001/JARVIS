import assert from "node:assert/strict";
import { test } from "node:test";
import { addMonths } from "../src/dates.ts";
import { paymentDays, perMonth } from "../src/overview.ts";

for (const zone of ["UTC", "America/New_York", "Asia/Tokyo", "Africa/Casablanca"]) {
  test(`in ${zone}`, () => {
    process.env.TZ = zone;
    assert.equal(addMonths("2026-01-31", 1), "2026-02-28");
    assert.equal(addMonths("2028-01-31", 1), "2028-02-29");
    assert.equal(addMonths("2026-12-01", 1), "2027-01-01");
    assert.equal(addMonths("2026-03-01", 1), "2026-04-01");
    assert.deepEqual(paymentDays("2026-01-31", 4), ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"]);
    assert.deepEqual(perMonth([{ day: "2026-03-01", cents: 100 }, { day: "2026-03-31", cents: 100 }]), { "2026-03": 200 });
  });
}
