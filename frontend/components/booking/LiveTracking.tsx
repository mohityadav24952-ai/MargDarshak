"use client";
/** Live tracking blocks for Trip progress (D-027).
 * - FlightTracker: the aircraft's position from OpenSky, LIVE with source and last report, or the honest reason
 *   there is none. Asked only inside the flight window; never interpolated.
 * - PhoneTracker: opt-in browser location for a train or bus leg. Labelled "Your phone's location", never the
 *   vehicle's. Distances are straight-line; arrival and connection checks are estimates from the leg's own
 *   scheduled pace (lib/tracking.ts). The position stays on this device. */
import Link from "next/link";
import { Crosshair, NavigationArrow, Warning } from "@phosphor-icons/react";
import { Button } from "react-aria-components";
import type { JourneyLegOut, JourneyOut } from "@/lib/api/types";
import { useFlightPosition } from "@/lib/api/hooks/journeys";
import { useLocationPoints } from "@/lib/api/hooks/locations";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { assess, kmText, type Assessment, type Connection } from "@/lib/tracking";
import { placeName, time } from "@/lib/format";
import type { PhoneLocation } from "./usePhoneLocation";

const FLIGHT_WINDOW_MS = 45 * 60_000;

function agoText(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 90 ? `${s} s ago` : `${Math.round(s / 60)} min ago`;
}

/** Same window the server enforces: 45 min before departure to 45 min after the scheduled arrival. */
export function inFlightWindow(leg: JourneyLegOut, now: number): boolean {
  const dep = Date.parse(leg.depart_at ?? ""), arr = Date.parse(leg.arrive_at ?? "");
  return Number.isFinite(dep) && Number.isFinite(arr) && now >= dep - FLIGHT_WINDOW_MS && now <= arr + FLIGHT_WINDOW_MS;
}

export function FlightTracker({ leg, now, inWindow, q }: {
  leg: JourneyLegOut; now: number; inWindow: boolean; q: ReturnType<typeof useFlightPosition>;
}) {
  const dep = Date.parse(leg.depart_at ?? "");
  const d = q.data;
  const title = `${leg.service_name ?? "Flight"}, ${placeName(leg.from_city ?? "")} to ${placeName(leg.to_city ?? "")}`;

  return (
    <section className="track-block" aria-labelledby={`fl-${leg.id}`}>
      <h3 id={`fl-${leg.id}`} className="track-h"><NavigationArrow aria-hidden size={16} /> Aircraft position</h3>
      <p className="track-sub">{title}</p>
      {!inWindow ? (
        <p className="track-note">The live position is checked from 45 minutes before departure, from {time(new Date(dep - FLIGHT_WINDOW_MS).toISOString())}.</p>
      ) : q.isLoading ? (
        <p className="track-note" aria-busy="true">Looking for the aircraft…</p>
      ) : q.isError || !d ? (
        <p className="track-note">The position service could not be reached. It is tried again automatically.</p>
      ) : d.status === "live" && d.position ? (
        <div className="grid gap-1" aria-live="polite">
          <p className="track-line">
            <ProvenanceBadge tag={{ label: "LIVE", source: "OpenSky", note: d.provenance.note as string | undefined }} />
            <span>{d.position.on_ground ? "On the ground" : "In the air"}{d.callsign ? `, callsign ${d.callsign}` : ""}</span>
          </p>
          <p className="track-facts">
            {d.position.altitude_m != null && !d.position.on_ground && <span>{Math.round(d.position.altitude_m).toLocaleString("en-IN")} m altitude</span>}
            {d.position.ground_speed_kmh != null && <span>{d.position.ground_speed_kmh} km/h</span>}
            {d.last_contact && <span>Last report {agoText(now - Date.parse(d.last_contact))}</span>}
          </p>
          <p className="track-attrib">Position data: The OpenSky Network. Shown on the map as the gold aircraft.</p>
        </div>
      ) : (
        <p className="track-line" aria-live="polite">
          <ProvenanceBadge tag={{ label: "UNAVAILABLE", source: "OpenSky", note: d.note }} />
          <span>{d.note}</span>
        </p>
      )}
    </section>
  );
}

function RiskCallout({ risk, children }: { risk: "tight" | "at_risk"; children: React.ReactNode }) {
  return (
    <div role="alert" className="callout track-risk" data-tone={risk === "at_risk" ? "bad" : "warn"}>
      <Warning aria-hidden size={20} />
      <div className="min-w-0 grid gap-1">{children}</div>
    </div>
  );
}

function AssessmentText({ a, destName, next, nextLeg, j }: {
  a: Assessment; destName: string; next: Connection | null; nextLeg: JourneyLegOut | null; j: JourneyOut;
}) {
  if (a.kind === "stale") return <p className="track-note">Your last location is {a.ageMin} min old, so no estimate is shown. Check that location is still on.</p>;
  if (a.kind === "low_accuracy") return <p className="track-note">Your phone&rsquo;s location is only accurate to about {kmText(a.accuracyM / 1000)}, too rough for an estimate.</p>;
  if (a.kind === "before_departure") {
    return (
      <>
        <p className="track-line">
          {a.atStop ? "You are at the departure stop." : `You are ${kmText(a.kmToStart)} (straight line) from the departure stop.`} Departure in {a.minutesToDeparture} min.
        </p>
        {a.risk !== "ok" && (
          <RiskCallout risk={a.risk}>
            <p className="font-medium">{a.risk === "at_risk" ? "You may not reach the departure in time." : "Getting to the departure looks tight."}</p>
            <p className="text-sm text-ink-muted">Estimate assumes about 20 km/h through the city. Leave now if you can.</p>
          </RiskCallout>
        )}
      </>
    );
  }
  const nextName = nextLeg ? `${nextLeg.service_name ?? "the next leg"} at ${time(nextLeg.depart_at)}` : "";
  return (
    <>
      <p className="track-line">
        {a.atEnd ? `You are at ${destName}.` : `Your phone is ${kmText(a.kmToEnd)} (straight line) from ${destName}.`}
      </p>
      {a.offRoute ? (
        <p className="track-note">Your phone seems far from this leg&rsquo;s route, so no arrival estimate is shown.</p>
      ) : a.projectedArrival !== undefined && !a.atEnd ? (
        <p className="track-line">
          <ProvenanceBadge tag={{ label: "ESTIMATED", source: "your phone and the schedule", note: "Assumes the leg keeps its scheduled average pace from where your phone is now." }} />
          <span>
            Around {time(new Date(a.projectedArrival).toISOString())}
            {a.delayMin !== undefined && Math.abs(a.delayMin) >= 5 ? `, about ${Math.abs(a.delayMin)} min ${a.delayMin > 0 ? "later" : "earlier"} than scheduled` : ", close to the schedule"}
          </span>
        </p>
      ) : null}
      {a.connection && next && a.connection.risk !== "ok" && (
        <RiskCallout risk={a.connection.risk}>
          <p className="font-medium">
            {a.connection.risk === "at_risk" ? `Your connection to ${nextName} is at risk.` : `Your connection to ${nextName} is getting tight.`}
          </p>
          <p className="text-sm text-ink-muted">
            By this estimate you would have {Math.max(0, a.connection.slackMin + next.minBufferMin)} min between legs; the plan needs {next.minBufferMin} min.
          </p>
          <p className="flex flex-wrap gap-3 text-sm">
            {j.open_recovery_case_id && <Link className="underline" href={`/recovery/${j.open_recovery_case_id}`}>See recovery options</Link>}
            {nextLeg?.handoff_url && <a className="underline" href={nextLeg.handoff_url} target="_blank" rel="noopener noreferrer">Check or change the next booking</a>}
            {!j.open_recovery_case_id && !nextLeg?.handoff_url && <span className="text-ink-muted">If the leg is delayed, contact its operator; recovery opens here when a disruption is reported.</span>}
          </p>
        </RiskCallout>
      )}
    </>
  );
}

export function PhoneTracker({ j, leg, now, phone }: {
  j: JourneyOut; leg: JourneyLegOut; now: number; phone: PhoneLocation & { start: () => void; stop: () => void };
}) {
  const { points } = useLocationPoints([leg.from_location_id ?? "", leg.to_location_id ?? ""]);
  const from = points[leg.from_location_id ?? ""], to = points[leg.to_location_id ?? ""];
  const active = j.legs.filter((l) => l.is_active && l.kind !== "stay").sort((a, b) => a.seq - b.seq);
  const nextLeg = active.find((l) => l.seq > leg.seq && l.depart_at) ?? null;
  const dep = nextLeg ? j.dependencies.find((d) => d.upstream === leg.id && d.downstream === nextLeg.id) : undefined;
  const next: Connection | null = nextLeg?.depart_at ? { departAt: Date.parse(nextLeg.depart_at), minBufferMin: dep?.min_buffer_min ?? 0 } : null;
  const destName = to?.name ?? placeName(leg.to_city ?? "");
  const a = phone.fix && from && to && leg.depart_at && leg.arrive_at
    ? assess(phone.fix, { departAt: Date.parse(leg.depart_at), arriveAt: Date.parse(leg.arrive_at), from, to }, next, now)
    : null;
  const on = phone.status === "on" || phone.status === "asking" || (phone.status === "error" && !!phone.fix);

  return (
    <section className="track-block" aria-labelledby={`ph-${leg.id}`}>
      <h3 id={`ph-${leg.id}`} className="track-h"><Crosshair aria-hidden size={16} /> Your phone&rsquo;s location</h3>
      <p className="track-sub">
        For {leg.service_name ?? "this leg"}, {placeName(leg.from_city ?? "")} to {placeName(leg.to_city ?? "")}. This shows where your phone is, not where the {leg.mode === "BUS" ? "bus" : leg.mode === "TRAIN" ? "train" : "vehicle"} is.
      </p>
      {!on ? (
        <>
          <p className="track-note">
            {phone.message ?? "Share your phone's location to see how far you are from the next stop and whether your connection is at risk. It stays on this device; MargDarshak's server never receives it."}
          </p>
          {phone.status !== "unsupported" && (
            <Button className="btn btn-secondary justify-center" onPress={phone.start}>Share my location</Button>
          )}
        </>
      ) : (
        <div className="grid gap-2" aria-live="polite">
          {phone.status === "asking" && !phone.fix && <p className="track-note">Waiting for your browser&rsquo;s permission and a first fix…</p>}
          {phone.message && <p className="track-note">{phone.message}</p>}
          {phone.fix && (
            <p className="track-facts">
              <span>Updated {agoText(now - phone.fix.at)}</span>
              <span>Accurate to about {kmText(phone.fix.accuracyM / 1000)}</span>
            </p>
          )}
          {phone.fix && (!from || !to) && <p className="track-note">Stop coordinates are not available for this leg, so distances cannot be shown.</p>}
          {a && <AssessmentText a={a} destName={destName} next={next} nextLeg={nextLeg} j={j} />}
          <Button className="btn btn-quiet justify-center" onPress={phone.stop}>Stop sharing</Button>
        </div>
      )}
    </section>
  );
}
