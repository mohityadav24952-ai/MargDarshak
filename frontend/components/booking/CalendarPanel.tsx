"use client";
/** Add confirmed tickets to a calendar (D-027). Only legs the backend reports as genuinely confirmed are offered;
 * the rest are listed with the reason. Google Calendar links open a prefilled event for the traveller to review
 * and save (no OAuth). The .ics file carries the chosen reminders; its events use the leg id as UID, so a second
 * import updates them instead of duplicating. Google links cannot de-duplicate, so this device remembers which
 * ones were opened and says so. */
import { useEffect, useState } from "react";
import { Button } from "react-aria-components";
import { CalendarPlus } from "@phosphor-icons/react";
import { api } from "@/lib/api/client";
import { useCalendar } from "@/lib/api/hooks/journeys";
import type { CalendarEventOut, JourneyOut } from "@/lib/api/types";
import { dayDate, time } from "@/lib/format";

const REMINDER_TEXT: Record<number, string> = {
  15: "15 min", 30: "30 min", 60: "1 hour", 120: "2 hours", 180: "3 hours", 360: "6 hours", 1440: "1 day", 2880: "2 days",
};
const OPENED_KEY = "margdarshak.calendar.opened";

function readOpened(): Record<string, string> {
  try { return JSON.parse(localStorage.getItem(OPENED_KEY) ?? "{}") as Record<string, string>; } catch { return {}; }
}

function span(e: { start: string; end: string }, overnight?: boolean): string {
  return `${dayDate(e.start)}, ${time(e.start)} to ${overnight ? `${dayDate(e.end)}, ` : ""}${time(e.end)}`;
}

export function CalendarPanel({ j }: { j: JourneyOut }) {
  const q = useCalendar(j.id, j.version);
  const [reminders, setReminders] = useState<number[] | null>(null);
  const [opened, setOpened] = useState<Record<string, string>>({});
  const [download, setDownload] = useState<{ state: "idle" | "busy" | "error"; key?: string }>({ state: "idle" });
  useEffect(() => setOpened(readOpened()), []);

  const d = q.data;
  const chosen = reminders ?? d?.default_reminders ?? [];

  function markOpened(key: string) {
    const next = { ...readOpened(), [key]: new Date().toISOString() };
    try { localStorage.setItem(OPENED_KEY, JSON.stringify(next)); } catch { /* private mode: no memory */ }
    setOpened(next);
  }

  async function ics(leg?: CalendarEventOut) {
    const key = leg ? leg.leg_id : "all";
    setDownload({ state: "busy", key });
    const { data, response } = await api.GET("/api/v1/journeys/{journey_id}/calendar.ics", {
      params: { path: { journey_id: j.id }, query: { leg: leg?.leg_id, reminder: chosen } },
      parseAs: "blob",
    });
    if (!response.ok || !data) return setDownload({ state: "error", key });
    const url = URL.createObjectURL(data as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `margdarshak-${leg ? `leg-${leg.seq}` : "tickets"}.ics`;
    a.click();
    URL.revokeObjectURL(url);
    setDownload({ state: "idle" });
  }

  if (q.isLoading) return <p className="text-sm text-ink-muted" aria-busy="true">Checking which tickets are confirmed…</p>;
  if (q.isError || !d) {
    return (
      <div className="cal-panel">
        <p role="alert" className="text-sm text-danger">Calendar details could not be loaded.</p>
        <Button className="btn btn-quiet justify-start" onPress={() => q.refetch()}>Try again</Button>
      </div>
    );
  }

  const openedText = (key: string) => (opened[key] ? `Opened in Google Calendar on ${dayDate(opened[key])}; open again only if you did not save it.` : null);

  return (
    <section className="cal-panel" aria-labelledby="cal-h">
      <h3 id="cal-h" className="track-h"><CalendarPlus aria-hidden size={16} /> Add tickets to your calendar</h3>
      {d.events.length === 0 ? (
        <p className="track-note">
          Tickets appear here once they are confirmed. A booking made on a provider&rsquo;s site counts after you mark it booked with its reference.
        </p>
      ) : (
        <>
          <fieldset className="cal-reminders">
            <legend>Reminders in the .ics file (up to 3)</legend>
            {d.reminder_choices.map((m) => {
              const on = chosen.includes(m);
              return (
                <label key={m}>
                  <input type="checkbox" checked={on} disabled={!on && chosen.length >= 3}
                    onChange={() => setReminders(on ? chosen.filter((x) => x !== m) : [...chosen, m].sort((a, b) => a - b))} />
                  {REMINDER_TEXT[m] ?? `${m} min`} before
                </label>
              );
            })}
          </fieldset>
          <p className="cal-left">Google Calendar links use your Google default reminders; pick either the whole journey or single legs there, so nothing is added twice. Importing the .ics file again updates the same events.</p>

          {d.whole_journey && (
            <div className="cal-item">
              <span className="cal-item-title">Whole journey: {d.whole_journey.title}</span>
              <span className="cal-item-meta">
                {span(d.whole_journey, dayDate(d.whole_journey.start) !== dayDate(d.whole_journey.end))}
                {d.all_confirmed ? "" : `. Only the ${d.events.length} confirmed ${d.events.length === 1 ? "leg is" : "legs are"} included.`}
              </span>
              <span className="cal-actions">
                <a href={d.whole_journey.google_url} target="_blank" rel="noopener noreferrer" onClick={() => markOpened(`whole:${j.id}`)}>
                  Add whole journey to Google Calendar
                </a>
                <button type="button" onClick={() => void ics()} disabled={download.state === "busy"}>
                  {download.state === "busy" && download.key === "all" ? "Preparing…" : "Download .ics (every confirmed leg)"}
                </button>
              </span>
              {openedText(`whole:${j.id}`) && <span className="cal-item-meta">{openedText(`whole:${j.id}`)}</span>}
            </div>
          )}

          <ul className="cal-list" aria-label="Confirmed legs">
            {d.events.map((e) => (
              <li key={e.leg_id} className="cal-item">
                <span className="cal-item-title">{e.title}</span>
                <span className="cal-item-meta">
                  {span(e, e.overnight)}{e.overnight ? " (overnight)" : ""}
                  {e.booking_ref ? `. Reference ${e.booking_ref}` : ""}
                </span>
                <span className="cal-actions">
                  <a href={e.google_url} target="_blank" rel="noopener noreferrer" onClick={() => markOpened(e.leg_id)}>Google Calendar</a>
                  <button type="button" onClick={() => void ics(e)} disabled={download.state === "busy"}>
                    {download.state === "busy" && download.key === e.leg_id ? "Preparing…" : ".ics file"}
                  </button>
                </span>
                {openedText(e.leg_id) && <span className="cal-item-meta">{openedText(e.leg_id)}</span>}
              </li>
            ))}
          </ul>
        </>
      )}
      {download.state === "error" && <p role="alert" className="text-sm text-danger">The calendar file could not be prepared. Try again in a moment.</p>}
      {d.left_out.length > 0 && (
        <details className="leg-details">
          <summary>Not added yet ({d.left_out.length})</summary>
          <ul className="mt-2 grid gap-1">
            {d.left_out.map((l) => <li key={l.leg_id} className="cal-left"><span className="text-ink">{l.title}</span>: {l.reason}</li>)}
          </ul>
        </details>
      )}
    </section>
  );
}
