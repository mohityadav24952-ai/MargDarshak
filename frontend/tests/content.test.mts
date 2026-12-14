/** D-017 content library + selector tests. Run: pnpm test:unit (node --test, built-in type stripping). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  ANIMATION_TO_STATE, OUTCOME_CONTEXTS, SUPPORTED_ANIMATIONS, contextFor, selectEntry, type ContentEntry,
} from "../lib/content/selector.ts";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "resources");
const load = (p: string) => JSON.parse(readFileSync(join(ROOT, "content", p), "utf-8")) as ContentEntry[];
const quotes = load("travel_quotes.json");
const rahii = load("mascot_dialogues/rahii.json");
const panda = load("mascot_dialogues/panda.json");
const cat = load("mascot_dialogues/explorer_cat.json");
const all = [...quotes, ...rahii, ...panda, ...cat];

/** Source lines straight from resources/quotes.txt, by part. */
function sourceLines(): string[][] {
  const parts: string[][] = [[], [], [], []];
  let p = 0;
  for (const raw of readFileSync(join(ROOT, "quotes.txt"), "utf-8").split(/\r?\n/)) {
    const line = raw.trim();
    const m = /^Part (\d)/.exec(line);
    if (m) p = Number(m[1]) - 1;
    const e = /^\d+\. (.+)$/.exec(line);
    if (e) parts[p]!.push(e[1]!);
  }
  return parts;
}

test("1. all 350 entries are present (200 + 50 + 50 + 50)", () => {
  assert.equal(quotes.length, 200);
  assert.equal(rahii.length, 50);
  assert.equal(panda.length, 50);
  assert.equal(cat.length, 50);
  assert.equal(all.length, 350);
});

test("2. ids are unique and sequential", () => {
  const seq = (items: ContentEntry[], prefix: string) =>
    items.forEach((e, i) => assert.equal(e.id, `${prefix}${String(i + 1).padStart(3, "0")}`));
  seq(quotes, "TQ"); seq(rahii, "RH"); seq(panda, "PD"); seq(cat, "CAT");
  assert.equal(new Set(all.map((e) => e.id)).size, 350);
});

test("3. every source line is present verbatim, in order", () => {
  const [q, r, p, c] = sourceLines();
  assert.deepEqual(quotes.map((e) => e.text), q);
  assert.deepEqual(rahii.map((e) => e.text), r);
  assert.deepEqual(panda.map((e) => e.text), p);
  assert.deepEqual(cat.map((e) => e.text), c);
});

test("4. no duplicate text", () => {
  assert.equal(new Set(all.map((e) => e.text)).size, all.length);
});

test("5/6. schema: language, attribution, required fields", () => {
  for (const e of all) {
    assert.ok(["en", "hinglish"].includes(e.language), e.id);
    assert.equal(e.attribution, "original_margdarshak");
    assert.equal(e.enabled, true);
    assert.ok(e.category && e.mood && e.contexts.length > 0, e.id);
  }
});

test("7/8. mascot ids and animations are supported", () => {
  for (const [items, m] of [[rahii, "rahii"], [panda, "panda"], [cat, "explorer_cat"]] as const) {
    for (const e of items) {
      assert.equal(e.mascot, m, e.id);
      assert.ok(SUPPORTED_ANIMATIONS.includes(e.animation!), `${e.id} ${e.animation}`);
      assert.ok(ANIMATION_TO_STATE[e.animation!], e.id);
      assert.ok(typeof e.priority === "number" && e.expression, e.id);
    }
  }
  assert.ok(!panda.some((e) => e.animation === "fly") && !cat.some((e) => e.animation === "fly"), "only Rahii flies");
});

test("9. context selection returns a matching entry", () => {
  const e = selectEntry(rahii, { context: "route_research", seed: 3 });
  assert.ok(e && e.contexts.includes("route_research"));
  const mountains = selectEntry(quotes, { context: "destination_selected", themes: ["mountains"], seed: 1 });
  assert.ok(mountains?.themes.includes("mountains"), "known mountain destination prefers mountain lines");
  for (let s = 0; s < 40; s++) {
    const q = selectEntry(quotes, { context: "destination_selected", seed: s });
    assert.ok(!q?.themes.includes("mountains") && !q?.themes.includes("coast"), "no scenery guessed");
  }
  const solo = selectEntry(quotes, { context: "journey_planning", partySize: 3, seed: 5, recent: [] });
  assert.ok(!solo?.themes.includes("solo"), "group trip never gets a solo line");
  assert.equal(selectEntry(quotes, { context: "home", language: "en", seed: 2 })?.language, "en");
});

test("10. no immediate repetition, recent entries deprioritised", () => {
  const recent: string[] = [];
  for (let i = 0; i < 30; i++) {
    const e = selectEntry(panda, { context: "route_comparison", recent, seed: i })!;
    assert.notEqual(e.id, recent[0]);
    recent.unshift(e.id);
  }
  const pool = panda.filter((e) => e.contexts.includes("route_comparison")).map((e) => e.id);
  const firstRound = recent.slice(-pool.length);
  assert.equal(new Set(firstRound).size, pool.length, "every candidate shown before any repeats");
});

test("11. fallback: empty context borrows a neighbour; outcomes stay silent", () => {
  const onlyHome = quotes.filter((e) => e.contexts.includes("home"));
  const e = selectEntry(onlyHome, { context: "welcome", seed: 0 });
  assert.ok(e?.contexts.includes("home"));
  assert.equal(selectEntry(rahii.filter((x) => !x.contexts.includes("booking_failure")), { context: "booking_failure" }), null);
});

test("12. booking dialogue follows real booking state", () => {
  assert.equal(contextFor({ journeyStatus: "BOOKING" }), "booking_progress");
  assert.equal(contextFor({ journeyStatus: "PLANNED" }), "route_selected");
  assert.equal(contextFor({ journeyStatus: "CONFIRMED" }), "journey_confirmed");
  assert.equal(contextFor({ journeyStatus: "PARTIALLY_FAILED" }), "booking_failure");
  assert.equal(contextFor({ searchStatus: "completed", resultCount: 0 }), "no_results");
  // Lines that announce a confirmation/success only exist in outcome contexts.
  for (const e of [...rahii, ...panda, ...cat]) {
    if (/confirmed|we did it|booking didn't/i.test(e.text)) {
      assert.ok(e.contexts.every((c) => OUTCOME_CONTEXTS.includes(c)), `${e.id} ${e.contexts}`);
    }
  }
  // While booking is in progress, no outcome line can be picked, for any seed.
  for (const items of [rahii, panda, cat]) {
    for (let s = 0; s < 20; s++) {
      const e = selectEntry(items, { context: contextFor({ journeyStatus: "BOOKING" }), seed: s });
      if (e) assert.ok(!e.contexts.some((c) => OUTCOME_CONTEXTS.includes(c)), e.id);
    }
  }
});
