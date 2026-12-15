/** Mode-specific leg details (cinematic stage 8, D-023), from the leg's own attributes only
 * (domain TrainAttributes / FlightAttributes / BusAttributes). Bus and flight attributes carry their own
 * provenance (Attr: value + provenance); a value the source did not give is listed as not provided, never guessed.
 * Train attributes come from the timetable snapshot and share the leg's schedule provenance. */
import type { LegOut, ProvenanceTagOut } from "@/lib/api/types";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";

type Any = Record<string, unknown>;
type Attr = { value: unknown; provenance: string };
type Row = { label: string; value: string | null; tag?: ProvenanceTagOut };

const isAttr = (v: unknown): v is Attr => typeof v === "object" && v !== null && "provenance" in v && "value" in v;
const words = (s: string) => s.replace(/_/g, " ");
const yesNo = (b: unknown) => (b === true ? "Yes" : b === false ? "No" : null);

function attrRow(label: string, a: unknown, fmt: (v: unknown) => string | null = (v) => (v == null ? null : String(v))): Row {
  if (!isAttr(a)) return { label, value: null };
  const value = a.value == null ? null : fmt(a.value);
  return { label, value, tag: value == null ? undefined : { label: a.provenance as ProvenanceTagOut["label"] } };
}

function list(v: unknown): string | null {
  return Array.isArray(v) && v.length ? v.map((x) => words(String(x))).join(", ") : null;
}

function points(v: unknown): string | null {
  if (!Array.isArray(v) || !v.length) return null;
  return (v as Any[]).map((p) => `${String(p.name)}${p.time ? ` ${String(p.time)}` : ""}`).join("; ");
}

function rules(v: unknown): string | null {
  if (!Array.isArray(v) || !v.length) return null;
  return (v as Any[])
    .map((r) => `${Math.round(Number(r.fee_pct) * 100)}% fee from ${String(r.hours_before_departure)} h before`)
    .join("; ");
}

function rowsFor(leg: LegOut): { title: string; rows: Row[] } | null {
  const a = (leg.attributes ?? null) as Any | null;
  if (!a) return null;
  const sched = leg.provenance.schedule;
  if (leg.mode === "TRAIN") {
    return {
      title: "Train details",
      rows: [
        { label: "Train number", value: a.train_number ? String(a.train_number) : null, tag: sched },
        { label: "Type", value: a.train_type ? words(String(a.train_type)) : null, tag: sched },
        { label: "Classes in the timetable", value: list(a.classes_available), tag: sched },
        { label: "Running days", value: a.running_days_verified ? "Verified" : "Not verified; check on IRCTC", tag: sched },
        { label: "Timetable", value: a.timetable_year ? `${String(a.timetable_year)} snapshot` : null, tag: sched },
      ],
    };
  }
  if (leg.mode === "FLIGHT") {
    const stops = typeof a.stops === "number" ? (a.stops === 0 ? "Non-stop" : `${a.stops} ${a.stops === 1 ? "stop" : "stops"}`) : null;
    return {
      title: "Flight details",
      rows: [
        { label: "Airline", value: a.airline ? String(a.airline) : null, tag: sched },
        { label: "Flight numbers", value: list(a.flight_numbers), tag: sched },
        { label: "Stops", value: stops, tag: sched },
        attrRow("Cabin bag", a.cabin_bag_kg, (v) => `${String(v)} kg`),
        attrRow("Checked bag", a.checked_bag_kg, (v) => `${String(v)} kg`),
        attrRow("Fare family", a.fare_family, (v) => words(String(v))),
        attrRow("Refundable", a.refundable, yesNo),
      ],
    };
  }
  if (leg.mode === "BUS") {
    return {
      title: "Bus details",
      rows: [
        attrRow("Operator", a.operator_name),
        attrRow("Air-conditioned", a.ac, yesNo),
        attrRow("Seats", a.seat_types, list),
        attrRow("Layout", a.layout),
        attrRow("Coach", a.coach_make, (v) => words(String(v))),
        attrRow("Class", a.class_tier, (v) => words(String(v))),
        attrRow("Amenities", a.amenities, list),
        attrRow("Boarding points", a.boarding_points, points),
        attrRow("Dropping points", a.dropping_points, points),
        attrRow("Seats left", a.seats_available),
        attrRow("Cancellation", a.cancellation_rules, rules),
      ],
    };
  }
  return null;
}

export function LegDetails({ leg }: { leg: LegOut }) {
  const d = rowsFor(leg);
  if (!d) return null;
  const known = d.rows.filter((r) => r.value != null);
  const missing = d.rows.filter((r) => r.value == null).map((r) => r.label.toLowerCase());
  return (
    <details className="leg-details">
      <summary>{d.title}</summary>
      {known.length > 0 ? (
        <dl className="leg-details-list">
          {known.map((r) => (
            <div key={r.label}>
              <dt>{r.label}</dt>
              <dd>
                <span>{r.value}</span>
                {r.tag && <ProvenanceBadge tag={r.tag} />}
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="text-sm text-ink-muted">The source gave no further details for this leg.</p>
      )}
      {missing.length > 0 && <p className="leg-details-missing">Not provided by the source: {missing.join(", ")}.</p>}
    </details>
  );
}
