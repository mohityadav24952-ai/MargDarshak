"use client";
/** Add confirmed tickets to a calendar (D-027). Only legs the backend reports as genuinely confirmed are offered;
 * the rest are listed with the reason. Google Calendar links open a prefilled event for the traveller to review
 * and save (no OAuth). The .ics file carries the chosen reminders; its events use the leg id as UID, so a second
 * import updates them instead of duplicating. Google links cannot de-duplicate, so this device remembers which
 * ones were opened and says so. */
import { useEffect, useState } from "react";
import { Button } from "react-aria-components";
import { CalendarBlank, DownloadSimple, GoogleLogo } from "@phosphor-icons/react";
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
  const [notice, setNotice] = useState<{ tone: "info" | "good"; text: string } | null>(null);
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
    setNotice({ tone: "good", text: `Itinerary downloaded as ${a.download}. Open the file to add the events to your calendar.` });
  }

  if (q.isLoading) {
    return (
      <section className="cal-card" aria-busy="true" aria-label="Your journey, on time">
        <span className="cal-skel" /><span className="cal-skel short" />
        <p className="sr-only">Checking which tickets are confirmed…</p>
      </section>
    );
  }
  if (q.isError || !d) {
    return (
      <section className="cal-card" aria-label="Your journey, on time">
        <p role="alert" className="cal-feedback" data-tone="bad">Calendar details could not be loaded. Check your connection and try again.</p>
        <Button className="btn btn-quiet justify-start" onPress={() => q.refetch()}>Try again</Button>
      </section>
    );
  }

  const openedText = (key: string) => (opened[key] ? `Opened in Google Calendar on ${dayDate(opened[key])}. Open it again only if you did not save it.` : null);
  const wj = d.whole_journey;
  const confirmedNote = d.all_confirmed ? `All ${d.events.length} confirmed ${d.events.length === 1 ? "ticket" : "tickets"}`
    : `${d.events.length} confirmed ${d.events.length === 1 ? "ticket" : "tickets"} so far`;

  function openGoogle(key: string) {
    markOpened(key);
    setNotice({ tone: "info", text: "Google Calendar opened in a new tab. The event is saved only after you press Save there." });
  }

  return (
    <section className="cal-card" aria-labelledby="cal-h">
      <div className="cal-head">
        <span className="cal-icon" aria-hidden>
          <CalendarBlank size={22} weight="duotone" />
        </span>
        <div className="min-w-0">
          <h3 id="cal-h" className="cal-title">Your journey, on time</h3>
          <p className="cal-sub">Take your travel plans with you: add confirmed tickets to your calendar.</p>
        </div>
      </div>

      {d.events.length === 0 ? (
        <p className="cal-empty">
          Tickets appear here once they are confirmed. A booking made on a provider&rsquo;s site counts after you mark it booked with its reference.
        </p>
      ) : (
        <>
          {wj && (
            <div className="cal-summary">
              <span className="cal-route">{wj.title}</span>
              <span className="cal-when">
                <span className="tnum">{dayDate(wj.start)}</span>
                <span className="cal-dot" aria-hidden>·</span>
                <span className="tnum">Departs {time(wj.start)}</span>
                {dayDate(wj.start) !== dayDate(wj.end) && <><span className="cal-dot" aria-hidden>·</span><span className="tnum">Arrives {dayDate(wj.end)}, {time(wj.end)}</span></>}
              </span>
              <span className="cal-count">{confirmedNote}{d.all_confirmed ? "" : "; only confirmed legs are added"}</span>
            </div>
          )}

          <fieldset className="cal-reminders">
            <legend>Remind me before departure <span className="cal-hint">(in the downloaded itinerary, up to 3)</span></legend>
            <div className="cal-chips">
              {d.reminder_choices.map((m) => {
                const on = chosen.includes(m);
                return (
                  <label key={m} className="cal-chip" data-on={on ? "" : undefined}>
                    <input type="checkbox" checked={on} disabled={!on && chosen.length >= 3}
                      onChange={() => setReminders(on ? chosen.filter((x) => x !== m) : [...chosen, m].sort((a, b) => a - b))} />
                    <span>{REMINDER_TEXT[m] ?? `${m} min`} before</span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          <div className="cal-cta">
            {wj && (
              <a className="btn btn-primary cal-google magnetic" href={wj.google_url} target="_blank" rel="noopener noreferrer"
                onClick={() => openGoogle(`whole:${j.id}`)}>
                <GoogleLogo aria-hidden size={18} weight="bold" /> Add to Google Calendar
              </a>
            )}
            <button type="button" className="btn btn-quiet cal-ics" onClick={() => void ics()} disabled={download.state === "busy"}>
              <DownloadSimple aria-hidden size={18} />
              {download.state === "busy" && download.key === "all" ? "Preparing…" : "Download travel itinerary (.ics)"}
            </button>
          </div>
          <p className="cal-fine">Google Calendar uses your Google default reminders; the downloaded itinerary carries the reminders chosen above,
            and importing it again updates the same events instead of adding copies.</p>
          {wj && openedText(`whole:${j.id}`) && <p className="cal-fine">{openedText(`whole:${j.id}`)}</p>}

          <details className="cal-legs">
            <summary>Add single legs instead ({d.events.length})</summary>
            <ul className="cal-list" aria-label="Confirmed legs">
              {d.events.map((e) => (
                <li key={e.leg_id} className="cal-item">
                  <span className="cal-item-title">{e.title}</span>
                  <span className="cal-item-meta tnum">
                    {span(e, e.overnight)}{e.overnight ? " (overnight)" : ""}
                    {e.booking_ref ? `. Reference ${e.booking_ref}` : ""}
                  </span>
                  <span className="cal-actions">
                    <a href={e.google_url} target="_blank" rel="noopener noreferrer" aria-label="Google Calendar" onClick={() => openGoogle(e.leg_id)}>
                      <GoogleLogo aria-hidden size={14} /> Google Calendar
                    </a>
                    <button type="button" onClick={() => void ics(e)} disabled={download.state === "busy"}>
                      <DownloadSimple aria-hidden size={14} /> {download.state === "busy" && download.key === e.leg_id ? "Preparing…" : ".ics file"}
                    </button>
                  </span>
                  {openedText(e.leg_id) && <span className="cal-item-meta">{openedText(e.leg_id)}</span>}
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
      <div aria-live="polite">
        {download.state === "error" && <p role="alert" className="cal-feedback" data-tone="bad">The itinerary file could not be prepared. Nothing was downloaded; try again in a moment.</p>}
        {download.state !== "error" && notice && <p className="cal-feedback" data-tone={notice.tone}>{notice.text}</p>}
      </div>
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
