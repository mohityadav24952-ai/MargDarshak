"use client";
/** Demo trip preview (D-030): Demo Mode only. Runs a simulated clock across the journey's scheduled legs so
 * the live-tracking view can be shown before the trip: each leg goes upcoming → in progress → completed, a
 * simulated vehicle moves along the route map, and an optional demo delay shows its effect on the next
 * connection. Client-only: nothing is sent or stored, and no booking or leg state changes. Every value carries
 * the Simulation label; it is never offered on a Live journey. */
import { useEffect, useMemo, useState } from "react";
import { Pause, Play, Stop } from "@phosphor-icons/react";
import { Button, Label, Slider, SliderOutput, SliderThumb, SliderTrack, ToggleButton, ToggleButtonGroup } from "react-aria-components";
import type { JourneyLegOut, JourneyOut } from "@/lib/api/types";
import { useLocationPoints } from "@/lib/api/hooks/locations";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { simRange, simulate, type SimLeg, type SimState } from "@/lib/demoTrip";
import { dayDate, placeName, time } from "@/lib/format";
import type { MapMarker } from "@/components/map/RouteMap";

const TICK_MS = 250;
const RUN_SECONDS = 60; // the whole trip plays in about a minute
const DELAYS = [0, 20, 60] as const;

export type DemoTrip = {
  active: boolean;
  now: number | null;
  state: SimState | null;
  marker: MapMarker | null;
  panel: React.ReactNode;
};

export function useDemoTripPreview(j: JourneyOut, legs: JourneyLegOut[]): DemoTrip {
  const travel = legs.filter((l) => l.kind !== "stay" && l.depart_at && l.arrive_at);
  const pts = useLocationPoints(j.is_demo ? travel.flatMap((l) => [l.from_location_id ?? "", l.to_location_id ?? ""]) : []).points;
  const simLegs: SimLeg[] = useMemo(
    () => travel.map((l) => {
      const f = pts[l.from_location_id ?? ""], t = pts[l.to_location_id ?? ""];
      return {
        id: l.id,
        departAt: Date.parse(l.depart_at!),
        arriveAt: Date.parse(l.arrive_at!),
        from: f ? { lat: f.lat, lon: f.lon } : null,
        to: t ? { lat: t.lat, lon: t.lon } : null,
      };
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [JSON.stringify(travel.map((l) => [l.id, l.depart_at, l.arrive_at])), pts],
  );
  const connections = useMemo(
    () => j.dependencies
      .filter((d) => d.kind === "connection")
      .map((d) => ({ upstream: d.upstream, downstream: d.downstream, minBufferMin: d.min_buffer_min })),
    [j.dependencies],
  );
  const [active, setActive] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [delay, setDelay] = useState<number>(0);
  const range = simRange(simLegs, delay);
  const [now, setNow] = useState<number | null>(null);

  useEffect(() => {
    if (!active || !playing || !range) return;
    const step = (range.to - range.from) / ((RUN_SECONDS * 1000) / TICK_MS);
    const t = setInterval(() => {
      setNow((n) => {
        const next = (n ?? range.from) + step;
        if (next >= range.to) { setPlaying(false); return range.to; }
        return next;
      });
    }, TICK_MS);
    return () => clearInterval(t);
  }, [active, playing, range?.from, range?.to]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!j.is_demo || !range) return { active: false, now: null, state: null, marker: null, panel: null };

  const simNow = active ? Math.min(Math.max(now ?? range.from, range.from), range.to) : null;
  const state = simNow !== null ? simulate(simLegs, connections, simNow, delay) : null;
  const cur = state?.current ?? null;
  const curLeg = cur ? travel.find((l) => l.id === cur.legId) : undefined;
  const marker: MapMarker | null = cur?.position && curLeg
    ? { id: "sim-vehicle", kind: "sim", lat: cur.position.lat, lon: cur.position.lon, label: `Simulated ${curLeg.mode.toLowerCase()} position, not live` }
    : null;
  const nextLeg = state?.connection ? travel.find((l) => l.id === state.connection!.downstreamId) : undefined;

  const start = () => { setActive(true); setNow(range.from); setPlaying(true); };
  const stop = () => { setActive(false); setPlaying(false); setNow(null); };

  const panel = (
    <section className="track-block sim-hatch" aria-labelledby={`sim-${j.id}`} data-sim>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id={`sim-${j.id}`} className="track-h">Trip preview</h3>
        <ProvenanceBadge tag={{ label: "SIMULATED", note: "Demo trip preview" }} />
      </div>
      {!active ? (
        <>
          <p className="text-sm text-ink-muted">Play the trip on a simulated clock to see how live tracking looks: legs move from upcoming to under way to finished, and a simulated vehicle moves along the map. Nothing is booked, changed or saved.</p>
          <Button className="btn btn-demo w-fit" onPress={start}><Play aria-hidden size={16} weight="fill" /> Simulate live tracking (demo)</Button>
        </>
      ) : (
        <div className="grid gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button className="btn btn-secondary" onPress={() => { if (simNow !== null && simNow >= range.to) setNow(range.from); setPlaying((p) => !p); }}>
              {playing ? <><Pause aria-hidden size={16} weight="fill" /> Pause</> : <><Play aria-hidden size={16} weight="fill" /> Play</>}
            </Button>
            <Button className="btn btn-quiet" onPress={stop}><Stop aria-hidden size={16} weight="fill" /> End preview</Button>
          </div>
          <Slider
            minValue={range.from}
            maxValue={range.to}
            step={60_000}
            value={simNow ?? range.from}
            onChange={(v) => { setPlaying(false); setNow(v as number); }}
            className="grid gap-1"
          >
            <div className="flex justify-between text-sm">
              <Label>Simulated time</Label>
              <SliderOutput className="mono">{({ state: s }) => `${dayDate(new Date(s.values[0]!).toISOString())} ${time(new Date(s.values[0]!).toISOString())}`}</SliderOutput>
            </div>
            <SliderTrack className="sim-slider-track">
              <SliderThumb className="sim-slider-thumb" aria-label="Simulated time" />
            </SliderTrack>
          </Slider>
          <ToggleButtonGroup
            aria-label="Simulated delay"
            selectionMode="single"
            disallowEmptySelection
            selectedKeys={[String(delay)]}
            onSelectionChange={(k) => setDelay(Number([...k][0] ?? 0))}
            className="flex flex-wrap gap-2"
          >
            {DELAYS.map((d) => (
              <ToggleButton key={d} id={String(d)} className="btn btn-secondary">{d === 0 ? "On time" : `${d} min late`}</ToggleButton>
            ))}
          </ToggleButtonGroup>
          <div aria-live="polite" className="grid gap-1 text-sm">
            {cur && curLeg ? (
              <>
                <p className="font-medium">{placeName(curLeg.from_city ?? "")} to {placeName(curLeg.to_city ?? "")}: under way, {Math.round(cur.progress * 100)}% of the way</p>
                <p className="text-ink-muted">{cur.delayMin > 0 ? `Running ${cur.delayMin} min late` : "Running on time"}; arrives about {time(new Date(cur.etaAt).toISOString())}{curLeg.mode === "FLIGHT" ? "" : ". Position is a straight line at the scheduled pace"}.</p>
              </>
            ) : (
              <p className="text-ink-muted">{state && Object.values(state.phases).every((p) => p === "completed") ? "Trip finished (simulated)." : "Waiting between legs or before departure (simulated)."}</p>
            )}
            {state?.connection && nextLeg && (
              <p data-tone={state.connection.status}>
                {state.connection.status === "missed"
                  ? `Connection to ${placeName(nextLeg.from_city ?? "")} → ${placeName(nextLeg.to_city ?? "")} would be missed: ${-state.connection.spareMin} min short of the buffer. In a real trip, recovery would start here.`
                  : `Connection to ${placeName(nextLeg.from_city ?? "")} → ${placeName(nextLeg.to_city ?? "")}: ${state.connection.spareMin} min spare after the buffer${state.connection.status === "tight" ? " (tight)" : ""}.`}
              </p>
            )}
          </div>
        </div>
      )}
    </section>
  );

  return { active, now: simNow, state, marker, panel };
}
