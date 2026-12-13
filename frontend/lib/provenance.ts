/** Provenance labels → badge text (§5.5, DESIGN-proposal §7). Labels are rendered only by ProvenanceBadge. */
import type { ProvenanceTagOut } from "./api/types";

export type Label = ProvenanceTagOut["label"];

export function ageText(fetchedAt: string | null | undefined, now: Date = new Date()): string | null {
  if (!fetchedAt) return null;
  const mins = Math.max(0, Math.round((now.getTime() - new Date(fetchedAt).getTime()) / 60000));
  if (mins < 60) return `${mins} min ago`;
  const h = Math.round(mins / 60);
  if (h < 48) return `${h} h ago`;
  return `${Math.round(h / 24)} days ago`;
}

/** 'fresh' | 'amber' (>24 h) | 'stale' (>72 h): cached prices "may have changed". */
export function cacheAge(fetchedAt: string | null | undefined, now: Date = new Date()): "fresh" | "amber" | "stale" {
  if (!fetchedAt) return "fresh";
  const h = (now.getTime() - new Date(fetchedAt).getTime()) / 3_600_000;
  return h > 72 ? "stale" : h > 24 ? "amber" : "fresh";
}

export function badgeText(tag: ProvenanceTagOut, now: Date = new Date()): string {
  switch (tag.label) {
    case "LIVE":
      return "Live";
    case "CACHED": {
      const age = ageText(tag.fetched_at, now);
      return age ? `Cached · ${age}` : "Cached";
    }
    case "STATIC":
      return tag.note?.startsWith("Timetable snapshot") ? tag.note : "Reference data";
    case "ESTIMATED":
      return "Estimate";
    case "SIMULATED":
      return "Simulation";
    case "HANDOFF":
      return "Book on site";
    case "UNAVAILABLE":
      return "Not available";
  }
}

export function badgeTitle(tag: ProvenanceTagOut): string {
  const parts = [LABEL_MEANING[tag.label]];
  if (tag.source) parts.push(`Source: ${tag.source}`);
  if (tag.note) parts.push(tag.note);
  if (tag.label === "CACHED" && cacheAge(tag.fetched_at) !== "fresh") parts.push("Prices may have changed.");
  return parts.join(". ");
}

export const LABEL_MEANING: Record<Label, string> = {
  LIVE: "Fetched from the provider for this search",
  CACHED: "From a recent provider response, shown with its fetch time",
  STATIC: "Reference data such as a published timetable snapshot",
  ESTIMATED: "Calculated estimate shown as a range, not a quote",
  SIMULATED: "Demo inventory, not real; no ticket is issued",
  HANDOFF: "Booked on the supplier's own site",
  UNAVAILABLE: "Not provided by the source; never guessed",
};

export const FACETS = ["schedule", "price", "availability", "booking"] as const;
