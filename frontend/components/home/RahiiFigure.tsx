"use client";
/** A quiet drawing of the original Rahii (RahiiSvg) for pages whose primary Rahii slot is elsewhere or absent:
 * no bubble, no clicks, aria-hidden, hidden with the Show setting and still with reduced movement (D-033). */
import { useEffect, useState } from "react";
import { RAHII_ENABLED } from "@/lib/features";

import { RahiiSvg } from "@/components/rahii/character/RahiiSvg";
import type { ExpressionId } from "@/components/rahii/engine/types";
import { SERVER_SNAPSHOT, useRahiiSnapshot } from "@/components/rahii/runtime";
import type { OutfitId } from "@/components/rahii/character/wardrobe";
import { outfitOf } from "@/components/rahii/useOutfit";

export function RahiiFigure({ size = 120, expression = "happy", className = "", outfitHint = null }: { size?: number; expression?: ExpressionId; className?: string; outfitHint?: OutfitId | null }) {
  const live = useRahiiSnapshot();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const snap = mounted ? live : SERVER_SNAPSHOT;
  if (!RAHII_ENABLED || snap.prefs.hidden) return null;
  return (
    <div className={`rahii-figure ${className}`} aria-hidden>
      <RahiiSvg expression={expression} size={size} outfit={outfitOf(snap, outfitHint)} paused={snap.hidden} reduced={snap.prefs.motion === "reduced"}
        blinkDelayMs={1800} dataAttrs={{ "data-rahii": "figure" }} />
    </div>
  );
}
