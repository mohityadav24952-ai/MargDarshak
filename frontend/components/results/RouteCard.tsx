import Link from "next/link";
import type { OptionOut } from "@/lib/api/types";
import { dayDate, duration, money, time } from "@/lib/format";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { LegChain } from "./LegChain";
import { JourneyStrip } from "./JourneyStrip";
import { RiskChip } from "./RiskChip";

const LABEL: Record<string, string> = {
  recommended: "Recommended",
  cheapest: "Cheapest",
  fastest: "Fastest",
  comfort: "Most comfortable",
};

const REASON: Record<string, (p: Record<string, unknown>) => string> = {
  CHEAPEST_OVERALL: () => "Lowest total price",
  FASTEST_OVERALL: () => "Shortest door-to-door time",
  MOST_COMFORTABLE: () => "Most comfortable seats and fewest changes",
  SAVES_X_MIN_VS_DIRECT: (p) => `Saves ${p.minutes} min against the best direct route`,
  SAFE_BUFFER_X_MIN: (p) => `${p.minutes} min spare at the tightest connection`,
  TIGHT_CONNECTION_X_MIN: (p) => `Only ${p.minutes} min spare at a connection`,
  CONTAINS_ESTIMATED_FARE: () => "Some fares are estimates (shown as ranges)",
  CONTAINS_UNPRICED_LEG: () => "One leg has no price from its source",
  CONTAINS_SIMULATED_LEG: () => "Includes demo inventory (not real)",
  TIMETABLE_SNAPSHOT: (p) => `Train times from the ${p.year ?? ""} timetable snapshot; check on IRCTC`,
  RUNNING_DAYS_NOT_VERIFIED: () => "Train running days not verified",
  OVER_BUDGET_BY_X: (p) => `Over budget by ₹${Math.round(Number(p.minor ?? 0) / 100)}`,
  LATE_BY_X: (p) => `Arrives ${p.minutes} min after your deadline`,
  OVERNIGHT_LAYOVER_HOTEL_SUGGESTED: () => "Overnight wait; a hotel is suggested",
};

export function reasonText(r: Record<string, unknown>): string {
  const code = String(r.code);
  const f = REASON[code];
  return f ? f((r.params as Record<string, unknown>) ?? {}) : code.toLowerCase().replace(/_/g, " ");
}

export function RouteCard({ option, searchId }: { option: OptionOut; searchId: string }) {
  const tight = option.connections.reduce<number | undefined>((m, c) => (m === undefined ? c.margin_min : Math.min(m, c.margin_min)), undefined);
  return (
    <article
      aria-labelledby={`opt-${option.id}`}
      className={`rounded-[var(--radius-md)] border bg-surface p-4 ${option.label === "recommended" ? "border-teal" : "border-line"}`}
    >
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id={`opt-${option.id}`} className="flex items-center gap-2 font-semibold">
          {option.label === "recommended" && <span aria-hidden className="inline-block h-3 w-1.5 rounded-full bg-saffron" />}
          {option.label ? LABEL[option.label] ?? "Alternative" : "Alternative"}
          <span className="sr-only">, option {option.rank}</span>
        </h3>
        <p className="mono text-lg font-semibold">{money(option.cost)}</p>
      </header>
      <div className="mt-3"><JourneyStrip legs={option.legs} /></div>
      <div className="mt-2"><LegChain legs={option.legs} /></div>
      <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-muted">
        <div><dt className="inline">Leaves </dt><dd className="mono inline">{dayDate(option.depart_at)} {time(option.depart_at)}</dd></div>
        <div><dt className="inline">Arrives </dt><dd className="mono inline">{dayDate(option.arrive_at)} {time(option.arrive_at)}</dd></div>
        <div><dt className="inline">Total </dt><dd className="mono inline">{duration(option.duration_min)}</dd></div>
        <div><dt className="inline">Changes </dt><dd className="mono inline">{option.transfers}</dd></div>
      </dl>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <ProvenanceBadge tag={{ label: option.provenance_summary }} />
        {option.connections.length > 0 && <RiskChip level={option.risk_level} minutes={tight} />}
      </div>
      {option.reasons.length > 0 && (
        <ul className="mt-2 list-disc pl-5 text-sm text-ink-muted">
          {option.reasons.slice(0, 3).map((r, i) => (
            <li key={i}>{reasonText(r)}</li>
          ))}
        </ul>
      )}
      <Link href={`/plan/${searchId}/option/${option.id}`} className="mt-3 inline-block underline">
        View route details
      </Link>
    </article>
  );
}
