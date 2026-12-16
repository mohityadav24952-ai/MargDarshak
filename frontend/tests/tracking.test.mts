/** Journey tracking maths (D-027): distances, staleness, estimates and connection risk. Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { assess, distanceKm, kmText, legToTrack, riskOf, STALE_MS } from "../lib/tracking.ts";

const JAIPUR = { lat: 26.9196, lon: 75.7878 };
const DELHI = { lat: 28.6431, lon: 77.2197 };
const T = Date.UTC(2026, 11, 23, 0, 30); // 06:00 IST
const H = 3_600_000;
const leg = { departAt: T, arriveAt: T + 4.5 * H, from: JAIPUR, to: DELHI };

test("great-circle distance Jaipur to New Delhi is about 236 km", () => {
  const d = distanceKm(JAIPUR, DELHI);
  assert.ok(d > 230 && d < 242, String(d));
  assert.equal(distanceKm(JAIPUR, JAIPUR), 0);
});

test("a stale or coarse fix gives no estimate", () => {
  const now = T + H;
  assert.deepEqual(assess({ ...JAIPUR, accuracyM: 20, at: now - STALE_MS - 60_000 }, leg, null, now), { kind: "stale", ageMin: 3 });
  assert.equal(assess({ ...JAIPUR, accuracyM: 5000, at: now }, leg, null, now).kind, "low_accuracy");
});

test("before departure: at the station is fine; far away with little time is at risk", () => {
  const now = T - 30 * 60_000;
  const at = assess({ ...JAIPUR, accuracyM: 30, at: now }, leg, null, now);
  assert.equal(at.kind, "before_departure");
  assert.ok(at.kind === "before_departure" && at.atStop && at.risk === "ok");
  const far = { lat: JAIPUR.lat + 0.2, lon: JAIPUR.lon, accuracyM: 30, at: now }; // ~22 km away
  const r = assess(far, leg, null, now);
  assert.ok(r.kind === "before_departure" && !r.atStop && r.risk === "at_risk", JSON.stringify(r));
});

test("halfway at half time is on schedule; the connection keeps its buffer", () => {
  const now = T + 2.25 * H;
  const mid = { lat: (JAIPUR.lat + DELHI.lat) / 2, lon: (JAIPUR.lon + DELHI.lon) / 2, accuracyM: 50, at: now };
  const next = { departAt: leg.arriveAt + 90 * 60_000, minBufferMin: 45 };
  const r = assess(mid, leg, next, now);
  assert.equal(r.kind, "underway");
  if (r.kind !== "underway") return;
  assert.ok(Math.abs(r.delayMin!) <= 3, String(r.delayMin));
  assert.ok(r.connection && r.connection.risk === "ok" && Math.abs(r.connection.slackMin - 45) <= 3);
});

test("still near the start late in the leg: running late and the connection is at risk", () => {
  const now = T + 3 * H;
  const nearStart = { lat: JAIPUR.lat + 0.05, lon: JAIPUR.lon + 0.05, accuracyM: 50, at: now };
  const next = { departAt: leg.arriveAt + 60 * 60_000, minBufferMin: 45 };
  const r = assess(nearStart, leg, next, now);
  assert.ok(r.kind === "underway" && r.delayMin! > 120 && r.connection?.risk === "at_risk", JSON.stringify(r));
});

test("far off the route gives no arrival estimate", () => {
  const now = T + H;
  const mumbai = { lat: 19.076, lon: 72.8777, accuracyM: 30, at: now };
  const r = assess(mumbai, leg, null, now);
  assert.ok(r.kind === "underway" && r.offRoute && r.projectedArrival === undefined);
});

test("at the destination counts as arrived now", () => {
  const now = T + 4 * H;
  const r = assess({ ...DELHI, accuracyM: 30, at: now }, leg, null, now);
  assert.ok(r.kind === "underway" && r.atEnd && r.projectedArrival === now);
});

test("risk thresholds and distance text", () => {
  assert.equal(riskOf(-1), "at_risk");
  assert.equal(riskOf(5), "tight");
  assert.equal(riskOf(15), "ok");
  assert.equal(kmText(0.43), "430 m");
  assert.equal(kmText(4.26), "4.3 km");
  assert.equal(kmText(236.4), "236 km");
});

test("the leg to track is underway or departing within three hours, by sequence", () => {
  const iso = (ms: number) => new Date(ms).toISOString();
  const legs = [
    { id: "a", seq: 1, mode: "TRAIN", kind: "transport", is_active: true, depart_at: iso(T), arrive_at: iso(T + 4 * H) },
    { id: "b", seq: 2, mode: "FLIGHT", kind: "transport", is_active: true, depart_at: iso(T + 6 * H), arrive_at: iso(T + 8 * H) },
    { id: "c", seq: 3, mode: "BUS", kind: "transport", is_active: false, depart_at: iso(T), arrive_at: iso(T + H) },
  ];
  assert.equal(legToTrack(legs, T - 2 * H, ["TRAIN", "BUS"])?.id, "a");
  assert.equal(legToTrack(legs, T - 4 * H, ["TRAIN", "BUS"]), null);
  assert.equal(legToTrack(legs, T + 5 * H, ["FLIGHT"])?.id, "b");
  assert.equal(legToTrack(legs, T + 9 * H, ["TRAIN", "BUS"]), null);
});
