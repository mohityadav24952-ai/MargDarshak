"use client";
/** The app's single Rahii store and its lifecycle (D-024). `RahiiRuntime` is mounted once in the app shell: it
 * forwards tab visibility, typing focus, real input and route changes to the store and keeps exactly one timer,
 * aimed at the store's next deadline. Screens send events with `emitRahii` only after real state changes. */
import { useEffect, useSyncExternalStore } from "react";
import { usePathname } from "next/navigation";
import rahiiLines from "@content/mascot_dialogues/rahii.json";
import eventLines from "@content/mascot_dialogues/rahii_events.json";
import type { ContentEntry } from "@/lib/content/selector";
import { seeded } from "./engine/rng.ts";
import type { RahiiEvent } from "./engine/events.ts";
import { createRahiiStore, DEFAULT_PREFS, type RahiiSnapshot, type RahiiStore } from "./store.ts";
import { initialArbiter } from "./engine/arbiter.ts";

const ENTRIES = [...(rahiiLines as ContentEntry[]), ...(eventLines as ContentEntry[])];

let store: RahiiStore | null = null;

function sessionSeed(): number {
  try {
    const v = sessionStorage.getItem("md.content.seed");
    if (v) return Number(v);
    const s = Math.floor(Math.random() * 10_000);
    sessionStorage.setItem("md.content.seed", String(s));
    return s;
  } catch { return Math.floor(Math.random() * 10_000); }
}

export function rahiiStore(): RahiiStore {
  if (!store) {
    const browser = typeof window !== "undefined";
    const seed = browser ? sessionSeed() : 0;
    store = createRahiiStore({ now: Date.now, rng: seeded(seed), seed, entries: ENTRIES, storage: browser ? window.localStorage : null,
      blocked: () => Boolean(document.querySelector('[role="dialog"], [role="alertdialog"], [aria-busy="true"], [data-rahii-quiet], form:focus-within')) });
  }
  return store;
}

export function emitRahii(e: RahiiEvent) {
  if (typeof window === "undefined") return;
  rahiiStore().emit(e);
}

/** Snapshot used for the server render and the first client render, so hydration always matches. */
export const SERVER_SNAPSHOT: RahiiSnapshot = {
  arb: initialArbiter("/"), bubble: null, announcement: null, hidden: false, typing: false, idle: false,
  prefs: DEFAULT_PREFS, lastDecision: null, tempOutfit: null,
};

export function useRahiiSnapshot(): RahiiSnapshot {
  const s = rahiiStore();
  return useSyncExternalStore(s.subscribe, s.getSnapshot, () => SERVER_SNAPSHOT);
}

const TEXT_ENTRY = "input:not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]), textarea, select, [contenteditable=true]";

function journeyIdOf(path: string): string | null {
  return /^\/journeys\/([^/]+)/.exec(path)?.[1] ?? null;
}

export function RahiiRuntime() {
  const path = usePathname() ?? "/";

  useEffect(() => { rahiiStore().route(path, journeyIdOf(path)); }, [path]);

  useEffect(() => {
    const s = rahiiStore();
    const onVis = () => s.setHidden(document.hidden);
    const onInput = () => s.noteInput();
    const onFocusIn = (e: FocusEvent) => { if ((e.target as Element | null)?.matches?.(TEXT_ENTRY)) s.setTyping(true); };
    const onFocusOut = (e: FocusEvent) => {
      const next = e.relatedTarget as Element | null;
      if (!next?.matches?.(TEXT_ENTRY)) s.setTyping(false);
    };
    onVis();
    document.addEventListener("visibilitychange", onVis);
    window.addEventListener("pointerdown", onInput, { passive: true });
    window.addEventListener("keydown", onInput, { passive: true });
    document.addEventListener("focusin", onFocusIn);
    document.addEventListener("focusout", onFocusOut);

    // One timer, always aimed at the store's next deadline.
    let timer: ReturnType<typeof setTimeout> | null = null;
    let aimedAt: number | null = null;
    const aim = () => {
      const at = s.nextWake();
      if (at === aimedAt) return;
      if (timer) clearTimeout(timer);
      aimedAt = at;
      timer = at === null ? null : setTimeout(() => { aimedAt = null; timer = null; s.tick(); aim(); }, Math.max(50, at - Date.now()));
    };
    const unsub = s.subscribe(aim);
    aim();
    return () => {
      unsub();
      if (timer) clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("pointerdown", onInput);
      window.removeEventListener("keydown", onInput);
      document.removeEventListener("focusin", onFocusIn);
      document.removeEventListener("focusout", onFocusOut);
    };
  }, []);

  return null;
}
