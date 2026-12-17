"use client";
/** Trip progress (cinematic stage 7, D-023; live sources D-027). Where the journey stands, from what MargDarshak
 * actually knows: each leg's scheduled times against the clock, and the leg statuses and events the backend
 * recorded; the copy says the phase is by schedule. A disrupted or failed leg is shown from its real status.
 * Live sources sit below, each labelled: a flight's aircraft position from OpenSky (LIVE, or the reason there is
 * none) and, opt-in, the traveller's own phone location for a train or bus leg (never called the vehicle's). */
import { useEffect, useState } from "react";
import { AirplaneTilt, Bed, Bus, Car, CheckCircle, Circle, Train, WarningOctagon } from "@phosphor-icons/react";
import type { JourneyOut } from "@/lib/api/types";
import { dayDate, duration, placeName, time } from "@/lib/format";
import { RouteMap, type MapLeg, type MapMarker } from "@/components/map/RouteMap";
import { legToTrack } from "@/lib/tracking";
import { useFlightPosition } from "@/lib/api/hooks/journeys";
import { FlightTracker, PhoneTracker, inFlightWindow } from "./LiveTracking";
import { usePhoneLocation } from "./usePhoneLocation";
import { Countdown } from "./Countdown";
import { useDemoTripPreview } from "./DemoTripPreview";

const MODE_ICON = { FLIGHT: AirplaneTilt, TRAIN: Train, BUS: Bus, CAB: Car } as const;
type Phase = "done" | "now" | "next" | "unknown" | "problem";

function useClock(everyMs: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    setNow(Date.now());
    const t = setInterval(() => setNow(Date.now()), everyMs);
    return () => clearInterval(t);
  }, [everyMs]);
  return now;
}

function phaseOf(dep: string | null | undefined, arr: string | null | undefined, now: number, status: string): Phase {
  if (["DISRUPTED", "FAILED", "CANCELLED", "CANCEL_FAILED"].includes(status)) return "problem";
  if (!dep || !arr) return "unknown";
  const d = Date.parse(dep), a = Date.parse(arr);
  if (now >= a) return "done";
  if (now >= d) return "now";
  return "next";
}

function untilText(ms: number): string {
  const min = Math.round(ms / 60_000);
  if (min < 60) return `${min} min`;
  if (min < 48 * 60) return duration(min);
  return `${Math.round(min / 1440)} days`;
}

const PHASE_TEXT: Record<Phase, string> = {
  done: "Finished, by schedule",
  now: "Underway, by schedule",
  next: "Upcoming",
  unknown: "Time not set",
  problem: "Needs attention",
};

const SIM_PHASE = { upcoming: "next", in_progress: "now", completed: "done" } as const;
const SIM_TEXT = { upcoming: "Upcoming (simulated)", in_progress: "In progress (simulated)", completed: "Completed (simulated)" } as const;

export function TripProgress({ j, onSimulatedArrival }: { j: JourneyOut; onSimulatedArrival?: () => void }) {
  const phone = usePhoneLocation();
  const legs = j.legs.filter((l) => l.is_active).sort((a, b) => a.seq - b.seq);
  const minuteNow = useClock(60_000);
  const groundLeg = legToTrack(legs, minuteNow, ["TRAIN", "BUS"]);
  const flightLeg = legToTrack(legs, minuteNow, ["FLIGHT"], 2, 1);
  // A faster clock only while something live is on screen ("updated 20 s ago").
  const now = useClock(phone.fix || flightLeg ? 10_000 : 60_000);
  const flightInWindow = flightLeg ? inFlightWindow(flightLeg, minuteNow) : false;
  const flight = useFlightPosition(j.id, flightLeg && flightInWindow ? flightLeg.id : null);
  const demo = useDemoTripPreview(j, legs);
  const simArrived = !!demo.state && Object.keys(demo.state.phases).length > 0 && Object.values(demo.state.phases).every((p) => p === "completed");
  useEffect(() => {
    if (simArrived) onSimulatedArrival?.();
  }, [simArrived, onSimulatedArrival]);
  const markers: MapMarker[] = [];
  if (demo.marker) markers.push(demo.marker);
  if (phone.fix) markers.push({ id: "phone", kind: "phone", lat: phone.fix.lat, lon: phone.fix.lon, label: "Device location" });
  const fp = flight.data?.status === "live" ? flight.data.position : null;
  if (fp) markers.push({ id: "aircraft", kind: "aircraft", lat: fp.lat, lon: fp.lon, trackDeg: fp.track_deg, label: `${flight.data?.callsign ?? "Aircraft"}: live aircraft position` });
  const travel = legs.filter((l) => l.kind !== "stay");
  const start = j.start_at ? Date.parse(j.start_at) : null;
  const end = j.end_at ? Date.parse(j.end_at) : null;
  const headline =
    demo.active && demo.now !== null ? `Simulated time: ${dayDate(new Date(demo.now).toISOString())} ${time(new Date(demo.now).toISOString())} (demo preview).`
    : start === null ? "Times are not set for this trip yet."
    : now < start ? `Starts in ${untilText(start - now)}, ${dayDate(j.start_at)} at ${time(j.start_at)}.`
    : end !== null && now >= end ? "This trip has ended, by schedule."
    : "Underway, by schedule.";
  const mapLegs: MapLeg[] = travel
    .filter((l) => l.from_location_id && l.to_location_id)
    .map((l) => ({ from: l.from_location_id!, to: l.to_location_id!, mode: l.mode, label: l.service_name ?? undefined }));
  const first = travel[0];
  const last = travel[travel.length - 1];

  return (
    <section aria-labelledby="progress-h" className="progress-card">
      <h2 id="progress-h" className="summary-title">Trip progress</h2>
      <p className="progress-headline">{headline}</p>
      {!demo.active && <Countdown iso={j.start_at} />}
      <p className="progress-note">Progress is by scheduled times and the booking events MargDarshak recorded. Live sources, when there are any, are shown below with their labels.</p>
      <ol className="progress-list">
        {legs.map((l) => {
          const sim = demo.state?.phases[l.id];
          const ph: Phase = sim ? SIM_PHASE[sim] : phaseOf(l.depart_at, l.arrive_at, now, l.status);
          const Icon = l.kind === "stay" ? Bed : MODE_ICON[l.mode as keyof typeof MODE_ICON] ?? Car;
          const Mark = ph === "done" ? CheckCircle : ph === "problem" ? WarningOctagon : Circle;
          const name = l.kind === "stay"
            ? ((l.property as { name?: string } | null)?.name ?? l.service_name ?? "Stay")
            : `${placeName(l.from_city ?? "")} to ${placeName(l.to_city ?? "")}`;
          return (
            <li key={l.id} data-phase={ph}>
              <span className="progress-mark" aria-hidden><Mark size={16} weight={ph === "now" ? "fill" : "bold"} /></span>
              <span className="min-w-0">
                <span className="progress-leg"><Icon aria-hidden size={15} /> {name}</span>
                <span className="progress-meta">
                  {sim ? SIM_TEXT[sim] : PHASE_TEXT[ph]}
                  {l.depart_at && ph !== "unknown" ? `; ${dayDate(l.depart_at)} ${time(l.depart_at)}` : ""}
                  {l.arrive_at && ph !== "unknown" ? ` to ${time(l.arrive_at)}` : ""}
                </span>
              </span>
            </li>
          );
        })}
      </ol>
      {demo.panel}
      {!demo.active && (flightLeg || groundLeg) && (
        <div className="grid gap-3">
          {flightLeg && <FlightTracker leg={flightLeg} now={now} inWindow={flightInWindow} q={flight} />}
          {groundLeg && <PhoneTracker j={j} leg={groundLeg} now={now} phone={phone} />}
        </div>
      )}
      {mapLegs.length > 0 && first && last && (
        <RouteMap originId={first.from_location_id ?? null} destinationId={last.to_location_id ?? null} legs={mapLegs} markers={markers} />
      )}
    </section>
  );
}
