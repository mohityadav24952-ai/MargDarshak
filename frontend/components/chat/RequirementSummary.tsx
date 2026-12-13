import type { RequirementsState } from "@/lib/api/types";
import { placeName, rupees } from "@/lib/format";

/** What the planner has understood so far (deterministic state, not model text). */
export function RequirementSummary({ state }: { state: RequirementsState }) {
  const r = state.requirements;
  const items: [string, string | null][] = [
    ["From", r.origin_id ? placeName(r.origin_id) : null],
    ["To", r.destination_id ? placeName(r.destination_id) : null],
    ["Date", r.depart_date ?? null],
    ["Travellers", r.passengers ? String(r.passengers.adults + r.passengers.children) : null],
    ["Budget", r.budget_max_minor ? `up to ${rupees(r.budget_max_minor)}` : null],
  ];
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 rounded-[var(--radius-md)] bg-surface-2 p-2 text-sm">
      {items.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-ink-muted">{k}</dt>
          <dd>{v ?? <span className="text-ink-muted">not set</span>}</dd>
        </div>
      ))}
    </dl>
  );
}
