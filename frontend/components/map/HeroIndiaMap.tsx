"use client";
/** Home hero map (D-023): India in relief with only what the traveller has chosen marked on it, at the coordinates
 * /locations returns. No route line and no vehicle before a search: there is no route yet. Tiers (lib/visual.ts):
 * the SVG relief always renders first; on the 3D tier the WebGL scene loads lazily and cross-fades in over it, and
 * if it fails the SVG simply stays. The text equivalent is the figure's label and caption. */
import { lazy, Suspense, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { MAP_H, MAP_W, project } from "@/lib/map/indiaGeo";
import { useLocationPoints } from "@/lib/api/hooks/locations";
import { mark3dFailed, useVisualTier } from "@/lib/visual";
import { ReliefBase } from "./IndiaRelief";
import type { MapMark } from "./IndiaMap3D";
import { useCompanion3dPlanned } from "@/components/companion/manifest";
import { useAppStore } from "@/lib/store";

const IndiaMap3D = lazy(() => import("./IndiaMap3D"));

export function HeroIndiaMap({ originId, destinationId }: { originId: string | null; destinationId: string | null }) {
  const ids = [originId, destinationId].filter((x): x is string => Boolean(x));
  const { points } = useLocationPoints(ids);
  const tier = useVisualTier();
  const reduce = (useReducedMotion() ?? false) || tier === "static";
  const [ready3d, setReady3d] = useState(false);
  const [failed, setFailed] = useState(false);
  const marks: MapMark[] = [
    originId && points[originId] ? { ...points[originId], role: "From" as const } : null,
    destinationId && points[destinationId] ? { ...points[destinationId], role: "To" as const } : null,
  ].filter((m): m is MapMark => Boolean(m));
  const described = marks.map((m) => `${m.role} ${m.name}`).join(", ");
  // One WebGL canvas per screen: a 3D companion on the home screen takes the canvas and the map stays SVG until
  // Rahii is composed into this scene (Rahii track R5, D-023). Wait for the manifest before starting the scene.
  const companion = useAppStore((s) => s.companion);
  const companion3d = useCompanion3dPlanned(tier === "3d", companion);
  const use3d = tier === "3d" && !failed && companion3d === false;

  return (
    <figure className="hero-map" data-tier={use3d ? "3d" : tier} aria-label={described ? `Map of India marking ${described}` : "Map of India"}>
      <div className={`hero-map-flat ${use3d && ready3d ? "is-hidden" : ""}`}>
        <svg viewBox={`-30 -20 ${MAP_W + 60} ${MAP_H + 80}`} className="block h-auto w-full" aria-hidden focusable="false">
          <ReliefBase unit={1.5} depthPx={12} />
          {marks.map((m, i) => {
            const [x, y] = project(m.lat, m.lon);
            const left = x > 620;
            const w = m.name.length * 15 + 40;
            return (
              <motion.g key={m.id} initial={reduce ? false : { opacity: 0, y: -16 }} animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: i * 0.12, ease: [0.22, 1, 0.36, 1] }}>
                <circle cx={x} cy={y} r="30" fill="#f0d08d" opacity="0.16" />
                <circle cx={x} cy={y} r="10" fill="#f2a24e" stroke="#1b1405" strokeWidth="3.5" />
                <g transform={`translate(${left ? x - 20 : x + 20} ${y - 22})`}>
                  <rect x={left ? -w : 0} y="-24" rx="20" height="42" width={w} fill="#0a1324" fillOpacity="0.92"
                    stroke="#dcb76c" strokeOpacity="0.75" strokeWidth="2" />
                  <text x={left ? -20 : 20} y="5" textAnchor={left ? "end" : "start"} fill="#f4ecdc" fontSize="25" fontWeight="600"
                    fontFamily="var(--font-sans)">{m.name}</text>
                </g>
              </motion.g>
            );
          })}
        </svg>
      </div>
      {use3d && (
        <Suspense fallback={null}>
          <div className={`hero-map-3d ${ready3d ? "is-ready" : ""}`}>
            <IndiaMap3D marks={marks} onReady={() => setReady3d(true)} onFail={() => { mark3dFailed(); setFailed(true); }} />
          </div>
        </Suspense>
      )}
      {described && <figcaption className="sr-only">{described}. Exact routes appear after you plan.</figcaption>}
    </figure>
  );
}
