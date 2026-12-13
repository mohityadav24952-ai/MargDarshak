"use client";
/** One journey leg: facts with provenance, booking state and the actions the server allows. */
import { useState } from "react";
import { Button, Input, Label, TextField } from "react-aria-components";
import type { JourneyLegOut, ProvenanceTagOut } from "@/lib/api/types";
import { ProvenanceBadge, ProvenanceRow } from "@/components/provenance/ProvenanceBadge";
import { StatusPill } from "./StatusPill";
import { dayDate, placeName, rupees, time } from "@/lib/format";
import { SOURCE } from "@/lib/status";

type Facets = Record<"schedule" | "price" | "availability" | "booking", ProvenanceTagOut>;
const UNAV: ProvenanceTagOut = { label: "UNAVAILABLE" };

export function facetsOf(p: Record<string, unknown>): Facets {
  const g = (k: string) => (p[k] as ProvenanceTagOut | undefined) ?? UNAV;
  return { schedule: g("schedule"), price: g("price"), availability: g("availability"), booking: g("booking") };
}

export function LegBookingCard({
  leg,
  busy,
  onBook,
  onCancel,
  onHandoffOpened,
  onHandoffConfirm,
  demoControls,
}: {
  leg: JourneyLegOut;
  busy: boolean;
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
    : `${placeName(leg.from_city ?? "")} → ${placeName(leg.to_city ?? "")}`;
  const can = (a: string) => leg.actions.includes(a);
  const cancelling = leg.status === "CANCELLING";
  return (
    <article
      aria-labelledby={`leg-${leg.id}`}
      className={`grid gap-2 rounded-[var(--radius-md)] border bg-surface p-3 ${leg.is_simulated ? "border-sim" : "border-line"} ${leg.is_active ? "" : "opacity-60"}`}
    >
      <header className="flex flex-wrap items-center gap-2">
        <span className="mono text-xs text-ink-muted">Leg {leg.seq}</span>
        <h3 id={`leg-${leg.id}`} className="font-semibold">{title}</h3>
        <span className="text-sm text-ink-muted">{stay ? "Hotel" : leg.mode.toLowerCase()} · {leg.service_name}</span>
        <StatusPill status={leg.status} />
        {!leg.is_active && leg.replaced_by_leg_id && <span className="text-xs text-ink-muted">(replaced)</span>}
      </header>
      <p className="mono text-sm">
        {stay ? "Check-in" : "Leaves"} {dayDate(leg.depart_at)} {time(leg.depart_at)} · {stay ? "check-out" : "arrives"} {dayDate(leg.arrive_at)} {time(leg.arrive_at)}
        {leg.price_min_minor != null && ` · ${rupees(leg.price_min_minor)}${leg.price_max_minor && leg.price_max_minor !== leg.price_min_minor ? `–${rupees(leg.price_max_minor)}` : ""}`}
      </p>
      <ProvenanceRow provenance={facetsOf(leg.provenance)} />
      {b && (
        <div className="rounded-[var(--radius-sm)] border border-line p-2 text-sm">
          <p>
            Booking <span className="mono">{b.supplier_ref ?? "pending"}</span> · {b.status.toLowerCase().replaceAll("_", " ")}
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
        <div className="grid gap-2 rounded-[var(--radius-sm)] border border-line p-2 text-sm">
          <p>{cancelling ? "Cancel this booking on the supplier site, then tell us the outcome." : "Book this leg on the supplier site, then enter the reference here."}</p>
          <a className="underline" href={leg.handoff_url} target="_blank" rel="noopener noreferrer" onClick={() => can("handoff_open") && onHandoffOpened()}>
            Open supplier site (new tab)
          </a>
          {can("handoff_confirm") && (
            <div className="flex flex-wrap items-end gap-2">
              {!cancelling && (
                <TextField value={ref} onChange={setRef} maxLength={64}>
                  <Label className="text-xs">Booking reference</Label>
                  <Input className="rounded-[var(--radius-sm)] border border-line px-2 py-1 mono" />
                </TextField>
              )}
              {cancelling ? (
                <Button className="rounded-[var(--radius-sm)] border border-ink px-2 py-1" onPress={() => onHandoffConfirm("cancelled")}>I cancelled it</Button>
              ) : (
                <>
                  <Button isDisabled={!ref.trim() || busy} className="rounded-[var(--radius-sm)] bg-teal px-2 py-1 text-surface disabled:opacity-50" onPress={() => onHandoffConfirm("booked", ref.trim())}>
                    I booked it
                  </Button>
                  <Button className="rounded-[var(--radius-sm)] border border-line px-2 py-1" onPress={() => onHandoffConfirm("not_booked")}>Couldn’t book</Button>
                </>
              )}
            </div>
          )}
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {can("book") && (
          <Button isDisabled={busy} onPress={onBook} className="rounded-[var(--radius-sm)] bg-teal px-3 py-1.5 text-surface disabled:opacity-50">
            {leg.status === "FAILED" ? "Retry booking" : leg.booking_mode === "SIMULATED" ? "Book (demo)" : "Book on supplier site"}
          </Button>
        )}
        {can("cancel") && (
          <Button isDisabled={busy} onPress={onCancel} className="rounded-[var(--radius-sm)] border border-danger px-3 py-1.5 text-danger disabled:opacity-50">
            {leg.status === "CANCEL_FAILED" ? "Retry cancellation" : "Cancel…"}
          </Button>
        )}
        {demoControls}
      </div>
    </article>
  );
}
