/** Which travel outfit Rahii wears (D-038). Pure rules, no React and no clock, so they are unit-tested directly.
 *
 * Priority, highest first:
 *   1. the outfit the user picked by hand (until they choose Automatic again)
 *   2. a short celebration after a REAL milestone (every leg confirmed, a finished trip, a resolved recovery)
 *   3. Sleepy, after a long stretch with no input
 *   4. the screen's own context (the journey's current mode, the destination's landscape), passed as a hint
 *   5. the page's default
 *   6. Explorer
 * Rainy Day is manual only: MargDarshak has no weather data, so Rahii never pretends it is raining. */
import type { OutfitId } from "../character/wardrobe.ts";
import type { RahiiEvent } from "./events.ts";

export type OutfitPref = OutfitId | "auto";
export type TempOutfit = { outfit: OutfitId; until: number };

/** How long a milestone outfit stays before Rahii returns to the context outfit. */
export const TEMP_OUTFIT_MS = 12_000;

/** A milestone outfit for an event that reports a real, finished outcome; null for everything else. */
export function tempOutfitFor(e: RahiiEvent): OutfitId | null {
  switch (e.type) {
    case "booking.all_confirmed":
    case "journey.completed":
    case "recovery.resolved":
      return "celebration";
    default:
      return null;
  }
}

/** The page's default outfit. */
export function outfitForPath(path: string): OutfitId {
  if (path.startsWith("/plan")) return "adventure";
  if (path.startsWith("/journeys/")) return "train";
  return "explorer";
}

/** A context hint from a destination's categories (Mountains, Beaches...) or a travel mode. */
export function outfitHint(input: { categories?: readonly string[]; mode?: string | null }): OutfitId | null {
  const m = input.mode?.toUpperCase();
  if (m === "FLIGHT") return "sky";
  if (m === "TRAIN") return "train";
  const c = (input.categories ?? []).map((x) => x.toLowerCase());
  if (c.some((x) => x.startsWith("mountain"))) return "mountain";
  if (c.some((x) => x.startsWith("beach"))) return "beach";
  return null;
}

export function resolveOutfit(s: { pref: OutfitPref; temp: TempOutfit | null; idle: boolean; hint: OutfitId | null; path: string; now: number }): OutfitId {
  if (s.pref !== "auto") return s.pref;
  if (s.temp && s.temp.until > s.now) return s.temp.outfit;
  if (s.idle) return "sleepy";
  return s.hint ?? outfitForPath(s.path);
}
