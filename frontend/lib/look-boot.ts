/** Server-safe part of the visual mode (D-035): names and the pre-paint boot script. */
export type Look = "cinematic" | "minimal";
export const LOOK_KEY = "md.look";
export const DEFAULT_LOOK: Look = "cinematic";

/** Runs in <head> before paint. Keep it tiny and dependency-free. */
export const LOOK_BOOT = `try{var l=localStorage.getItem("${LOOK_KEY}");document.documentElement.dataset.look=(l==="minimal"||l==="cinematic")?l:"${DEFAULT_LOOK}"}catch(e){document.documentElement.dataset.look="${DEFAULT_LOOK}"}`;

