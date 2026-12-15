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
      <p className="flex flex-wrap items-center gap-3 text-sm">
        <span className="status-pill" data-tone="ok">Saved</span>
        Traveller details are saved for this journey.
        <button type="button" className="btn btn-quiet" onClick={() => setOpen(true)}>Edit</button>
      </p>
    );
  const valid = names.every((n) => n.trim().length > 0);
  return (
    <form
      className="form-card"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) m.mutate(names.map((n) => ({ full_name: n.trim() })), { onSuccess: () => setOpen(false) });
      }}
    >
            <p className="text-sm text-ink-muted">Names are used only for the booking. They are never shown to an AI model or written to logs.</p>
      {names.map((n, i) => (
        <TextField key={i} value={n} onChange={(v) => setNames((a) => a.map((x, k) => (k === i ? v : x)))} isRequired maxLength={120}>
          <Label className="field-label">Traveller {i + 1}: full name, as on the ID</Label>
          <Input className="field-input" autoComplete={i === 0 ? "name" : "off"} />
        </TextField>
      ))}
      {m.isError && <ErrorState error={m.error} />}
      <div>
        <Button type="submit" isDisabled={!valid || m.isPending} className="btn btn-primary">
          {m.isPending ? "Saving…" : "Save travellers"}
        </Button>
      </div>
    </form>
  );
}
