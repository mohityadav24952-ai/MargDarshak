"use client";
/** The outfit Rahii wears right now (D-038): the pure resolver fed by the store snapshot. */
import type { OutfitId } from "./character/wardrobe.ts";
import { resolveOutfit } from "./engine/outfit.ts";
import type { RahiiSnapshot } from "./store.ts";

export function outfitOf(snap: RahiiSnapshot, hint: OutfitId | null = null): OutfitId {
  return resolveOutfit({ pref: snap.prefs.outfit ?? "auto", temp: snap.tempOutfit, idle: snap.idle, hint, path: snap.arb.route, now: Date.now() });
}
