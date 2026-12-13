"use client";
/** The journey's audit trail (booking_events). */
import { useJourneyEvents } from "@/lib/api/hooks/journeys";
import { ErrorState } from "@/components/ui/ErrorState";
import { dayDate, time } from "@/lib/format";
import { LEG_STATUS } from "@/lib/status";

const WHO: Record<string, string> = { user: "You", system: "MargDarshak", supplier: "Supplier", simulator: "Simulator", demo_injector: "Demo control" };

export function EventTimeline({ journeyId }: { journeyId: string }) {
  const q = useJourneyEvents(journeyId);
  if (q.isLoading) return <p className="text-sm">Loading history…</p>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const evs = q.data!.events;
  if (!evs.length) return <p className="text-sm text-ink-muted">No events yet.</p>;
  return (
    <ol className="grid gap-1 text-sm" aria-label="Journey history">
      {[...evs].reverse().map((e) => (
        <li key={e.id} className="grid grid-cols-[7rem_1fr] gap-2 border-b border-line py-1">
          <span className="mono text-xs text-ink-muted">{dayDate(e.created_at)} {time(e.created_at)}</span>
          <span>
            <span className="font-medium">{e.type.replaceAll("_", " ").toLowerCase()}</span>
            {e.to_status && <> → {LEG_STATUS[e.to_status] ?? e.to_status}</>}
            <span className="text-ink-muted"> · {WHO[e.actor] ?? e.actor}</span>
            {typeof e.payload?.reason === "string" && <span className="text-ink-muted"> · {e.payload.reason}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}
