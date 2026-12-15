"use client";
/** Visual quality setting (D-023, lib/visual.ts). Automatic follows the device once per session; Cinematic asks for
 * the 3D scene; Standard keeps drawn scenery; Still turns animation off everywhere. */
import { useAppStore, type VisualPref } from "@/lib/store";

const OPTIONS: { id: VisualPref; label: string }[] = [
  { id: "auto", label: "Automatic" },
  { id: "3d", label: "Cinematic 3D" },
  { id: "2d", label: "Standard" },
  { id: "still", label: "Still (no motion)" },
];

export function VisualSetting() {
  const pref = useAppStore((s) => s.visualPref);
  const set = useAppStore((s) => s.setVisualPref);
  return (
    <label className="visual-setting">
      <span>Visuals</span>
      <select value={pref} onChange={(e) => set(e.target.value as VisualPref)}>
        {OPTIONS.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
      </select>
    </label>
  );
}
