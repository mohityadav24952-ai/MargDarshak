"use client";
import { friendlyError } from "@/lib/api/client";

/** What happened, what to do, and the request ID (CLAUDE.md frontend rules). */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const f = friendlyError(error);
  return (
    <div role="alert" className="error-state">
      <p className="error-state-title">{f.title}</p>
      <p className="text-ink-muted">{f.action}</p>
      {f.requestId && <p className="text-xs text-ink-muted">Request ID <span className="mono">{f.requestId}</span></p>}
      {onRetry && (
        <button type="button" className="btn btn-secondary w-fit" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
