/** Demo trip preview (D-030): a simulated clock run across a demo journey's scheduled legs, so live tracking can
 * be shown before the trip happens. Pure and deterministic. It never touches the server: nothing is stored, no
 * leg or booking state changes, and every value it produces is shown with the Simulation label, in Demo Mode only.
 * Position is a straight line between the leg's stops at the scheduled pace, shifted by the chosen demo delay. */

export type SimLeg = {
  id: string;
  departAt: number;
  arriveAt: number;
  from: { lat: number; lon: number } | null;
  to: { lat: number; lon: number } | null;
};

export type SimConnection = { upstream: string; downstream: string; minBufferMin: number };

export type SimPhase = "upcoming" | "in_progress" | "completed";

export type SimState = {
  phases: Record<string, SimPhase>;
  /** The leg under way at the simulated time, or null between legs / before / after the trip. */
  current: null | {
    legId: string;
    progress: number; // 0..1 along the leg, after the delay
    position: { lat: number; lon: number } | null;
    etaAt: number; // scheduled arrival + delay
    delayMin: number;
  };
  /** The connection right after the current (or next) leg, judged against the delayed arrival. */
  connection: null | { downstreamId: string; spareMin: number; status: "ok" | "tight" | "missed" };
};

export const TIGHT_SPARE_MIN = 15;

/** Bounds of the preview: from 30 min before the first departure to 30 min after the last arrival (+ delay). */
export function simRange(legs: SimLeg[], delayMin = 0): { from: number; to: number } | null {
  const timed = legs.filter((l) => Number.isFinite(l.departAt) && Number.isFinite(l.arriveAt));
  if (timed.length === 0) return null;
  const from = Math.min(...timed.map((l) => l.departAt)) - 30 * 60_000;
  const to = Math.max(...timed.map((l) => l.arriveAt)) + (30 + delayMin) * 60_000;
  return { from, to };
}

function lerp(a: { lat: number; lon: number }, b: { lat: number; lon: number }, t: number) {
  return { lat: a.lat + (b.lat - a.lat) * t, lon: a.lon + (b.lon - a.lon) * t };
}

/**
 * State of the trip at simulated time `now`. The delay applies to the first leg that is not finished at the
 * scheduled time (one late vehicle), so the effect on the following connection is visible.
 */
export function simulate(legs: SimLeg[], connections: SimConnection[], now: number, delayMin = 0): SimState {
  const ordered = [...legs].sort((a, b) => a.departAt - b.departAt);
  const delayed = ordered.find((l) => now < l.arriveAt + delayMin * 60_000)?.id ?? null;
  const phases: Record<string, SimPhase> = {};
  let current: SimState["current"] = null;
  for (const l of ordered) {
    const d = l.id === delayed ? delayMin : 0;
    const dep = l.departAt + d * 60_000;
    const arr = l.arriveAt + d * 60_000;
    if (now >= arr) phases[l.id] = "completed";
    else if (now >= dep) {
      phases[l.id] = "in_progress";
      const progress = arr > dep ? (now - dep) / (arr - dep) : 1;
      current = {
        legId: l.id,
        progress,
        position: l.from && l.to ? lerp(l.from, l.to, progress) : null,
        etaAt: arr,
        delayMin: d,
      };
    } else phases[l.id] = "upcoming";
  }
  const focus = current?.legId ?? ordered.find((l) => phases[l.id] === "upcoming")?.id ?? null;
  let connection: SimState["connection"] = null;
  const c = focus ? connections.find((x) => x.upstream === focus) : undefined;
  const up = c ? ordered.find((l) => l.id === c.upstream) : undefined;
  const down = c ? ordered.find((l) => l.id === c.downstream) : undefined;
  if (c && up && down) {
    const eta = up.arriveAt + (up.id === delayed ? delayMin : 0) * 60_000;
    const spareMin = Math.round((down.departAt - eta) / 60_000) - c.minBufferMin;
    connection = {
      downstreamId: down.id,
      spareMin,
      status: spareMin < 0 ? "missed" : spareMin < TIGHT_SPARE_MIN ? "tight" : "ok",
    };
  }
  return { phases, current, connection };
}
