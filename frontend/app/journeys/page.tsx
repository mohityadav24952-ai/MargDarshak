"use client";
import Link from "next/link";
import { useJourneys } from "@/lib/api/hooks/journeys";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { dayDate } from "@/lib/format";
import { JOURNEY_STATUS } from "@/lib/status";

export default function JourneysPage() {
  const q = useJourneys();
  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <h1 id="h1" className="text-xl font-semibold">My journeys</h1>
      {q.isLoading && <Skeleton className="h-32" />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && q.data.length === 0 && (
        <EmptyState title="No journeys yet">Search for a route and choose “Book this route”. <Link className="underline" href="/">Start a search</Link></EmptyState>
      )}
      {q.data && q.data.length > 0 && (
        <ul className="grid gap-2">
          {q.data.map((j) => (
            <li key={j.id} className="flex flex-wrap items-center gap-3 rounded-[var(--radius-md)] border border-line bg-surface p-3">
              <Link href={`/journeys/${j.id}`} className="font-medium underline">{j.title}</Link>
              <ModeTag isDemo={j.is_demo} />
              <span className="text-sm">{JOURNEY_STATUS[j.status] ?? j.status}</span>
              <span className="text-sm text-ink-muted">{dayDate(j.start_at)}{j.parent_journey_id ? " · return trip" : ""}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
