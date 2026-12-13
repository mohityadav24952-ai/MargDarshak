"use client";
import { Switch, ToggleButton, ToggleButtonGroup } from "react-aria-components";

export type SortKey = "rank" | "price" | "duration" | "depart";

export function ResultsToolbar({
  sort,
  onSort,
  hideSimulated,
  onHideSimulated,
  showSimToggle,
  count,
}: {
  sort: SortKey;
  onSort: (s: SortKey) => void;
  hideSimulated: boolean;
  onHideSimulated: (v: boolean) => void;
  showSimToggle: boolean;
  count: number;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p aria-live="polite" className="text-sm text-ink-muted">{count} options</p>
      <ToggleButtonGroup
        aria-label="Sort options"
        selectionMode="single"
        disallowEmptySelection
        selectedKeys={[sort]}
        onSelectionChange={(k) => onSort([...k][0] as SortKey)}
        className="flex gap-1"
      >
        {([
          ["rank", "Best"],
          ["price", "Price"],
          ["duration", "Duration"],
          ["depart", "Departure"],
        ] as const).map(([id, label]) => (
          <ToggleButton
            key={id}
            id={id}
            className="rounded-[var(--radius-sm)] border border-line px-2 py-1 text-sm data-[selected]:border-teal data-[selected]:text-teal data-[selected]:font-semibold"
          >
            {label}
          </ToggleButton>
        ))}
      </ToggleButtonGroup>
      {showSimToggle && (
        <Switch isSelected={hideSimulated} onChange={onHideSimulated} className="flex items-center gap-2 text-sm">
          <span aria-hidden className="inline-block h-4 w-7 rounded-full border border-teal data-[selected]:bg-teal" />
          Hide simulated
        </Switch>
      )}
    </div>
  );
}
