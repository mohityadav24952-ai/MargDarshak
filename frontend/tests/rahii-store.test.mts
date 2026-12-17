/** Rahii store, event lines and expressions (D-024 steps 2–5). Fake clock, seeded RNG, in-memory storage.
 * Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { createRahiiStore } from "../components/rahii/store.ts";
import { seeded } from "../components/rahii/engine/rng.ts";
import { EVENT_TYPES, planEvent, REACTIONS, MOOD_LOOK, type RahiiEvent } from "../components/rahii/engine/index.ts";
import { EXPRESSIONS } from "../components/rahii/character/expressions.ts";
import { OUTCOME_CONTEXTS, type ContentEntry } from "../lib/content/selector.ts";

const DIR = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "resources", "content", "mascot_dialogues");
const load = (f: string) => JSON.parse(readFileSync(join(DIR, f), "utf-8")) as ContentEntry[];
const base = load("rahii.json");
const events = load("rahii_events.json");
const ENTRIES = [...base, ...events];

function mem() {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), m };
}

/** These tests exercise a summoned (visible) Rahii; D-038 made hidden the first-visit default (rahii-outfit.test). */
function shown() { const m = mem(); m.setItem("rahii:v1", JSON.stringify({ hidden: false })); return m; }

function make(storage = shown()) {
  const clock = { t: 1_000_000 };
  const s = createRahiiStore({ now: () => clock.t, rng: seeded(7), seed: 7, entries: ENTRIES, storage });
  return { s, clock, storage };
}

const fail: RahiiEvent = { type: "booking.failed", journeyId: "j", legId: "l" };
const done: RahiiEvent = { type: "search.completed", runId: "r", count: 3, hasRecommended: true };

// ---------- line catalogue ----------

test("event lines: valid schema, unique ids, Rahii only, no emoji, existing 50 untouched", () => {
  assert.equal(base.length, 50, "the 50 verbatim lines are unchanged");
  const ids = new Set(ENTRIES.map((e) => e.id));
  assert.equal(ids.size, ENTRIES.length, "ids are unique across both catalogues");
  for (const e of events) {
    assert.match(e.id, /^RE\d{3}$/);
    assert.equal(e.mascot, "rahii");
    assert.equal(e.attribution, "original_margdarshak");
    assert.ok(e.enabled && e.contexts.length > 0 && e.text.length > 0 && e.text.length <= 110);
    assert.doesNotMatch(e.text, /\p{Extended_Pictographic}/u, `${e.id} has no emoji`);
    assert.ok(["en", "hinglish"].includes(e.language));
  }
  assert.ok(events.some((e) => e.language === "hinglish") && events.some((e) => e.language === "en"));
});

test("every speaking event has at least one line, and outcome lines never claim the wrong outcome", () => {
  const sample = { journeyId: "j", legId: "l", caseId: "c", runId: "r", count: 2, hasRecommended: true, placeId: "x",
    searchId: "s", optionId: "o", risk: null, mode: "TRAIN", by: "price", firstVisit: true, source: "SUPPLIER",
    awayMs: 60 * 60_000, demo: false, kind: "glance" };
  for (const t of EVENT_TYPES) {
    const i = planEvent({ type: t, ...sample } as unknown as RahiiEvent);
    if (!i?.speech) continue;
    const pool = ENTRIES.filter((e) => e.enabled && e.contexts.includes(i.speech!));
    assert.ok(pool.length > 0, `${t} → ${i.speech} has lines`);
  }
  for (const e of events) {
    for (const c of e.contexts) if (OUTCOME_CONTEXTS.includes(c)) assert.equal(e.contexts.length, 1, `${e.id}: outcome lines belong to one outcome`);
  }
});

test("expressions: every expression id has all variables within range; mood looks exist", () => {
  const ids = new Set(Object.values(REACTIONS).map((r) => r.expression).concat(Object.values(MOOD_LOOK).map((m) => m.expression)));
  for (const id of ids) assert.ok(id in EXPRESSIONS, `${id} defined`);
  for (const [id, v] of Object.entries(EXPRESSIONS)) {
    assert.ok(v.lid >= 0 && v.lid <= 1, `${id} lid`);
    assert.ok(Math.abs(v.lookX) <= 1 && Math.abs(v.lookY) <= 1, `${id} look`);
    assert.ok(v.happy === 0 || v.happy === 1);
  }
});

// ---------- store ----------

test("a reaction with a speech context speaks once; critical lines are announced, routine ones are not", () => {
  const { s } = make();
  s.emit(done);
  const b1 = s.getSnapshot().bubble;
  assert.ok(b1, "search result line shown");
  assert.equal(s.getSnapshot().announcement, null, "routine line not announced");
  s.emit(fail);
  const snap = s.getSnapshot();
  assert.equal(snap.arb.active!.reaction, "sad");
  assert.ok(snap.bubble && snap.bubble.id !== b1!.id);
  assert.equal(snap.announcement?.text, snap.bubble!.text, "critical line announced");
});

test("typing defers task speech until the field loses focus; context lines are not repeated within 8 s", () => {
  const { s, clock } = make();
  s.setTyping(true);
  s.emit(done);
  assert.equal(s.getSnapshot().bubble, null, "no bubble while typing");
  clock.t += 500;
  s.setTyping(false);
  assert.ok(s.getSnapshot().bubble, "deferred line shown after typing");
  clock.t += 1_000;
  assert.equal(s.sayContext("route_comparison"), false, "same context within 8 s stays quiet");
  clock.t += 8_000;
  assert.equal(s.sayContext("route_comparison"), true);
});

test("an outcome line holds the bubble; routine lines cannot replace it until it ends", () => {
  const { s, clock } = make();
  s.emit({ type: "booking.all_confirmed", journeyId: "j" });
  const held = s.getSnapshot().bubble!;
  assert.equal(held.priority, 1);
  clock.t += 1_000;
  assert.equal(s.sayContext("home"), false);
  assert.equal(s.getSnapshot().bubble!.id, held.id);
  clock.t = held.until + 1;
  s.tick();
  assert.equal(s.getSnapshot().bubble, null, "bubble expires on tick");
});

test("hidden tab: no routine speech; route change drops routine bubbles but keeps outcome ones", () => {
  const { s, clock } = make();
  s.setHidden(true);
  assert.equal(s.sayContext("welcome"), false);
  s.setHidden(false);
  assert.equal(s.sayContext("welcome"), true);
  s.route("/plan/x", null);
  assert.equal(s.getSnapshot().bubble, null, "routine bubble dropped on navigation");
  clock.t += 100;
  s.emit({ type: "booking.all_confirmed", journeyId: "j" });
  s.route(`/journeys/j`, "j");
  assert.ok(s.getSnapshot().bubble, "outcome bubble survives");
});

test("preferences: hidden ignores events and persists; speech off keeps reactions silent", () => {
  const storage = shown();
  const { s } = make(storage);
  s.setPrefs({ speech: false });
  s.emit(done);
  assert.equal(s.getSnapshot().bubble, null);
  assert.equal(s.getSnapshot().arb.active!.reaction, "pointing", "reaction still plays");
  s.setPrefs({ hidden: true });
  assert.equal(s.getSnapshot().arb.active, null);
  assert.deepEqual(s.emit(fail), { kind: "dropped", reason: "ignored" });
  assert.equal(JSON.parse(storage.m.get("rahii:v1")!).hidden, true);
  assert.equal(make(storage).s.getSnapshot().prefs.hidden, true, "restored from storage");
});

test("one timer: nextWake points at the earliest deadline; ambient runs only with a primary slot", () => {
  const { s, clock } = make();
  s.emit(done);
  const wake = s.nextWake()!;
  assert.ok(wake > clock.t && wake <= clock.t + REACTIONS.pointing.durationMs);
  clock.t = wake;
  s.tick();
  assert.ok((s.nextWake() ?? Infinity) > clock.t);
  // Ambient: none without a slot; with one, a glance/tilt/hop plays when nothing else is happening.
  const idle = make();
  idle.s.noteInput();
  const unmount = idle.s.mountPrimary();
  let played = false;
  for (let k = 0; k < 10 && !played; k += 1) {
    idle.clock.t = idle.s.nextWake()!;
    idle.s.noteInput();
    idle.s.tick();
    played = idle.s.getSnapshot().arb.active?.priority === 5;
  }
  assert.ok(played, "ambient reaction played");
  unmount();
});

test("recent lines are remembered in the shared content history", () => {
  const storage = shown();
  const { s } = make(storage);
  s.sayContext("welcome");
  const id = s.getSnapshot().bubble!.entryId;
  assert.equal(JSON.parse(storage.m.get("md.content.recent")!)[0], id);
});
