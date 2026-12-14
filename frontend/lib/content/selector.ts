/** Content selection engine for travel quotes and mascot dialogues (D-017). Pure and dependency-free so it runs
 * under `node --test`. Content lives in resources/content (original MargDarshak lines, verbatim).
 *
 * Rules: enabled entries for the requested context only; entries whose scenery theme (mountains/coast) is not a
 * known theme of the destination are excluded (themes are never guessed); solo/group lines are excluded when they
 * contradict the known party size; recently shown entries are skipped (the least recent is reused only if every
 * candidate was shown); booking-outcome contexts never fall back to other contexts, so a dialogue can't claim an
 * outcome that hasn't happened. */

export type Language = "en" | "hinglish";
export type LanguagePref = "en" | "hinglish" | "mixed";
export type ContentContext =
  | "welcome" | "home" | "destination_selected" | "journey_planning" | "route_research" | "route_comparison"
  | "risky_connection" | "no_results" | "route_selected" | "booking_progress" | "booking_success" | "booking_failure"
  | "recovery" | "journey_confirmed" | "journey_completed";
export type MascotAnimation = "idle" | "wave" | "think" | "excited" | "celebrate" | "sleep" | "concerned" | "fly";

export type ContentEntry = {
  id: string;
  text: string;
  language: Language;
  category: string;
  mood: string;
  contexts: ContentContext[];
  themes: string[];
  attribution: "original_margdarshak";
  enabled: boolean;
  mascot?: "rahii" | "panda" | "explorer_cat";
  animation?: MascotAnimation;
  expression?: string;
  priority?: number;
};

export const SCENERY_THEMES = ["mountains", "coast"] as const;
export const SUPPORTED_ANIMATIONS: MascotAnimation[] = ["idle", "wave", "think", "excited", "celebrate", "sleep", "concerned", "fly"];

/** Contexts that state an outcome; they are only used when the real state says so and never as a fallback. */
export const OUTCOME_CONTEXTS: ContentContext[] = ["booking_success", "booking_failure", "journey_confirmed", "journey_completed"];

/** Where to look when a context has nothing left. Outcome contexts stay silent instead of borrowing lines. */
export const FALLBACK: Partial<Record<ContentContext, ContentContext[]>> = {
  welcome: ["home"],
  home: ["welcome"],
  destination_selected: ["journey_planning", "home"],
  journey_planning: ["home", "welcome"],
  route_research: ["route_comparison", "journey_planning"],
  route_comparison: ["route_research", "journey_planning"],
  route_selected: ["route_comparison"],
  risky_connection: ["route_comparison"],
  no_results: ["recovery"],
  booking_progress: [],
  recovery: [],
};

export type SelectOptions = {
  context: ContentContext;
  language?: LanguagePref;
  themes?: string[]; // known destination/trip themes, e.g. ["mountains"], ["solo"]
  partySize?: number | null;
  recent?: string[]; // most recent first
  seed?: number; // varies per session so sessions differ
  avoidLast?: number;
};

function eligible(e: ContentEntry, o: SelectOptions, ctx: ContentContext): boolean {
  if (!e.enabled || !e.contexts.includes(ctx)) return false;
  const known = new Set(o.themes ?? []);
  for (const t of SCENERY_THEMES) if (e.themes.includes(t) && !known.has(t)) return false;
  if (o.partySize != null) {
    if (o.partySize > 1 && e.themes.includes("solo")) return false;
    if (o.partySize === 1 && e.themes.includes("group")) return false;
  }
  if (o.language === "en" && e.language !== "en") return false;
  return true;
}

function score(e: ContentEntry, o: SelectOptions): number {
  const known = new Set(o.themes ?? []);
  let s = (e.priority ?? 1) * 10 + e.themes.filter((t) => known.has(t)).length * 6;
  if (o.language === "hinglish" && e.language === "hinglish") s += 4;
  return s;
}

/** Pick one entry or null (null = say nothing). Deterministic for the same inputs. */
export function selectEntry(entries: ContentEntry[], o: SelectOptions): ContentEntry | null {
  const chain: ContentContext[] = [o.context, ...(OUTCOME_CONTEXTS.includes(o.context) ? [] : FALLBACK[o.context] ?? [])];
  const avoid = new Set((o.recent ?? []).slice(0, o.avoidLast ?? 12));
  for (const ctx of chain) {
    const pool = entries.filter((e) => eligible(e, o, ctx));
    if (!pool.length) continue;
    const fresh = pool.filter((e) => !avoid.has(e.id));
    if (!fresh.length) {
      // Everything was shown recently: reuse the one shown longest ago, never the immediately previous one.
      const recent = o.recent ?? [];
      const byAge = [...pool].sort((a, b) => recent.indexOf(b.id) - recent.indexOf(a.id));
      const pick = byAge.find((e) => e.id !== recent[0]) ?? null;
      if (pick) return pick;
      continue;
    }
    const top = Math.max(...fresh.map((e) => score(e, o)));
    const best = fresh.filter((e) => score(e, o) >= top - 6); // keep near-best for variety
    return best[Math.abs(o.seed ?? 0) % best.length]!;
  }
  return null;
}

/** Real app state → content context. Outcome contexts come only from stored statuses, never from intent. */
export type StateInputs = {
  hasDestination?: boolean;
  searchStatus?: string | null; // running | completed | failed
  resultCount?: number;
  riskyConnection?: boolean;
  optionSelected?: boolean;
  journeyStatus?: string | null;
  bookingFailed?: boolean;
  recoveryStatus?: string | null;
  firstVisit?: boolean;
};

export function contextFor(s: StateInputs): ContentContext {
  if (s.recoveryStatus && s.recoveryStatus !== "RESOLVED") return "recovery";
  if (s.journeyStatus) {
    if (s.journeyStatus === "COMPLETED") return "journey_completed";
    if (s.journeyStatus === "CONFIRMED") return "journey_confirmed";
    if (["PARTIALLY_FAILED", "FAILED", "RECOVERY_NEEDED", "DISRUPTED"].includes(s.journeyStatus) || s.bookingFailed)
      return "booking_failure";
    if (["BOOKING", "CANCELLING", "IN_RECOVERY"].includes(s.journeyStatus)) return "booking_progress";
    return "route_selected"; // PLANNED: a route was chosen, nothing booked yet
  }
  if (s.optionSelected) return s.riskyConnection ? "risky_connection" : "route_selected";
  if (s.searchStatus === "running") return "route_research";
  if (s.searchStatus === "completed") return (s.resultCount ?? 0) > 0 ? "route_comparison" : "no_results";
  if (s.searchStatus === "failed") return "no_results";
  if (s.hasDestination) return "destination_selected";
  return s.firstVisit ? "welcome" : "home";
}

/** Dialogue animation → companion rig state. "fly" has no dedicated flight cycle yet (needs the 3D model); it
 * uses the wings-up jump of "celebrating", documented in MASCOT_ASSETS.md. */
export const ANIMATION_TO_STATE: Record<MascotAnimation, { state: string; wave?: boolean }> = {
  idle: { state: "idle" },
  wave: { state: "idle", wave: true },
  think: { state: "thinking" },
  excited: { state: "found" },
  celebrate: { state: "celebrating" },
  sleep: { state: "resting" },
  concerned: { state: "concerned" },
  fly: { state: "celebrating" },
};
