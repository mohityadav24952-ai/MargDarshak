"use client";
/** The visual mode switch under the mode notice (D-035): a two-option radio group, keyboard and screen-reader
 * friendly. Changing it re-themes the page in place; no navigation, no state lost. */
import { Radio, RadioGroup, Label } from "react-aria-components";
import { FilmStrip, Square } from "@phosphor-icons/react";
import { setLook, useLook, type Look } from "@/lib/look";

export function LookSwitch() {
  const look = useLook();
  return (
    <div className="look-bar">
      <RadioGroup value={look} onChange={(v) => setLook(v as Look)} orientation="horizontal" className="look-switch">
        <Label className="look-label">Look</Label>
        <Radio value="minimal" className="look-opt"><Square aria-hidden size={15} />Minimalist</Radio>
        <Radio value="cinematic" className="look-opt"><FilmStrip aria-hidden size={15} />Cinematic</Radio>
      </RadioGroup>
    </div>
  );
}
