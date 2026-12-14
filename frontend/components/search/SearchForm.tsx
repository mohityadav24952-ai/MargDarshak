"use client";
/** Journey planner (form path, no LLM): requirements → search session → run (§3.2, §9.4). Editorial planner
 * bar (DESIGN.md + D-016): From ⇄ To · Date · Travellers · Plan, then Budget · Comfort · Arrive by · Modes.
 * Reports the chosen route upward so the hero, backdrop and companion can follow it. */
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, Checkbox, CheckboxGroup, Label } from "react-aria-components";
import { ArrowsLeftRight, ArrowRight, Minus, Plus } from "@phosphor-icons/react";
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
const COMFORT: { id: TripRequirementsInput["comfort"]; label: string }[] = [
  { id: "budget", label: "Budget" },
  { id: "balanced", label: "Moderate" },
  { id: "comfort", label: "Comfort" },
];

function todayIST(offsetDays = 0): string {
  const d = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(d);
}

export type PlannerRoute = { from: LocationSuggestion | null; to: LocationSuggestion | null; travellers: number };

function Stepper({ label, value, min, onChange }: { label: string; value: number; min: number; onChange: (n: number) => void }) {
  return (
    <div className="flex items-center justify-between gap-2" role="group" aria-label={label}>
      <span className="text-sm">{label}</span>
      <span className="flex items-center gap-1">
        <Button aria-label={`Fewer ${label.toLowerCase()}`} isDisabled={value <= min} onPress={() => onChange(value - 1)} className="step-btn"><Minus size={14} /></Button>
        <output aria-live="polite" className="mono w-5 text-center">{value}</output>
        <Button aria-label={`More ${label.toLowerCase()}`} isDisabled={value >= 9} onPress={() => onChange(value + 1)} className="step-btn"><Plus size={14} /></Button>
      </span>
    </div>
  );
}

export function SearchForm({ onRouteChange }: { onRouteChange?: (r: PlannerRoute) => void }) {
  const router = useRouter();
  const start = useStartSearch();
  const setLast = useAppStore((s) => s.setLastSearchId);
  const setDestination = useAppStore((s) => s.setDestination);
  const [from, setFrom] = useState<LocationSuggestion | null>(null);
  const [to, setTo] = useState<LocationSuggestion | null>(null);
  const [date, setDate] = useState(todayIST(7));
  const [adults, setAdults] = useState(1);
  const [children, setChildren] = useState(0);
  const [budget, setBudget] = useState("");
  const [budgetHard, setBudgetHard] = useState(true);
  const [comfort, setComfort] = useState<TripRequirementsInput["comfort"]>("balanced");
  const [arriveBy, setArriveBy] = useState("");
  const [modes, setModes] = useState<string[]>(["FLIGHT", "TRAIN", "BUS"]);
  const [problems, setProblems] = useState<string[]>([]);
  const [swapKey, setSwapKey] = useState(0);

  useEffect(() => {
    onRouteChange?.({ from, to, travellers: adults + children });
    setDestination(to ? { id: to.city_id ?? to.id, name: to.city_name ?? to.name } : null);
  }, [from, to, adults, children, onRouteChange, setDestination]);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const req: TripRequirementsInput = {
      origin_id: from?.city_id ?? from?.id ?? null,
      destination_id: to?.city_id ?? to?.id ?? null,
      depart_date: date || null,
      passengers: { adults, children },
      budget_max_minor: budget ? Math.round(Number(budget) * 100) : null,
      arrive_by: arriveBy ? `${arriveBy}:00+05:30` : null,
      comfort,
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

  const travellers = adults + children;
  return (
    <form onSubmit={submit} aria-label="Plan a journey" className="planner">
      <div className="planner-row">
        <div className="planner-cell planner-place" key={`f${swapKey}`}>
          <LocationCombobox variant="planner" label="From" value={from} onChange={setFrom} name="from" placeholder="Where from?" />
        </div>
        <Button aria-label="Swap start and destination" className="swap-btn" isDisabled={!from && !to}
          onPress={() => { setFrom(to); setTo(from); setSwapKey((k) => k + 1); }}>
          <ArrowsLeftRight size={16} />
        </Button>
        <div className="planner-cell planner-place" key={`t${swapKey}`}>
          <LocationCombobox variant="planner" label="To" value={to} onChange={setTo} name="to" placeholder="Where to?" />
        </div>
        <label className="planner-cell planner-field">
          <span className="planner-label">Date</span>
          <input type="date" required min={todayIST()} value={date} onChange={(e) => setDate(e.target.value)} className="planner-input" />
        </label>
        <details className="planner-cell planner-field travellers">
          <summary>
            <span className="planner-label">Travellers</span>
            <span className="planner-input block">{travellers} {travellers === 1 ? "traveller" : "travellers"}</span>
          </summary>
          <div className="travellers-pop">
            <Stepper label="Adults" value={adults} min={0} onChange={setAdults} />
            <Stepper label="Children" value={children} min={0} onChange={setChildren} />
          </div>
        </details>
        <button type="submit" disabled={start.isPending} className="plan-btn">
          {start.isPending ? "Starting…" : "Plan journey"} <ArrowRight size={16} aria-hidden />
        </button>
      </div>
      <div className="planner-sub">
        <label className="sub-field">
          <span>Budget ₹</span>
          <input type="number" min={1} inputMode="numeric" placeholder="Any" value={budget} onChange={(e) => setBudget(e.target.value)} />
        </label>
        <label className="sub-field">
          <span>Comfort</span>
          <select value={comfort} onChange={(e) => setComfort(e.target.value as TripRequirementsInput["comfort"])}>
            {COMFORT.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>
        </label>
        <details className="sub-more">
          <summary>More options</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <label className="flex flex-col gap-1 text-sm font-medium">
              Arrive by (optional)
              <input type="datetime-local" value={arriveBy} onChange={(e) => setArriveBy(e.target.value)} className="field" />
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
      </div>
      {problems.length > 0 && (
        <ul role="alert" className="mx-4 mb-3 list-disc rounded-[var(--radius-sm)] border border-warning p-3 pl-8 text-sm">
          {problems.map((p) => <li key={p}>{p}</li>)}
        </ul>
      )}
      {start.isError && <div className="px-4 pb-3"><ErrorState error={start.error} /></div>}
    </form>
  );
}
