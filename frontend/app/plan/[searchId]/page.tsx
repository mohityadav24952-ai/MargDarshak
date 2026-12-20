"use client";
/** Planning workspace (§8.2 + D-016): route header over the destination backdrop, agent activity from the real
 * run, ranked options, simulated group, and a route map that follows the option in focus. */
import { use, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { Rahii } from "@/components/rahii/Rahii";
import { useSearchBridge } from "@/components/rahii/bridges";
import { emitRahii } from "@/components/rahii/runtime";
import { useRun, useSearchSession } from "@/lib/api/hooks/search";
import type { OptionOut } from "@/lib/api/types";
import { RouteCard } from "@/components/results/RouteCard";
import { ResultsToolbar, type SortKey } from "@/components/results/ResultsToolbar";
import { SearchActivity } from "@/components/results/SearchActivity";
import { InterruptedRun } from "@/components/results/InterruptedRun";
import { MissingModeNotice } from "@/components/results/MissingModeNotice";
import { ReturnDateForm } from "@/components/search/ReturnDateForm";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { PlanLoading, PlanResultsLoading } from "@/components/results/PlanLoading";
import { ModeTag } from "@/components/ui/ModeTag";
import { HeritageBackdrop } from "@/components/heritage/HeritageBackdrop";
import { TravelQuote } from "@/components/content/TravelQuote";
import { RouteMap, type MapLeg } from "@/components/map/RouteMap";
import { contextFor } from "@/lib/content/selector";
import { destinationThemes } from "@/lib/quotes";
import { placeName } from "@/lib/format";
import { useBusyNotice, type BusyInfo } from "@/lib/busy";
import type { RunOut } from "@/lib/api/types";

const SORTERS: Record<SortKey, (a: OptionOut, b: OptionOut) => number> = {
  rank: (a, b) => a.rank - b.rank,
  price: (a, b) => a.cost.min_minor - b.cost.min_minor,
  duration: (a, b) => a.duration_min - b.duration_min,
  depart: (a, b) => (a.depart_at ?? "").localeCompare(b.depart_at ?? ""),
};

/** What the run is doing now, from the server's own progress (same wording as SearchActivity). */
function runDetail(run: RunOut | undefined): string | undefined {
  if (!run) return undefined;
  if (run.status === "queued") return "Waiting for the search to start.";
  const n = run.progress.length;
  if (n === 0) return "Starting the search…";
  const resolved = run.progress.filter((p) => p.state !== "running").length;
  return resolved < n ? `${resolved} of ${n} route segments checked` : "All segments checked. Combining legs into journeys…";
}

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

  // Rahii mirrors the run (hooks must run before early returns).
  useSearchBridge(run.data);
  const working = run.data ? run.data.status === "running" || run.data.status === "queued" : run.isLoading && !!runId;
  const planReq = ss.data?.state.requirements;
  const route = planReq?.origin_id && planReq?.destination_id ? ` from ${placeName(planReq.origin_id)} to ${placeName(planReq.destination_id)}` : "";
  const startedAt = run.data?.started_at ? Date.parse(run.data.started_at) : NaN;
  const planning: BusyInfo | null = working ? {
    kind: "planning",
    title: "Planning your journey",
    body: `Checking routes${route} and fitting them together. Results appear on this page as soon as they are ready.`,
    detail: runDetail(run.data),
    demo: ss.data?.is_demo,
    since: Number.isFinite(startedAt) ? startedAt : undefined,
  } : null;
  useBusyNotice(`plan-${runId ?? searchId}`, planning);
  if (ss.isLoading) return <PlanLoading />;
  if (ss.isError) return <ErrorState error={ss.error} onRetry={() => ss.refetch()} />;
  const s = ss.data!;
  const req = s.state.requirements;
  const running = working;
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
          <Rahii size={72} side="left" context={context} themes={themes} partySize={travellers || null}
            facts={{ searchStatus: run.data?.status ?? (running ? "running" : null), error: ss.isError || run.isError }} />
        </div>
      </header>

      {!runId && s.trip_direction === "return" && (
        <ReturnDateForm searchId={searchId} req={req} onStarted={(id) => { setRunId(id); router.replace(`/plan/${searchId}?run=${id}`); }} />
      )}
      {!runId && s.trip_direction !== "return" && <EmptyState title="No search yet">Complete the trip details on the home page to search.</EmptyState>}
      {run.isError && <ErrorState error={run.error} onRetry={() => run.refetch()} />}

      <div className="plan-grid">
        <div className="grid min-w-0 gap-4">
          {run.data && <SearchActivity run={run.data} />}
          {running && !run.data?.progress.length && <PlanResultsLoading />}

          {(run.data?.status === "failed" || run.data?.status === "stale") && (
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
              {run.data.explanation && <p className="results-explain">{run.data.explanation}</p>}
              <MissingModeNotice run={run.data} allowedModes={req.modes} />
              <ResultsToolbar
                sort={sort}
                onSort={(k) => { setSort(k); emitRahii({ type: "results.sorted", by: k }); }}
                hideSimulated={hideSim}
                onHideSimulated={setHideSim}
                showSimToggle={sim.length > 0}
                count={real.length + (hideSim ? 0 : sim.length)}
              />
              {real.length + sim.length === 0 && (
                <EmptyState title="No route found for these details">Nothing was invented to fill the gap. Try another date, allow more modes, relax the budget or deadline, or pick a nearby city.</EmptyState>
              )}
              {real.length > 0 && (
                <ol className="results-list" aria-label="Routes">
                  {real.map((o) => (
                    <li key={o.id} onMouseEnter={() => setFocusId(o.id)} onFocus={() => setFocusId(o.id)}><RouteCard option={o} searchId={searchId} onMap={o.id === mapOption?.id} /></li>
                  ))}
                </ol>
              )}
              {sim.length > 0 && !hideSim && (
                <section aria-labelledby="sim-h" className="sim-group sim-hatch">
                  <h2 id="sim-h" className="sim-group-h">Demo inventory, not real buses</h2>
                  <p className="text-sm">These routes include simulated listings. Booking them issues no ticket.</p>
                  <ol className="results-list">
                    {sim.map((o) => (
                      <li key={o.id} onMouseEnter={() => setFocusId(o.id)} onFocus={() => setFocusId(o.id)}><RouteCard option={o} searchId={searchId} onMap={o.id === mapOption?.id} /></li>
                    ))}
                  </ol>
                </section>
              )}
            </>
          )}
        </div>
        <aside className="plan-aside grid gap-4" aria-label="Map and notes">
          <RouteMap originId={req.origin_id ?? null} destinationId={req.destination_id ?? null} legs={mapLegs} />
          {mapOption && <p className="map-caption" aria-live="polite">Map shows option {mapOption.rank}{mapOption.contains_simulated ? " (demo inventory)" : ""}. Point at or tab to a route to show it here.</p>}
          {run.data?.status === "completed" && (
            <TravelQuote context={real.length + sim.length > 0 ? "route_comparison" : "no_results"} themes={themes} partySize={travellers || null} />
          )}
        </aside>
      </div>
    </section>
  );
}
