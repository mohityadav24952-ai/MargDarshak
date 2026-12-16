/** Journey tracking maths (D-027). Pure and deterministic; runs only in the browser.
 *
 * The traveller's phone position never leaves this device: these functions take it as an argument and return
 * plain numbers and words for the screen. Nothing here claims to know where a train or bus is. The only inputs
 * are the phone's own fix, the leg's scheduled times, its two stop coordinates and the connection buffer the
 * backend stored. With no track geometry, distances are straight-line and say so; arrival estimates assume the
 * leg keeps its own scheduled average pace from where the phone is now, and are labelled estimates. */

export type LatLon = { lat: number; lon: number };
export type Fix = LatLon & { accuracyM: number; at: number };
export type LegPlan = { departAt: number; arriveAt: number; from: LatLon; to: LatLon };
export type Connection = { departAt: number; minBufferMin: number };
export type Risk = "ok" | "tight" | "at_risk";

/** A fix older than this is shown as stale and not used for estimates. */
export const STALE_MS = 2 * 60_000;
/** Worse accuracy than this (metres) is too coarse to estimate from. */
export const LOW_ACCURACY_M = 3_000;
/** Within this distance of a stop the phone counts as at the stop. */
export const AT_STOP_KM = 2;
/** Assumed speed of getting to the departure stop through a city, for the "can you make it" check. */
export const CITY_SPEED_KMH = 20;
/** Slack below this many minutes is "tight". */
export const TIGHT_MIN = 15;

const R_KM = 6371.0088;
const rad = (d: number) => (d * Math.PI) / 180;

/** Great-circle distance in km. */
export function distanceKm(a: LatLon, b: LatLon): number {
  const dLat = rad(b.lat - a.lat);
  const dLon = rad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * R_KM * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function riskOf(slackMin: number): Risk {
  return slackMin < 0 ? "at_risk" : slackMin < TIGHT_MIN ? "tight" : "ok";
}

export type Assessment =
  | { kind: "stale"; ageMin: number }
  | { kind: "low_accuracy"; accuracyM: number }
  | { kind: "before_departure"; kmToStart: number; minutesToDeparture: number; atStop: boolean; risk: Risk }
  | {
      kind: "underway";
      kmToEnd: number;
      atEnd: boolean;
      offRoute: boolean;
      /** Estimated arrival (epoch ms) at the leg's scheduled average pace; absent when off route. */
      projectedArrival?: number;
      /** Minutes later (+) or earlier (−) than the scheduled arrival. */
      delayMin?: number;
      connection?: { slackMin: number; risk: Risk };
    };

/** What the phone's fix says about this leg and the next connection. */
export function assess(fix: Fix, leg: LegPlan, next: Connection | null, now: number): Assessment {
  const ageMs = now - fix.at;
  if (ageMs > STALE_MS) return { kind: "stale", ageMin: Math.floor(ageMs / 60_000) };
  if (fix.accuracyM > LOW_ACCURACY_M) return { kind: "low_accuracy", accuracyM: Math.round(fix.accuracyM) };

  const kmToStart = distanceKm(fix, leg.from);
  const kmToEnd = distanceKm(fix, leg.to);
  if (now < leg.departAt) {
    const minutesToDeparture = Math.round((leg.departAt - now) / 60_000);
    const atStop = kmToStart <= AT_STOP_KM;
    const needMin = atStop ? 0 : (kmToStart / CITY_SPEED_KMH) * 60;
    return { kind: "before_departure", kmToStart, minutesToDeparture, atStop, risk: riskOf(minutesToDeparture - needMin) };
  }

  const legKm = distanceKm(leg.from, leg.to);
  const atEnd = kmToEnd <= AT_STOP_KM;
  // Inside an ellipse around the two stops (rail and road detours included): otherwise no estimate.
  const offRoute = kmToStart + kmToEnd > legKm * 1.6 + 20;
  const durationMs = leg.arriveAt - leg.departAt;
  if (offRoute || durationMs <= 0 || legKm < 1) return { kind: "underway", kmToEnd, atEnd, offRoute };

  const paceKmPerMs = legKm / durationMs;
  const projectedArrival = atEnd ? now : now + kmToEnd / paceKmPerMs;
  const delayMin = Math.round((projectedArrival - leg.arriveAt) / 60_000);
  const out: Assessment = { kind: "underway", kmToEnd, atEnd, offRoute, projectedArrival, delayMin };
  if (next) {
    const slackMin = Math.round((next.departAt - projectedArrival) / 60_000 - next.minBufferMin);
    out.connection = { slackMin, risk: riskOf(slackMin) };
  }
  return out;
}

/** "42 km" / "800 m" for straight-line distances. */
export function kmText(km: number): string {
  if (km < 1) return `${Math.max(10, Math.round((km * 1000) / 10) * 10)} m`;
  return km < 10 ? `${km.toFixed(1)} km` : `${Math.round(km)} km`;
}

export type TrackableLeg = {
  id: string;
  seq: number;
  mode: string;
  kind: string;
  is_active: boolean;
  depart_at?: string | null;
  arrive_at?: string | null;
};

/** The transport leg to track now: underway, or departing within `leadH` hours, or arrived within `tailH`. */
export function legToTrack<T extends TrackableLeg>(legs: T[], now: number, modes: string[], leadH = 3, tailH = 2): T | null {
  const travel = legs
    .filter((l) => l.is_active && l.kind !== "stay" && modes.includes(l.mode) && l.depart_at && l.arrive_at)
    .sort((a, b) => a.seq - b.seq);
  return (
    travel.find((l) => {
      const d = Date.parse(l.depart_at!), a = Date.parse(l.arrive_at!);
      return now >= d - leadH * 3_600_000 && now <= a + tailH * 3_600_000;
    }) ?? null
  );
}
