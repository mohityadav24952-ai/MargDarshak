"use client";
/** Trip progress (cinematic stage 7, D-023). Where the journey stands, from what MargDarshak actually knows:
 * each leg's scheduled times against the clock, and the leg statuses and events the backend recorded. There is
 * no live vehicle position in the API, so nothing here moves on a map or claims to be tracked; the copy says the
 * phase is by schedule. A disrupted or failed leg is shown from its real status, not inferred from the clock. */
import { useEffect, useState } from "react";
import { AirplaneTilt, Bed, Bus, Car, CheckCircle, Circle, Train, WarningOctagon } from "@phosphor-icons/react";
import type { JourneyOut } from "@/lib/api/types";
import { dayDate, duration, placeName, time } from "@/lib/format";
import { RouteMap, type MapLeg } from "@/components/map/RouteMap";

const MODE_ICON = { FLIGHT: AirplaneTilt, TRAIN: Train, BUS: Bus, CAB: Car } as const;
type Phase = "done" | "now" | "next" | "unknown" | "problem";

function useMinuteClock(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(t);
  }, []);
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

export function TripProgress({ j }: { j: JourneyOut }) {
  const now = useMinuteClock();
  const legs = j.legs.filter((l) => l.is_active).sort((a, b) => a.seq - b.seq);
  const travel = legs.filter((l) => l.kind !== "stay");
  const start = j.start_at ? Date.parse(j.start_at) : null;
  const end = j.end_at ? Date.parse(j.end_at) : null;
  const headline =
    start === null ? "Times are not set for this trip yet."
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
      <p className="progress-note">Based on scheduled times and the booking events MargDarshak recorded. Not live vehicle tracking.</p>
      <ol className="progress-list">
        {legs.map((l) => {
          const ph = phaseOf(l.depart_at, l.arrive_at, now, l.status);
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
                  {PHASE_TEXT[ph]}
                  {l.depart_at && ph !== "unknown" ? `; ${dayDate(l.depart_at)} ${time(l.depart_at)}` : ""}
                  {l.arrive_at && ph !== "unknown" ? ` to ${time(l.arrive_at)}` : ""}
                </span>
              </span>
            </li>
          );
        })}
      </ol>
      {mapLegs.length > 0 && first && last && (
        <RouteMap originId={first.from_location_id ?? null} destinationId={last.to_location_id ?? null} legs={mapLegs} />
      )}
    </section>
  );
}
