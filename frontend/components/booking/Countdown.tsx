"use client";
/** Countdown to the real departure (D-039). Updates every 30 s, pauses while the tab is hidden, and renders
 * nothing when the time is missing, invalid or already past. Fixed height: no layout shift. Cinematic only (CSS). */
import { useEffect, useState } from "react";
import { countdown } from "@/lib/mood";
import { dayDate, time } from "@/lib/format";

export function useMinuteClock(everyMs = 30_000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    let t: ReturnType<typeof setInterval> | null = null;
    const start = () => { if (!t) { setNow(Date.now()); t = setInterval(() => setNow(Date.now()), everyMs); } };
    const stop = () => { if (t) { clearInterval(t); t = null; } };
    const onVis = () => (document.hidden ? stop() : start());
    onVis();
    document.addEventListener("visibilitychange", onVis);
    return () => { stop(); document.removeEventListener("visibilitychange", onVis); };
  }, [everyMs]);
  return now;
}

export function Countdown({ iso }: { iso: string | null | undefined }) {
  const now = useMinuteClock();
  const c = countdown(iso, now);
  if (!c || !iso) return null;
  return (
    <div className="countdown" role="timer" aria-label={`Your journey begins in ${c.text}`}>
      <span className="countdown-label">Your journey begins in</span>
      <span className="countdown-value tnum">{c.text}</span>
      <span className="countdown-when tnum">{dayDate(iso)} · {time(iso)}</span>
      <span className="countdown-line" aria-hidden />
    </div>
  );
}
