/** Every Rahii timing and rule constant in one place (milliseconds unless the name says otherwise). */
import type { ExpressionId, Mood, MotionId, Priority, ReactionId } from "./types.ts";

export const RAHII_CONFIG = {
  /** Queue length; lowest-priority, newest item is dropped first. */
  queueMax: 2,
  /** How long a queued item may wait before it is dropped instead of played late, by priority (0 = never queued). */
  ttlMs: { 0: 30_000, 1: 20_000, 2: 0, 3: 8_000, 4: 0, 5: 0 } as Record<Priority, number>,
  /** A reaction cannot be replaced by the same or a lower priority before it has shown this long. */
  minShowMs: { 0: 2_000, 1: 2_000, 2: 1_200, 3: 1_200, 4: 1_200, 5: 600 } as Record<Priority, number>,
  /** While the tab is hidden, events at this priority or lower importance (higher number) are dropped; more
   * important ones (critical, outcome) wait in the queue until the tab is visible again. */
  hiddenDropFrom: 2 as Priority,
  /** While the user is typing, events at this priority or lower importance are dropped. */
  typingDropFrom: 4 as Priority,
  /** No input for this long → resting mood (never on critical screens). */
  restAfterMs: 4 * 60_000,
  /** Ambient life: next ambient moment is drawn uniformly from this range. */
  ambientMinMs: 9_000,
  ambientMaxMs: 18_000,
  /** Away from the tab at least this long counts as "returned". */
  returnedAfterMs: 30 * 60_000,
  /** A search running at least this long earns one patient line. */
  searchSlowMs: 12_000,
} as const;

/** What each reaction looks like and how long it lasts. */
export const REACTIONS: Record<ReactionId, { expression: ExpressionId; motions: MotionId[]; durationMs: number }> = {
  greeting: { expression: "happy", motions: ["greet"], durationMs: 1_800 },
  curious: { expression: "curious", motions: ["headTilt", "look"], durationMs: 1_400 },
  thinking: { expression: "thinking", motions: ["think"], durationMs: 1_600 },
  excited: { expression: "excited", motions: ["wingRaise", "flutter"], durationMs: 1_500 },
  pointing: { expression: "excited", motions: ["point", "look"], durationMs: 2_200 },
  happy: { expression: "happy", motions: ["happyBounce"], durationMs: 1_300 },
  confident: { expression: "confident", motions: ["nod"], durationMs: 1_000 },
  patient: { expression: "confident", motions: ["nod", "look"], durationMs: 1_600 },
  concerned: { expression: "concerned", motions: ["concernedSlump", "look"], durationMs: 2_400 },
  sad: { expression: "sad", motions: ["concernedSlump"], durationMs: 2_400 },
  celebrating: { expression: "excited", motions: ["celebrate", "land"], durationMs: 2_000 },
  farewell: { expression: "happy", motions: ["farewell"], durationMs: 2_000 },
  glance: { expression: "neutral", motions: ["look"], durationMs: 1_200 },
  hop: { expression: "happy", motions: ["hop", "land"], durationMs: 900 },
  tilt: { expression: "curious", motions: ["headTilt"], durationMs: 1_000 },
};

/** Expression and held pose for each mood when no reaction is active. */
export const MOOD_LOOK: Record<Mood, { expression: ExpressionId; motions: MotionId[] }> = {
  calm: { expression: "neutral", motions: [] },
  busy: { expression: "thinking", motions: ["think"] },
  attentive: { expression: "attentive", motions: ["look"] },
  concerned: { expression: "concerned", motions: ["concernedSlump"] },
  resting: { expression: "sleepy", motions: [] },
};
