"use client";
/** Backend cold-start screen (§12.5): /healthz with 4 s timeout, retry every 3 s up to 90 s. */
import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL, WAKE_MAX_MS, WAKE_RETRY_MS, WAKE_TIMEOUT_MS } from "@/lib/constants";
import { useAppStore } from "@/lib/store";
import { Companion } from "@/components/companion/Companion";
import { bootstrapSession } from "@/lib/api/hooks/session";

async function ping(): Promise<boolean> {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), WAKE_TIMEOUT_MS);
  try {
    const r = await fetch(`${API_BASE_URL}/api/v1/healthz`, { signal: ctl.signal, cache: "no-store" });
    return r.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(t);
  }
}

export function WakeGate({ children }: { children: React.ReactNode }) {
  const awake = useAppStore((s) => s.backendAwake);
  const hasSession = useAppStore((s) => Boolean(s.sessionToken) || s.authKind === "supabase");
  const setAwake = useAppStore((s) => s.setBackendAwake);
  const [elapsed, setElapsed] = useState(0);
  const [failed, setFailed] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const started = useRef(0);

  const run = useCallback(async () => {
    setFailed(false);
    started.current = Date.now();
    while (Date.now() - started.current < WAKE_MAX_MS) {
      if (await ping()) {
        setAwake(true);
        return;
      }
      await new Promise((r) => setTimeout(r, WAKE_RETRY_MS));
    }
    setFailed(true);
  }, [setAwake]);

  useEffect(() => {
    if (!awake) void run();
  }, [awake, run]);

  useEffect(() => {
    if (awake) return;
    const id = setInterval(() => setElapsed(Math.round((Date.now() - started.current) / 1000)), 1000);
    return () => clearInterval(id);
  }, [awake]);

  useEffect(() => {
    if (awake && !hasSession) {
      bootstrapSession().catch((e: unknown) => setSessionError(e instanceof Error ? e.message : "Session failed"));
    }
  }, [awake, hasSession]);

  if (awake && hasSession) return <>{children}</>;
  return (
    <div role="status" aria-live="polite" className="mx-auto mt-24 max-w-md rounded-[var(--radius-md)] border border-line bg-surface p-6 text-center">
      <Companion state={failed || sessionError ? "confused" : "waking"} size={120} className="mx-auto mb-3" />
      {failed ? (
        <>
          <p className="font-semibold">The server did not wake up in 90 seconds.</p>
          <p className="text-ink-muted mt-1">It may be redeploying. Retry, or try again in a minute.</p>
          <button className="mt-4 btn btn-primary px-4 py-2" onClick={() => void run()}>
            Retry
          </button>
        </>
      ) : sessionError ? (
        <>
          <p className="font-semibold">Could not start a session.</p>
          <p className="text-ink-muted mt-1">{sessionError}</p>
          <button className="mt-4 btn btn-primary px-4 py-2" onClick={() => { setSessionError(null); void bootstrapSession().catch(() => setSessionError("Session failed")); }}>
            Retry
          </button>
        </>
      ) : (
        <>
          <p className="font-semibold">{awake ? "Starting your session…" : "Waking up the server…"}</p>
          <p className="text-ink-muted mt-1">
            The free server sleeps when idle and takes about a minute to wake. <span className="mono">{elapsed}s</span>
          </p>
        </>
      )}
    </div>
  );
}
