/** Rahii engine types (step 1 of the Rahii plan). Pure data: no React, no DOM, no clocks.
 *
 * Four separate channels, never mixed:
 *   mood        long-lived, derived from real app facts (context.ts); no timer
 *   reaction    short-lived, chosen by the arbiter from typed product events (planner.ts, arbiter.ts)
 *   expression  what the face/body show; reaction's if one is active, else the mood's (machine.ts)
 *   speech      which content context a line may come from; existing selector picks the line (speech.ts)
 */
import type { ContentContext } from "../../../lib/content/selector.ts";

/** 0 = critical (highest) … 5 = ambient (lowest). Lower number always wins. */
export type Priority = 0 | 1 | 2 | 3 | 4 | 5;

/** What survives navigation: route items are dropped on any route change; journey items survive only while the
 * same journey is on screen; global items always survive. */
export type Scope = "route" | "journey" | "global";

export type Mood = "calm" | "busy" | "attentive" | "concerned" | "resting";

export type ReactionId =
  | "greeting" | "curious" | "thinking" | "excited" | "pointing" | "happy" | "confident" | "patient"
  | "concerned" | "sad" | "celebrating" | "farewell" | "glance" | "hop" | "tilt";

export type ExpressionId =
  | "neutral" | "curious" | "thinking" | "excited" | "happy" | "confident" | "concerned" | "sad"
  | "sleepy" | "focused" | "attentive";

export type MotionId =
  | "wave" | "point" | "wingRaise" | "think" | "hop" | "happyBounce" | "flutter" | "concernedSlump"
  | "celebrate" | "greet" | "farewell" | "nod" | "headTilt" | "look" | "land";

/** A planned reaction, before the arbiter decides whether it plays. */
export type Intent = {
  reaction: ReactionId;
  priority: Priority;
  scope: Scope;
  /** Journey the event belongs to (journey scope, and failure-cancels-celebration). */
  journeyId?: string;
  /** Same key within dedupeMs counts once (polling sees a status many times). */
  dedupeKey: string;
  dedupeMs: number;
  /** Per-kind rate limit; 0 = none. */
  cooldownKey: string;
  cooldownMs: number;
  /** Content context for a line, or null for a silent reaction. Outcome contexts only from outcome events. */
  speech: ContentContext | null;
  /** Optional hint of what Rahii looks or points at (a data-rahii-target value on the page). */
  target?: string;
  /** Reactions this one cancels for the same journey (active or queued), e.g. failure cancels celebration. */
  cancels?: ReactionId[];
  /** Name of the event that produced it (debugging and the preview lab). */
  source: string;
};

export type Decision =
  | { kind: "played"; id: number }
  | { kind: "preempted"; id: number; replaced: ReactionId }
  | { kind: "queued"; id: number }
  | { kind: "dropped"; reason: "duplicate" | "cooldown" | "hidden" | "typing" | "busy" | "queue_full" | "ignored" }
  | { kind: "none" };
