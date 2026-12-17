"use client";
/** Rahii preferences in the footer (D-024): show or hide Rahii, speech bubbles, and Rahii's movement. Stored in
 * localStorage ("rahii:v1"). Hiding Rahii never hides information: every screen says the same facts in its text. */
import { useEffect, useState } from "react";
import { RAHII_ENABLED } from "@/lib/features";

import { rahiiStore, useRahiiSnapshot } from "./runtime";
import { OUTFITS, OUTFIT_LABEL } from "./character/wardrobe.ts";
import type { OutfitPref } from "./engine/outfit.ts";

export function RahiiSettings() {
  return RAHII_ENABLED ? <RahiiSettingsOn /> : null;
}

function RahiiSettingsOn() {
  const { prefs } = useRahiiSnapshot();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  if (!mounted) return null;
  const s = rahiiStore();
  return (
    <fieldset className="rahii-settings">
      <legend className="sr-only">Rahii, the travel companion</legend>
      <span aria-hidden>Rahii</span>
      <label><input type="checkbox" checked={!prefs.hidden} onChange={(e) => s.setPrefs({ hidden: !e.target.checked })} /> Show</label>
      <label><input type="checkbox" checked={prefs.speech} disabled={prefs.hidden} onChange={(e) => s.setPrefs({ speech: e.target.checked })} /> Speech</label>
      <label><input type="checkbox" checked={prefs.motion === "full"} disabled={prefs.hidden} onChange={(e) => s.setPrefs({ motion: e.target.checked ? "full" : "reduced" })} /> Movement</label>
      <label>Outfit{" "}
        <select value={prefs.outfit ?? "auto"} disabled={prefs.hidden} onChange={(e) => s.setPrefs({ outfit: e.target.value as OutfitPref })}>
          <option value="auto">Automatic</option>
          {OUTFITS.map((o) => <option key={o} value={o}>{OUTFIT_LABEL[o]}</option>)}
        </select>
      </label>
    </fieldset>
  );
}
