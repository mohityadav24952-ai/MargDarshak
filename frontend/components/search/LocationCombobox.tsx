"use client";
/** Accessible autocomplete (React Aria ComboBox): kind, code and state per row; keyboard navigable. */
import { useState } from "react";
import { ComboBox, Input, Label, ListBox, ListBoxItem, Popover, Text } from "react-aria-components";
import { useLocationSearch, type LocationSuggestion } from "@/lib/api/hooks/locations";

const KIND_LABEL: Record<LocationSuggestion["kind"], string> = {
  city: "City",
  airport: "Airport",
  rail_station: "Station",
  bus_point: "Bus stand",
};

export function LocationCombobox({
  label,
  value,
  onChange,
  name,
  variant = "plain",
  placeholder = "City, station or airport",
}: {
  label: string;
  value: LocationSuggestion | null;
  onChange: (v: LocationSuggestion | null) => void;
  name?: string;
  variant?: "plain" | "planner";
  placeholder?: string;
}) {
  const planner = variant === "planner";
  const [input, setInput] = useState(value?.name ?? "");
  const q = useLocationSearch(input === value?.name ? "" : input);
  // Keep the chosen place in the collection: if it drops out, React Aria clears the field on blur.
  const found = q.data ?? [];
  const items = value && !found.some((i) => i.id === value.id) ? [value, ...found] : found;
  return (
    <ComboBox
      name={name}
      inputValue={input}
      onInputChange={setInput}
      items={items}
      selectedKey={value?.id ?? null}
      onSelectionChange={(key) => {
        const picked = items.find((i) => i.id === key) ?? null;
        onChange(picked);
        if (picked) setInput(picked.name);
      }}
      menuTrigger="input"
      allowsEmptyCollection
      className={planner ? "planner-field" : "flex flex-col gap-1"}
    >
      <Label className={planner ? "planner-label" : "text-sm font-medium"}>{label}</Label>
      <Input className={planner ? "planner-input" : "rounded-[var(--radius-sm)] border border-line bg-surface px-3 py-2"} placeholder={placeholder} />
      <Popover className="w-[--trigger-width] rounded-[var(--radius-md)] border border-line bg-surface shadow-md">
        <ListBox className="max-h-80 overflow-auto p-1" renderEmptyState={() => (
          <p className="p-2 text-sm text-ink-muted">{q.isFetching ? "Searching…" : q.isError ? "Search failed, keep typing to retry." : "No matching places."}</p>
        )}>
          {(item: LocationSuggestion) => (
            <ListBoxItem
              id={item.id}
              textValue={item.name}
              className={`flex cursor-pointer items-baseline gap-2 rounded-[var(--radius-sm)] px-2 py-1.5 outline-none data-[focused]:bg-surface-2 ${item.kind === "city" ? "" : "pl-6"}`}
            >
              <span className="text-xs text-ink-muted w-16 shrink-0">{KIND_LABEL[item.kind]}</span>
              <Text slot="label" className="flex-1">{item.name}</Text>
              {item.code && <span className="mono text-xs">{item.code}</span>}
              <Text slot="description" className="text-xs text-ink-muted">{item.state ?? item.city_name ?? ""}</Text>
            </ListBoxItem>
          )}
        </ListBox>
      </Popover>
    </ComboBox>
  );
}
