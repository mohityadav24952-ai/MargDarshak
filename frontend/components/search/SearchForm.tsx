"use client";
/** Journey planner (form path, no LLM): requirements → search session → run (§3.2, §9.4). Cinematic planner bar
 * (D-023): From ⇄ To · Date · Travellers · Budget · Comfort · Plan journey, then More options (arrive by, hard
 * budget, modes). Checked with zod before anything is sent; the backend still validates and its missing-field and
 * conflict codes are shown in the same place. Reports the chosen route upward for the hero map and companion. */
import { useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";
import { z } from "zod";
import { Button, Checkbox, CheckboxGroup, Label } from "react-aria-components";
import {
  ArrowsLeftRight, ArrowRight, CalendarBlank, CurrencyInr, MapPin, MapPinLine, Minus, Plus, Sparkle, Users,
} from "@phosphor-icons/react";
import { LocationCombobox } from "./LocationCombobox";
import type { LocationSuggestion } from "@/lib/api/hooks/locations";
import { useStartSearch } from "@/lib/api/hooks/search";
import { useBusyNotice } from "@/lib/busy";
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
const MODES = [
  { id: "FLIGHT", label: "Flight" },
  { id: "TRAIN", label: "Train" },
  { id: "BUS", label: "Bus" },
] as const;

function todayIST(offsetDays = 0): string {
  const d = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(d);
}

/** Client-side checks (same wording as the backend's codes); the backend remains the authority. */
const PlanInput = z
  .object({
    originId: z.string({ error: "Choose where you start from the suggestions." }),
    destinationId: z.string({ error: "Choose where you are going from the suggestions." }),
    date: z
      .string()
      .regex(/^\d{4}-\d{2}-\d{2}$/, "Choose a travel date.")
      .refine((d) => d >= todayIST(), CONFLICT_TEXT.DEPART_DATE_IN_PAST),
    adults: z.number().int().min(0).max(9),
    children: z.number().int().min(0).max(9),
    budget: z.string().refine((v) => v === "" || (Number.isFinite(Number(v)) && Number(v) > 0), "Budget must be a positive amount in rupees."),
    modes: z.array(z.string()).min(1, "Choose at least one way to travel."),
  })
  .refine((v) => v.adults + v.children >= 1, { message: FIELD_TEXT.passengers, path: ["adults"] })
  .refine((v) => v.children === 0 || v.adults > 0, { message: CONFLICT_TEXT.CHILDREN_WITHOUT_ADULT, path: ["adults"] })
  .refine((v) => v.originId !== v.destinationId, { message: CONFLICT_TEXT.SAME_ORIGIN_DESTINATION, path: ["destinationId"] });

type FieldKey = "originId" | "destinationId" | "date" | "adults" | "budget" | "modes";

export type PlannerRoute = { from: LocationSuggestion | null; to: LocationSuggestion | null; travellers: number };

function Stepper({ label, value, min, onChange }: { label: string; value: number; min: number; onChange: (n: number) => void }) {
  return (
    <div className="flex items-center justify-between gap-2" role="group" aria-label={label}>
      <span className="text-sm">{label}</span>
      <span className="flex items-center gap-1">
        <Button aria-label={`Fewer ${label.toLowerCase()}`} isDisabled={value <= min} onPress={() => onChange(value - 1)} className="step-btn"><Minus size={14} /></Button>
        <output aria-live="polite" className="w-6 text-center font-semibold tabular-nums">{value}</output>
        <Button aria-label={`More ${label.toLowerCase()}`} isDisabled={value >= 9} onPress={() => onChange(value + 1)} className="step-btn"><Plus size={14} /></Button>
      </span>
    </div>
  );
}

/** `prefill` sets the destination (and, from a quick route, the origin) from outside; a new `key` applies it again. */
export type PlannerPrefill = { to: LocationSuggestion; from?: LocationSuggestion; key: number };

export function SearchForm({ onRouteChange, prefill = null, submitLabel = "Plan journey" }: {
  onRouteChange?: (r: PlannerRoute) => void; prefill?: PlannerPrefill | null; submitLabel?: string;
}) {
  const router = useRouter();
  const start = useStartSearch();
  // Stays up from the click until the plan page replaces this form (the route change can take a moment).
  const [opening, setOpening] = useState(false);
  useBusyNotice("search-start", start.isPending || opening ? {
    kind: "starting",
    title: "Starting your search",
    body: "Saving your trip details. Your journey plan opens in a moment.",
  } : null);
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
  const [invalid, setInvalid] = useState<Set<FieldKey>>(new Set());
  const [swapKey, setSwapKey] = useState(0);
  const problemsId = useId();

  useEffect(() => {
    if (!prefill) return;
    setTo(prefill.to);
    if (prefill.from) setFrom(prefill.from);
    setSwapKey((k) => k + 1); // remount the comboboxes so the field shows the new value
  }, [prefill]);

  useEffect(() => {
    onRouteChange?.({ from, to, travellers: adults + children });
    setDestination(to ? { id: to.city_id ?? to.id, name: to.city_name ?? to.name } : null);
  }, [from, to, adults, children, onRouteChange, setDestination]);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const checked = PlanInput.safeParse({
      originId: from?.city_id ?? from?.id, destinationId: to?.city_id ?? to?.id, date, adults, children, budget, modes,
    });
    if (!checked.success) {
      const issues = checked.error.issues;
      setProblems([...new Set(issues.map((i) => i.message))]);
      setInvalid(new Set(issues.map((i) => i.path[0] as FieldKey)));
      return;
    }
    setProblems([]);
    setInvalid(new Set());
    const req: TripRequirementsInput = {
      origin_id: checked.data.originId,
      destination_id: checked.data.destinationId,
      depart_date: date,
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
          setOpening(true);
          router.push(`/plan/${searchId}?run=${runId}`);
        },
      },
    );
  }

  const bad = (k: FieldKey) => (invalid.has(k) ? { "data-invalid": true, "aria-describedby": problemsId } : {});
  const travellers = adults + children;
  return (
    <form onSubmit={submit} aria-label="Plan a journey" className="planner" noValidate>
      <div className="planner-row">
        <div className="planner-places">
        <div className="planner-cell planner-place" key={`f${swapKey}`} {...bad("originId")}>
          <MapPin aria-hidden size={20} className="planner-icon" />
          <LocationCombobox variant="planner" label="From" value={from} onChange={setFrom} name="from" placeholder="City, station or airport" />
        </div>
        <Button aria-label="Swap start and destination" className="swap-btn" isDisabled={!from && !to}
          onPress={() => { setFrom(to); setTo(from); setSwapKey((k) => k + 1); }}>
          <ArrowsLeftRight size={16} />
        </Button>
        <div className="planner-cell planner-place" key={`t${swapKey}`} {...bad("destinationId")}>
          <MapPinLine aria-hidden size={20} className="planner-icon" />
          <LocationCombobox variant="planner" label="To" value={to} onChange={setTo} name="to" placeholder="Where are you going?" />
        </div>
        </div>
        <label className="planner-cell cell-date" {...bad("date")}>
          <CalendarBlank aria-hidden size={20} className="planner-icon" />
          <span className="planner-field">
            <span className="planner-label">Date</span>
            <input type="date" required min={todayIST()} value={date} onChange={(e) => setDate(e.target.value)} className="planner-input" />
          </span>
        </label>
        <details className="planner-cell cell-trav travellers" {...bad("adults")}>
          <summary aria-label={`Travellers: ${travellers}`}>
            <Users aria-hidden size={20} className="planner-icon" />
            <span className="planner-field">
              <span className="planner-label">Travellers</span>
              <span className="planner-input">{travellers} {travellers === 1 ? "traveller" : "travellers"}</span>
            </span>
          </summary>
          <div className="travellers-pop">
            <Stepper label="Adults" value={adults} min={0} onChange={setAdults} />
            <Stepper label="Children" value={children} min={0} onChange={setChildren} />
          </div>
        </details>
        <label className="planner-cell cell-budget" {...bad("budget")}>
          <CurrencyInr aria-hidden size={20} className="planner-icon" />
          <span className="planner-field">
            <span className="planner-label">Budget (₹, total)</span>
            <input type="number" min={1} step={100} inputMode="numeric" placeholder="Any budget" value={budget}
              onChange={(e) => setBudget(e.target.value)} className="planner-input" />
          </span>
        </label>
        <label className="planner-cell cell-comfort">
          <Sparkle aria-hidden size={20} className="planner-icon" />
          <span className="planner-field">
            <span className="planner-label">Comfort</span>
            <select value={comfort} onChange={(e) => setComfort(e.target.value as TripRequirementsInput["comfort"])} className="planner-input planner-select">
              {COMFORT.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
            </select>
          </span>
        </label>
        <button type="submit" disabled={start.isPending} className="plan-btn">
          {start.isPending ? "Starting…" : submitLabel} <ArrowRight size={18} aria-hidden />
        </button>
      </div>
      <details className="planner-more" {...bad("modes")}>
        <summary>More options: arrive by, budget limit, ways to travel</summary>
        <div className="planner-more-body">
          <label className="more-field">
            <span>Arrive by (optional)</span>
            <input type="datetime-local" value={arriveBy} onChange={(e) => setArriveBy(e.target.value)} className="field" />
          </label>
          <label className="more-check">
            <input type="checkbox" checked={budgetHard} onChange={(e) => setBudgetHard(e.target.checked)} />
            Treat the budget as a hard limit
          </label>
          <CheckboxGroup value={modes} onChange={setModes} className="more-modes" isRequired>
            <Label className="more-label">Ways to travel</Label>
            <div className="flex flex-wrap gap-2">
              {MODES.map((m) => (
                <Checkbox key={m.id} value={m.id} className="mode-chip">
                  {({ isSelected }) => (
                    <>
                      <span aria-hidden className="mode-box">{isSelected ? "✓" : ""}</span>
                      {m.label}
                    </>
                  )}
                </Checkbox>
              ))}
            </div>
          </CheckboxGroup>
        </div>
      </details>
      {problems.length > 0 && (
        <ul role="alert" id={problemsId} className="planner-problems">
          {problems.map((p) => <li key={p}>{p}</li>)}
        </ul>
      )}
      {start.isError && <div className="px-5 pb-4"><ErrorState error={start.error} /></div>}
    </form>
  );
}
