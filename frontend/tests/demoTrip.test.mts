/** Demo trip preview (D-030): phases, position and connection under a simulated clock. Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { simRange, simulate, type SimLeg } from "../lib/demoTrip.ts";

const H = 3_600_000;
const T0 = Date.parse("2026-12-24T16:40:00Z");
const train: SimLeg = { id: "t", departAt: T0, arriveAt: T0 + 35 * H, from: { lat: 12.97, lon: 77.59 }, to: { lat: 28.64, lon: 77.22 } };
const bus: SimLeg = { id: "b", departAt: T0 + 36.5 * H, arriveAt: T0 + 44.5 * H, from: { lat: 28.64, lon: 77.22 }, to: { lat: 31.1, lon: 77.17 } };
const conn = [{ upstream: "t", downstream: "b", minBufferMin: 30 }];

test("legs move from upcoming to in progress to completed", () => {
  assert.deepEqual(simulate([train, bus], conn, T0 - H).phases, { t: "upcoming", b: "upcoming" });
  assert.deepEqual(simulate([train, bus], conn, T0 + H).phases, { t: "in_progress", b: "upcoming" });
  assert.deepEqual(simulate([train, bus], conn, T0 + 40 * H).phases, { t: "completed", b: "in_progress" });
  assert.deepEqual(simulate([train, bus], conn, T0 + 50 * H).phases, { t: "completed", b: "completed" });
});

test("position is interpolated along the current leg", () => {
  const s = simulate([train, bus], conn, T0 + 17.5 * H);
  assert.equal(s.current?.legId, "t");
  assert.ok(Math.abs((s.current?.progress ?? 0) - 0.5) < 1e-9);
  assert.ok(Math.abs((s.current?.position?.lat ?? 0) - (12.97 + 28.64) / 2) < 1e-9);
});

test("a delay shifts the running leg and squeezes the next connection", () => {
  const onTime = simulate([train, bus], conn, T0 + H, 0);
  assert.equal(onTime.connection?.spareMin, 60); // 90 min gap - 30 min buffer
  assert.equal(onTime.connection?.status, "ok");
  const late = simulate([train, bus], conn, T0 + H, 50);
  assert.equal(late.current?.delayMin, 50);
  assert.equal(late.connection?.spareMin, 10);
  assert.equal(late.connection?.status, "tight");
  assert.equal(simulate([train, bus], conn, T0 + H, 75).connection?.status, "missed");
  // still running after its scheduled arrival because of the delay
  assert.equal(simulate([train, bus], conn, T0 + 35.5 * H, 50).phases.t, "in_progress");
});

test("range covers the whole trip with margins", () => {
  const r = simRange([train, bus], 20)!;
  assert.equal(r.from, T0 - 0.5 * H);
  assert.equal(r.to, T0 + 44.5 * H + 50 * 60_000);
  assert.equal(simRange([]), null);
});
