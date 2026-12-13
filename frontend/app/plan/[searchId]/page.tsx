"use client";
/** Planning workspace: requirements summary, run progress, ranked options, simulated group (§8.2). */
import { Rahii } from "@/components/rahii/Rahii";
import { useRahiiState } from "@/components/rahii/useRahiiState";
import { use, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useRun, useSearchSession } from "@/lib/api/hooks/search";
import type { OptionOut } from "@/lib/api/types";
import { RouteCard } from "@/components/results/RouteCard";
import { ResultsToolbar, type SortKey } from "@/components/results/ResultsToolbar";
import { SearchProgress } from "@/components/results/SearchProgress";
import { InterruptedRun } from "@/components/results/InterruptedRun";
import { ReturnDateForm } from "@/components/search/ReturnDateForm";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { placeName } from "@/lib/format";

const SORTERS: Record<SortKey, (a: OptionOut, b: OptionOut) => number> = {
  rank: (a, b) => a.rank - b.rank,
  price: (a, b) => a.cost.min_minor - b.cost.min_minor,
  duration: (a, b) => a.duration_min - b.duration_min,
  depart: (a, b) => (a.depart_at ?? "").localeCompare(b.depart_at ?? ""),
};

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

  const { real, sim } = useMemo(() => {
    const opts = [...(run.data?.options ?? [])].sort(SORTERS[sort]);
    return { real: opts.filter((o) => !o.contains_simulated), sim: opts.filter((o) => o.contains_simulated) };
  }, [run.data?.options, sort]);

  // Rahii mirrors the run (hooks must run before early returns).
  const rahii = useRahiiState({ loading: ss.isLoading, error: ss.isError || run.isError, searchStatus: run.data?.status, resultCount: run.data?.options.length });
  if (ss.isLoading) return <Skeleton className="h-40" />;
  if (ss.isError) return <ErrorState error={ss.error} onRetry={() => ss.refetch()} />;
  const s = ss.data!;
  const req = s.state.requirements;
  const running = run.data?.status === "running" || (run.isLoading && !!runId);

  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <header className="flex flex-wrap items-center gap-3">
        <Rahii state={rahii} size={40} plate={{ code: req.destination_id ? placeName(req.destination_id) : "MRG" }} />
        <h1 id="h1" className="text-xl font-semibold">
          {req.origin_id ? placeName(req.origin_id) : "?"} → {req.destination_id ? placeName(req.destination_id) : "?"}
        </h1>
        <ModeTag isDemo={s.is_demo} />
        <p className="text-sm text-ink-muted">
          {req.depart_date} · {(req.passengers?.adults ?? 0) + (req.passengers?.children ?? 0)} traveller(s)
        </p>
        <Link href="/" className="ml-auto text-sm underline">New search</Link>
      </header>

      {!runId && s.trip_direction === "return" && (
        <ReturnDateForm searchId={searchId} req={req} onStarted={(id) => { setRunId(id); router.replace(`/plan/${searchId}?run=${id}`); }} />
      )}
      {!runId && s.trip_direction !== "return" && <EmptyState title="No search yet">Complete the trip details on the home page to search.</EmptyState>}
      {run.isError && <ErrorState error={run.error} onRetry={() => run.refetch()} />}
      {run.data && <SearchProgress progress={run.data.progress} running={running} />}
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
                <li key={o.id}><RouteCard option={o} searchId={searchId} /></li>
              ))}
            </ol>
          )}
          {sim.length > 0 && !hideSim && (
            <section aria-labelledby="sim-h" className="sim-hatch grid gap-3 rounded-[var(--radius-md)] border border-sim p-3">
              <h2 id="sim-h" className="font-semibold text-sim">Demo inventory, not real buses</h2>
              <p className="text-sm">These routes include simulated listings. Booking them issues no ticket.</p>
              <ol className="grid gap-3">
                {sim.map((o) => (
                  <li key={o.id}><RouteCard option={o} searchId={searchId} /></li>
                ))}
              </ol>
            </section>
          )}
        </>
      )}
    </section>
  );
}
