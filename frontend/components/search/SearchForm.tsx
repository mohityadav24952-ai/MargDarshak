"use client";
/** Structured search (form path, no LLM): requirements → search session → run (§3.2, §9.4). */
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Checkbox, CheckboxGroup, Label } from "react-aria-components";
import { LocationCombobox } from "./LocationCombobox";
import type { LocationSuggestion } from "@/lib/api/hooks/locations";
import { useStartSearch } from "@/lib/api/hooks/search";
import type { TripRequirementsInput } from "@/lib/api/types";
import { ErrorState } from "@/components/ui/ErrorState";
import { useAppStore } from "@/lib/store";

const FIELD_TEXT: Record<string, string> = {
  origin_id: "Choose where you start.",
  destination_id: "Choose where you are going.",
  depart_date: "Choose a travel date.",
  passengers: "Add at least one traveller.",
};
const CONFLICT_TEXT: Record<string, string> = {
  SAME_ORIGIN_DESTINATION: "Start and destination are the same place.",
  DEPART_DATE_IN_PAST: "The travel date is in the past.",
  DEPART_DATE_TOO_FAR: "The travel date is more than a year away.",
  RETURN_BEFORE_DEPART: "The return date is before the outbound date.",
  ARRIVE_BY_BEFORE_DEPARTURE: "The arrive-by time is before you leave.",
  CHILDREN_WITHOUT_ADULT: "Children need at least one adult.",
  UNKNOWN_ORIGIN_ID: "The start place is not in our list; pick it from the suggestions.",
  UNKNOWN_DESTINATION_ID: "The destination is not in our list; pick it from the suggestions.",
  EMPTY_DEPART_WINDOW: "The departure window is empty.",
};

function todayIST(offsetDays = 0): string {
  const d = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(d);
}

const input = "rounded-[var(--radius-sm)] border border-line bg-surface px-3 py-2";

export function SearchForm() {
  const router = useRouter();
  const start = useStartSearch();
  const setLast = useAppStore((s) => s.setLastSearchId);
  const [from, setFrom] = useState<LocationSuggestion | null>(null);
  const [to, setTo] = useState<LocationSuggestion | null>(null);
  const [date, setDate] = useState(todayIST(7));
  const [adults, setAdults] = useState(1);
  const [children, setChildren] = useState(0);
  const [budget, setBudget] = useState("");
  const [budgetHard, setBudgetHard] = useState(true);
  const [arriveBy, setArriveBy] = useState("");
  const [modes, setModes] = useState<string[]>(["FLIGHT", "TRAIN", "BUS"]);
  const [problems, setProblems] = useState<string[]>([]);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const req: TripRequirementsInput = {
      origin_id: from?.city_id ?? from?.id ?? null,
      destination_id: to?.city_id ?? to?.id ?? null,
      depart_date: date || null,
      passengers: { adults, children },
      budget_max_minor: budget ? Math.round(Number(budget) * 100) : null,
      arrive_by: arriveBy ? `${arriveBy}:00+05:30` : null,
      modes: modes as TripRequirementsInput["modes"],
      strictness: { budget: budgetHard ? "hard" : "preference", arrive_by: "hard", modes: "hard" },
    };
    start.mutate(
      { requirements: req },
      {
        onSuccess: ({ searchId, state, runId }) => {
          setLast(searchId);
          if (!runId) {
            setProblems([
              ...state.missing_fields.map((f) => FIELD_TEXT[f] ?? f),
              ...state.conflicts.map((c) => CONFLICT_TEXT[c] ?? c),
            ]);
            return;
          }
          router.push(`/plan/${searchId}?run=${runId}`);
        },
      },
    );
  }

  return (
    <form onSubmit={submit} aria-label="Search journeys" className="grid gap-4 rounded-[var(--radius-md)] border border-line bg-surface p-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <LocationCombobox label="From" value={from} onChange={setFrom} name="from" />
        <LocationCombobox label="To" value={to} onChange={setTo} name="to" />
      </div>
      <div className="grid gap-4 sm:grid-cols-4">
        <label className="flex flex-col gap-1 text-sm font-medium">
          Date
          <input type="date" required min={todayIST()} value={date} onChange={(e) => setDate(e.target.value)} className={input} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Adults
          <input type="number" min={0} max={9} value={adults} onChange={(e) => setAdults(Number(e.target.value))} className={input} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Children
          <input type="number" min={0} max={9} value={children} onChange={(e) => setChildren(Number(e.target.value))} className={input} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Budget per trip (₹, optional)
          <input type="number" min={1} inputMode="numeric" value={budget} onChange={(e) => setBudget(e.target.value)} className={input} />
        </label>
      </div>
      <details>
        <summary className="cursor-pointer text-sm">More options</summary>
        <div className="mt-3 grid gap-4 sm:grid-cols-3">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Arrive by (optional)
            <input type="datetime-local" value={arriveBy} onChange={(e) => setArriveBy(e.target.value)} className={input} />
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={budgetHard} onChange={(e) => setBudgetHard(e.target.checked)} />
            Budget is a hard limit
          </label>
          <CheckboxGroup value={modes} onChange={setModes} className="flex flex-col gap-1" isRequired>
            <Label className="text-sm font-medium">Modes</Label>
            {(["FLIGHT", "TRAIN", "BUS"] as const).map((m) => (
              <Checkbox key={m} value={m} className="flex items-center gap-2 text-sm">
                {({ isSelected }) => (
                  <>
                    <span aria-hidden className="inline-flex h-4 w-4 items-center justify-center rounded-[3px] border border-ink text-xs">
                      {isSelected ? "✓" : ""}
                    </span>
                    {m === "FLIGHT" ? "Flight" : m === "TRAIN" ? "Train" : "Bus"}
                  </>
                )}
              </Checkbox>
            ))}
          </CheckboxGroup>
        </div>
      </details>
      {problems.length > 0 && (
        <ul role="alert" className="list-disc rounded-[var(--radius-sm)] border border-warning p-3 pl-8 text-sm">
          {problems.map((p) => <li key={p}>{p}</li>)}
        </ul>
      )}
      {start.isError && <ErrorState error={start.error} />}
      <button type="submit" disabled={start.isPending} className="justify-self-start rounded-[var(--radius-sm)] bg-ink px-4 py-2 font-medium text-paper disabled:opacity-60">
        {start.isPending ? "Starting search…" : "Search routes"}
      </button>
    </form>
  );
}
