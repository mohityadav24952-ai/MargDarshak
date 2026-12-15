/** When Rahii may speak, for how long, and which line, using the existing dialogue selector (D-017) unchanged.
 * Pure: the host supplies the live facts. Speech is its own channel: a reaction can play silently when speech is
 * not allowed. Only priorities 0–1 are announced to screen readers; the page's own text carries the facts. */
import { selectEntry, type ContentContext, type ContentEntry, type LanguagePref } from "../../../lib/content/selector.ts";
import type { Priority } from "./types.ts";

export const SPEECH_RULES = {
  /** Minimum gap between ambient or low-priority (4–5) lines. */
  cooldownMs: 3 * 60_000,
  /** No input for this long = nobody is there, so priority 4–5 lines stop. */
  idleCutoffMs: 2 * 60_000,
  minShowMs: 3_600,
  maxShowMs: 9_000,
  /** Outcome lines (0–1) stay a little longer. */
  outcomeExtraMs: 1_500,
  outcomeMaxMs: 10_500,
} as const;

export type SpeechFacts = {
  now: number;
  lastSpoke: number;
  /** While now < holdUntil an outcome line is on screen and may only be replaced by priority 0. */
  holdUntil: number;
  hasBubble: boolean;
  typing: boolean;
  hidden: boolean;
  idleMs: number;
  /** User setting: speech bubbles off. */
  muted: boolean;
};

export type SpeechVerdict = "speak" | "defer" | "skip";

export function canSpeak(p: Priority, s: SpeechFacts): SpeechVerdict {
  if (s.muted || s.hidden) return p <= 1 ? "defer" : "skip";
  if (p === 0) return "speak";
  if (s.now < s.holdUntil) return p <= 1 ? "defer" : "skip";
  if (p === 1 || p === 2) return "speak";
  if (s.typing) return p === 3 ? "defer" : "skip";
  if (p === 3) return "speak";
  if (s.now - s.lastSpoke < SPEECH_RULES.cooldownMs || s.hasBubble || s.idleMs > SPEECH_RULES.idleCutoffMs) return "skip";
  return "speak";
}

/** Reading time: a floor plus a little per character, capped; outcome lines linger. */
export function displayMs(text: string, p: Priority): number {
  const base = Math.min(SPEECH_RULES.maxShowMs, Math.max(SPEECH_RULES.minShowMs, 3_200 + text.length * 55));
  return p <= 1 ? Math.min(SPEECH_RULES.outcomeMaxMs, base + SPEECH_RULES.outcomeExtraMs) : base;
}

/** Announce to screen readers only critical and outcome lines. */
export const announce = (p: Priority): boolean => p <= 1;

/** A line for a reaction's speech context from Rahii's entries, or null (stay silent). */
export function lineFor(
  entries: ContentEntry[],
  context: ContentContext | null,
  o: { recent?: string[]; seed?: number; language?: LanguagePref; themes?: string[]; partySize?: number | null } = {},
): ContentEntry | null {
  if (!context) return null;
  return selectEntry(entries.filter((e) => !e.mascot || e.mascot === "rahii"), { context, ...o });
}
