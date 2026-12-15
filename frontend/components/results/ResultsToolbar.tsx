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
    <div className="results-toolbar">
      <p aria-live="polite" className="results-count">{count} {count === 1 ? "route" : "routes"}</p>
      <ToggleButtonGroup
        aria-label="Sort routes"
        selectionMode="single"
        disallowEmptySelection
        selectedKeys={[sort]}
        onSelectionChange={(k) => onSort([...k][0] as SortKey)}
        className="segmented"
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
            className="segmented-item"
          >
            {label}
          </ToggleButton>
        ))}
      </ToggleButtonGroup>
      {showSimToggle && (
        <Switch isSelected={hideSimulated} onChange={onHideSimulated} className="switch">
          <span aria-hidden className="switch-track"><span className="switch-thumb" /></span>
          Hide simulated
        </Switch>
      )}
    </div>
  );
}
