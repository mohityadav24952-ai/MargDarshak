"use client";
/** Backend cold-start notice (§12.5): /healthz with 4 s timeout, retry every 3 s up to 90 s. The page renders at
 * once (perf, D-025); API requests wait for the backend and a session in lib/api/ready.ts. The wake card shows as a
 * fixed panel only when the API is still not ready after NOTICE_DELAY_MS, so a warm start never flashes it. */
import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL, WAKE_MAX_MS, WAKE_RETRY_MS, WAKE_TIMEOUT_MS } from "@/lib/constants";
import { useAppStore } from "@/lib/store";
import { Rahii } from "@/components/rahii/Rahii";
import { emitRahii } from "@/components/rahii/runtime";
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

const NOTICE_DELAY_MS = 1200;

export function WakeGate({ children }: { children: React.ReactNode }) {
  const awake = useAppStore((s) => s.backendAwake);
  const hasSession = useAppStore((s) => Boolean(s.sessionToken) || s.authKind === "supabase");
  const setAwake = useAppStore((s) => s.setBackendAwake);
  const [elapsed, setElapsed] = useState(0);
  const [failed, setFailed] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const started = useRef(0);
  const [showNotice, setShowNotice] = useState(false);

  const run = useCallback(async () => {
    setFailed(false);
    started.current = Date.now();
    while (Date.now() - started.current < WAKE_MAX_MS) {
      if (await ping()) {
        // A real cold start (the gate waited): Rahii greets once the app appears.
        if (Date.now() - started.current > 3000) emitRahii({ type: "app.awake" });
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
      setSessionError(null);
      bootstrapSession().catch((e: unknown) =>
        setSessionError(e instanceof DOMException && (e.name === "TimeoutError" || e.name === "AbortError")
          ? "The server took too long to answer. Retrying…"
          : e instanceof Error ? e.message : "Session failed"));
    }
  }, [awake, hasSession]);

  const ready = awake && hasSession;
  useEffect(() => {
    if (ready) {
      setShowNotice(false);
      return;
    }
    const id = setTimeout(() => setShowNotice(true), NOTICE_DELAY_MS);
    return () => clearTimeout(id);
  }, [ready]);

  return (
    <>
      {children}
      {!ready && (showNotice || failed || sessionError) && (
        <WakeNotice awake={awake} elapsed={elapsed} failed={failed} sessionError={sessionError}
          onRetry={() => void run()}
          onRetrySession={() => { setSessionError(null); void bootstrapSession().catch(() => setSessionError("Session failed")); }} />
      )}
    </>
  );
}

function WakeNotice({ awake, elapsed, failed, sessionError, onRetry, onRetrySession }: {
  awake: boolean; elapsed: number; failed: boolean; sessionError: string | null; onRetry: () => void; onRetrySession: () => void;
}) {
  return (
    <div role="status" aria-live="polite" className="wake-notice">
      <Rahii size={120} variant="compact" className="rahii-wake" facts={failed || sessionError ? { error: true } : { waking: true }} />
      <div>
      {failed ? (
        <>
          <p className="font-semibold">The server did not wake up in 90 seconds.</p>
          <p className="text-ink-muted mt-1">It may be redeploying. Retry, or try again in a minute.</p>
          <button className="mt-3 btn btn-primary px-4 py-2" onClick={onRetry}>
            Retry
          </button>
        </>
      ) : sessionError ? (
        <>
          <p className="font-semibold">Could not start a session.</p>
          <p className="text-ink-muted mt-1">{sessionError}</p>
          <button className="mt-3 btn btn-primary px-4 py-2" onClick={onRetrySession}>
            Retry
          </button>
        </>
      ) : (
        <>
          <p className="font-semibold">{awake ? "Starting your session…" : "Waking up the server…"}</p>
          <p className="text-ink-muted mt-1">
            The free server sleeps when idle and takes about a minute to wake. Keep this page open: anything you
            started carries on by itself once it is awake. <span className="mono">{elapsed}s</span>
          </p>
        </>
      )}
      </div>
    </div>
  );
}
