"use client";
import { useRetrySearch } from "@/lib/api/hooks/search";
import { ErrorState } from "@/components/ui/ErrorState";

/** A run whose server restarted mid-search is reported failed; one click retries (§9.2). */
export function InterruptedRun({ searchId, interrupted, error, onStarted }: {
  searchId: string;
  interrupted: boolean;
  error: string | null | undefined;
  onStarted: (runId: string) => void;
}) {
  const retry = useRetrySearch(searchId);
  return (
    <div role="alert" className="rounded-[var(--radius-md)] border border-warning bg-surface p-4">
      <p className="font-semibold">{interrupted ? "The search was interrupted." : "The search failed."}</p>
      <p className="text-ink-muted">
        {interrupted
          ? "The server restarted while searching. Nothing was booked. Run the same search again."
          : `${error ?? "Something went wrong"}. Run the search again; if it keeps failing, try fewer modes.`}
      </p>
      <button
        className="mt-2 rounded-[var(--radius-sm)] border border-ink px-3 py-1"
        disabled={retry.isPending}
        onClick={() => retry.mutate(undefined, { onSuccess: (r) => onStarted(r.run_id) })}
      >
        {retry.isPending ? "Starting…" : "Search again"}
      </button>
      {retry.isError && <div className="mt-2"><ErrorState error={retry.error} /></div>}
    </div>
  );
}
