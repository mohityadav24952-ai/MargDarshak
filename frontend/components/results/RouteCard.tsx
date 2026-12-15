import Link from "next/link";
import type { OptionOut } from "@/lib/api/types";
import { dayDate, duration, money, time } from "@/lib/format";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { LegChain } from "./LegChain";
import { JourneyStrip } from "./JourneyStrip";
import { RiskChip } from "./RiskChip";

/** Option labels come only from the backend ranking (option.label); the UI never promotes an option itself. */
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

const IST_DAY = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" });
/** Calendar days between two instants in IST (for the "+1" next-day mark), or 0 when either is unknown. */
function dayShift(a?: string | null, b?: string | null): number {
  if (!a || !b) return 0;
  const d = (iso: string) => Date.parse(`${IST_DAY.format(new Date(iso))}T00:00:00Z`);
  return Math.round((d(b) - d(a)) / 86_400_000);
}

export function RouteCard({ option, searchId, onMap = false }: { option: OptionOut; searchId: string; onMap?: boolean }) {
  const tight = option.connections.reduce<number | undefined>((m, c) => (m === undefined ? c.margin_min : Math.min(m, c.margin_min)), undefined);
  const label = option.label ? LABEL[option.label] ?? "Alternative" : "Alternative";
  const shift = dayShift(option.depart_at, option.arrive_at);
  const changes = option.transfers === 0 ? "Direct" : `${option.transfers} ${option.transfers === 1 ? "change" : "changes"}`;
  return (
    <article
      aria-labelledby={`opt-${option.id}`}
      className="route-card"
      data-recommended={option.label === "recommended" || undefined}
      data-onmap={onMap || undefined}
      data-sim={option.contains_simulated || undefined}
    >
      <header className="route-card-head">
        <h3 id={`opt-${option.id}`} className="route-card-label">
          {option.label === "recommended" && <span aria-hidden className="route-card-marker" />}
          {label}
          <span className="sr-only">, option {option.rank}</span>
        </h3>
        {onMap && <span className="route-card-onmap">Shown on map</span>}
      </header>

      <div className="route-card-times">
        <p className="route-card-time">
          <span className="sr-only">Leaves </span>
          <span className="mono">{time(option.depart_at)}</span>
          <span className="route-card-day">{dayDate(option.depart_at)}</span>
        </p>
        <p className="route-card-span" aria-hidden>
          <span className="route-card-dur">{duration(option.duration_min)}</span>
          <span className="route-card-rule" />
          <span className="route-card-changes">{changes}</span>
        </p>
        <p className="route-card-time">
          <span className="sr-only">Arrives </span>
          <span className="mono">{time(option.arrive_at)}{shift > 0 && <sup className="route-card-plus" aria-label={`, ${shift} day${shift > 1 ? "s" : ""} later`}>+{shift}</sup>}</span>
          <span className="route-card-day">{dayDate(option.arrive_at)}</span>
        </p>
        <p className="route-card-price">
          <span className="mono">{money(option.cost)}</span>
          <span className="route-card-day">total</span>
        </p>
      </div>
      <p className="sr-only">Total {duration(option.duration_min)}, {changes}.</p>

      <JourneyStrip legs={option.legs} />
      <LegChain legs={option.legs} />

      <div className="route-card-facts">
        <ProvenanceBadge tag={{ label: option.provenance_summary }} />
        {option.connections.length > 0 && <RiskChip level={option.risk_level} minutes={tight} />}
      </div>
      {option.reasons.length > 0 && (
        <ul className="route-card-reasons">
          {option.reasons.slice(0, 3).map((r, i) => <li key={i}>{reasonText(r)}</li>)}
        </ul>
      )}
      <Link href={`/plan/${searchId}/option/${option.id}`} className="btn btn-secondary route-card-cta">
        View route details<span className="sr-only">: {label}, option {option.rank}</span>
      </Link>
    </article>
  );
}
