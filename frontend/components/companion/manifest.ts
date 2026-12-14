"use client";
import { useEffect, useState } from "react";
import type { CompanionId } from "@/lib/store";

/** One companion's 3D model (public/mascots/manifest.json, docs/MASCOT_ASSETS.md).
 * glb: path under /mascots/ or null (SVG). clips: app state → clip name. once: clip-name fragments that play once.
 * blink: morph-target name for blinking. yaw: radians to turn the model toward the camera. */
export type MascotModel = {
  glb: string | null; scale: number; clips: Partial<Record<string, string>>;
  once?: string[]; blink?: string; yaw?: number;
};
export type MascotManifest = Record<CompanionId, MascotModel>;

let cache: Promise<MascotManifest | null> | null = null;

/** Fetched once per page load and only when a 3D companion could be shown. */
export function useMascotManifest(enabled: boolean): MascotManifest | null {
  const [m, setM] = useState<MascotManifest | null>(null);
  useEffect(() => {
    if (!enabled) return;
    cache ??= fetch("/mascots/manifest.json").then((r) => (r.ok ? (r.json() as Promise<MascotManifest>) : null)).catch(() => null);
    let live = true;
    void cache.then((v) => { if (live) setM(v); });
    return () => { live = false; };
  }, [enabled]);
  return m;
}
