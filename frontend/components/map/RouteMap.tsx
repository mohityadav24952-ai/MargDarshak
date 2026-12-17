"use client";
/** Route map (D-016, D-037): India base (Natural Earth, India point of view, public domain) drawn as SVG, with the
 * journey's legs as arcs between real stop coordinates from /locations. No tile server, no extra provider.
 * Interactive: "Fit route" / "All India" zoom, legs focusable with a description, stops selectable (the stop's
 * arriving and leaving legs stay lit and are described below the map). Mode is shown by line style + legend text,
 * never colour alone. D-037 look: a lit route (soft outer glow, mode line, bright inner core drawn in once),
 * origin / destination / stop / device markers with halos, a faint 5° graticule. Colours come from CSS variables
 * per visual mode; no coordinates or geometry are invented. */
import { useId, useMemo, useState } from "react";
import { ToggleButton, ToggleButtonGroup } from "react-aria-components";
import { INDIA_PATH, MAP_H, MAP_W, NEIGHBOUR_PATHS, project } from "@/lib/map/indiaGeo";
import { useLocationPoints } from "@/lib/api/hooks/locations";
import { MODE_LABEL } from "@/lib/format";

export type MapLeg = { from: string; to: string; mode: string; label?: string };
/** A point on the map (D-027): the traveller's device location (never sent anywhere), a matched aircraft, or, in Demo Mode
 * only, a simulated vehicle from the trip preview (D-030), drawn as a dashed lilac ring and labelled "Simulated". */
export type MapMarker = { id: string; kind: "phone" | "aircraft" | "sim"; lat: number; lon: number; label: string; trackDeg?: number | null };

const STYLE: Record<string, { stroke: string; dash?: string; width: number }> = {
  FLIGHT: { stroke: "var(--mode-flight)", dash: "2 7", width: 3 },
  TRAIN: { stroke: "var(--mode-train)", width: 3.5 },
  BUS: { stroke: "var(--mode-bus)", dash: "10 5", width: 3 },
  ROAD: { stroke: "var(--ink-muted)", dash: "4 4", width: 2.5 },
};
const RENDER_W = 360;
const styleFor = (m: string) => STYLE[m] ?? STYLE.ROAD!;

function arc(a: [number, number], b: [number, number], curved: boolean): string {
  if (!curved) return `M${a[0]},${a[1]} L${b[0]},${b[1]}`;
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const k = 0.18;
  return `M${a[0]},${a[1]} Q${mx - dy * k},${my + dx * k} ${b[0]},${b[1]}`;
}

export function RouteMap({ originId, destinationId, legs, markers = [], className = "" }: {
  originId: string | null; destinationId: string | null; legs: MapLeg[]; markers?: MapMarker[]; className?: string;
}) {
  const ids = [originId, destinationId, ...legs.flatMap((l) => [l.from, l.to])].filter((x): x is string => Boolean(x));
  const { points, loading } = useLocationPoints(ids);
  const [zoom, setZoom] = useState<"route" | "india">("route");
  const [active, setActive] = useState<number | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const uid = useId().replace(/:/g, "");

  const drawn = legs
    .map((l, i) => ({ ...l, i, a: points[l.from], b: points[l.to] }))
    .filter((l) => l.a && l.b);
  const ends = [originId, destinationId].map((id) => (id ? points[id] : undefined));
  const stops = useMemo(() => {
    const m = new Map<string, { name: string; xy: [number, number]; end: boolean }>();
    for (const l of drawn) {
      m.set(l.from, { name: l.a!.name, xy: project(l.a!.lat, l.a!.lon), end: false });
      m.set(l.to, { name: l.b!.name, xy: project(l.b!.lat, l.b!.lon), end: false });
    }
    ends.forEach((p) => { if (p) m.set(p.id, { name: p.name, xy: project(p.lat, p.lon), end: true }); });
    return m;
  }, [drawn, ends]);

  const live = markers.map((m) => ({ ...m, xy: project(m.lat, m.lon) }));
  const view = useMemo(() => {
    const xy = [...[...stops.values()].map((s) => s.xy), ...live.map((m) => m.xy)];
    if (zoom === "india" || xy.length < 2) return `0 0 ${MAP_W} ${MAP_H}`;
    const xs = xy.map((p) => p[0]), ys = xy.map((p) => p[1]);
    let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const pad = Math.max(60, (x1 - x0 + y1 - y0) * 0.18);
    x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
    // keep the map's aspect so the outline isn't distorted
    const w = x1 - x0, h = y1 - y0, r = MAP_W / MAP_H;
    if (w / h > r) { const nh = w / r; y0 -= (nh - h) / 2; y1 = y0 + nh; } else { const nw = h * r; x0 -= (nw - w) / 2; x1 = x0 + nw; }
    return `${x0} ${y0} ${x1 - x0} ${y1 - y0}`;
  }, [stops, zoom, live]);
  // Sizes below are in screen pixels: the panel renders ~360px wide, so one px = viewBox width / 360 units.
  const scale = Number(view.split(" ")[2]) / RENDER_W;

  const modes = [...new Set(drawn.map((l) => l.mode))];
  const firstFrom = drawn[0]?.from, lastTo = drawn[drawn.length - 1]?.to;
  const role = (id: string) => (id === originId || id === firstFrom ? "origin" : id === destinationId || id === lastTo ? "destination" : "stop");
  const pickedStop = picked ? stops.get(picked) : undefined;
  const arriving = drawn.filter((l) => l.to === picked), leaving = drawn.filter((l) => l.from === picked);
  const lit = (l: { i: number; from: string; to: string }) =>
    picked ? l.from === picked || l.to === picked : active === null || active === l.i;
  const grat: string[] = [];
  for (let lat = 10; lat <= 35; lat += 5) grat.push(`M${[66, 72, 78, 84, 90, 96, 99].map((lon) => project(lat, lon).join(",")).join(" L")}`);
  for (let lon = 70; lon <= 95; lon += 5) grat.push(`M${project(37.5, lon).join(",")} L${project(5.5, lon).join(",")}`);
  return (
    <figure className={`route-map ${className}`} aria-label="Route map">
      <div className="route-map-tools">
        <ToggleButtonGroup selectionMode="single" disallowEmptySelection selectedKeys={[zoom]}
          onSelectionChange={(k) => setZoom([...k][0] as "route" | "india")} aria-label="Map zoom" className="flex gap-1">
          <ToggleButton id="route" className="map-toggle magnetic">Fit route</ToggleButton>
          <ToggleButton id="india" className="map-toggle">All India</ToggleButton>
        </ToggleButtonGroup>
        {loading && <span className="text-xs text-ink-muted">Loading places…</span>}
      </div>
      <svg viewBox={view} role="img" aria-label={drawn.length ? `Map of ${drawn.length} legs` : "Map of India"} className="rm-svg block h-auto w-full"
        style={{ transition: "all 400ms ease" }}>
        <defs>
          <filter id={`${uid}-glow`} x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation={4 * scale} /></filter>
          <radialGradient id={`${uid}-land`} cx="55%" cy="40%" r="75%">
            <stop offset="0" stopColor="var(--map-land-hi)" /><stop offset="1" stopColor="var(--map-land)" />
          </radialGradient>
        </defs>
        {NEIGHBOUR_PATHS.map((d, i) => <path key={i} d={d} className="rm-neighbour" strokeWidth={1 * scale} />)}
        <path d={INDIA_PATH} fill={`url(#${uid}-land)`} className="rm-india" strokeWidth={1.4 * scale} />
        <g className="rm-graticule" aria-hidden>{grat.map((d) => <path key={d} d={d} fill="none" strokeWidth={0.8 * scale} strokeDasharray={`${3 * scale} ${5 * scale}`} />)}</g>
        {drawn.map((l) => {
          const s = styleFor(l.mode);
          const d = arc(project(l.a!.lat, l.a!.lon), project(l.b!.lat, l.b!.lon), l.mode === "FLIGHT");
          const on = lit(l);
          return (
            <g key={l.i} tabIndex={0} role="img" aria-label={`${MODE_LABEL[l.mode] ?? l.mode}: ${l.a!.name} to ${l.b!.name}${l.label ? `, ${l.label}` : ""}`}
              onMouseEnter={() => setActive(l.i)} onMouseLeave={() => setActive(null)} onFocus={() => setActive(l.i)} onBlur={() => setActive(null)}
              className="map-leg" data-on={on} style={{ opacity: on ? 1 : 0.28 }}>
              <path d={d} fill="none" stroke="transparent" strokeWidth={14 * scale} />
              <path d={d} fill="none" className="rm-glow" strokeWidth={10 * scale} filter={`url(#${uid}-glow)`} strokeLinecap="round" />
              <path d={d} fill="none" stroke={s.stroke} strokeWidth={s.width * scale} strokeDasharray={s.dash?.split(" ").map((n) => Number(n) * scale).join(" ")} strokeLinecap="round" />
              <path d={d} fill="none" className="rm-core" pathLength={1} strokeWidth={1.1 * scale} strokeLinecap="round" style={{ animationDelay: `${l.i * 220}ms` }} />
              {/* D-039: a slow light travelling along this leg's own drawn path (Cinematic only, still under reduced motion). */}
              <circle r={2.6 * scale} className="rm-runner" style={{ offsetPath: `path("${d}")`, animationDelay: `${l.i * 1.6}s` }} />
            </g>
          );
        })}
        {[...stops.entries()].map(([id, s]) => {
          const r = role(id), sel = picked === id;
          const big = r !== "stop";
          return (
            <g key={id} className={`rm-stop rm-${r}`} data-selected={sel} tabIndex={0} role="button" aria-pressed={sel}
              aria-label={`${s.name}, ${r === "origin" ? "start" : r === "destination" ? "destination" : "stop"}. ${sel ? "Selected." : "Select to see its legs."}`}
              onClick={() => setPicked(sel ? null : id)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setPicked(sel ? null : id); } }}>
              <circle cx={s.xy[0]} cy={s.xy[1]} r={(big ? 16 : 11) * scale} className="rm-halo" />
              <circle cx={s.xy[0]} cy={s.xy[1]} r={(big ? 7.5 : 5) * scale} className="rm-ring" strokeWidth={2 * scale} />
              <circle cx={s.xy[0]} cy={s.xy[1]} r={(big ? 3.2 : 2.2) * scale} className="rm-dot" />
              {(big || sel || stops.size <= 5) && (
                <text x={s.xy[0] + 12 * scale} y={s.xy[1] + 4.5 * scale} fontSize={(big ? 13.5 : 12) * scale} fontWeight={big ? 600 : 500}
                  className="rm-label" strokeWidth={3.4 * scale}>{s.name}</text>
              )}
            </g>
          );
        })}
        {live.map((m) => (
          <g key={m.id} role="img" aria-label={m.label} className={`map-marker map-marker-${m.kind}`}>
            {m.kind === "sim" ? (
              <>
                <circle cx={m.xy[0]} cy={m.xy[1]} r={11 * scale} fill="var(--sim-tint)" stroke="var(--sim)" strokeWidth={2 * scale} strokeDasharray={`${3 * scale} ${2.5 * scale}`} />
                <circle cx={m.xy[0]} cy={m.xy[1]} r={4 * scale} fill="var(--sim)" />
              </>
            ) : m.kind === "phone" ? (
              <>
                <circle cx={m.xy[0]} cy={m.xy[1]} r={11 * scale} fill="none" className="rm-pulse" strokeWidth={2 * scale} />
                <circle cx={m.xy[0]} cy={m.xy[1]} r={11 * scale} fill="none" stroke="var(--map-device)" strokeWidth={2 * scale} />
                <circle cx={m.xy[0]} cy={m.xy[1]} r={4.5 * scale} fill="var(--map-device)" />
              </>
            ) : (
              <path d={`M0,-10 L6,8 L0,4 L-6,8 Z`} fill="var(--gold)" stroke="var(--night-0)" strokeWidth={1}
                transform={`translate(${m.xy[0]} ${m.xy[1]}) scale(${scale}) rotate(${m.trackDeg ?? 0})`} />
            )}
            <text x={m.kind === "aircraft" ? m.xy[0] + 14 * scale : m.xy[0]} y={m.kind === "aircraft" ? m.xy[1] - 10 * scale : m.xy[1] + 26 * scale}
              textAnchor={m.kind === "aircraft" ? "start" : "middle"} fontSize={12 * scale} fontWeight={600} fill={m.kind === "sim" ? "var(--sim)" : "var(--map-device)"}
              paintOrder="stroke" stroke="var(--map-halo-stroke)" strokeWidth={3 * scale}>{m.kind === "phone" ? "Your device" : m.kind === "sim" ? "Simulated" : m.label.split(":")[0]}</text>
          </g>
        ))}
      </svg>
      <p className="rm-picked" aria-live="polite">
        {pickedStop ? (
          <>
            <strong>{pickedStop.name}</strong>
            {arriving.map((l) => <span key={`a${l.i}`}>Arrive by {(MODE_LABEL[l.mode] ?? l.mode).toLowerCase()} from {l.a!.name}{l.label ? ` (${l.label})` : ""}</span>)}
            {leaving.map((l) => <span key={`l${l.i}`}>Leave by {(MODE_LABEL[l.mode] ?? l.mode).toLowerCase()} to {l.b!.name}{l.label ? ` (${l.label})` : ""}</span>)}
            <button type="button" className="rm-clear" onClick={() => setPicked(null)}>Clear</button>
          </>
        ) : drawn.length ? <span className="text-ink-muted">Select a stop on the map to see its legs.</span> : null}
      </p>
      {modes.length > 0 && (
        <figcaption className="route-map-legend">
          {modes.map((m) => {
            const s = styleFor(m);
            return (
              <span key={m} className="inline-flex items-center gap-1.5">
                <svg width="26" height="8" aria-hidden><line x1="1" y1="4" x2="25" y2="4" stroke={s.stroke} strokeWidth="3" strokeDasharray={s.dash} strokeLinecap="round" /></svg>
                {MODE_LABEL[m] ?? m}
              </span>
            );
          })}
          <span className="rm-key"><span className="rm-key-dot rm-key-origin" aria-hidden />Start</span>
          <span className="rm-key"><span className="rm-key-dot rm-key-dest" aria-hidden />Destination</span>
          <span className="ml-auto text-ink-muted">Straight/curved lines show the order of stops, not the exact track.</span>
        </figcaption>
      )}
    </figure>
  );
}
