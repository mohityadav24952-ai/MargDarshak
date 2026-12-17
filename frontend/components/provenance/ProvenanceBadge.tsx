"use client";
/** The only place provenance labels are rendered (CLAUDE.md rule 2). Icon + text, never colour alone. */
import { ArrowSquareOut, BookOpen, Clock, Minus, Pulse, Waves, Flask } from "@phosphor-icons/react";
import type { ProvenanceTagOut } from "@/lib/api/types";
import { badgeText, badgeTitle, cacheAge } from "@/lib/provenance";

const ICON = {
  LIVE: Pulse,
  CACHED: Clock,
  STATIC: BookOpen,
  ESTIMATED: Waves,
  SIMULATED: Flask,
  HANDOFF: ArrowSquareOut,
  UNAVAILABLE: Minus,
} as const;

export function ProvenanceBadge({
  tag,
  facet,
  size = "sm",
}: {
  tag: ProvenanceTagOut;
  facet?: string;
  size?: "sm" | "md";
}) {
  const Icon = ICON[tag.label];
  const sim = tag.label === "SIMULATED";
  const amber = tag.label === "CACHED" && cacheAge(tag.fetched_at) !== "fresh";
  const text = badgeText(tag);
  return (
    <span
      title={badgeTitle(tag)}
      data-provenance={tag.label}
      className={[
        "prov-badge inline-flex items-center gap-1 rounded-[var(--radius-sm)] border px-1.5 font-medium",
        size === "md" ? "py-0.5 text-sm" : "text-xs leading-5",
        sim ? "sim-hatch border-sim bg-sim-tint text-sim" : amber ? "border-warning text-warning" : "border-line text-ink-muted",
      ].join(" ")}
    >
      {tag.label === "LIVE" && <span aria-hidden className="prov-dot" />}
      <Icon aria-hidden size={size === "md" ? 14 : 12} weight="bold" />
      {facet && <span className="sr-only">{facet}: </span>}
      <span>{text}</span>
      {amber && <span className="sr-only"> (prices may have changed)</span>}
    </span>
  );
}

/** Schedule / price / availability / booking, de-duplicated when identical. */
export function ProvenanceRow({ provenance }: { provenance: Record<"schedule" | "price" | "availability" | "booking", ProvenanceTagOut> }) {
  const seen = new Set<string>();
  const items = (["schedule", "price", "availability", "booking"] as const).filter((f) => {
    const t = provenance[f];
    const k = `${t.label}|${t.note ?? ""}|${t.fetched_at ?? ""}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
  return (
    <span className="flex flex-wrap gap-1">
      {items.map((f) => (
        <ProvenanceBadge key={f} tag={provenance[f]} facet={f} />
      ))}
    </span>
  );
}
