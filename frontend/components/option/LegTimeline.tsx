import { AirplaneTilt, ArrowSquareOut, Bus, Car, ListMagnifyingGlass, Train } from "@phosphor-icons/react/dist/ssr";
import type { LegOut, TransferOut } from "@/lib/api/types";
import { dayDate, duration, money, MODE_LABEL, placeName, time } from "@/lib/format";
import { ProvenanceRow } from "@/components/provenance/ProvenanceBadge";
import { RiskChip } from "@/components/results/RiskChip";
import { LegDetails } from "./LegDetails";

/** Itinerary (cinematic stage 5, D-023): a vertical rail of stops. Each leg is a card on the rail with its own
 * mode, service, times, classes, price and provenance; each change between legs is a gap on the rail with the
 * wait, the buffer the engine required and the risk it computed (TransferOut). Nothing here is computed by the UI
 * except IST formatting. */
const MODE_ICON = { FLIGHT: AirplaneTilt, TRAIN: Train, BUS: Bus, CAB: Car } as const;

export function TransferGap({ t }: { t: TransferOut }) {
  return (
    <li className="itin-gap" data-risk={t.risk}>
      <div className="itin-gap-body">
        <p className="itin-gap-title">
          Change at {placeName(t.hub)}: {duration(t.gap_min)} between legs{t.overnight_layover ? ", overnight" : ""}
        </p>
        <p className="itin-gap-meta">
          Needs {duration(t.required_buffer_min)}, including {t.transfer_min} min to transfer ({t.transfer_provenance === "ESTIMATED" ? "estimated" : "from reference data"})
        </p>
        <RiskChip level={t.risk} minutes={t.margin_min} />
      </div>
    </li>
  );
}

export function LegRow({ leg, onAlternatives, onHandoff, active }: {
  leg: LegOut;
  onAlternatives?: () => void;
  onHandoff?: () => void;
  active?: boolean;
}) {
  const Icon = MODE_ICON[leg.mode as keyof typeof MODE_ICON] ?? Car;
  const mode = MODE_LABEL[leg.mode] ?? leg.mode;
  return (
    <li className="itin-leg" data-mode={leg.mode} data-active={active || undefined} data-sim={leg.is_simulated || undefined}>
      <span className="itin-node" aria-hidden><Icon size={16} weight="bold" /></span>
      <article className={`itin-card ${leg.is_simulated ? "sim-hatch" : ""}`} aria-labelledby={`leg-${leg.seq}`}>
        <header className="itin-card-head">
          <h3 id={`leg-${leg.seq}`} className="itin-card-title">
            <span className="itin-mode">{mode}</span>
            <span className="sr-only">, leg {leg.seq}: </span>
            {placeName(leg.from_city)} to {placeName(leg.to_city)}
          </h3>
          <p className="itin-price mono">{money(leg.price)}</p>
        </header>
        {leg.summary && <p className="itin-service">{leg.summary}</p>}

        {leg.flexible_timing ? (
          <p className="itin-flex">
            Timing is flexible, about {duration(leg.duration_min)}
            {leg.depart_at ? `; planned ${time(leg.depart_at)} to ${time(leg.arrive_at)}` : ""}
          </p>
        ) : (
          <div className="itin-times">
            <p><span className="sr-only">Departs </span><span className="mono itin-time">{time(leg.depart_at)}</span><span className="itin-day">{dayDate(leg.depart_at)}</span></p>
            <p className="itin-dur" aria-label={`Takes ${duration(leg.duration_min)}`}>{duration(leg.duration_min)}</p>
            <p className="text-right"><span className="sr-only">Arrives </span><span className="mono itin-time">{time(leg.arrive_at)}</span><span className="itin-day">{dayDate(leg.arrive_at)}</span></p>
          </div>
        )}
        <p className="itin-stops">
          {placeName(leg.from_loc)} to {placeName(leg.to_loc)}{leg.distance_km ? `, ${Math.round(leg.distance_km)} km` : ""}
        </p>

        {leg.classes.length > 0 && (
          <ul className="itin-classes" aria-label="Classes and fares">
            {leg.classes.map((c) => (
              <li key={c.code}><span>{c.code}</span> <span className="mono">{money(c.price)}</span></li>
            ))}
          </ul>
        )}
        <ProvenanceRow provenance={leg.provenance} />
        <LegDetails leg={leg} />
        {(onAlternatives || (onHandoff && !leg.is_simulated)) && (
          <div className="itin-actions">
            {onAlternatives && (
              <button type="button" className="btn btn-quiet" onClick={onAlternatives} aria-expanded={active}>
                <ListMagnifyingGlass aria-hidden size={16} /> Other options for this leg
              </button>
            )}
            {onHandoff && !leg.is_simulated && (
              <button type="button" className="btn btn-quiet" onClick={onHandoff}>
                <ArrowSquareOut aria-hidden size={16} /> Get the supplier link
              </button>
            )}
          </div>
        )}
      </article>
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
  const last = legs[legs.length - 1];
  return (
    <ol className="itin" aria-label="Journey legs">
      {legs.map((l, i) => (
        <LegFragment key={l.seq} leg={l} transfer={i < connections.length ? connections[i] : undefined} {...h} />
      ))}
      {last && (
        <li className="itin-end">
          <span className="itin-node itin-node-end" aria-hidden />
          <p><span className="font-medium">Arrive {placeName(last.to_city)}</span>{last.arrive_at && <span className="itin-day"> {dayDate(last.arrive_at)}, {time(last.arrive_at)}</span>}</p>
        </li>
      )}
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
