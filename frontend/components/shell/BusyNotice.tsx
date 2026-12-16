"use client";
/** Work-in-progress panel (D-026): tells the traveller what MargDarshak is doing right now (starting a search,
 * planning, booking, recovering) and how long it has been at it. Screens register work with `useBusyNotice`
 * (lib/busy.ts). Hidden while the backend is still waking, because the wake notice already explains that wait.
 * It appears only after a short delay, so quick actions never flash it; work the server says began earlier (after a
 * reload) shows at once. */
import { useEffect, useState } from "react";
import { X } from "@phosphor-icons/react";
import { pickBusy, useBusyStore } from "@/lib/busy";
import { useAppStore } from "@/lib/store";
import { ModeTag } from "@/components/ui/ModeTag";

const SHOW_AFTER_MS = 500;

function RouteGlyph() {
  return (
    <svg className="busy-glyph" viewBox="0 0 64 16" width="64" height="16" aria-hidden focusable="false">
      <line x1="6" y1="8" x2="58" y2="8" className="busy-glyph-line" />
      <circle cx="6" cy="8" r="3.5" className="busy-glyph-stop" />
      <circle cx="58" cy="8" r="3.5" className="busy-glyph-stop" />
      <circle cx="6" cy="8" r="2.5" className="busy-glyph-marker" />
    </svg>
  );
}

export function BusyNotice() {
  const entries = useBusyStore((s) => s.entries);
  const hidden = useBusyStore((s) => s.hidden);
  const hide = useBusyStore((s) => s.hide);
  const ready = useAppStore((s) => s.backendAwake && (Boolean(s.sessionToken) || s.authKind === "supabase"));
  const top = pickBusy(entries, hidden);
  const topId = top?.id ?? null;
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!topId) return;
    setNow(Date.now());
    const id = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(id);
  }, [topId]);

  const visible = Boolean(top && ready && (top.since < top.addedAt - SHOW_AFTER_MS || now - top.addedAt >= SHOW_AFTER_MS));
  // The live region stays mounted so screen readers announce each change of phase, not the ticking clock.
  const announce = visible && top ? `${top.title}${top.demo ? " (demo)" : ""}. ${top.detail ?? ""}` : "";
  const secs = top ? Math.max(0, Math.floor((now - top.since) / 1000)) : 0;
  const clock = secs < 60 ? `${secs} s` : `${Math.floor(secs / 60)} min ${String(secs % 60).padStart(2, "0")} s`;

  return (
    <>
    <div className="sr-only" aria-live="polite" aria-atomic="true">{announce}</div>
    {visible && top && (
    <div className="busy-notice" data-kind={top.kind}>
      <RouteGlyph />
      <div className="busy-main">
        <p className="busy-title">
          <span>{top.title}</span>
          {top.demo && <ModeTag isDemo />}
        </p>
        <p className="busy-text">{top.body}</p>
        {top.detail && <p className="busy-detail">{top.detail}</p>}
      </div>
      <span className="busy-clock mono" aria-hidden>{clock}</span>
      <button type="button" className="busy-hide" onClick={() => hide(top.id)} aria-label="Hide this message">
        <X size={16} aria-hidden />
      </button>
    </div>
    )}
    </>
  );
}
