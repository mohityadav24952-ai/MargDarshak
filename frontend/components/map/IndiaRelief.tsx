"use client";
/** Raised relief rendering of India (D-023), the 2D / still tier of the hero map. Geometry: the existing Natural
 * Earth India-POV outline and equirectangular projection (lib/map/indiaGeo.ts), never reshaped. Surface: Natural
 * Earth 1:50m "cross-blended hypsometric tints with shaded relief" (public domain), cropped to exactly the map's
 * lon/lat box by scripts/crop-india-relief.py so terrain and outline coincide. Depth: offset copies of the outline
 * (the cliff); light: a warm wash from the north-west and a controlled gold coastline. Decorative (aria-hidden). */
import { useId } from "react";
import { INDIA_PATH, MAP_H, MAP_W } from "@/lib/map/indiaGeo";

export const RELIEF_TEXTURE = "/maps/india-relief.webp";

/** `unit` = SVG user units per screen pixel, so depth and line widths stay constant on screen at any size. */
export function ReliefBase({ unit = 1, depthPx = 12 }: { unit?: number; depthPx?: number }) {
  const raw = useId().replace(/:/g, "");
  const id = (s: string) => `${raw}-${s}`;
  const layers = 8;
  const step = (depthPx * unit) / layers;
  return (
    <g aria-hidden>
      <defs>
        <path id={id("india")} d={INDIA_PATH} />
        <clipPath id={id("clip")}><use href={`#${id("india")}`} /></clipPath>
        <linearGradient id={id("cliff")} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#b08440" />
          <stop offset="0.5" stopColor="#6e4f22" />
          <stop offset="1" stopColor="#2b1e0c" />
        </linearGradient>
        {/* low sun from the north-west; the south-east falls into evening shade */}
        <linearGradient id={id("light")} x1="0.1" y1="0" x2="0.9" y2="1">
          <stop offset="0" stopColor="#ffe2a8" stopOpacity="0.16" />
          <stop offset="0.45" stopColor="#ffe2a8" stopOpacity="0" />
          <stop offset="0.75" stopColor="#0a1324" stopOpacity="0.18" />
          <stop offset="1" stopColor="#0a1324" stopOpacity="0.42" />
        </linearGradient>
        <filter id={id("glow")} x="-10%" y="-10%" width="120%" height="120%">
          <feGaussianBlur stdDeviation={6 * unit} />
        </filter>
        <filter id={id("shadow")} x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation={18 * unit} />
        </filter>
      </defs>
      {/* cast shadow on the sea */}
      <use href={`#${id("india")}`} transform={`translate(${10 * unit} ${(depthPx + 14) * unit})`} fill="#01040b" opacity="0.7"
        filter={`url(#${id("shadow")})`} />
      {/* cliff: offset copies, darkest at the bottom */}
      {Array.from({ length: layers }, (_, k) => layers - k).map((k) => (
        <use key={k} href={`#${id("india")}`} transform={`translate(0 ${k * step})`}
          fill={`url(#${id("cliff")})`} stroke="#e2b56a" strokeOpacity={k === layers ? 0.55 : 0.06} strokeWidth={1 * unit} />
      ))}
      <use href={`#${id("india")}`} fill="#3b5a35" />
      <g clipPath={`url(#${id("clip")})`}>
        <image href={RELIEF_TEXTURE} x="0" y="0" width={MAP_W} height={MAP_H} preserveAspectRatio="none" />
        <rect x="0" y="0" width={MAP_W} height={MAP_H} fill={`url(#${id("light")})`} />
      </g>
      <use href={`#${id("india")}`} fill="none" stroke="#f0c77c" strokeOpacity="0.6" strokeWidth={7 * unit} filter={`url(#${id("glow")})`} />
      <use href={`#${id("india")}`} fill="none" stroke="#f6d999" strokeWidth={1.3 * unit} strokeLinejoin="round" />
    </g>
  );
}
