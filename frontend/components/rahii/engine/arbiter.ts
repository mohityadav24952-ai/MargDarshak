/** The arbiter: one pure reducer that decides which reaction plays. Same state + same action → same result, so
 * every rule is unit-tested with a fake clock (`now` is always passed in; nothing here reads a clock).
 *
 * Rules, in order, for a new intent:
 *   1. duplicate   same dedupeKey seen within dedupeMs → dropped (polling reports a status many times); the
 *                  window starts at the first sighting and is not extended by repeats
 *   2. cooldown    its cooldownKey is still cooling down → dropped
 *   3. hidden tab  priority ≥ hiddenDropFrom → dropped; more important ones wait in the queue
 *   4. typing      priority ≥ typingDropFrom → dropped
 *   5. cancels     a failure removes active/queued celebrations of the same journey
 *   6. play        nothing active → plays now
 *   7. preempt     higher priority than the active one → replaces it at once; same priority → replaces it only
 *                  after the active one's minimum show time
 *   8. queue       otherwise queued if its priority has a TTL (0, 1, 3), ordered by priority then age, at most
 *                  queueMax; else dropped as busy
 * `tick` ends the active reaction when its duration is over and promotes the next unexpired queue item.
 * `route` drops route-scoped work (and journey-scoped work for another journey). `reset` clears everything. */
import { RAHII_CONFIG, REACTIONS } from "./config.ts";
import { planEvent } from "./planner.ts";
import type { RahiiEvent } from "./events.ts";
import type { Decision, Intent, Priority } from "./types.ts";

export type Active = Intent & { id: number; startedAt: number; endsAt: number };
export type Queued = Intent & { id: number; enqueuedAt: number; expiresAt: number };

export type ArbiterState = {
  active: Active | null;
  queue: Queued[];
  /** dedupeKey → time until which the same key counts as a duplicate. */
  seenUntil: Record<string, number>;
  /** cooldownKey → time the cooldown ends. */
  coolUntil: Record<string, number>;
  route: string;
  journeyId: string | null;
  hidden: boolean;
  typing: boolean;
  nextId: number;
};

export type ArbiterAction =
  | { type: "event"; event: RahiiEvent; now: number }
  | { type: "intent"; intent: Intent; now: number }
  | { type: "tick"; now: number }
  | { type: "route"; route: string; journeyId: string | null; now: number }
  | { type: "visibility"; hidden: boolean; now: number }
  | { type: "typing"; typing: boolean; now: number }
  | { type: "reset" };

export type ArbiterResult = { state: ArbiterState; decision: Decision };

export function initialArbiter(route = "/", journeyId: string | null = null): ArbiterState {
  return { active: null, queue: [], seenUntil: {}, coolUntil: {}, route, journeyId, hidden: false, typing: false, nextId: 1 };
}

const C = RAHII_CONFIG;
const NONE: Decision = { kind: "none" };

function start(s: ArbiterState, i: Intent, now: number, id: number): ArbiterState {
  const active: Active = { ...i, id, startedAt: now, endsAt: now + REACTIONS[i.reaction].durationMs };
  const coolUntil = i.cooldownMs > 0 ? prune({ ...s.coolUntil, [i.cooldownKey]: now + i.cooldownMs }, now) : s.coolUntil;
  return { ...s, active, coolUntil };
}

/** Drop expired keys once the map grows, so a long session never accumulates them. */
const PRUNE_AT = 64;
function prune(m: Record<string, number>, now: number): Record<string, number> {
  const keys = Object.keys(m);
  if (keys.length <= PRUNE_AT) return m;
  const out: Record<string, number> = {};
  for (const k of keys) if (m[k]! > now) out[k] = m[k]!;
  return out;
}

function sameJourney(a: { journeyId?: string }, b: { journeyId?: string }): boolean {
  return a.journeyId !== undefined && a.journeyId === b.journeyId;
}

/** Items that cannot play right now are kept (hidden) or dropped (typing/expired) by priority. */
function playable(s: ArbiterState, p: Priority): boolean {
  if (s.hidden) return false;
  if (s.typing && p >= C.typingDropFrom) return false;
  return true;
}

function toIntent(q: Queued): Intent {
  const i: Partial<Queued> = { ...q };
  delete i.id;
  delete i.enqueuedAt;
  delete i.expiresAt;
  return i as Intent;
}

function promote(s: ArbiterState, now: number): ArbiterState {
  if (s.active || s.hidden) return s;
  const queue = s.queue.filter((q) => q.expiresAt > now && !(s.typing && q.priority >= C.typingDropFrom));
  const next = queue[0];
  if (!next) return { ...s, queue };
  return start({ ...s, queue: queue.slice(1) }, toIntent(next), now, next.id);
}

function admit(s: ArbiterState, i: Intent, now: number): ArbiterResult {
  // 1. duplicate
  const until = s.seenUntil[i.dedupeKey];
  if (until !== undefined && now < until) return { state: s, decision: { kind: "dropped", reason: "duplicate" } };
  let st: ArbiterState = { ...s, seenUntil: prune({ ...s.seenUntil, [i.dedupeKey]: now + i.dedupeMs }, now) };
  // 2. cooldown
  const cool = st.coolUntil[i.cooldownKey];
  if (i.cooldownMs > 0 && cool !== undefined && now < cool) return { state: st, decision: { kind: "dropped", reason: "cooldown" } };
  // 3–4. hidden tab, typing
  if (st.hidden && i.priority >= C.hiddenDropFrom) return { state: st, decision: { kind: "dropped", reason: "hidden" } };
  if (st.typing && i.priority >= C.typingDropFrom) return { state: st, decision: { kind: "dropped", reason: "typing" } };
  // 5. cancels
  if (i.cancels?.length) {
    const hit = (r: { reaction: string; journeyId?: string }) => i.cancels!.includes(r.reaction as never) && sameJourney(r, i);
    st = { ...st, queue: st.queue.filter((q) => !hit(q)), active: st.active && hit(st.active) ? null : st.active };
  }
  const id = st.nextId;
  st = { ...st, nextId: id + 1 };
  // 6. play now
  if (!st.active && playable(st, i.priority)) return { state: start(st, i, now, id), decision: { kind: "played", id } };
  // 7. preempt
  const a = st.active;
  if (a && playable(st, i.priority)) {
    const higher = i.priority < a.priority;
    const sameAfterMin = i.priority === a.priority && now - a.startedAt >= C.minShowMs[a.priority];
    if (higher || sameAfterMin) {
      return { state: start(st, i, now, id), decision: { kind: "preempted", id, replaced: a.reaction } };
    }
  }
  // 8. queue
  const ttl = C.ttlMs[i.priority];
  if (ttl <= 0) return { state: st, decision: { kind: "dropped", reason: "busy" } };
  const item: Queued = { ...i, id, enqueuedAt: now, expiresAt: now + ttl };
  const queue = [...st.queue.filter((q) => q.expiresAt > now), item].sort(
    (x, y) => x.priority - y.priority || x.enqueuedAt - y.enqueuedAt || x.id - y.id,
  );
  const kept = queue.slice(0, C.queueMax);
  const decision: Decision = kept.includes(item) ? { kind: "queued", id } : { kind: "dropped", reason: "queue_full" };
  return { state: { ...st, queue: kept }, decision };
}

export function arbitrate(s: ArbiterState, a: ArbiterAction): ArbiterResult {
  switch (a.type) {
    case "event": {
      const i = planEvent(a.event);
      if (!i) return { state: s, decision: { kind: "dropped", reason: "ignored" } };
      return admit(tickOnly(s, a.now), i, a.now);
    }
    case "intent":
      return admit(tickOnly(s, a.now), a.intent, a.now);
    case "tick":
      return { state: tickOnly(s, a.now), decision: NONE };
    case "route": {
      const keep = (x: Intent) => x.scope === "global" || (x.scope === "journey" && a.journeyId !== null && x.journeyId === a.journeyId);
      const active = s.active && keep(s.active) ? s.active : null;
      const st = { ...s, route: a.route, journeyId: a.journeyId, active, queue: s.queue.filter(keep) };
      return { state: promote(st, a.now), decision: NONE };
    }
    case "visibility":
      return { state: tickOnly({ ...s, hidden: a.hidden }, a.now), decision: NONE };
    case "typing": {
      const st = { ...s, typing: a.typing };
      // Typing stops low-priority motion at once so Rahii never moves next to the field being edited.
      const active = st.active && a.typing && st.active.priority >= C.typingDropFrom ? null : st.active;
      return { state: tickOnly({ ...st, active }, a.now), decision: NONE };
    }
    case "reset":
      return { state: { ...initialArbiter(s.route, s.journeyId), hidden: s.hidden, typing: s.typing, nextId: s.nextId }, decision: NONE };
  }
}

function tickOnly(s: ArbiterState, now: number): ArbiterState {
  const active = s.active && now >= s.active.endsAt ? null : s.active;
  return promote(active === s.active ? s : { ...s, active }, now);
}

/** When the next tick matters (active end or queue expiry), so a host schedules exactly one timer. */
export function nextDeadline(s: ArbiterState): number | null {
  const times = [s.active?.endsAt, ...s.queue.map((q) => q.expiresAt)].filter((t): t is number => t !== undefined);
  return times.length ? Math.min(...times) : null;
}
