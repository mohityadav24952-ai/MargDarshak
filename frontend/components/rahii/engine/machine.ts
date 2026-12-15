/** What Rahii shows right now: the active reaction's look, else the mood's held look. Pure. */
import { MOOD_LOOK, REACTIONS } from "./config.ts";
import type { Active } from "./arbiter.ts";
import type { ExpressionId, Mood, MotionId, ReactionId } from "./types.ts";

export type Presentation = {
  mood: Mood;
  reaction: ReactionId | null;
  /** Changes every time a new reaction starts, so a host can replay one-shot motions. */
  reactionId: number | null;
  expression: ExpressionId;
  motions: MotionId[];
  target: string | null;
  /** Ambient loops (breathing, blinking) run unless resting or reduced motion; the host decides reduced motion. */
  breathing: boolean;
};

export function present(mood: Mood, active: Active | null): Presentation {
  if (active) {
    const r = REACTIONS[active.reaction];
    return { mood, reaction: active.reaction, reactionId: active.id, expression: r.expression, motions: r.motions,
      target: active.target ?? null, breathing: true };
  }
  const m = MOOD_LOOK[mood];
  return { mood, reaction: null, reactionId: null, expression: m.expression, motions: m.motions, target: null,
    breathing: mood !== "resting" };
}
