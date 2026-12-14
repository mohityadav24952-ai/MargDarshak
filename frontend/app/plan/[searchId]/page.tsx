"use client";
/** Planning workspace (§8.2 + D-016): route header over the destination backdrop, agent activity from the real
 * run, ranked options, simulated group, and a route map that follows the option in focus. */
import { use, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useRahiiState } from "@/components/rahii/useRahiiState";
import { useRun, useSearchSession } from "@/lib/api/hooks/search";
import type { OptionOut } from "@/lib/api/types";
import { RouteCard } from "@/components/results/RouteCard";
import { ResultsToolbar, type SortKey } from "@/components/results/ResultsToolbar";
import { SearchProgress } from "@/components/results/SearchProgress";
import { AgentActivity } from "@/components/results/AgentActivity";
import { InterruptedRun } from "@/components/results/InterruptedRun";
import { ReturnDateForm } from "@/components/search/ReturnDateForm";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { HeritageBackdrop } from "@/components/heritage/HeritageBackdrop";
import { MascotDialogue } from "@/components/content/MascotDialogue";
import { TravelQuote } from "@/components/content/TravelQuote";
import { RouteMap, type MapLeg } from "@/components/map/RouteMap";
import { contextFor } from "@/lib/content/selector";
import { destinationThemes } from "@/lib/quotes";
import { placeName } from "@/lib/format";

const SORTERS: Record<SortKey, (a: OptionOut, b: OptionOut) => number> = {
  rank: (a, b) => a.rank - b.rank,
  price: (a, b) => a.cost.min_minor - b.cost.min_minor,
  duration: (a, b) => a.duration_min - b.duration_min,
  depart: (a, b) => (a.depart_at ?? "").localeCompare(b.depart_at ?? ""),
};

function dateLabel(iso?: string | null): string {
  if (!iso) return "";
  return new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" }).format(new Date(`${iso}T12:00:00+05:30`));
}

export default function PlanPage({ params }: { params: Promise<{ searchId: string }> }) {
  const { searchId } = use(params);
  const sp = useSearchParams();
  const router = useRouter();
  const ss = useSearchSession(searchId);
  const [runId, setRunId] = useState<string | null>(sp.get("run"));
  useEffect(() => {
    if (!runId && ss.data?.latest_run_id) setRunId(ss.data.latest_run_id);
  }, [ss.data?.latest_run_id, runId]);
  const run = useRun(runId);
  const [sort, setSort] = useState<SortKey>("rank");
  const [hideSim, setHideSim] = useState(false);
  const [focusId, setFocusId] = useState<string | null>(null);

  const { real, sim } = useMemo(() => {
    const opts = [...(run.data?.options ?? [])].sort(SORTERS[sort]);
    return { real: opts.filter((o) => !o.contains_simulated), sim: opts.filter((o) => o.contains_simulated) };
  }, [run.data?.options, sort]);
  const mapOption = useMemo(() => {
    const all = [...real, ...(hideSim ? [] : sim)];
    return all.find((o) => o.id === focusId) ?? real[0] ?? all[0] ?? null;
  }, [real, sim, hideSim, focusId]);
  const mapLegs: MapLeg[] = (mapOption?.legs ?? []).map((l) => ({ from: l.from_loc, to: l.to_loc, mode: l.mode, label: l.service_name }));

  // Companion mirrors the run (hooks must run before early returns).
  const companionState = useRahiiState({ loading: ss.isLoading, error: ss.isError || run.isError, searchStatus: run.data?.status, resultCount: run.data?.options.length });
  if (ss.isLoading) return <Skeleton className="h-40" />;
  if (ss.isError) return <ErrorState error={ss.error} onRetry={() => ss.refetch()} />;
  const s = ss.data!;
  const req = s.state.requirements;
  const running = run.data?.status === "running" || (run.isLoading && !!runId);
  const travellers = (req.passengers?.adults ?? 0) + (req.passengers?.children ?? 0);
  const themes = destinationThemes(req.destination_id, travellers || null);
  const context = contextFor({ hasDestination: true, searchStatus: run.data?.status ?? null, resultCount: run.data?.options.length });
  const fromName = req.origin_id ? placeName(req.origin_id) : "?";
  const toName = req.destination_id ? placeName(req.destination_id) : "?";

  return (
    <section aria-labelledby="h1" className="grid gap-6">
      <header className="plan-hero">
        <HeritageBackdrop destinationId={req.destination_id ?? null} originId={req.origin_id ?? null} destinationName={toName} />
        <div className="plan-hero-inner">
          <div className="min-w-0 flex-1">
            <h1 id="h1" className="plan-route">
              {fromName} <span aria-hidden className="text-saffron">→</span><span className="sr-only"> to </span> {toName}
            </h1>
            <div className="plan-meta">
              <span>{dateLabel(req.depart_date)}</span>
              <span>{travellers} {travellers === 1 ? "traveller" : "travellers"}</span>
              {req.budget_max_minor ? <span>Budget ₹{Math.round(req.budget_max_minor / 100).toLocaleString("en-IN")}</span> : null}
              <ModeTag isDemo={s.is_demo} />
              <Link href="/" className="underline">New search</Link>
            </div>
          </div>
          <MascotDialogue context={context} baseState={companionState} themes={themes} partySize={travellers || null} size={72} side="left" />
        </div>
      </header>

      {!runId && s.trip_direction === "return" && (
        <ReturnDateForm searchId={searchId} req={req} onStarted={(id) => { setRunId(id); router.replace(`/plan/${searchId}?run=${id}`); }} />
      )}
      {!runId && s.trip_direction !== "return" && <EmptyState title="No search yet">Complete the trip details on the home page to search.</EmptyState>}
      {run.isError && <ErrorState error={run.error} onRetry={() => run.refetch()} />}

      <div className="plan-grid">
        <div className="grid min-w-0 gap-4">
          {run.data && (
            <AgentActivity progress={run.data.progress} running={running} completed={run.data.status === "completed"} hasBudget={Boolean(req.budget_max_minor)} />
          )}
          {run.data && run.data.progress.length > 0 && <SearchProgress progress={run.data.progress} running={running} />}
          {running && !run.data?.progress.length && <Skeleton className="h-32" />}

          {run.data?.status === "failed" && (
            <InterruptedRun
              searchId={searchId}
              interrupted={run.data.interrupted}
              error={run.data.error}
              onStarted={(id) => {
                setRunId(id);
                router.replace(`/plan/${searchId}?run=${id}`);
              }}
            />
          )}

          {run.data?.status === "completed" && (
            <>
              {run.data.explanation && <p className="rounded-[var(--radius-md)] bg-surface-2 p-3 text-sm">{run.data.explanation}</p>}
              <ResultsToolbar
                sort={sort}
                onSort={setSort}
                hideSimulated={hideSim}
                onHideSimulated={setHideSim}
                showSimToggle={sim.length > 0}
                count={real.length + (hideSim ? 0 : sim.length)}
              />
              {real.length + sim.length === 0 && (
                <EmptyState title="No route found for these details">Nothing was invented to fill the gap. Try another date, allow more modes, relax the budget or deadline, or pick a nearby city.</EmptyState>
              )}
              {real.length > 0 && (
                <ol className="grid gap-3" aria-label="Routes">
                  {real.map((o) => (
                    <li key={o.id} onMouseEnter={() => setFocusId(o.id)} onFocus={() => setFocusId(o.id)}><RouteCard option={o} searchId={searchId} /></li>
                  ))}
                </ol>
              )}
              {sim.length > 0 && !hideSim && (
                <section aria-labelledby="sim-h" className="sim-hatch grid gap-3 rounded-[var(--radius-md)] border border-sim p-3">
                  <h2 id="sim-h" className="font-semibold text-sim">Demo inventory, not real buses</h2>
                  <p className="text-sm">These routes include simulated listings. Booking them issues no ticket.</p>
                  <ol className="grid gap-3">
                    {sim.map((o) => (
                      <li key={o.id} onMouseEnter={() => setFocusId(o.id)} onFocus={() => setFocusId(o.id)}><RouteCard option={o} searchId={searchId} /></li>
                    ))}
                  </ol>
                </section>
              )}
            </>
          )}
        </div>
        <aside className="plan-aside grid gap-4" aria-label="Map and notes">
          <RouteMap originId={req.origin_id ?? null} destinationId={req.destination_id ?? null} legs={mapLegs} />
          {mapOption && <p className="text-xs text-ink-muted">Map shows: option {mapOption.rank}{mapOption.contains_simulated ? " (demo inventory)" : ""}. Hover or focus a route to see it.</p>}
          {run.data?.status === "completed" && (
            <TravelQuote context={real.length + sim.length > 0 ? "route_comparison" : "no_results"} themes={themes} partySize={travellers || null} />
          )}
        </aside>
      </div>
    </section>
  );
}
