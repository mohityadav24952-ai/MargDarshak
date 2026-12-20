"use client";
/** Demo centre (§11.5; cinematic stage 10, D-023): packaged scenarios and reset. Demo Mode only; everything here is
 * simulated and labelled. Deleting demo journeys asks for confirmation first. */
import { PhotoBanner } from "@/components/ui/PhotoBanner";
import { destinationBySlug } from "@/lib/destinations";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "react-aria-components";
import { Flask, Play, Trash } from "@phosphor-icons/react";
import { useDemoReset, useScenarios, useStartScenario } from "@/lib/api/hooks/journeys";
import { useAppStore } from "@/lib/store";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { ModeSwitchDialog } from "@/components/shell/ModeSwitchDialog";
import { placeName } from "@/lib/format";
import { DemoGuide } from "@/components/demo/DemoGuide";

export default function DemoPage() {
  const demo = useAppStore((s) => s.demoMode);
  const router = useRouter();
  const q = useScenarios(demo);
  const start = useStartScenario();
  const reset = useDemoReset();
  const [confirming, setConfirming] = useState(false);
  if (!demo)
    return (
      <EmptyState title="The demo centre works in Demo Mode">
        <p>Live Mode never shows simulated data, so the scenarios are hidden here.</p>
        <div className="mt-2 flex justify-center"><ModeSwitchDialog /></div>
      </EmptyState>
    );
  return (
    <section aria-labelledby="h1" className="journeys-page">
      <PhotoBanner photo={destinationBySlug("alleppey")!.photo} eyebrow="Try MargDarshak">
        <h1 id="h1" className="page-title">Demo centre</h1>
        <p className="option-meta">
          <ProvenanceBadge tag={{ label: "SIMULATED", note: "Scenarios use simulated suppliers" }} size="md" />
        </p>
        <p className="about-lead">
          Each scenario builds a journey from a real search, books it through simulated suppliers and then injects a problem,
          so you can watch disruption and recovery end to end. No real ticket is issued.
        </p>
      </PhotoBanner>
      {q.isLoading && <div className="grid gap-3" aria-busy="true"><Skeleton className="h-28" /><Skeleton className="h-28" /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {start.isError && <ErrorState error={start.error} />}
      {q.data && q.data.length === 0 && <EmptyState title="No scenarios are available">The server has no packaged scenarios configured.</EmptyState>}
      {q.data && q.data.length > 0 && (
        <ul className="scenario-grid">
          {q.data.map((s) => (
            <li key={s.id} className="scenario">
              <p className="itin-mode"><Flask aria-hidden size={14} className="inline" /> Scenario{s.origin_id && s.destination_id ? `: ${placeName(s.origin_id)} to ${placeName(s.destination_id)}` : ""}</p>
              <h2 className="itin-card-title">{s.title}</h2>
              <p className="text-sm text-ink-muted">{s.description}</p>
              <Button
                isDisabled={start.isPending}
                onPress={() => start.mutate(s.id, { onSuccess: (j) => router.push(`/journeys/${j.id}`) })}
                className="btn btn-primary w-fit"
              >
                <Play aria-hidden size={16} weight="fill" />
                {start.isPending && start.variables === s.id ? "Preparing the journey…" : "Start scenario"}
              </Button>
            </li>
          ))}
        </ul>
      )}
      <DemoGuide />
      <section aria-labelledby="reset-h" className="step">
        <h2 id="reset-h" className="step-h">Start over</h2>
        <p className="text-sm text-ink-muted">Deletes every demo journey in this browser session. Real journeys are never touched.</p>
        {!confirming ? (
          <Button onPress={() => setConfirming(true)} isDisabled={reset.isPending} className="btn btn-danger w-fit">
            <Trash aria-hidden size={16} /> Delete my demo journeys…
          </Button>
        ) : (
          <div className="callout" data-tone="warn" role="group" aria-label="Confirm deletion">
            <Trash aria-hidden size={22} />
            <p className="min-w-0">Delete all demo journeys? This cannot be undone.</p>
            <div className="flex flex-wrap gap-2">
              <Button className="btn btn-secondary" onPress={() => setConfirming(false)} autoFocus>Keep them</Button>
              <Button className="btn btn-danger" isDisabled={reset.isPending}
                onPress={() => reset.mutate(undefined, { onSettled: () => setConfirming(false) })}>
                {reset.isPending ? "Deleting…" : "Delete"}
              </Button>
            </div>
          </div>
        )}
        {reset.isError && <ErrorState error={reset.error} />}
        {reset.data != null && <p role="status" className="text-sm">Deleted {String((reset.data as { deleted_journeys?: number }).deleted_journeys ?? 0)} demo journey(s).</p>}
      </section>
    </section>
  );
}
