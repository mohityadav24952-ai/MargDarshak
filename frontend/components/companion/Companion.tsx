"use client";
/** One travel companion per screen (D-016 generalises DESIGN.md §9 "one Rahii"): the user's chosen character,
 * driven by useRahiiState. Decorative (aria-hidden) unless `announce`; surrounding aria-live text carries state.
 * A 3D model is used only when public/mascots/manifest.json lists a GLB for the character, the companion is
 * at least 72 px and reduced motion is off; otherwise, and while it loads or if it fails, the SVG renders. */
import { lazy, Suspense, useEffect, useState } from "react";
import { useReducedMotion } from "motion/react";
import { useAppStore, type CompanionId } from "@/lib/store";
import { POSES, type RahiiState } from "@/components/rahii/poses";
import { COMPANION_INFO } from "@/lib/quotes";
import { CompanionArt } from "./CompanionArt";
import { useMascotManifest } from "./manifest";
import { useVisualTier } from "@/lib/visual";

const Companion3D = lazy(() => import("./Companion3D"));

export function Companion({
  state = "idle",
  size = 72,
  kind,
  greet = false,
  announce = false,
  className,
}: {
  state?: RahiiState;
  size?: 40 | 72 | 120 | 180;
  kind?: CompanionId;
  greet?: boolean;
  announce?: boolean;
  className?: string;
}) {
  const chosen = useAppStore((s) => s.companion);
  const id = kind ?? chosen;
  const reduce = useReducedMotion() ?? false;
  const [wave, setWave] = useState(greet);
  useEffect(() => {
    if (!greet) return;
    setWave(true);
    const t = setTimeout(() => setWave(false), 2000);
    return () => clearTimeout(t);
  }, [greet, id]);
  const still = useVisualTier() === "static";
  const manifest = useMascotManifest(size >= 72 && !reduce && !still); // one small canvas per screen; 40 px stays SVG
  const model = manifest?.[id];
  const label = `${COMPANION_INFO[id].name}: ${POSES[state].label.replace(/^Rahii /, "")}`;
  const svg = (
    <svg viewBox="0 0 120 140" width={size} height={(size * 140) / 120} className={className}
      role={announce ? "img" : undefined} aria-label={announce ? label : undefined} aria-hidden={announce ? undefined : true}
      focusable="false" data-companion={id} data-companion-state={state}>
      <CompanionArt kind={id} state={state} wave={wave} animate />
    </svg>
  );
  if (model?.glb) {
    return (
      <Suspense fallback={svg}>
        <Companion3D model={model} state={state} wave={wave} size={size} fallback={svg} label={announce ? label : undefined} className={className} />
      </Suspense>
    );
  }
  return svg;
}
