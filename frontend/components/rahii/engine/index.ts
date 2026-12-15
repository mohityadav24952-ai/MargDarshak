/** Public surface of the Rahii engine. Pure TypeScript: no React, no DOM, no clocks; callers pass `now`. */
export * from "./types.ts";
export * from "./events.ts";
export { RAHII_CONFIG, REACTIONS, MOOD_LOOK } from "./config.ts";
export { planEvent } from "./planner.ts";
export { arbitrate, initialArbiter, nextDeadline, type Active, type Queued, type ArbiterState, type ArbiterAction, type ArbiterResult } from "./arbiter.ts";
export { resolveMood, type AppFacts } from "./context.ts";
export { present, type Presentation } from "./machine.ts";
export { SPEECH_RULES, canSpeak, displayMs, announce, lineFor, type SpeechFacts, type SpeechVerdict } from "./speech.ts";
export { nextAmbient, type AmbientKind } from "./ambient.ts";
export { seeded, type Rng } from "./rng.ts";
