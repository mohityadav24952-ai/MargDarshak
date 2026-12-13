"use client";
import { friendlyError } from "@/lib/api/client";

/** What happened, what to do, and the request ID (CLAUDE.md frontend rules). */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const f = friendlyError(error);
  return (
    <div role="alert" className="rounded-[var(--radius-md)] border border-danger bg-surface p-4">
      <p className="font-semibold text-danger">{f.title}</p>
      <p className="text-ink-muted">{f.action}</p>
      {f.requestId && <p className="mono mt-1 text-xs text-ink-muted">Request ID: {f.requestId}</p>}
      {onRetry && (
        <button className="mt-2 rounded-[var(--radius-sm)] border border-ink px-3 py-1" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
