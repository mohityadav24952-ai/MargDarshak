"use client";
/** The home page's second, quiet appearance of Rahii: the same original character (RahiiSvg), drawn only.
 * It speaks no bubble, owns no announcement and takes no clicks, so the hero keeps the one primary Rahii slot
 * (D-024). It follows the Show and Movement settings: hidden with Rahii, still when movement is reduced. */
import { useEffect, useState } from "react";
import { RAHII_ENABLED } from "@/lib/features";

import { Ledge } from "@/components/heritage/Ledge";
import { RahiiSvg } from "@/components/rahii/character/RahiiSvg";
import { SERVER_SNAPSHOT, useRahiiSnapshot } from "@/components/rahii/runtime";
import { outfitOf } from "@/components/rahii/useOutfit";
import { summonRahii } from "@/components/home/HeroCompanion";

export function RahiiCompanion() {
  return RAHII_ENABLED ? <RahiiCompanionOn /> : null;
}

function RahiiCompanionOn() {
  const live = useRahiiSnapshot();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const snap = mounted ? live : SERVER_SNAPSHOT;
  return (
    <section className="companion-card" aria-labelledby="companion-h">
      {!snap.prefs.hidden && (
        <div className="companion-art" aria-hidden>
          <RahiiSvg expression="happy" size={150} outfit={outfitOf(snap)} paused={snap.hidden} reduced={snap.prefs.motion === "reduced"}
            blinkDelayMs={2600} dataAttrs={{ "data-rahii": "signature" }} />
          <Ledge className="companion-ledge" />
        </div>
      )}
      <div className="companion-copy">
        <h2 id="companion-h" className="companion-name">Rahii</h2>
        <p className="companion-line">Your travel companion for every journey!</p>
        {snap.prefs.hidden ? (
          <>
            <p className="companion-note">Rahii is resting until you call. Rahii reacts to your searches and bookings, wears a
              travel outfit for the trip, and can be hidden again at any time.</p>
            <button type="button" className="invite-btn" onClick={summonRahii}>Meet Rahii</button>
          </>
        ) : (
          <p className="companion-note">Rahii reacts to your searches and bookings. You can hide Rahii, change its outfit or turn
            off its speech and movement at the bottom of the page.</p>
        )}
      </div>
    </section>
  );
}
