"use client";
/** A return search session arrives with origin/destination swapped; the user picks the date and searches. */
import { useState } from "react";
import { Button } from "react-aria-components";
import { useStartSearch } from "@/lib/api/hooks/search";
import type { TripRequirements } from "@/lib/api/types";
import { ErrorState } from "@/components/ui/ErrorState";

export function ReturnDateForm({ searchId, req, onStarted }: { searchId: string; req: TripRequirements; onStarted: (runId: string) => void }) {
  const [date, setDate] = useState(req.depart_date ?? "");
  const start = useStartSearch();
  return (
    <form
      className="flex flex-wrap items-end gap-2 rounded-[var(--radius-md)] border border-line bg-surface p-3"
      onSubmit={(e) => {
        e.preventDefault();
        start.mutate(
          { searchId, requirements: { ...req, depart_date: date } },
          { onSuccess: (r) => r.runId && onStarted(r.runId) },
        );
      }}
    >
      <label className="grid text-sm">
        Return date
        <input type="date" required value={date} onChange={(e) => setDate(e.target.value)} className="rounded-[var(--radius-sm)] border border-line px-2 py-1" />
      </label>
      <Button type="submit" isDisabled={!date || start.isPending} className="rounded-[var(--radius-sm)] bg-teal px-3 py-1.5 text-surface disabled:opacity-50">
        {start.isPending ? "Searching…" : "Search return"}
      </Button>
      {start.data && !start.data.runId && <p role="alert" className="text-sm text-danger">Check the date: {[...start.data.state.missing_fields, ...start.data.state.conflicts].join(", ")}</p>}
      {start.isError && <ErrorState error={start.error} />}
    </form>
  );
}
