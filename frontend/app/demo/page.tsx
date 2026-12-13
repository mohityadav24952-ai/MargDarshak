"use client";
/** Demo centre: packaged scenarios (§11.5) and reset. Demo Mode only; everything here is labelled. */
import { useRouter } from "next/navigation";
import { Button } from "react-aria-components";
import { useDemoReset, useScenarios, useStartScenario } from "@/lib/api/hooks/journeys";
import { useAppStore } from "@/lib/store";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { ModeSwitchDialog } from "@/components/shell/ModeSwitchDialog";

export default function DemoPage() {
  const demo = useAppStore((s) => s.demoMode);
  const router = useRouter();
  const q = useScenarios(demo);
  const start = useStartScenario();
  const reset = useDemoReset();
  if (!demo)
    return (
      <EmptyState title="The demo centre works in Demo Mode">
        <p>Live Mode never shows simulated data.</p>
        <div className="mt-2 flex justify-center"><ModeSwitchDialog /></div>
      </EmptyState>
    );
  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <header className="flex flex-wrap items-center gap-3">
        <h1 id="h1" className="text-xl font-semibold">Demo centre</h1>
        <ProvenanceBadge tag={{ label: "SIMULATED", note: "Scenarios use simulated suppliers" }} size="md" />
      </header>
      <p className="text-ink-muted">Each scenario builds a journey from a real search on a date with cached flight prices, then injects a failure through the simulated suppliers. No real ticket is issued.</p>
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {start.isError && <ErrorState error={start.error} />}
      {q.data && (
        <ul className="grid gap-3">
          {q.data.map((s) => (
            <li key={s.id} className="grid gap-1 rounded-[var(--radius-md)] border border-line bg-surface p-3">
              <p className="font-semibold">{s.title}</p>
              <p className="text-sm text-ink-muted">{s.description}</p>
              <div>
                <Button
                  isDisabled={start.isPending}
                  onPress={() => start.mutate(s.id, { onSuccess: (j) => router.push(`/journeys/${j.id}`) })}
                  className="rounded-[var(--radius-sm)] bg-teal px-3 py-1.5 text-surface disabled:opacity-50"
                >
                  {start.isPending && start.variables === s.id ? "Preparing…" : "Start scenario"}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <div>
        <Button onPress={() => reset.mutate(undefined)} isDisabled={reset.isPending} className="rounded-[var(--radius-sm)] border border-danger px-3 py-1.5 text-danger">
          {reset.isPending ? "Resetting…" : "Delete my demo journeys"}
        </Button>
        {reset.data != null && <p role="status" className="text-sm">Deleted {String((reset.data as { deleted_journeys?: number }).deleted_journeys ?? 0)} demo journey(s).</p>}
      </div>
    </section>
  );
}
