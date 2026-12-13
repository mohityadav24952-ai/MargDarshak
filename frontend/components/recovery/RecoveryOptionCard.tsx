"use client";
/** One deterministic recovery option: what changes, cost/fees, feasibility, provenance, approval need. */
import { Button } from "react-aria-components";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { RiskChip } from "@/components/results/RiskChip";
import type { ProvenanceTagOut } from "@/lib/api/types";
import { dayDate, rupees, time } from "@/lib/format";

type Opt = Record<string, unknown> & {
  id: string; kind: string; title: string; changes: Record<string, unknown>[]; requires_approval: boolean;
  feasibility: { risk_level: string | null; margin_min: number | null }; recommended?: boolean;
};

export function RecoveryOptionCard({ o, onChoose, disabled }: { o: Opt; onChoose: () => void; disabled: boolean }) {
  const fees = o.fees_minor as number | null | undefined;
  const delta = o.cost_delta_minor as number | null | undefined;
  return (
    <article aria-labelledby={`ro-${o.id}`} className={`grid gap-2 rounded-[var(--radius-md)] border bg-surface p-3 ${o.recommended ? "border-teal" : "border-line"}`}>
      <header className="flex flex-wrap items-center gap-2">
        <h3 id={`ro-${o.id}`} className="font-semibold">{o.title}</h3>
        {o.recommended && <span className="rounded-[var(--radius-sm)] border border-teal px-1.5 text-xs text-teal">Recommended</span>}
        {o.feasibility.risk_level && <RiskChip level={o.feasibility.risk_level as "SAFE" | "TIGHT" | "RISKY"} />}
        <ProvenanceBadge tag={{ label: o.provenance_summary as ProvenanceTagOut["label"] }} />
      </header>
      <table className="w-full text-sm">
        <caption className="sr-only">Changes</caption>
        <tbody>
          {o.changes.map((c, i) => {
            const snap = (c.offer_snapshot ?? {}) as Record<string, unknown>;
            return (
              <tr key={i} className="border-b border-line">
                <td className="py-1 pr-2">{c.action === "CANCEL_BOOKING" ? "Cancel" : "Book"} leg {String(c.leg_seq)}</td>
                <td className="py-1">
                  {c.action === "REPLACE_LEG"
                    ? `${String(snap.service_name ?? snap.mode ?? "")} · ${dayDate(snap.depart_at as string)} ${time(snap.depart_at as string)}`
                    : "existing booking"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mono text-sm">
        {delta != null && `Cost change ${delta >= 0 ? "+" : "−"}${rupees(Math.abs(delta))}`}
        {fees !== undefined && ` · Fees ${fees == null ? "depend on the supplier" : rupees(fees)}`}
        {o.feasibility.margin_min != null && ` · ${o.feasibility.margin_min} min spare`}
      </p>
      {o.requires_approval && <p className="text-sm text-warning">Cancels confirmed bookings: you will review fees and approve first.</p>}
      <div>
        <Button isDisabled={disabled} onPress={onChoose} className="rounded-[var(--radius-sm)] bg-teal px-3 py-1.5 text-surface disabled:opacity-50">
          Choose this
        </Button>
      </div>
    </article>
  );
}
