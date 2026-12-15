"use client";
/** My journeys (cinematic stage 6): upcoming and past journeys, split by their scheduled end time. */
import Link from "next/link";
import { ArrowRight, Compass } from "@phosphor-icons/react";
import { useJourneys } from "@/lib/api/hooks/journeys";
import type { JourneySummary } from "@/lib/api/types";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { StatusPill } from "@/components/booking/StatusPill";
import { dayDate, time } from "@/lib/format";

function JourneyRow({ j }: { j: JourneySummary }) {
  return (
    <li>
      <Link href={`/journeys/${j.id}`} className="journey-row">
        <span className="min-w-0 grid gap-1">
          <span className="journey-row-title">{j.title}</span>
          <span className="journey-row-meta">
            {j.start_at ? <span>{dayDate(j.start_at)}, {time(j.start_at)}</span> : <span>Dates not set</span>}
            <span>{j.passengers} {j.passengers === 1 ? "traveller" : "travellers"}</span>
            {j.parent_journey_id && <span>Return trip</span>}
          </span>
        </span>
        <span className="journey-row-side">
          <ModeTag isDemo={j.is_demo} />
          <StatusPill status={j.status} kind="journey" />
          <ArrowRight aria-hidden size={18} className="text-gold" />
        </span>
      </Link>
    </li>
  );
}

export default function JourneysPage() {
  const q = useJourneys();
  const now = Date.now();
  const list = [...(q.data ?? [])].sort((a, b) => (a.start_at ?? "").localeCompare(b.start_at ?? ""));
  const past = list.filter((j) => j.end_at && Date.parse(j.end_at) < now).reverse();
  const upcoming = list.filter((j) => !past.includes(j));
  return (
    <section aria-labelledby="h1" className="journeys-page">
      <header className="grid gap-2">
        <h1 id="h1" className="option-title">My journeys</h1>
        <p className="option-meta">Every journey you started from a route, with its booking state. Demo journeys stay separate from real ones.</p>
      </header>
      {q.isLoading && <div className="grid gap-3" aria-busy="true"><Skeleton className="h-20" /><Skeleton className="h-20" /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && q.data.length === 0 && (
        <EmptyState title="No journeys yet">
          Plan a route, open it and choose “Continue to booking”. It will appear here.{" "}
          <Link className="btn btn-primary mt-3" href="/"><Compass aria-hidden size={18} /> Plan a journey</Link>
        </EmptyState>
      )}
      {upcoming.length > 0 && (
        <section aria-labelledby="up-h" className="grid gap-3">
          <h2 id="up-h" className="step-h">Upcoming and in progress</h2>
          <ul className="grid gap-3">{upcoming.map((j) => <JourneyRow key={j.id} j={j} />)}</ul>
        </section>
      )}
      {past.length > 0 && (
        <section aria-labelledby="past-h" className="grid gap-3">
          <h2 id="past-h" className="step-h">Past</h2>
          <ul className="grid gap-3">{past.map((j) => <JourneyRow key={j.id} j={j} />)}</ul>
        </section>
      )}
    </section>
  );
}
