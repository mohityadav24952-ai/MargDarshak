/** Time-of-day mood and countdown (D-039). Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { countdown, departureMood } from "../lib/mood.ts";

test("mood follows the IST departure hour, whatever the offset in the timestamp", () => {
  assert.equal(departureMood("2026-12-18T06:30:00+05:30"), "morning");
  assert.equal(departureMood("2026-12-18T01:00:00Z"), "morning", "01:00Z is 06:30 IST");
  assert.equal(departureMood("2026-12-18T13:00:00+05:30"), "day");
  assert.equal(departureMood("2026-12-18T17:05:00+05:30"), "evening");
  assert.equal(departureMood("2026-12-18T22:10:00+05:30"), "night");
  assert.equal(departureMood("2026-12-18T23:59:00+05:30"), "night", "late night");
  assert.equal(departureMood("2026-12-19T02:30:00+05:30"), "night", "after midnight");
  assert.equal(departureMood(null), "neutral");
  assert.equal(departureMood("not a date"), "neutral");
});

test("countdown: exact, past and missing departures", () => {
  const now = Date.parse("2026-12-18T00:08:00+05:30");
  assert.deepEqual(countdown("2026-12-18T17:05:00+05:30", now)?.text, "16h 57m");
  assert.equal(countdown("2026-12-20T02:08:00+05:30", now)?.text, "2d 2h");
  assert.equal(countdown("2026-12-18T00:30:00+05:30", now)?.text, "22m");
  assert.equal(countdown("2026-12-17T10:00:00+05:30", now), null, "already departed");
  assert.equal(countdown(undefined, now), null);
  assert.equal(countdown("garbage", now), null);
});
