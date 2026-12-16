/** Rahii engine (step 1): planner, arbiter, mood, presentation, speech rules, ambient. Fake clock (`now` is a plain
 * number passed in) and seeded randomness only. Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  EVENT_TYPES, MOOD_LOOK, RAHII_CONFIG, REACTIONS, announce, arbitrate, canSpeak, displayMs, initialArbiter, lineFor,
  nextAmbient, nextDeadline, planEvent, present, resolveMood, seeded,
  type ArbiterState, type Decision, type RahiiEvent, type SpeechFacts,
} from "../components/rahii/engine/index.ts";
import { OUTCOME_CONTEXTS, type ContentEntry } from "../lib/content/selector.ts";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "resources", "content", "mascot_dialogues");
const rahiiLines = JSON.parse(readFileSync(join(ROOT, "rahii.json"), "utf-8")) as ContentEntry[];

/** A tiny driver: feeds events at fake times and records decisions. */
function run(steps: Array<[number, RahiiEvent | "tick"]>, s0: ArbiterState = initialArbiter("/plan/s1")) {
  let s = s0;
  const out: Decision[] = [];
  for (const [now, e] of steps) {
    const r = e === "tick" ? arbitrate(s, { type: "tick", now }) : arbitrate(s, { type: "event", event: e, now });
    s = r.state;
    out.push(r.decision);
  }
  return { s, out };
}

const J = "j1";
const ev = {
  sorted: { type: "results.sorted", by: "price" } as RahiiEvent,
  done: (n = 3) => ({ type: "search.completed", runId: "r1", count: n, hasRecommended: true }) as RahiiEvent,
  legOk: (leg = "l1") => ({ type: "booking.leg_confirmed", journeyId: J, legId: leg, source: "SIMULATED" }) as RahiiEvent,
  allOk: { type: "booking.all_confirmed", journeyId: J } as RahiiEvent,
  fail: (leg = "l2") => ({ type: "booking.failed", journeyId: J, legId: leg }) as RahiiEvent,
  recovery: { type: "recovery.opened", journeyId: J, caseId: "c1" } as RahiiEvent,
  poke: { type: "user.poked" } as RahiiEvent,
  ambient: { type: "ambient.idle", kind: "glance" } as RahiiEvent,
  origin: (p = "DEL") => ({ type: "planner.origin_set", placeId: p }) as RahiiEvent,
};

// ---------- planner ----------

test("every event type plans a valid intent (or null only where documented)", () => {
  const samples: Record<string, RahiiEvent> = {
    "planner.opened": { type: "planner.opened", firstVisit: true },
    "planner.origin_set": ev.origin(),
    "planner.destination_set": { type: "planner.destination_set", placeId: "GOA" },
    "planner.submitted": { type: "planner.submitted", searchId: "s1" },
    "search.slow": { type: "search.slow", runId: "r1" },
    "search.completed": ev.done(),
    "search.failed": { type: "search.failed", runId: "r1" },
    "search.interrupted": { type: "search.interrupted", runId: "r1" },
    "results.sorted": ev.sorted,
    "results.compared": { type: "results.compared" },
    "option.opened": { type: "option.opened", optionId: "o1", risk: "SAFE" },
    "option.details_opened": { type: "option.details_opened", mode: "TRAIN" },
    "option.last_mile_opened": { type: "option.last_mile_opened" },
    "booking.started": { type: "booking.started", journeyId: J },
    "booking.leg_confirmed": ev.legOk(),
    "booking.all_confirmed": ev.allOk,
    "booking.failed": ev.fail(),
    "recovery.opened": ev.recovery,
    "recovery.option_chosen": { type: "recovery.option_chosen", journeyId: J, caseId: "c1" },
    "recovery.resolved": { type: "recovery.resolved", journeyId: J, caseId: "c1" },
    "journey.upcoming": { type: "journey.upcoming", journeyId: J },
    "journey.completed": { type: "journey.completed", journeyId: J },
    "app.awake": { type: "app.awake" },
    "user.poked": ev.poke,
    "user.returned": { type: "user.returned", awayMs: 31 * 60_000 },
    "mode.switched": { type: "mode.switched", demo: true },
    "ambient.idle": ev.ambient,
  };
  assert.deepEqual(Object.keys(samples).sort(), [...EVENT_TYPES].sort(), "every event type has a sample");
  for (const t of EVENT_TYPES) {
    const i = planEvent(samples[t]!);
    assert.ok(i, `${t} plans an intent`);
    assert.ok(i.reaction in REACTIONS, `${t} uses a known reaction`);
    assert.ok(i.priority >= 0 && i.priority <= 5);
    assert.equal(i.source, t);
    if (i.scope === "journey") assert.ok(i.journeyId, `${t} journey scope carries its journey`);
  }
  assert.equal(planEvent({ type: "user.returned", awayMs: 5 * 60_000 }), null, "short absence is not a return");
});

test("outcome speech contexts come only from outcome events; failures are critical", () => {
  const outcomeSources = new Set<string>();
  for (const t of EVENT_TYPES) {
    const sample = planEvent({ type: t, journeyId: J, legId: "l", caseId: "c", runId: "r", count: 1, hasRecommended: false,
      placeId: "x", searchId: "s", optionId: "o", risk: null, mode: "BUS", by: "price", firstVisit: false, source: "SUPPLIER",
      awayMs: 60 * 60_000, demo: false, kind: "glance" } as unknown as RahiiEvent);
    if (sample?.speech && OUTCOME_CONTEXTS.includes(sample.speech)) outcomeSources.add(t);
  }
  assert.deepEqual([...outcomeSources].sort(),
    ["booking.all_confirmed", "booking.failed", "booking.leg_confirmed", "journey.completed"]);
  assert.equal(planEvent(ev.fail())!.priority, 0);
  assert.equal(planEvent(ev.recovery)!.priority, 0);
  assert.equal(planEvent(ev.allOk)!.priority, 1);
  assert.equal(planEvent(ev.ambient)!.priority, 5);
});

test("risky connection plans concern; empty results plan concern, not excitement", () => {
  assert.equal(planEvent({ type: "option.opened", optionId: "o", risk: "RISKY" })!.reaction, "concerned");
  assert.equal(planEvent({ type: "option.opened", optionId: "o", risk: "TIGHT" })!.reaction, "curious");
  assert.equal(planEvent(ev.done(0))!.reaction, "concerned");
  assert.equal(planEvent(ev.done(0))!.speech, "no_results");
  assert.equal(planEvent(ev.done(4))!.reaction, "pointing");
});

// ---------- arbiter: play, priority, interruption ----------

test("plays when idle and ends after its duration", () => {
  const { s, out } = run([[0, ev.done()]]);
  assert.equal(out[0]!.kind, "played");
  assert.equal(s.active!.reaction, "pointing");
  assert.equal(nextDeadline(s), REACTIONS.pointing.durationMs);
  const after = arbitrate(s, { type: "tick", now: REACTIONS.pointing.durationMs }).state;
  assert.equal(after.active, null);
});

test("higher priority preempts at once; critical beats celebration", () => {
  // Different journey: no cancellation, plain preemption.
  const other = { type: "booking.all_confirmed", journeyId: "j2" } as RahiiEvent;
  const { s, out } = run([[0, other], [100, ev.fail()]]);
  assert.equal(out[0]!.kind, "played");
  assert.deepEqual(out[1], { kind: "preempted", id: 2, replaced: "celebrating" });
  assert.equal(s.active!.reaction, "sad");
  assert.equal(s.active!.priority, 0);
  // Same journey: the failure cancels the celebration first, then plays.
  const same = run([[0, ev.allOk], [100, ev.fail()]]);
  assert.equal(same.out[1]!.kind, "played");
  assert.equal(same.s.active!.reaction, "sad");
});

test("lower priority never interrupts; it queues when it has a TTL, else drops as busy", () => {
  const { s, out } = run([[0, ev.fail()], [100, ev.done()], [200, ev.sorted]]);
  assert.equal(out[1]!.kind, "queued", "P3 task waits");
  assert.deepEqual(out[2], { kind: "dropped", reason: "busy" }, "P4 context does not wait");
  assert.equal(s.active!.reaction, "sad");
  assert.equal(s.queue.length, 1);
});

test("same priority replaces only after the active one's minimum show time", () => {
  // Two failures (P0, sad lasts 2.4 s, minimum show 2 s).
  const a = ev.fail("a");
  const b = ev.fail("b");
  assert.ok(REACTIONS.sad.durationMs > RAHII_CONFIG.minShowMs[0]);
  const early = run([[0, a], [RAHII_CONFIG.minShowMs[0] - 1, b]]);
  assert.equal(early.out[1]!.kind, "queued");
  const late = run([[0, a], [RAHII_CONFIG.minShowMs[0], b]]);
  assert.equal(late.out[1]!.kind, "preempted");
});

test("a failure cancels a queued and an active celebration for the same journey only", () => {
  // Celebration active, a leg confirmation queued behind it, then the failure.
  const { s } = run([[0, ev.allOk], [100, ev.legOk("l9")], [200, ev.fail()]]);
  assert.equal(s.active!.reaction, "sad");
  assert.equal(s.queue.some((q) => q.reaction === "happy" || q.reaction === "celebrating"), false);
  // Another journey's celebration is untouched.
  const other = { type: "booking.all_confirmed", journeyId: "j2" } as RahiiEvent;
  const r = run([[0, other], [100, ev.fail()]]);
  assert.equal(r.out[1]!.kind, "preempted", "failure still outranks it");
  assert.equal(r.s.active!.reaction, "sad");
});

// ---------- arbiter: dedupe, cooldown ----------

test("polling the same status twice reacts once (dedupe), the window does not slide", () => {
  const { out } = run([[0, ev.done()], [5_000, ev.done()], [60_000, ev.done()]]);
  assert.equal(out[0]!.kind, "played");
  assert.deepEqual(out[1], { kind: "dropped", reason: "duplicate" });
  assert.deepEqual(out[2], { kind: "dropped", reason: "duplicate" });
  // Short-window keys: a repeat inside 4 s is a duplicate, after it is not (the window starts at first sighting).
  const p = run([[0, ev.origin("DEL")], [3_000, ev.origin("DEL")], [4_000, "tick"]]);
  assert.deepEqual(p.out[1], { kind: "dropped", reason: "duplicate" });
});

test("cooldown limits a reaction kind even with different keys", () => {
  const { out } = run([[0, ev.origin("DEL")], [5_000, ev.origin("BOM")], [20_001, ev.origin("GOA")]]);
  assert.equal(out[0]!.kind, "played");
  assert.deepEqual(out[1], { kind: "dropped", reason: "cooldown" });
  assert.equal(out[2]!.kind, "played");
});

test("dedupe and cooldown maps are pruned in long sessions", () => {
  let s = initialArbiter("/");
  for (let k = 0; k < 200; k += 1) {
    s = arbitrate(s, { type: "event", event: { type: "option.opened", optionId: `o${k}`, risk: null }, now: k * 70_000 }).state;
  }
  assert.ok(Object.keys(s.seenUntil).length <= 65, `seen map stays small (${Object.keys(s.seenUntil).length})`);
});

// ---------- arbiter: queue ----------

test("queue orders by priority, keeps at most queueMax, drops the least important", () => {
  const recovery = ev.recovery; // P0
  const slow = { type: "search.slow", runId: "r2" } as RahiiEvent; // P3
  // Another journey's leg (P1), so the recovery's cancel rule does not remove it.
  const leg = { type: "booking.leg_confirmed", journeyId: "j2", legId: "l3", source: "SUPPLIER" } as RahiiEvent;
  const { s, out } = run([[0, ev.fail()], [10, slow], [20, leg], [30, recovery]]);
  assert.equal(s.queue.length, RAHII_CONFIG.queueMax);
  assert.deepEqual(s.queue.map((q) => q.reaction), ["concerned", "happy"]);
  assert.equal(out[1]!.kind, "queued");
  assert.equal(out[3]!.kind, "queued");
});

test("queued items expire instead of playing late; unexpired ones are promoted", () => {
  const { s } = run([[0, ev.fail()], [100, ev.done()]]);
  // sad lasts 2400 ms; search.completed (P3) has an 8 s TTL → still valid at 2400.
  const promoted = arbitrate(s, { type: "tick", now: REACTIONS.sad.durationMs }).state;
  assert.equal(promoted.active!.reaction, "pointing");
  // If nothing ticks until after the TTL, it is dropped.
  const stale = arbitrate(s, { type: "tick", now: 100 + RAHII_CONFIG.ttlMs[3] + 1 }).state;
  assert.equal(stale.active, null);
  assert.equal(stale.queue.length, 0);
});

// ---------- arbiter: hidden tab, typing ----------

test("hidden tab drops routine events and holds outcomes until visible", () => {
  let s = arbitrate(initialArbiter("/j"), { type: "visibility", hidden: true, now: 0 }).state;
  const r1 = arbitrate(s, { type: "event", event: ev.done(), now: 10 });
  assert.deepEqual(r1.decision, { kind: "dropped", reason: "hidden" });
  const r2 = arbitrate(r1.state, { type: "event", event: ev.allOk, now: 20 });
  assert.equal(r2.decision.kind, "queued");
  assert.equal(r2.state.active, null, "nothing plays in a hidden tab");
  s = arbitrate(r2.state, { type: "visibility", hidden: false, now: 5_000 }).state;
  assert.equal(s.active!.reaction, "celebrating", "plays on return within its TTL");
  const late = arbitrate(r2.state, { type: "visibility", hidden: false, now: 20 + RAHII_CONFIG.ttlMs[1] + 1 }).state;
  assert.equal(late.active, null, "expired while away: dropped, not played late");
  const poke = arbitrate(arbitrate(initialArbiter("/"), { type: "visibility", hidden: true, now: 0 }).state,
    { type: "event", event: ev.poke, now: 1 });
  assert.deepEqual(poke.decision, { kind: "dropped", reason: "hidden" });
});

test("typing drops context/ambient events and stops low-priority motion, but not tasks or outcomes", () => {
  const playing = run([[0, ev.sorted]]).s;
  assert.equal(playing.active!.reaction, "thinking");
  let s = arbitrate(playing, { type: "typing", typing: true, now: 100 }).state;
  assert.equal(s.active, null, "low-priority motion stops next to the field being edited");
  const r = arbitrate(s, { type: "event", event: ev.origin("PNQ"), now: 200 });
  assert.deepEqual(r.decision, { kind: "dropped", reason: "typing" });
  const t = arbitrate(r.state, { type: "event", event: ev.done(), now: 300 });
  assert.equal(t.decision.kind, "played", "task events still play (speech is deferred separately)");
  s = arbitrate(t.state, { type: "typing", typing: false, now: 400 }).state;
  assert.equal(s.typing, false);
});

// ---------- arbiter: route change, reset ----------

test("recovery cancels a pending happy reaction for the same journey", () => {
  const { s } = run([[0, ev.fail()], [20, ev.legOk("l3")], [30, ev.recovery]]);
  assert.deepEqual(s.queue.map((q) => q.reaction), ["concerned"]);
});

test("route change drops route work, keeps same-journey and global work", () => {
  const base = initialArbiter(`/journeys/${J}`, J);
  const a = run([[0, ev.fail()], [10, { type: "search.slow", runId: "x" }], [20, ev.legOk("l5")]], base).s;
  assert.equal(a.queue.length, 2);
  const same = arbitrate(a, { type: "route", route: `/journeys/${J}/legs`, journeyId: J, now: 30 }).state;
  assert.equal(same.active!.reaction, "sad", "same journey keeps its critical reaction");
  assert.deepEqual(same.queue.map((q) => q.reaction), ["happy"], "route-scoped search line dropped");
  const away = arbitrate(a, { type: "route", route: "/", journeyId: null, now: 30 }).state;
  assert.equal(away.active, null);
  assert.equal(away.queue.length, 0);
  const g = run([[0, { type: "planner.submitted", searchId: "s9" }]]).s;
  const kept = arbitrate(g, { type: "route", route: "/plan/s9", journeyId: null, now: 50 }).state;
  assert.equal(kept.active!.reaction, "confident", "global intents survive navigation");
});

test("reset clears active, queue, dedupe and cooldowns but keeps ids increasing", () => {
  const s = run([[0, ev.fail()], [10, ev.done()]]).s;
  const r = arbitrate(s, { type: "reset" }).state;
  assert.equal(r.active, null);
  assert.equal(r.queue.length, 0);
  assert.deepEqual(r.seenUntil, {});
  assert.ok(r.nextId > s.nextId - 1);
  assert.equal(arbitrate(r, { type: "event", event: ev.fail(), now: 20 }).decision.kind, "played", "dedupe cleared");
});

test("arbiter is deterministic and never mutates its input", () => {
  const steps: Array<[number, RahiiEvent | "tick"]> = [[0, ev.done()], [50, ev.allOk], [60, ev.fail()], [3_000, "tick"]];
  const a = run(steps);
  const b = run(steps);
  assert.deepEqual(a.s, b.s);
  assert.deepEqual(a.out, b.out);
  const s0 = initialArbiter("/");
  const frozen = JSON.stringify(s0);
  arbitrate(s0, { type: "event", event: ev.done(), now: 0 });
  assert.equal(JSON.stringify(s0), frozen);
});

// ---------- mood + presentation ----------

test("mood follows real statuses with a fixed precedence", () => {
  assert.equal(resolveMood({ waking: true, recoveryStatus: "OPEN" }), "resting");
  assert.equal(resolveMood({ recoveryStatus: "EXECUTING" }), "busy");
  assert.equal(resolveMood({ recoveryStatus: "OPTIONS_READY", searchStatus: "running" }), "concerned");
  assert.equal(resolveMood({ recoveryStatus: "RESOLVED" }), "calm");
  assert.equal(resolveMood({ journeyStatus: "AT_RISK" }), "concerned");
  assert.equal(resolveMood({ legTrouble: true }), "concerned");
  assert.equal(resolveMood({ bookingBusy: true }), "busy");
  assert.equal(resolveMood({ searchStatus: "running", typing: true }), "busy");
  assert.equal(resolveMood({ typing: true }), "attentive");
  assert.equal(resolveMood({ idleMs: RAHII_CONFIG.restAfterMs }), "resting");
  assert.equal(resolveMood({ idleMs: RAHII_CONFIG.restAfterMs, critical: true }), "calm", "critical screens never rest");
  assert.equal(resolveMood({}), "calm");
  assert.equal(resolveMood({ working: true }), "busy");
  assert.equal(resolveMood({ error: true, working: true }), "concerned");
});

test("presentation: reaction look overrides mood, mood look otherwise", () => {
  const s = run([[0, ev.fail()]]).s;
  const p = present("calm", s.active);
  assert.equal(p.reaction, "sad");
  assert.equal(p.expression, REACTIONS.sad.expression);
  assert.equal(p.reactionId, s.active!.id);
  const idle = present("busy", null);
  assert.equal(idle.expression, MOOD_LOOK.busy.expression);
  assert.equal(idle.reaction, null);
  assert.equal(present("resting", null).breathing, false);
  const pointing = present("calm", run([[0, ev.done()]]).s.active);
  assert.equal(pointing.target, "recommended");
});

// ---------- speech ----------

const quiet: SpeechFacts = { now: 1_000_000, lastSpoke: 0, holdUntil: 0, hasBubble: false, typing: false, hidden: false,
  idleMs: 1_000, muted: false };

test("speech rules: critical always, outcomes hold, ambient waits for quiet", () => {
  assert.equal(canSpeak(0, { ...quiet, holdUntil: quiet.now + 5_000 }), "speak");
  assert.equal(canSpeak(1, { ...quiet, holdUntil: quiet.now + 5_000 }), "defer");
  assert.equal(canSpeak(3, { ...quiet, holdUntil: quiet.now + 5_000 }), "skip");
  assert.equal(canSpeak(3, { ...quiet, typing: true }), "defer");
  assert.equal(canSpeak(4, { ...quiet, typing: true }), "skip");
  assert.equal(canSpeak(5, quiet), "speak");
  assert.equal(canSpeak(5, { ...quiet, lastSpoke: quiet.now - 1_000 }), "skip", "cooldown");
  assert.equal(canSpeak(5, { ...quiet, hasBubble: true }), "skip");
  assert.equal(canSpeak(5, { ...quiet, idleMs: 10 * 60_000 }), "skip", "nobody is there");
  assert.equal(canSpeak(1, { ...quiet, muted: true }), "defer");
  assert.equal(canSpeak(3, { ...quiet, hidden: true }), "skip");
});

test("bubble time grows with length within bounds; outcomes linger; only 0–1 are announced", () => {
  assert.equal(displayMs("Hi", 3), 3_600);
  assert.equal(displayMs("x".repeat(500), 3), 9_000);
  assert.ok(displayMs("Booking confirm ho gayi!", 1) > displayMs("Booking confirm ho gayi!", 3));
  assert.ok(displayMs("x".repeat(500), 0) <= 10_500);
  assert.deepEqual([0, 1, 2, 3, 4, 5].map((p) => announce(p as 0)), [true, true, false, false, false, false]);
});

test("lines come from the existing 50 Rahii entries via the unchanged selector", () => {
  assert.equal(rahiiLines.length, 50, "existing content preserved");
  const covered = new Set<string>();
  for (const t of EVENT_TYPES) {
    const i = planEvent({ type: t, journeyId: J, legId: "l", caseId: "c", runId: "r", count: 2, hasRecommended: true,
      placeId: "x", searchId: "s", optionId: "o", risk: null, mode: "TRAIN", by: "price", firstVisit: true,
      source: "SUPPLIER", awayMs: 60 * 60_000, demo: false, kind: "glance" } as unknown as RahiiEvent);
    if (!i?.speech) continue;
    const line = lineFor(rahiiLines, i.speech, { seed: 7 });
    if (line) covered.add(i.speech);
    if (line) assert.ok(line.contexts.includes(i.speech) || !OUTCOME_CONTEXTS.includes(i.speech),
      `${t}: outcome lines never borrowed from another context`);
  }
  assert.ok(covered.size >= 8, `most speaking events find a line (${[...covered].join(", ")})`);
  assert.equal(lineFor(rahiiLines, null), null, "silent reactions stay silent");
  const a = lineFor(rahiiLines, "route_comparison", { seed: 3 });
  const b = lineFor(rahiiLines, "route_comparison", { seed: 3, recent: [a!.id] });
  assert.notEqual(a!.id, b!.id, "recently shown line is skipped");
});

// ---------- ambient ----------

test("ambient timing is seeded, bounded and reproducible", () => {
  const xs = (seed: number) => { const r = seeded(seed); return Array.from({ length: 50 }, (_, k) => nextAmbient(r, k * 1_000)); };
  assert.deepEqual(xs(42), xs(42));
  assert.notDeepEqual(xs(42), xs(43));
  for (const [k, a] of xs(9).entries()) {
    const gap = a.at - k * 1_000;
    assert.ok(gap >= RAHII_CONFIG.ambientMinMs && gap < RAHII_CONFIG.ambientMaxMs);
    assert.ok(["glance", "hop", "tilt"].includes(a.kind));
  }
  // Ambient never interrupts anything.
  const busy = run([[0, ev.done()], [100, ev.ambient]]);
  assert.deepEqual(busy.out[1], { kind: "dropped", reason: "busy" });
});
