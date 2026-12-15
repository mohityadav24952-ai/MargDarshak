"use client";
/** The journey's audit trail (booking_events). */
import { useJourneyEvents } from "@/lib/api/hooks/journeys";
import { ErrorState } from "@/components/ui/ErrorState";
import { dayDate, time } from "@/lib/format";
import { LEG_STATUS } from "@/lib/status";

const WHO: Record<string, string> = { user: "you", system: "MargDarshak", supplier: "Supplier", simulator: "Simulator", demo_injector: "Demo control" };

const sentence = (t: string) => { const x = t.replaceAll("_", " ").toLowerCase(); return x.charAt(0).toUpperCase() + x.slice(1); };

export function EventTimeline({ journeyId }: { journeyId: string }) {
  const q = useJourneyEvents(journeyId);
  if (q.isLoading) return <p className="text-sm text-ink-muted">Loading history…</p>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const evs = q.data!.events;
  if (!evs.length) return <p className="text-sm text-ink-muted">Nothing has happened on this journey yet. Bookings, changes and approvals will be listed here.</p>;
  return (
    <ol className="history" aria-label="Journey history">
      {[...evs].reverse().map((e) => (
        <li key={e.id}>
          <span className="history-when"><span className="mono">{time(e.created_at)}</span> {dayDate(e.created_at)}</span>
          <span>
            <span className="font-medium">{sentence(e.type)}</span>
            {e.to_status && <>: {LEG_STATUS[e.to_status] ?? e.to_status}</>}
            <span className="text-ink-muted">, by {WHO[e.actor] ?? e.actor}</span>
            {typeof e.payload?.reason === "string" && <span className="text-ink-muted"> ({e.payload.reason})</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}
