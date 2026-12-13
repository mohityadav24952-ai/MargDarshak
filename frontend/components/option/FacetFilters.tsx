"use client";
/** Bus filters from the facets actually returned (§4.13): OR within a field, AND across fields. */
import { Checkbox, CheckboxGroup, Label } from "react-aria-components";

type Facet = { field: string; values: { value: unknown; count: number; label?: string }[] };

const FIELD_LABEL: Record<string, string> = {
  ac: "AC",
  seat_types: "Seat type",
  berth_types: "Berth",
  layout: "Layout",
  coach_make: "Coach make",
  multi_axle: "Multi-axle",
  class_tier: "Class",
  operator_id: "Operator",
};

function valueText(field: string, v: unknown, label?: string): string {
  if (label) return label;
  if (typeof v === "boolean") return field === "ac" ? (v ? "AC" : "Non-AC") : v ? "Yes" : "No";
  return String(v).replace(/_/g, " ");
}

export function serializeFilters(sel: Record<string, string[]>): string {
  return Object.entries(sel)
    .filter(([, v]) => v.length)
    .map(([k, v]) => `${k}:${v.join(",")}`)
    .join(";");
}

export function FacetFilters({ facets, selected, onChange, note }: {
  facets: Facet[];
  selected: Record<string, string[]>;
  onChange: (s: Record<string, string[]>) => void;
  note?: string | null;
}) {
  if (!facets.length) return note ? <p className="text-sm text-ink-muted">{note}</p> : null;
  return (
    <div className="grid gap-3" role="group" aria-label="Filters">
      {facets.map((f) => (
        <CheckboxGroup
          key={f.field}
          value={selected[f.field] ?? []}
          onChange={(v) => onChange({ ...selected, [f.field]: v })}
          className="grid gap-1"
        >
          <Label className="text-sm font-medium">{FIELD_LABEL[f.field] ?? f.field}</Label>
          {f.values.map((v) => (
            <Checkbox key={String(v.value)} value={String(v.value).toLowerCase()} className="flex items-center gap-2 text-sm">
              {({ isSelected }) => (
                <>
                  <span aria-hidden className="inline-flex h-4 w-4 items-center justify-center rounded-[3px] border border-ink text-xs">{isSelected ? "✓" : ""}</span>
                  {valueText(f.field, v.value, v.label)} <span className="mono text-ink-muted">({v.count})</span>
                </>
              )}
            </Checkbox>
          ))}
        </CheckboxGroup>
      ))}
      <button className="justify-self-start text-sm underline" onClick={() => onChange({})}>Clear filters</button>
    </div>
  );
}
