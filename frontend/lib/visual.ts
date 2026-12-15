"use client";
/** Visual quality tiers (D-023). STATIC: no animation, static SVG scenery. 2D: SVG scenery with Motion. 3D: the
 * WebGL scene (lazy) on capable devices. The automatic choice is made once per page session from device signals
 * and never flips mid-use; the user's choice in the footer (store.visualPref) overrides it, except that 3D is
 * never forced where WebGL is missing. A failed 3D load falls back to 2D for the rest of the session. */
import { useEffect, useState } from "react";
import { useAppStore, type VisualPref } from "./store";

export type VisualTier = "static" | "2d" | "3d";

type Signals = { reducedMotion: boolean; saveData: boolean; webgl: boolean; capable: boolean };

let signals: Signals | null = null;
let failed3d = false;

function readSignals(): Signals {
  if (signals) return signals;
  const nav = navigator as Navigator & { connection?: { saveData?: boolean }; deviceMemory?: number };
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const saveData = Boolean(nav.connection?.saveData);
  let webgl = false;
  try {
    const c = document.createElement("canvas");
    const gl = c.getContext("webgl2");
    webgl = Boolean(gl);
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
  } catch { webgl = false; }
  const wide = window.matchMedia("(min-width: 1024px)").matches;
  const finePointer = window.matchMedia("(pointer: fine)").matches;
  const memoryOk = nav.deviceMemory === undefined || nav.deviceMemory >= 4;
  const coresOk = (nav.hardwareConcurrency ?? 4) >= 4;
  signals = { reducedMotion, saveData, webgl, capable: wide && finePointer && memoryOk && coresOk };
  return signals;
}

export function resolveTier(pref: VisualPref, s: Signals): VisualTier {
  if (pref === "still") return "static";
  if (pref === "2d") return s.reducedMotion ? "static" : "2d";
  if (pref === "3d") return s.webgl && !failed3d ? "3d" : s.reducedMotion ? "static" : "2d";
  if (s.reducedMotion || s.saveData) return "static";
  return s.webgl && s.capable && !failed3d ? "3d" : "2d";
}

/** Called by a 3D scene that could not start; the session stays on 2D afterwards. */
export function mark3dFailed() {
  failed3d = true;
}

/** The tier for this session; "2d" during server render and the first client render (no device signals yet). */
export function useVisualTier(): VisualTier {
  const pref = useAppStore((s) => s.visualPref);
  const [tier, setTier] = useState<VisualTier>("2d");
  useEffect(() => setTier(resolveTier(pref, readSignals())), [pref]);
  return tier;
}
