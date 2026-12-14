"use client";
/** Choose a travel companion (persisted in the app store). React Aria radio group: arrow keys move, visible focus. */
import { Radio, RadioGroup, Label } from "react-aria-components";
import { useAppStore, type CompanionId } from "@/lib/store";
import { COMPANION_INFO } from "@/lib/quotes";
import { CompanionArt } from "./CompanionArt";

const IDS: CompanionId[] = ["rahii", "panda", "meowchu"];

export function CompanionPicker({ compact = false }: { compact?: boolean }) {
  const companion = useAppStore((s) => s.companion);
  const setCompanion = useAppStore((s) => s.setCompanion);
  return (
    <RadioGroup value={companion} onChange={(v) => setCompanion(v as CompanionId)} orientation="horizontal" className="grid gap-2">
      <Label className={compact ? "sr-only" : "text-xs font-medium uppercase tracking-[0.08em] text-ink-muted"}>Travel companion</Label>
      <div className="flex gap-2">
        {IDS.map((id) => (
          <Radio key={id} value={id}
            className="group flex cursor-pointer items-center gap-2 rounded-full border border-line bg-surface/90 py-1 pl-1 pr-3 text-sm outline-none transition-colors data-[selected]:border-teal data-[selected]:bg-surface data-[focus-visible]:outline data-[focus-visible]:outline-2 data-[focus-visible]:outline-offset-2 data-[focus-visible]:outline-teal">
            <svg viewBox="8 6 104 74" width="30" height="22" aria-hidden focusable="false">
              <CompanionArt kind={id} state="idle" animate={false} />
            </svg>
            <span className="font-medium group-data-[selected]:text-teal">{COMPANION_INFO[id].name}</span>
          </Radio>
        ))}
      </div>
    </RadioGroup>
  );
}
