import { Car } from "@phosphor-icons/react/dist/ssr";
import type { OptionOut } from "@/lib/api/types";
import { duration, money, placeName } from "@/lib/format";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";

/** Last-mile cab suggestions (§4.11): suggestion only, not bookable; estimated time and fare; map link. */
const WHERE = { start: "To your first departure", transfer: "Between connections", end: "To the city centre" } as const;

export function LastMileList({ items }: { items: OptionOut["last_mile"] }) {
  if (!items?.length) return null;
  return (
    <section aria-labelledby="lastmile-h" className="card grid gap-2 p-3">
      <h2 id="lastmile-h" className="flex items-center gap-2 font-semibold">
        <Car aria-hidden size={20} /> Getting between points
      </h2>
      <p className="text-sm text-ink-muted">Suggestions only: MargDarshak does not book cabs. Times and fares are estimates.</p>
      <ul className="grid gap-2">
        {items.map((s) => (
          <li key={`${s.where}-${s.after_leg_seq}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <span className="font-medium">{WHERE[s.where]}</span>
            <span>{placeName(s.from_loc)} → {placeName(s.to_loc)}</span>
            <span className="mono">{s.road_km} km · ~{duration(s.duration_min)} · {money(s.fare)}</span>
            <ProvenanceBadge tag={{ label: s.provenance }} />
            <a href={s.map_url} target="_blank" rel="noopener noreferrer">Directions<span className="sr-only"> (opens map in a new tab)</span></a>
          </li>
        ))}
      </ul>
    </section>
  );
}
