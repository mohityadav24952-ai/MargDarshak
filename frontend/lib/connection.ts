"use client";
/** Backend connection status for the header indicator (D-044). Uses the existing /api/v1/healthz (no database, not
 * rate limited). Starts as "checking": the page loading says nothing about the backend. A failed API request only
 * triggers a fresh check; the backend counts as unavailable after two failed checks in a row. The device being
 * offline is reported separately, since then the backend cannot be judged at all.
 * Traffic: one check every 90 s while the tab is visible and connected; backoff 5-30 s while unavailable; paused in
 * background tabs; re-checked when the tab returns or the device comes back online. */
import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE_URL, WAKE_TIMEOUT_MS } from "./constants";
import { useAppStore } from "./store";

export type ConnState = "checking" | "connected" | "reconnecting" | "unavailable" | "offline";
export type ConnFailure = "timeout" | "network" | "server";

export type ConnStatus = {
  state: ConnState;
  failure: ConnFailure | null; // what the last failed check saw
  httpStatus: number | null;
  checkedAt: number | null; // ms epoch of the last finished check
  checking: boolean;
  retry: () => void;
};

const OK_EVERY_MS = 90_000;
const BACKOFF_MS = [5_000, 10_000, 20_000, 30_000];
const FAILS_FOR_UNAVAILABLE = 2;

type Result = { ok: true } | { ok: false; failure: ConnFailure; status: number | null };

async function check(): Promise<Result> {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), WAKE_TIMEOUT_MS);
  try {
    const r = await fetch(`${API_BASE_URL}/api/v1/healthz`, { signal: ctl.signal, cache: "no-store" });
    return r.ok ? { ok: true } : { ok: false, failure: "server", status: r.status };
  } catch {
    return { ok: false, failure: ctl.signal.aborted ? "timeout" : "network", status: null };
  } finally {
    clearTimeout(t);
  }
}

export function useBackendConnection(): ConnStatus {
  const [state, setState] = useState<ConnState>("checking");
  const [failure, setFailure] = useState<ConnFailure | null>(null);
  const [httpStatus, setHttpStatus] = useState<number | null>(null);
  const [checkedAt, setCheckedAt] = useState<number | null>(null);
  const [checking, setChecking] = useState(false);
  const fails = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const inFlight = useRef(false);
  const alive = useRef(true);
  const awake = useAppStore((s) => s.backendAwake);

  const run = useCallback(async () => {
    if (inFlight.current || !alive.current) return;
    if (timer.current) clearTimeout(timer.current);
    if (typeof navigator !== "undefined" && !navigator.onLine) {
      setState("offline");
      return; // the "online" event starts the next check
    }
    inFlight.current = true;
    setChecking(true);
    const res = await check();
    inFlight.current = false;
    if (!alive.current) return;
    setChecking(false);
    setCheckedAt(Date.now());
    if (res.ok) {
      fails.current = 0;
      setFailure(null);
      setHttpStatus(null);
      setState("connected");
    } else {
      fails.current += 1;
      setFailure(res.failure);
      setHttpStatus(res.status);
      setState(fails.current >= FAILS_FOR_UNAVAILABLE ? "unavailable" : "reconnecting");
    }
    if (document.visibilityState === "visible") {
      const wait = res.ok ? OK_EVERY_MS : BACKOFF_MS[Math.min(fails.current - 1, BACKOFF_MS.length - 1)];
      timer.current = setTimeout(() => void run(), wait);
    }
  }, []);

  useEffect(() => {
    alive.current = true;
    void run();
    const onVisible = () => { if (document.visibilityState === "visible") void run(); };
    const onOnline = () => void run();
    const onOffline = () => { if (timer.current) clearTimeout(timer.current); setState("offline"); };
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      alive.current = false;
      if (timer.current) clearTimeout(timer.current);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [run]);

  // An API request failed with a network error or 502/503 (lib/api/client.ts): check now instead of assuming.
  useEffect(() => {
    if (!awake && state === "connected") void run();
  }, [awake, state, run]);

  return { state, failure, httpStatus, checkedAt, checking, retry: () => void run() };
}
