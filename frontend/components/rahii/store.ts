/** Rahii's runtime store (D-024): the pure arbiter plus the speech channel, ambient life and preferences.
 * Created by a factory with an injected clock, random source and storage, so it is unit-tested with a fake clock
 * and the preview lab gets an isolated instance that can never touch the app's Rahii. It never schedules timers
 * itself: `nextWake()` says when `tick()` is next needed and the host keeps one timer for that. */
import { arbitrate, initialArbiter, nextDeadline, type ArbiterState } from "./engine/arbiter.ts";
import { nextAmbient } from "./engine/ambient.ts";
import type { RahiiEvent } from "./engine/events.ts";
import { announce, canSpeak, displayMs, lineFor } from "./engine/speech.ts";
import type { Rng } from "./engine/rng.ts";
import type { Decision, Priority } from "./engine/types.ts";
import { TEMP_OUTFIT_MS, resolveOutfit, tempOutfitFor, type OutfitPref, type TempOutfit } from "./engine/outfit.ts";
import { CHATTER, canChatter, moodForOutfit, nextChatterAt, pickChatter } from "./engine/chatter.ts";
import type { ContentContext, ContentEntry } from "../../lib/content/selector.ts";

/** D-038: Rahii starts hidden; the user summons Rahii. `outfit` is "auto" or a manual pick. `hintSeen` marks the
 * one-time scroll hint on the home page as shown. */
export type RahiiPrefs = { hidden: boolean; speech: boolean; motion: "full" | "reduced"; outfit: OutfitPref; hintSeen: boolean };
export const DEFAULT_PREFS: RahiiPrefs = { hidden: true, speech: true, motion: "full", outfit: "auto", hintSeen: false };

export type Bubble = { id: number; entryId: string; text: string; lang: "en" | "hi-Latn"; priority: Priority; until: number };

export type RahiiSnapshot = {
  arb: ArbiterState;
  bubble: Bubble | null;
  /** The last line announced to screen readers (priorities 0–1 only). */
  announcement: { id: number; text: string } | null;
  hidden: boolean;
  typing: boolean;
  idle: boolean;
  prefs: RahiiPrefs;
  lastDecision: Decision | null;
  /** A short milestone outfit (D-038), set only by events that report a real finished outcome. */
  tempOutfit: TempOutfit | null;
};

export type SpeakOpts = { themes?: string[]; partySize?: number | null };

type Deps = {
  now: () => number;
  rng: Rng;
  entries: ContentEntry[];
  storage?: Pick<Storage, "getItem" | "setItem"> | null;
  seed?: number;
  /** True while a dialog, busy region (booking, payment) or focused form is open: no unprompted lines (D-038). */
  blocked?: () => boolean;
};

const PREFS_KEY = "rahii:v1";
const RECENT_KEY = "md.content.recent"; // shared with the D-017 content hook, so lines don't repeat across both
const IDLE_AFTER_MS = 4 * 60_000;
const CONTEXT_REPEAT_MS = 8_000;
const DEFER_TTL_MS = 20_000;

export function createRahiiStore(d: Deps) {
  const readJson = <T,>(k: string, fallback: T): T => {
    try { const v = d.storage?.getItem(k); return v ? { ...fallback, ...(JSON.parse(v) as object) } as T : fallback; } catch { return fallback; }
  };
  const readRecent = (): string[] => {
    try { return JSON.parse(d.storage?.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; }
  };

  let snap: RahiiSnapshot = {
    arb: initialArbiter("/"), bubble: null, announcement: null, hidden: false, typing: false, idle: false,
    prefs: readJson(PREFS_KEY, DEFAULT_PREFS), lastDecision: null, tempOutfit: null,
  };
  const listeners = new Set<() => void>();
  let lastActiveId: number | null = null;
  let lastSpoke = -Infinity;
  let holdUntil = 0;
  let lastInput = d.now();
  let bubbleSeq = 0;
  let pickSeq = 0;
  let deferred: { context: ContentContext; priority: Priority; opts: SpeakOpts; until: number } | null = null;
  const spokenContextAt = new Map<string, number>();
  let primarySlots = 0;
  let ambientAt: number | null = null;
  let chatterAt: number | null = null;
  let ignored = 0;
  const recentChatter: string[] = [];

  const set = (patch: Partial<RahiiSnapshot>) => { snap = { ...snap, ...patch }; listeners.forEach((l) => l()); };

  function speechFacts(now: number) {
    return { now, lastSpoke, holdUntil, hasBubble: !!snap.bubble && snap.bubble.until > now, typing: snap.typing,
      hidden: snap.hidden, idleMs: now - lastInput, muted: !snap.prefs.speech || snap.prefs.hidden };
  }

  function speak(context: ContentContext, priority: Priority, opts: SpeakOpts, now: number): boolean {
    const recentCtx = spokenContextAt.get(context);
    if (priority >= 3 && recentCtx !== undefined && now - recentCtx < CONTEXT_REPEAT_MS) return false;
    const verdict = canSpeak(priority, speechFacts(now));
    if (verdict === "skip") return false;
    if (verdict === "defer") { deferred = { context, priority, opts, until: now + DEFER_TTL_MS }; return false; }
    const recent = readRecent();
    pickSeq += 1;
    const e = lineFor(d.entries, context, { recent, seed: (d.seed ?? 0) + pickSeq, language: "mixed", ...opts });
    if (!e) return false;
    try { d.storage?.setItem(RECENT_KEY, JSON.stringify([e.id, ...recent.filter((x) => x !== e.id)].slice(0, 60))); } catch { /* private mode */ }
    bubbleSeq += 1;
    const until = now + displayMs(e.text, priority);
    const bubble: Bubble = { id: bubbleSeq, entryId: e.id, text: e.text, lang: e.language === "hinglish" ? "hi-Latn" : "en", priority, until };
    lastSpoke = now;
    spokenContextAt.set(context, now);
    if (priority <= 1) holdUntil = until;
    deferred = null;
    set({ bubble, announcement: announce(priority) ? { id: bubble.id, text: e.text } : snap.announcement });
    return true;
  }

  /** After any arbiter change: a newly started reaction may speak. */
  function afterArb(arb: ArbiterState, decision: Decision | null, now: number) {
    set({ arb, lastDecision: decision ?? snap.lastDecision });
    const a = arb.active;
    if (a && a.id !== lastActiveId) {
      lastActiveId = a.id;
      if (a.speech) speak(a.speech, a.priority, {}, now);
    }
    if (!a) lastActiveId = null;
  }

  function scheduleAmbient(now: number) {
    ambientAt = primarySlots > 0 && !snap.hidden && snap.prefs.motion === "full" && !snap.prefs.hidden
      ? nextAmbient(d.rng, now).at : null;
  }

  const api = {
    subscribe(l: () => void) { listeners.add(l); return () => { listeners.delete(l); }; },
    getSnapshot: () => snap,

    emit(event: RahiiEvent): Decision {
      const now = d.now();
      if (snap.prefs.hidden) return { kind: "dropped", reason: "ignored" };
      if (event.type === "user.poked") ignored = 0; // answered: Rahii may chat again
      const r = arbitrate(snap.arb, { type: "event", event, now });
      const temp = tempOutfitFor(event);
      if (temp) set({ tempOutfit: { outfit: temp, until: now + TEMP_OUTFIT_MS } });
      afterArb(r.state, r.decision, now);
      return r.decision;
    },

    /** A line for the screen's context (the old MascotDialogue behaviour): when the context or its key changes. */
    sayContext(context: ContentContext | null, opts: SpeakOpts = {}, priority: Priority = 3) {
      if (!context || snap.prefs.hidden) return false;
      return speak(context, priority, opts, d.now());
    },

    tick() {
      const now = d.now();
      const r = arbitrate(snap.arb, { type: "tick", now });
      afterArb(r.state, null, now);
      if (snap.bubble && snap.bubble.until <= now) set({ bubble: null });
      if (snap.tempOutfit && snap.tempOutfit.until <= now) set({ tempOutfit: null });
      if (deferred) {
        if (deferred.until <= now) deferred = null;
        else speak(deferred.context, deferred.priority, deferred.opts, now);
      }
      const idle = now - lastInput >= IDLE_AFTER_MS;
      if (idle !== snap.idle) set({ idle });
      if (chatterAt !== null && now >= chatterAt) {
        const ok = now - lastSpoke >= CHATTER.minGapMs && now >= holdUntil && canChatter({
          speechOn: snap.prefs.speech, shown: !snap.prefs.hidden, tabHidden: snap.hidden, typing: snap.typing,
          hasBubble: Boolean(snap.bubble), blocked: d.blocked?.() ?? false, idle, ignored });
        if (ok) {
          const outfit = resolveOutfit({ pref: snap.prefs.outfit ?? "auto", temp: snap.tempOutfit, idle, hint: null, path: snap.arb.route, now });
          const text = pickChatter(moodForOutfit(outfit), recentChatter, d.rng);
          recentChatter.push(text);
          if (recentChatter.length > CHATTER.recentWindow) recentChatter.shift();
          ignored += 1;
          lastSpoke = now;
          bubbleSeq += 1;
          set({ bubble: { id: bubbleSeq, entryId: `chatter:${moodForOutfit(outfit)}`, text, lang: "en", priority: 5, until: now + displayMs(text, 5) } });
        }
        chatterAt = nextChatterAt(d.rng, now);
      }
      if (ambientAt !== null && now >= ambientAt) {
        const kind = nextAmbient(d.rng, now).kind;
        if (!snap.typing && !idle) api.emit({ type: "ambient.idle", kind });
        scheduleAmbient(now);
      }
    },

    /** When `tick` is next needed, or null. */
    nextWake(): number | null {
      const t = [nextDeadline(snap.arb), snap.bubble?.until, snap.tempOutfit?.until, deferred?.until, holdUntil > d.now() ? holdUntil : undefined,
        ambientAt ?? undefined, chatterAt ?? undefined, snap.idle ? undefined : lastInput + IDLE_AFTER_MS]
        .filter((x): x is number => typeof x === "number" && Number.isFinite(x));
      return t.length ? Math.min(...t) : null;
    },

    route(path: string, journeyId: string | null) {
      const now = d.now();
      if (path === snap.arb.route && journeyId === snap.arb.journeyId) return;
      ignored = 0;
      const r = arbitrate(snap.arb, { type: "route", route: path, journeyId, now });
      deferred = null;
      set({ bubble: snap.bubble && snap.bubble.priority <= 1 ? snap.bubble : null });
      afterArb(r.state, null, now);
    },

    setHidden(hidden: boolean) {
      const now = d.now();
      const r = arbitrate({ ...snap.arb }, { type: "visibility", hidden, now });
      set({ hidden });
      afterArb(r.state, null, now);
      if (!hidden && deferred) speak(deferred.context, deferred.priority, deferred.opts, now);
      scheduleAmbient(now);
    },

    setTyping(typing: boolean) {
      if (typing === snap.typing) return;
      const now = d.now();
      const r = arbitrate(snap.arb, { type: "typing", typing, now });
      set({ typing });
      afterArb(r.state, null, now);
      if (!typing && deferred) speak(deferred.context, deferred.priority, deferred.opts, now);
    },

    noteInput() {
      lastInput = d.now();
      if (snap.idle) set({ idle: false });
    },

    setPrefs(p: Partial<RahiiPrefs>) {
      const prefs = { ...snap.prefs, ...p };
      try { d.storage?.setItem(PREFS_KEY, JSON.stringify(prefs)); } catch { /* private mode */ }
      if (prefs.hidden) {
        const r = arbitrate(snap.arb, { type: "reset" });
        set({ prefs, arb: r.state, bubble: null, announcement: null });
      } else {
        set({ prefs, bubble: prefs.speech ? snap.bubble : null });
      }
      scheduleAmbient(d.now());
    },

    /** One primary (full-size) slot registers while mounted; ambient life only runs while one is on screen. */
    mountPrimary() {
      primarySlots += 1;
      scheduleAmbient(d.now());
      if (chatterAt === null) chatterAt = nextChatterAt(d.rng, d.now());
      return () => {
        primarySlots = Math.max(0, primarySlots - 1);
        if (primarySlots === 0) { ambientAt = null; chatterAt = null; }
      };
    },

    reset() {
      const r = arbitrate(snap.arb, { type: "reset" });
      deferred = null;
      set({ arb: r.state, bubble: null, announcement: null });
    },
  };
  return api;
}

export type RahiiStore = ReturnType<typeof createRahiiStore>;
