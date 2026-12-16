"use client";
/** Work-in-progress notices (D-026). A screen that is waiting on real backend work (starting a search, a running
 * search, a booking Saga, a recovery) registers what it is waiting for with `useBusyNotice`; `BusyNotice` in the
 * app shell shows the most important one as a small fixed panel. The text says what is happening, never a made-up
 * percentage or time estimate; the detail line comes from the server's own progress. */
import { useEffect } from "react";
import { create } from "zustand";

export type BusyKind = "booking" | "recovery" | "return" | "starting" | "planning";

export interface BusyInfo {
  kind: BusyKind;
  title: string;
  body: string;
  /** Real progress from the server, e.g. "3 of 8 route segments checked". */
  detail?: string;
  /** The work belongs to a Demo journey or search: the panel carries the Demo tag. */
  demo?: boolean;
  /** When the work started (epoch ms), if the server says; otherwise the first time it was registered. */
  since?: number;
}

export interface BusyEntry extends BusyInfo {
  id: string;
  since: number;
  /** When this screen first registered the work (epoch ms). */
  addedAt: number;
}

const PRIORITY: Record<BusyKind, number> = { booking: 5, recovery: 4, return: 3, starting: 2, planning: 1 };

interface BusyState {
  entries: Record<string, BusyEntry>;
  /** Ids the user hid; cleared when that work ends, so the next piece of work shows again. */
  hidden: Record<string, true>;
  put: (id: string, info: BusyInfo) => void;
  drop: (id: string) => void;
  hide: (id: string) => void;
}

export const useBusyStore = create<BusyState>()((set) => ({
  entries: {},
  hidden: {},
  put: (id, info) =>
    set((s) => {
      const prev = s.entries[id];
      const addedAt = prev?.addedAt ?? Date.now();
      const since = info.since ?? prev?.since ?? addedAt;
      return { entries: { ...s.entries, [id]: { ...info, id, since, addedAt } } };
    }),
  drop: (id) =>
    set((s) => {
      if (!s.entries[id] && !s.hidden[id]) return s;
      const entries = { ...s.entries };
      const hidden = { ...s.hidden };
      delete entries[id];
      delete hidden[id];
      return { entries, hidden };
    }),
  hide: (id) => set((s) => ({ hidden: { ...s.hidden, [id]: true } })),
}));

/** The entry to show: highest priority, then the oldest. */
export function pickBusy(entries: Record<string, BusyEntry>, hidden: Record<string, true>): BusyEntry | null {
  let best: BusyEntry | null = null;
  for (const e of Object.values(entries)) {
    if (hidden[e.id]) continue;
    if (!best || PRIORITY[e.kind] > PRIORITY[best.kind] || (PRIORITY[e.kind] === PRIORITY[best.kind] && e.since < best.since)) best = e;
  }
  return best;
}

/** Registers `info` under `id` while it is non-null; removes it when it becomes null or the screen unmounts. */
export function useBusyNotice(id: string, info: BusyInfo | null): void {
  const put = useBusyStore((s) => s.put);
  const drop = useBusyStore((s) => s.drop);
  const active = info !== null;
  const { kind, title, body, detail, demo, since } = info ?? ({} as Partial<BusyInfo>);
  useEffect(() => {
    if (!active || !kind || !title || !body) return;
    put(id, { kind, title, body, detail, demo, since });
  }, [id, active, kind, title, body, detail, demo, since, put]);
  useEffect(() => {
    if (!active) drop(id);
  }, [id, active, drop]);
  useEffect(() => () => drop(id), [id, drop]);
}
