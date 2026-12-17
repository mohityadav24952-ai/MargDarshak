"use client";
/** A compact summary that slides in once the journey header has scrolled away (D-039, Cinematic only via CSS).
 * Everything comes from the journey: its title, the real departure countdown and the confirmed booking count.
 * "Add to Calendar" takes the traveller to the calendar card and its own Google Calendar / .ics actions. */
import { useEffect, useState, type RefObject } from "react";
import { CalendarBlank } from "@phosphor-icons/react";
import { countdown } from "@/lib/mood";
import { useMinuteClock } from "./Countdown";

export function JourneyStickyBar({ watch, title, startIso, confirmed, total }: {
  watch: RefObject<HTMLElement | null>; title: string; startIso: string | null | undefined; confirmed: number; total: number;
}) {
  const [shown, setShown] = useState(false);
  const now = useMinuteClock(60_000);
  useEffect(() => {
    const el = watch.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setShown(!e?.isIntersecting && (e?.boundingClientRect.top ?? 0) < 0), { threshold: 0 });
    io.observe(el);
    return () => io.disconnect();
  }, [watch]);
  const c = countdown(startIso, now);
  const toCalendar = () => {
    const card = document.getElementById("cal-h")?.closest("section");
    card?.scrollIntoView({ behavior: "smooth", block: "center" });
    card?.querySelector<HTMLElement>(".cal-google, .cal-ics")?.focus({ preventScroll: true });
  };
  return (
    <div className="jbar" data-shown={shown ? "" : undefined} aria-hidden={!shown} inert={!shown}>
      <span className="jbar-title">{title}</span>
      {c && <span className="jbar-meta tnum">Starts in {c.text}</span>}
      <span className="jbar-meta tnum">{confirmed}/{total} confirmed</span>
      <button type="button" className="jbar-cta magnetic" onClick={toCalendar}><CalendarBlank aria-hidden size={16} /> Add to Calendar</button>
    </div>
  );
}
