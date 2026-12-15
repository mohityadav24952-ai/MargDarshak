"use client";
/** API readiness (perf, D-025). Pages render at once; requests wait here until the backend has answered /healthz
 * (WakeGate) and a session exists. Session creation itself waits only for the backend. Nothing is faked: a
 * waiting request is simply pending, so every screen shows its own loading state until the API is ready. */
import { useAppStore } from "../store";

type S = ReturnType<typeof useAppStore.getState>;
const awake = (s: S) => s.backendAwake;
const ready = (s: S) => s.backendAwake && (Boolean(s.sessionToken) || s.authKind === "supabase");

function waitFor(pred: (s: S) => boolean): Promise<void> {
  if (pred(useAppStore.getState())) return Promise.resolve();
  return new Promise((resolve) => {
    const unsub = useAppStore.subscribe((s) => {
      if (pred(s)) {
        unsub();
        resolve();
      }
    });
  });
}

/** Resolves when this request may be sent. `POST /sessions` needs only an awake backend. */
export function whenApiReady(method: string, url: string): Promise<void> {
  const creatingSession = method === "POST" && new URL(url).pathname.endsWith("/api/v1/sessions");
  return waitFor(creatingSession ? awake : ready);
}
