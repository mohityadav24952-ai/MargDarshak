/** Ambient life, drawn from a seeded generator so it is reproducible (tests, preview lab). The host turns each
 * moment into an `ambient.idle` event; the arbiter then drops it whenever anything else is happening. */
import { RAHII_CONFIG } from "./config.ts";
import type { Rng } from "./rng.ts";

export type AmbientKind = "glance" | "hop" | "tilt";

export function nextAmbient(rng: Rng, now: number): { at: number; kind: AmbientKind } {
  const span = RAHII_CONFIG.ambientMaxMs - RAHII_CONFIG.ambientMinMs;
  const at = now + RAHII_CONFIG.ambientMinMs + Math.floor(rng() * span);
  const r = rng();
  return { at, kind: r < 0.55 ? "glance" : r < 0.8 ? "tilt" : "hop" };
}
