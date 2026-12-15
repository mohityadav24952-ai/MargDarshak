"use client";
/** One deterministic recovery option (cinematic stage 9, D-023): what changes, the cost and fee figures the
 * backend computed, the arrival change, feasibility, provenance and whether approval is needed. "Recommended"
 * appears only when the backend marked the option. Nothing promises a refund or a successful rebooking. */
import { Button } from "react-aria-components";
import { ArrowsClockwise, CalendarX, XCircle } from "@phosphor-icons/react";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { RiskChip } from "@/components/results/RiskChip";
import type { ProvenanceTagOut } from "@/lib/api/types";
import { dayDate, duration, rupees, time } from "@/lib/format";

type Opt = Record<string, unknown> & {
  id: string; kind: string; title: string; changes: Record<string, unknown>[]; requires_approval: boolean;
  feasibility: { risk_level: string | null; margin_min: number | null }; recommended?: boolean;
};

const KIND_ICON = { REBOOK_LEG: ArrowsClockwise, SHIFT_DAY: CalendarX, CANCEL_ALL: XCircle } as const;
const BOOKING_TEXT: Record<string, string> = {
  handoff: "You book the new leg on the supplier's site.",
  simulated: "Demo: the new leg is booked with the simulator; no real ticket.",
  cancel: "Cancels the bookings listed above.",
};

function arrival(min: unknown): string | null {
  if (typeof min !== "number") return null;
  if (min === 0) return "Same arrival time";
  return `Arrives ${duration(Math.abs(min))} ${min > 0 ? "later" : "earlier"}`;
}

export function RecoveryOptionCard({ o, onChoose, disabled }: { o: Opt; onChoose: () => void; disabled: boolean }) {
  const fees = o.fees_minor as number | null | undefined;
  const delta = o.cost_delta_minor as number | null | undefined;
  const Icon = KIND_ICON[o.kind as keyof typeof KIND_ICON] ?? ArrowsClockwise;
  const arr = arrival(o.arrival_change_min);
  return (
    <article aria-labelledby={`ro-${o.id}`} className="route-card recovery-card" data-recommended={o.recommended || undefined} data-sim={o.contains_simulated ? true : undefined}>
      <header className="route-card-head">
        <span className="itin-node" aria-hidden><Icon size={16} weight="bold" /></span>
        <div className="min-w-0 flex-1">
          {o.recommended && <p className="route-card-label"><span aria-hidden className="route-card-marker" />Recommended</p>}
          <h3 id={`ro-${o.id}`} className="itin-card-title">{o.title}</h3>
        </div>
      </header>

      <ul className="recovery-changes" aria-label="What changes">
        {o.changes.map((c, i) => {
          const snap = (c.offer_snapshot ?? {}) as Record<string, unknown>;
          return (
            <li key={i}>
              <span className="font-medium">{c.action === "CANCEL_BOOKING" ? "Cancel" : "Book"} leg {String(c.leg_seq)}</span>
              <span className="text-ink-muted">
                {c.action === "REPLACE_LEG"
                  ? `${String(snap.service_name ?? snap.mode ?? "new service")}, ${dayDate(snap.depart_at as string)} ${time(snap.depart_at as string)}`
                  : "the existing booking"}
              </span>
            </li>
          );
        })}
      </ul>

      <dl className="booking-facts">
        {delta != null && <div><dt>Cost change</dt><dd className="mono">{delta >= 0 ? "+" : "−"}{rupees(Math.abs(delta))}</dd></div>}
        {fees !== undefined && <div><dt>Fees</dt><dd className={fees == null ? "" : "mono"}>{fees == null ? "Set by the supplier" : rupees(fees)}</dd></div>}
        {arr && <div><dt>Arrival</dt><dd>{arr}</dd></div>}
      </dl>

      <div className="route-card-facts">
        <ProvenanceBadge tag={{ label: o.provenance_summary as ProvenanceTagOut["label"] }} />
        {o.feasibility.risk_level && <RiskChip level={o.feasibility.risk_level} minutes={o.feasibility.margin_min ?? undefined} />}
      </div>
      {typeof o.booking === "string" && BOOKING_TEXT[o.booking] && <p className="text-sm text-ink-muted">{BOOKING_TEXT[o.booking]}</p>}
      {o.requires_approval && (
        <p className="text-sm text-warning">This cancels confirmed bookings. You will see the exact fees and approve before anything happens.</p>
      )}
      <Button isDisabled={disabled} onPress={onChoose} className={`btn ${o.recommended ? "btn-primary" : "btn-secondary"} route-card-cta`}>
        {o.requires_approval ? "Review this option" : "Choose this option"}
      </Button>
    </article>
  );
}
