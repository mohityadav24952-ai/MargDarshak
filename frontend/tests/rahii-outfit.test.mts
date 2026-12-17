/** Rahii summon default and travel outfits (D-038). Fake clock, seeded RNG, in-memory storage. Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRahiiStore } from "../components/rahii/store.ts";
import { seeded } from "../components/rahii/engine/rng.ts";
import { resolveOutfit, outfitHint, outfitForPath, tempOutfitFor, TEMP_OUTFIT_MS } from "../components/rahii/engine/outfit.ts";
import { OUTFITS, SCARF, keepsHat } from "../components/rahii/character/wardrobe.ts";

function mem() {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), m };
}
function make(storage = mem()) {
  const clock = { t: 5_000_000 };
  return { s: createRahiiStore({ now: () => clock.t, rng: seeded(3), seed: 3, entries: [], storage }), clock, storage };
}

test("first visit: Rahii is hidden and ignores events until summoned", () => {
  const { s } = make();
  assert.equal(s.getSnapshot().prefs.hidden, true);
  assert.deepEqual(s.emit({ type: "user.poked" }), { kind: "dropped", reason: "ignored" });
});

test("summon persists across reloads; hide persists too", () => {
  const storage = mem();
  make(storage).s.setPrefs({ hidden: false });
  assert.equal(make(storage).s.getSnapshot().prefs.hidden, false, "summoned after refresh");
  make(storage).s.setPrefs({ hidden: true });
  assert.equal(make(storage).s.getSnapshot().prefs.hidden, true, "hidden after refresh");
});

test("old stored prefs without the new fields get safe defaults", () => {
  const storage = mem();
  storage.setItem("rahii:v1", JSON.stringify({ hidden: false, speech: true, motion: "full" }));
  const p = make(storage).s.getSnapshot().prefs;
  assert.equal(p.outfit, "auto");
  assert.equal(p.hintSeen, false);
});

test("manual outfit beats everything, Automatic returns to context", () => {
  const base = { temp: { outfit: "celebration" as const, until: 10 }, idle: true, hint: "mountain" as const, path: "/plan/x", now: 0 };
  assert.equal(resolveOutfit({ ...base, pref: "rainy" }), "rainy");
  assert.equal(resolveOutfit({ ...base, pref: "auto" }), "celebration");
  assert.equal(resolveOutfit({ ...base, pref: "auto", now: 11 }), "sleepy", "temp expired, idle wins next");
  assert.equal(resolveOutfit({ ...base, pref: "auto", now: 11, idle: false }), "mountain", "then the screen's hint");
  assert.equal(resolveOutfit({ ...base, pref: "auto", now: 11, idle: false, hint: null }), "adventure", "then the page default");
  assert.equal(resolveOutfit({ ...base, pref: "auto", now: 11, idle: false, hint: null, path: "/about" }), "explorer");
});

test("milestone outfit only after real finished outcomes, and it expires", () => {
  assert.equal(tempOutfitFor({ type: "booking.all_confirmed", journeyId: "j" }), "celebration");
  assert.equal(tempOutfitFor({ type: "journey.completed", journeyId: "j" }), "celebration");
  assert.equal(tempOutfitFor({ type: "booking.failed", journeyId: "j", legId: "l" }), null, "a failure never celebrates");
  assert.equal(tempOutfitFor({ type: "booking.started", journeyId: "j" }), null, "starting is not success");
  const storage = mem(); storage.setItem("rahii:v1", JSON.stringify({ hidden: false }));
  const { s, clock } = make(storage);
  s.emit({ type: "booking.all_confirmed", journeyId: "j" });
  assert.equal(s.getSnapshot().tempOutfit?.outfit, "celebration");
  assert.ok((s.nextWake() ?? Infinity) <= clock.t + TEMP_OUTFIT_MS, "a timer is aimed at the expiry");
  clock.t += TEMP_OUTFIT_MS + 1;
  s.tick();
  assert.equal(s.getSnapshot().tempOutfit, null);
});

test("hints and page defaults; rainy is never automatic", () => {
  assert.equal(outfitHint({ mode: "FLIGHT" }), "sky");
  assert.equal(outfitHint({ mode: "TRAIN" }), "train");
  assert.equal(outfitHint({ categories: ["Mountains", "Nature"] }), "mountain");
  assert.equal(outfitHint({ categories: ["Beaches"] }), "beach");
  assert.equal(outfitHint({ categories: ["Heritage"] }), null);
  assert.equal(outfitForPath("/"), "explorer");
  for (const p of ["/", "/plan/a", "/journeys/b", "/about", "/destinations/goa"]) assert.notEqual(outfitForPath(p), "rainy");
});

test("wardrobe: nine outfits, each with a full scarf palette; the explorer hat stays for explorer and adventure", () => {
  assert.equal(OUTFITS.length, 9);
  for (const o of OUTFITS) assert.equal(SCARF[o].length, 4);
  assert.ok(keepsHat("explorer") && keepsHat("adventure") && !keepsHat("rainy"));
});

// ---------- ambient chatter (D-038) ----------
import { CHATTER, MOOD_LINES, canChatter, pickChatter } from "../components/rahii/engine/chatter.ts";

const ok = { speechOn: true, shown: true, tabHidden: false, typing: false, hasBubble: false, blocked: false, idle: false, ignored: 0 };

test("chatter pools: seven moods, twenty short original lines each, no facts or emoji", () => {
  const moods = Object.keys(MOOD_LINES);
  assert.equal(moods.length, 7);
  const all = new Set<string>();
  for (const m of moods) {
    const pool = MOOD_LINES[m as keyof typeof MOOD_LINES];
    assert.ok(pool.length >= 20, `${m} has 20+`);
    for (const l of pool) {
      assert.ok(l.length <= 70, `short: ${l}`);
      assert.doesNotMatch(l, /₹|\d{1,2}:\d{2}|confirmed|booked|PNR|available/i, `no facts: ${l}`);
      assert.doesNotMatch(l, /\p{Extended_Pictographic}/u);
      all.add(l);
    }
  }
  assert.ok(all.size >= 140, "lines are unique");
});

test("chatter never interrupts typing, dialogs or booking, a hidden tab, or someone who ignored it", () => {
  assert.ok(canChatter(ok));
  for (const k of ["typing", "tabHidden", "hasBubble", "blocked", "idle"] as const) assert.equal(canChatter({ ...ok, [k]: true }), false, k);
  assert.equal(canChatter({ ...ok, speechOn: false }), false, "muted");
  assert.equal(canChatter({ ...ok, shown: false }), false, "hidden Rahii");
  assert.equal(canChatter({ ...ok, ignored: CHATTER.maxIgnored }), false, "ignored twice: quiet");
});

test("chatter avoids the last five lines", () => {
  const rng = seeded(11);
  const recent: string[] = [];
  for (let i = 0; i < 60; i++) {
    const l = pickChatter("curious", recent, rng);
    assert.ok(!recent.slice(-5).includes(l), "not a recent repeat");
    recent.push(l);
  }
});

test("store: first unprompted line only after the cooldown, at most two when ignored, more after a tap", () => {
  const storage = mem(); storage.setItem("rahii:v1", JSON.stringify({ hidden: false }));
  const { s, clock } = make(storage);
  s.noteInput();
  const start = clock.t;
  const unmount = s.mountPrimary();
  const seen = new Set<number>();
  let first = Infinity;
  const run = (ms: number) => {
    const end = clock.t + ms;
    while (clock.t < end) {
      clock.t += 15_000;
      s.noteInput(); // someone is using the page, but not answering Rahii
      s.tick();
      const b = s.getSnapshot().bubble;
      if (b && b.entryId.startsWith("chatter:") && !seen.has(b.id)) { seen.add(b.id); first = Math.min(first, clock.t); }
    }
  };
  run(40 * 60_000);
  assert.ok(first - start >= CHATTER.minGapMs, "nothing before 4 minutes");
  assert.equal(seen.size, CHATTER.maxIgnored, "two lines, then quiet");
  s.emit({ type: "user.poked" });
  run(30 * 60_000);
  assert.ok(seen.size > CHATTER.maxIgnored, "a tap lets Rahii chat again");
  unmount();
});
