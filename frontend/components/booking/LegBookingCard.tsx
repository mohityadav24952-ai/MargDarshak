"use client";
/** One journey leg: facts with provenance, booking state and the actions the server allows. */
import { useEffect, useState } from "react";
import { Button, Input, Label, Text, TextField } from "react-aria-components";
import { AirplaneTilt, ArrowSquareOut, Bed, Bus, Car, Copy, Train } from "@phosphor-icons/react";
import type { JourneyLegOut, ProvenanceTagOut } from "@/lib/api/types";
import { ProvenanceBadge, ProvenanceRow } from "@/components/provenance/ProvenanceBadge";
import { StatusPill } from "./StatusPill";
import { dayDate, MODE_LABEL, placeName, rupees, time } from "@/lib/format";
import { SOURCE } from "@/lib/status";

type Facets = Record<"schedule" | "price" | "availability" | "booking", ProvenanceTagOut>;
const UNAV: ProvenanceTagOut = { label: "UNAVAILABLE" };
const MODE_ICON = { FLIGHT: AirplaneTilt, TRAIN: Train, BUS: Bus, CAB: Car } as const;

export function facetsOf(p: Record<string, unknown>): Facets {
  const g = (k: string) => (p[k] as ProvenanceTagOut | undefined) ?? UNAV;
  return { schedule: g("schedule"), price: g("price"), availability: g("availability"), booking: g("booking") };
}

/** Mirrors the server check (orchestrator.clean_reference): letters, digits, simple separators, one digit. */
export function referenceProblem(ref: string): string | null {
  const r = ref.trim();
  if (!r) return null;
  if (!/^[A-Za-z0-9][A-Za-z0-9 /_-]{2,63}$/.test(r) || !/\d/.test(r))
    return "Copy the PNR or booking ID from the supplier's confirmation: letters and digits, for example 4512367890.";
  return null;
}

export function LegBookingCard({
  leg,
  busy,
  travellersComplete = true,
  onBook,
  onCancel,
  onHandoffOpened,
  onHandoffConfirm,
  demoControls,
}: {
  leg: JourneyLegOut;
  busy: boolean;
  travellersComplete?: boolean;
  onBook: () => void;
  onCancel: () => void;
  onHandoffOpened: () => void;
  onHandoffConfirm: (outcome: "booked" | "not_booked" | "cancelled", reference?: string) => void;
  demoControls?: React.ReactNode;
}) {
  const [ref, setRef] = useState("");
  const b = leg.active_booking;
  const stay = leg.kind === "stay";
  const title = stay
    ? `${(leg.property as { name?: string } | null)?.name ?? leg.service_name ?? "Stay"}`
    : `${placeName(leg.from_city ?? "")} to ${placeName(leg.to_city ?? "")}`;
  const Icon = stay ? Bed : MODE_ICON[leg.mode as keyof typeof MODE_ICON] ?? Car;
  const can = (a: string) => leg.actions.includes(a);
  const cancelling = leg.status === "CANCELLING";
  const refProblem = referenceProblem(ref);
  const handoffBook = can("book") && leg.booking_mode === "HANDOFF" && leg.status !== "FAILED" && !!leg.handoff_url;
  const bookBlocked = busy || !travellersComplete;
  return (
    <article
      aria-labelledby={`leg-${leg.id}`}
      className="booking-card ticket"
      data-sim={leg.is_simulated || undefined}
      data-inactive={!leg.is_active || undefined}
    >
      <header className="booking-card-head">
        <span className="itin-node" aria-hidden><Icon size={16} weight="bold" /></span>
        <div className="min-w-0 flex-1">
          <p className="itin-mode">{stay ? "Stay" : MODE_LABEL[leg.mode] ?? leg.mode}<span className="sr-only">, leg {leg.seq}</span>{leg.service_name ? ` · ${leg.service_name}` : ""}</p>
          <h3 id={`leg-${leg.id}`} className="itin-card-title">{title}</h3>
        </div>
        <StatusPill status={leg.status} />
        {!leg.is_active && leg.replaced_by_leg_id && <span className="text-xs text-ink-muted">Replaced</span>}
      </header>
      <dl className="booking-facts">
        <div><dt>{stay ? "Check-in" : "Leaves"}</dt><dd><span className="mono">{time(leg.depart_at)}</span> {dayDate(leg.depart_at)}</dd></div>
        <div><dt>{stay ? "Check-out" : "Arrives"}</dt><dd><span className="mono">{time(leg.arrive_at)}</span> {dayDate(leg.arrive_at)}</dd></div>
        <div><dt>Fare</dt><dd className="mono">{leg.price_min_minor != null ? `${rupees(leg.price_min_minor)}${leg.price_max_minor && leg.price_max_minor !== leg.price_min_minor ? `–${rupees(leg.price_max_minor)}` : ""}` : "Not available"}</dd></div>
      </dl>
      <ProvenanceRow provenance={facetsOf(leg.provenance)} />
      {b && <span className="ticket-perf" aria-hidden />}
      {b && (
        <div className="booking-ref">
          <p className="booking-ref-line">
            {b.status === "CONFIRMED" && !b.is_demo_booking && <span className="live-dot" aria-hidden />}
            Booking reference <span className="mono">{b.supplier_ref ?? "pending"}</span>
            , {b.status.toLowerCase().replaceAll("_", " ")}
            {b.supplier_ref && <CopyRef value={b.supplier_ref} />}
            {b.amount_minor != null && ` · ${rupees(b.amount_minor)}`}
          </p>
          {b.confirmation_source && (
            <p className="flex items-center gap-2">
              {b.is_demo_booking ? <ProvenanceBadge tag={{ label: "SIMULATED", note: "Demo booking" }} /> : null}
              <span>{SOURCE[b.confirmation_source] ?? b.confirmation_source}</span>
            </p>
          )}
          {typeof b.price_basis?.price_fetched_at === "string" && (
            <p className="text-xs text-ink-muted">Booked at the price fetched {new Date(b.price_basis.price_fetched_at as string).toLocaleString("en-IN")}</p>
          )}
        </div>
      )}
      {(can("handoff_open") || can("handoff_confirm")) && leg.handoff_url && (
        <div className="booking-handoff">
          <p>{cancelling ? "Cancel this booking on the supplier site, then tell us the outcome." : "Book this leg on the supplier site, then enter the reference here."}</p>
          <a className="btn btn-secondary w-fit" href={leg.handoff_url} target="_blank" rel="noopener noreferrer" onClick={() => can("handoff_open") && onHandoffOpened()}>
            <ArrowSquareOut aria-hidden size={16} /> Open the supplier site<span className="sr-only"> (new tab)</span>
          </a>
          {!cancelling && leg.handoff && leg.handoff.details.length > 0 && (
            <dl className="booking-facts" aria-label="Details to enter on the provider's site">
              {leg.handoff.details.map((d) => (
                <div key={d.label}><dt>{d.label}</dt><dd className="mono">{d.value}</dd></div>
              ))}
            </dl>
          )}
          {!cancelling && leg.handoff && leg.handoff.links.length > 1 && (
            <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
              {leg.handoff.links.slice(1).map((l) => (
                <li key={l.url}><a className="underline" href={l.url} target="_blank" rel="noopener noreferrer" onClick={() => can("handoff_open") && onHandoffOpened()}>{l.title}<span className="sr-only"> (new tab)</span></a></li>
              ))}
            </ul>
          )}
          {!cancelling && leg.handoff?.note && <p className="text-xs text-ink-muted">{leg.handoff.note}</p>}
          {can("handoff_confirm") && (
            <div className="flex flex-wrap items-end gap-2">
              {!cancelling && (
                <TextField value={ref} onChange={setRef} maxLength={64} isInvalid={!!refProblem} className="grid gap-1">
                  <Label className="field-label">Booking reference (PNR or booking ID)</Label>
                  <Input className="field-input mono" placeholder="e.g. 4512367890" autoComplete="off" />
                  {refProblem && <Text slot="errorMessage" className="text-xs text-danger">{refProblem}</Text>}
                </TextField>
              )}
              {cancelling ? (
                <Button isDisabled={busy} className="btn btn-primary" onPress={() => onHandoffConfirm("cancelled")}>I cancelled it</Button>
              ) : (
                <>
                  <Button isDisabled={!ref.trim() || !!refProblem || busy} className="btn btn-primary" onPress={() => onHandoffConfirm("booked", ref.trim())}>
                    Mark as booked
                  </Button>
                  <Button isDisabled={busy} className="btn btn-secondary" onPress={() => onHandoffConfirm("not_booked")}>Couldn’t book</Button>
                </>
              )}
            </div>
          )}
        </div>
      )}
      <div className="booking-actions">
        {handoffBook && !bookBlocked && (
          // A real link, so the supplier site opens on the click itself (no wait for the server, no pop-up
          // blocker); the click is also recorded, which shows the reference form on this card.
          <a className="btn btn-primary" href={leg.handoff_url!} target="_blank" rel="noopener noreferrer" onClick={onBook}>
            <ArrowSquareOut aria-hidden size={16} /> Book on supplier site<span className="sr-only"> (new tab)</span>
          </a>
        )}
        {can("book") && !(handoffBook && !bookBlocked) && (
          <Button isDisabled={bookBlocked} onPress={onBook} className="btn btn-primary">
            {leg.status === "FAILED" ? "Retry booking" : leg.booking_mode === "SIMULATED" ? "Book (demo)" : "Book on supplier site"}
          </Button>
        )}
        {can("book") && !travellersComplete && (
          <p className="text-sm text-ink-muted">Save traveller details in step 1 to book this leg.</p>
        )}
        {can("cancel") && (
          <Button isDisabled={busy} onPress={onCancel} className="btn btn-danger">
            {leg.status === "CANCEL_FAILED" ? "Retry cancellation" : "Cancel…"}
          </Button>
        )}
        {demoControls}
      </div>
    </article>
  );
}

/** Copies the exact booking reference; says "Copied!" or explains a blocked clipboard (D-039). */
function CopyRef({ value }: { value: string }) {
  const [state, setState] = useState<"idle" | "ok" | "fail">("idle");
  useEffect(() => {
    if (state === "idle") return;
    const t = setTimeout(() => setState("idle"), 2200);
    return () => clearTimeout(t);
  }, [state]);
  async function copy() {
    try { await navigator.clipboard.writeText(value); setState("ok"); } catch { setState("fail"); }
  }
  return (
    <span className="copy-ref">
      <button type="button" className="copy-ref-btn" onClick={() => void copy()} aria-label={`Copy booking reference ${value}`}>
        <Copy aria-hidden size={14} />
      </button>
      <span className="copy-ref-toast" role="status" data-state={state}>
        {state === "ok" ? "Copied!" : state === "fail" ? "Copy blocked: select the reference and copy it" : ""}
      </span>
    </span>
  );
}
