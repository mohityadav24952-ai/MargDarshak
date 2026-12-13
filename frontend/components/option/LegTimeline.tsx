import type { LegOut, TransferOut } from "@/lib/api/types";
import { dayDate, duration, money, MODE_LABEL, placeName, time } from "@/lib/format";
import { ProvenanceRow } from "@/components/provenance/ProvenanceBadge";
import { RiskChip } from "@/components/results/RiskChip";

export function TransferGap({ t }: { t: TransferOut }) {
  return (
    <li className="ml-4 border-l-2 border-dashed border-line py-2 pl-4 text-sm">
      <p className="flex flex-wrap items-center gap-2">
        <span>Change at {placeName(t.hub)}: {duration(t.gap_min)} between legs</span>
        <RiskChip level={t.risk} minutes={t.margin_min} />
      </p>
      <p className="text-ink-muted">
        Needs {duration(t.required_buffer_min)} (incl. {t.transfer_min} min transfer, {t.transfer_provenance === "ESTIMATED" ? "estimated" : "from reference data"})
        {t.overnight_layover ? " · overnight wait" : ""}
      </p>
    </li>
  );
}

export function LegRow({ leg, onAlternatives, onHandoff, active }: {
  leg: LegOut;
  onAlternatives?: () => void;
  onHandoff?: () => void;
  active?: boolean;
}) {
  return (
    <li className={`rounded-[var(--radius-md)] border p-3 ${leg.is_simulated ? "sim-hatch border-sim" : "border-line"} ${active ? "outline outline-2 outline-ink" : ""} bg-surface`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold">
          {leg.seq}. {MODE_LABEL[leg.mode] ?? leg.mode}: {placeName(leg.from_city)} → {placeName(leg.to_city)}
        </h3>
        <span className="mono">{money(leg.price)}</span>
      </div>
      <p className="text-sm">{leg.summary}</p>
      <p className="mono text-sm">
        {leg.flexible_timing ? (
          <>Timing flexible · about {duration(leg.duration_min)}{leg.depart_at ? ` · planned ${time(leg.depart_at)}–${time(leg.arrive_at)}` : ""}</>
        ) : (
          <>{dayDate(leg.depart_at)} {time(leg.depart_at)} → {dayDate(leg.arrive_at)} {time(leg.arrive_at)} · {duration(leg.duration_min)}</>
        )}
      </p>
      <p className="text-xs text-ink-muted">{leg.from_loc} → {leg.to_loc}{leg.distance_km ? ` · ${Math.round(leg.distance_km)} km` : ""}</p>
      {leg.classes.length > 0 && (
        <ul className="mt-1 flex flex-wrap gap-2 text-xs" aria-label="Classes">
          {leg.classes.map((c) => (
            <li key={c.code} className="rounded-[var(--radius-sm)] border border-line px-1.5">
              {c.code} <span className="mono">{money(c.price)}</span>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-2"><ProvenanceRow provenance={leg.provenance} /></div>
      <div className="mt-2 flex flex-wrap gap-3 text-sm">
        {onAlternatives && <button className="underline" onClick={onAlternatives}>Other options for this leg</button>}
        {onHandoff && !leg.is_simulated && <button className="underline" onClick={onHandoff}>Book on supplier site</button>}
      </div>
    </li>
  );
}

export function LegTimeline({ legs, connections, ...h }: {
  legs: LegOut[];
  connections: TransferOut[];
  onAlternatives: (seq: number) => void;
  onHandoff: (seq: number) => void;
  activeSeq: number | null;
}) {
  return (
    <ol className="grid gap-2" aria-label="Journey legs">
      {legs.map((l, i) => (
        <LegFragment key={l.seq} leg={l} transfer={i < connections.length ? connections[i] : undefined} {...h} />
      ))}
    </ol>
  );
}

function LegFragment({ leg, transfer, onAlternatives, onHandoff, activeSeq }: {
  leg: LegOut;
  transfer?: TransferOut;
  onAlternatives: (seq: number) => void;
  onHandoff: (seq: number) => void;
  activeSeq: number | null;
}) {
  return (
    <>
      <LegRow leg={leg} active={activeSeq === leg.seq} onAlternatives={() => onAlternatives(leg.seq)} onHandoff={() => onHandoff(leg.seq)} />
      {transfer && <TransferGap t={transfer} />}
    </>
  );
}
