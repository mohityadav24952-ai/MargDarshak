"use client";
/** Header indicator of the backend connection (D-044), next to the notification bell. The dot is never the only
 * signal: the button's accessible name and the popover say the state in words, and problem states show a short
 * label. Status changes are announced politely. */
import { useEffect, useRef, useState } from "react";
import { Button, Dialog, DialogTrigger, Popover } from "react-aria-components";
import { useBackendConnection, type ConnStatus } from "@/lib/connection";
import { time } from "@/lib/format";

const FAILURE: Record<string, string> = {
  timeout: "the server did not answer within 4 seconds",
  network: "the server could not be reached",
  server: "the server answered with an error",
};

function copy(s: ConnStatus): { label: string; title: string; body: string } {
  const why = s.failure ? FAILURE[s.failure] + (s.httpStatus ? ` (HTTP ${s.httpStatus})` : "") : "";
  switch (s.state) {
    case "connected":
      return { label: "Connected", title: "Connected", body: "The MargDarshak server is responding." };
    case "reconnecting":
      return { label: "Checking…", title: "Connection problem", body: `The last check failed: ${why}. Checking again now; one failed check can be a brief hiccup.` };
    case "unavailable":
      return {
        label: "Server unavailable",
        title: "Backend unavailable. Retrying connection…",
        body: `Your device is online, but the MargDarshak server is not responding: ${why}. It may be starting up or redeploying. Anything you started carries on once it is back.`,
      };
    case "offline":
      return { label: "Offline", title: "Your device is offline", body: "There is no network connection on this device, so the server cannot be checked. This updates by itself when you reconnect." };
    default:
      return { label: "Checking…", title: "Checking connection…", body: "Asking the MargDarshak server whether it is responding." };
  }
}

export function ConnectionStatus() {
  const s = useBackendConnection();
  const c = copy(s);
  const problem = s.state === "unavailable" || s.state === "offline" || s.state === "reconnecting";
  // Announce problems and the recovery after one; a normal first "Connected" stays quiet.
  const hadProblem = useRef(false);
  const [say, setSay] = useState("");
  useEffect(() => {
    if (problem) { hadProblem.current = true; setSay(c.title); }
    else if (s.state === "connected" && hadProblem.current) { hadProblem.current = false; setSay("Connected to the server again."); }
  }, [s.state, problem, c.title]);
  return (
    <DialogTrigger>
      <Button aria-label={`Server connection: ${c.title}`} className="icon-btn conn-btn" data-state={s.state}>
        <span className="conn-dot" aria-hidden />
        <span className={problem ? "conn-label" : "sr-only"}>{c.label}</span>
      </Button>
      <span className="sr-only" aria-live="polite">{say}</span>
      <Popover placement="bottom end" className="popover w-72">
        <Dialog aria-label="Server connection" className="grid gap-2 p-2 text-sm outline-none">
          <p className="conn-title" data-state={s.state}>
            <span className="conn-dot" aria-hidden />
            {c.title}
          </p>
          <p className="text-ink-muted">{c.body}</p>
          {s.checkedAt && <p className="text-xs text-ink-muted">Last checked <span className="mono">{time(new Date(s.checkedAt).toISOString())}</span></p>}
          {s.state !== "offline" && (
            <button type="button" className="btn btn-secondary justify-self-start px-3 py-1.5" onClick={s.retry} disabled={s.checking}>
              {s.checking ? "Checking…" : "Check now"}
            </button>
          )}
        </Dialog>
      </Popover>
    </DialogTrigger>
  );
}
