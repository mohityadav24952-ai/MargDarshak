"use client";
/** Application-wide visual mode (D-035): "cinematic" (photography-led, forest green and gold, motion) or "minimal"
 * (the original quiet navy interface). Stored in localStorage and applied as <html data-look> before first paint by
 * an inline script in the root layout, so there is no flash and switching never reloads the page. */
import { useSyncExternalStore } from "react";

import { DEFAULT_LOOK, LOOK_KEY, type Look } from "./look-boot";
export { DEFAULT_LOOK, LOOK_KEY, type Look };

const listeners = new Set<() => void>();
const read = (): Look => (typeof document !== "undefined" && document.documentElement.dataset.look === "minimal" ? "minimal" : "cinematic");

export function setLook(look: Look) {
  const root = document.documentElement;
  root.classList.add("look-changing");
  window.setTimeout(() => root.classList.remove("look-changing"), 450);
  root.dataset.look = look;
  try { localStorage.setItem(LOOK_KEY, look); } catch { /* private mode: still applies for this visit */ }
  listeners.forEach((l) => l());
}

export function useLook(): Look {
  return useSyncExternalStore(
    (l) => { listeners.add(l); return () => { listeners.delete(l); }; },
    read,
    () => DEFAULT_LOOK,
  );
}
