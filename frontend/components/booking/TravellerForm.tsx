"use client";
/** Traveller details stay in our database only; never logged or sent to an AI model (§8). */
import { useState } from "react";
import { Button, Input, Label, TextField } from "react-aria-components";
import { useSaveTravellers } from "@/lib/api/hooks/journeys";
import { ErrorState } from "@/components/ui/ErrorState";

export function TravellerForm({ journeyId, passengers, complete }: { journeyId: string; passengers: number; complete: boolean }) {
  const [names, setNames] = useState<string[]>(() => Array.from({ length: passengers }, () => ""));
  const [open, setOpen] = useState(!complete);
  const m = useSaveTravellers(journeyId);
  if (!open)
    return (
      <p className="text-sm">
        Traveller details saved.{" "}
        <button className="underline" onClick={() => setOpen(true)}>Edit</button>
      </p>
    );
  const valid = names.every((n) => n.trim().length > 0);
  return (
    <form
      className="grid gap-2 rounded-[var(--radius-md)] border border-line bg-surface p-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) m.mutate(names.map((n) => ({ full_name: n.trim() })), { onSuccess: () => setOpen(false) });
      }}
    >
      <p className="font-medium">Traveller details</p>
      <p className="text-sm text-ink-muted">Names are used only for the booking. They are never shown to an AI model or written to logs.</p>
      {names.map((n, i) => (
        <TextField key={i} value={n} onChange={(v) => setNames((a) => a.map((x, k) => (k === i ? v : x)))} isRequired maxLength={120}>
          <Label className="text-sm">Traveller {i + 1} full name</Label>
          <Input className="w-full rounded-[var(--radius-sm)] border border-line px-2 py-1" autoComplete="name" />
        </TextField>
      ))}
      {m.isError && <ErrorState error={m.error} />}
      <div>
        <Button type="submit" isDisabled={!valid || m.isPending} className="rounded-[var(--radius-sm)] bg-teal px-3 py-1.5 text-surface disabled:opacity-50">
          {m.isPending ? "Saving…" : "Save travellers"}
        </Button>
      </div>
    </form>
  );
}
