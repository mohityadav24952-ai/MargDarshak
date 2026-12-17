"use client";
/** The visual mode switch (D-035, D-037): a sliding pill. Journal (Minimalist) or Afterglow (Cinematic). A React
 * Aria radio group, so arrows, Tab and screen readers work; changing it re-themes the page in place. */
import { Radio, RadioGroup, Label } from "react-aria-components";
import { BookOpenText, MoonStars } from "@phosphor-icons/react";
import { setLook, useLook, type Look } from "@/lib/look";

export function LookSwitch() {
  const look = useLook();
  return (
    <div className="look-bar">
      <RadioGroup value={look} onChange={(v) => setLook(v as Look)} orientation="horizontal" className="look-switch" data-look-value={look}>
        <Label className="look-label">Look</Label>
        <span className="look-track">
          <span className="look-thumb" aria-hidden />
          <Radio value="minimal" className="look-opt"><BookOpenText aria-hidden size={16} weight="duotone" />Minimalist</Radio>
          <Radio value="cinematic" className="look-opt"><MoonStars aria-hidden size={16} weight="duotone" />Cinematic</Radio>
        </span>
      </RadioGroup>
    </div>
  );
}
