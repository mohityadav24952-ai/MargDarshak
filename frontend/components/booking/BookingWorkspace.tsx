"use client";
/** Journey booking workspace (§8.2; cinematic stage 6, D-023): the journey as three steps — travellers, bookings,
 * history — beside its progress, map and calendar. Every action is one the server lists for the leg
 * (`leg.actions`); irreversible ones go through ApprovalDialog. Status words come from the backend status only. */
import { photoForCity, ILLUSTRATION, type JourneyPhoto } from "@/lib/journeyPhoto";
import { departureMood } from "@/lib/mood";
import { RAHII_ENABLED } from "@/lib/features";
import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowsClockwise, ShieldWarning, Stamp } from "@phosphor-icons/react";
import { Button } from "react-aria-components";
import type { JourneyOut } from "@/lib/api/types";
import {
  useBookAll,
  useBookLeg,
  useDisrupt,
  useHandoffConfirm,
  useHandoffOpened,
  usePlanReturn,
  useRequestCancel,
} from "@/lib/api/hooks/journeys";
import { LegBookingCard } from "./LegBookingCard";
import { TravellerForm } from "./TravellerForm";
import { ApprovalDialog } from "./ApprovalDialog";
import { EventTimeline } from "./EventTimeline";
import { StatusPill } from "./StatusPill";
import { TripProgress } from "./TripProgress";
import { ErrorState } from "@/components/ui/ErrorState";
import { ModeTag } from "@/components/ui/ModeTag";
import { CalendarPanel } from "./CalendarPanel";
import { JourneyStickyBar } from "./JourneyStickyBar";
import { TripCompleteDialog, arrivalShown, liveTripComplete, markArrivalShown } from "./TripCompleteDialog";
import { dayDate, time } from "@/lib/format";
import { StayPlanner } from "@/components/hotels/StayPlanner";
import { useBusyNotice } from "@/lib/busy";

export function BookingWorkspace({ j, companion }: { j: JourneyOut; companion?: ReactNode }) {
  const router = useRouter();
  const book = useBookLeg(j.id);
  const all = useBookAll(j.id);
  const cancel = useRequestCancel(j.id);
  const opened = useHandoffOpened(j.id);
  const confirm = useHandoffConfirm(j.id);
  const disrupt = useDisrupt(j.id);
  const ret = usePlanReturn(j.id);
  const [approvalId, setApprovalId] = useState<string | null>(null);
  const busy = j.active_saga?.status === "RUNNING";
  // Only the latest action's error is shown (D-030): an old "add travellers first" no longer lingers after the
  // travellers are saved and makes the page look stuck.
  const mutations = { book, all, cancel, opened, confirm, disrupt, ret };
  const [lastAction, setLastAction] = useState<keyof typeof mutations | null>(null);
  const start = (k: keyof typeof mutations) => {
    for (const [name, m] of Object.entries(mutations)) if (name !== k) m.reset();
    setLastAction(k);
  };
  const err = lastAction ? mutations[lastAction].error : null;
  // Arrival dialog (D-031): opens by itself once per journey (localStorage mark), from the demo preview's
  // simulated arrival or, for a Live journey, when every confirmed leg has arrived by schedule.
  const [arrival, setArrival] = useState<null | "simulated" | "live">(null);
  const openArrival = useCallback((kind: "simulated" | "live") => {
    if (arrivalShown(j.id)) return;
    markArrivalShown(j.id);
    setArrival(kind);
  }, [j.id]);
  const onSimulatedArrival = useCallback(() => openArrival("simulated"), [openArrival]);
  useEffect(() => {
    if (j.is_demo) return;
    const check = () => { if (liveTripComplete(j, Date.now())) openArrival("live"); };
    check();
    const t = setInterval(check, 60_000);
    return () => clearInterval(t);
  }, [j, openArrival]);
  const planReturn = () => { start("ret"); ret.mutate(undefined, { onSuccess: (r) => router.push(`/plan/${r.search_session_id}`) }); };
  const pending = j.pending_approvals[0];
  const active = j.legs.filter((l) => l.is_active).sort((a, b) => a.seq - b.seq);
  const replaced = j.legs.filter((l) => !l.is_active);
  const confirmed = active.filter((l) => l.status === "CONFIRMED").length;
  const processing = j.legs.some((l) => l.is_active && l.status === "PROCESSING");
  const booking = busy || processing || all.isPending || book.isPending;
  useBusyNotice(`booking-${j.id}`, booking ? {
    kind: "booking",
    title: "Booking in progress",
    body: j.is_demo
      ? "Working through each leg of this demo trip. No real ticket is issued. Progress is saved, so leaving this page loses nothing."
      : "Working through each leg with its provider. Each result shows on this page once it is known. Progress is saved, so leaving this page loses nothing.",
    detail: `${confirmed} of ${active.length} ${active.length === 1 ? "booking" : "bookings"} confirmed`,
    demo: j.is_demo,
  } : null);
  useBusyNotice(`return-${j.id}`, ret.isPending ? {
    kind: "return",
    title: "Setting up your return trip",
    body: "Creating a new search for the way back. It opens in a moment.",
  } : null);

  const photo = photoForCity(j.destination_id);
  const headRef = useRef<HTMLElement>(null);
  const mood = departureMood(j.start_at);
  return (
    <section aria-labelledby="jh" className="journey-page" data-rahii-quiet={busy ? "" : undefined} data-mood={mood}>
      <Link href="/journeys" className="back-link"><ArrowLeft aria-hidden size={16} /> All journeys</Link>
      <JourneyStickyBar watch={headRef} title={j.title} startIso={j.start_at} confirmed={confirmed} total={active.length} />

      <header className="journey-head has-photo" ref={headRef}
        style={{ "--glow": photo.kind === "illustration" ? undefined : `url("${photo.src}")` } as CSSProperties}>
        <JourneyHeadImage photo={photo} />
        {photo.credit ? (
          <a className="journey-head-credit" href={photo.credit.source} target="_blank" rel="noopener noreferrer">
            {photo.caption}. Photo: {photo.credit.author}, {photo.credit.license}
          </a>
        ) : <span className="journey-head-credit">{photo.caption}</span>}
        <div className="min-w-0 grid gap-2">
          <h1 id="jh" className="option-title">{j.title}</h1>
          <p className="option-meta">
            {j.start_at && <span>{dayDate(j.start_at)}, {time(j.start_at)}{j.end_at ? ` to ${dayDate(j.end_at)}, ${time(j.end_at)}` : ""}</span>}
            <span>{j.passengers} {j.passengers === 1 ? "traveller" : "travellers"}</span>
            {j.parent_journey_id && <span>Return trip</span>}
            <ModeTag isDemo={j.is_demo} />
          </p>
          <p className="flex flex-wrap items-center gap-3" aria-live="polite">
            <StatusPill status={j.status} kind="journey" size="md" />
            <span className="text-sm text-ink-muted">{confirmed} of {active.length} {active.length === 1 ? "booking" : "bookings"} confirmed</span>
            {busy && <span role="status" className="text-sm text-champagne">Working on your bookings…</span>}
          </p>
        </div>
        {companion && RAHII_ENABLED && <div className="journey-companion">{companion}</div>}
      </header>

      {j.open_recovery_case_id && (
        <div role="alert" className="callout" data-tone="bad">
          <ShieldWarning aria-hidden size={22} />
          <div className="min-w-0">
            <p className="font-medium">Part of this trip needs attention.</p>
            <p className="text-sm text-ink-muted">A leg was disrupted or could not be booked. MargDarshak has prepared options; nothing changes until you choose.</p>
          </div>
          <Link className="btn btn-primary" href={`/recovery/${j.open_recovery_case_id}`}>See recovery options</Link>
        </div>
      )}
      {pending && (
        <div className="callout" data-tone="warn">
          <Stamp aria-hidden size={22} />
          <div className="min-w-0">
            <p className="font-medium">An approval is waiting for you.</p>
            <p className="text-sm text-ink-muted">Review the exact change and any fees before anything happens.</p>
          </div>
          <Button className="btn btn-secondary" onPress={() => setApprovalId(pending.id)}>Review it</Button>
        </div>
      )}

      <div className="option-grid">
        <div className="option-main">
          <section aria-labelledby="step-travellers" className="step">
            <h2 id="step-travellers" className="step-h"><span className="step-n" aria-hidden>1</span>Travellers</h2>
            <TravellerForm journeyId={j.id} passengers={j.passengers} complete={j.travellers_complete} />
          </section>

          <section aria-labelledby="step-book" className="step">
            <div className="step-row">
              <h2 id="step-book" className="step-h"><span className="step-n" aria-hidden>2</span>Bookings</h2>
              {j.can_book_all && (
                <Button isDisabled={!j.travellers_complete || all.isPending || busy} onPress={() => { if (all.isPending) return; start("all"); all.mutate(undefined); }} className="btn btn-primary">
                  {all.isPending ? "Starting…" : j.is_demo ? "Book all remaining legs (demo)" : "Start booking all legs"}
                </Button>
              )}
            </div>
            {!j.travellers_complete && <p className="text-sm text-ink-muted">Add traveller details first; booking unlocks once they are saved.</p>}
            {err && <ErrorState error={err} />}
            <div className="grid gap-3">
              {active.map((leg) => (
                <LegBookingCard
                  key={leg.id}
                  leg={leg}
                  busy={(leg.booking_mode === "HANDOFF" ? false : busy) || book.isPending || confirm.isPending}
                  travellersComplete={j.travellers_complete}
                  onBook={() => { if (book.isPending) return; start("book"); book.mutate(leg.id); }}
                  onCancel={() => { start("cancel"); cancel.mutate(leg.id, { onSuccess: (a) => setApprovalId((a as { id: string }).id) }); }}
                  onHandoffOpened={() => { start("opened"); opened.mutate(leg.id); }}
                  onHandoffConfirm={(outcome, reference) => { start("confirm"); confirm.mutate({ legId: leg.id, outcome, reference }); }}
                  demoControls={
                    j.is_demo && leg.status === "CONFIRMED" ? (
                      <Button className="btn btn-demo sim-hatch" onPress={() => { start("disrupt"); disrupt.mutate(leg.id); }} isDisabled={disrupt.isPending}>
                        Disrupt this leg now (demo)
                      </Button>
                    ) : null
                  }
                />
              ))}
            </div>
            {replaced.length > 0 && (
              <details className="activity-details">
                <summary>Replaced legs ({replaced.length})</summary>
                <div className="mt-2 grid gap-2">
                  {replaced.map((leg) => (
                    <LegBookingCard key={leg.id} leg={leg} busy travellersComplete={j.travellers_complete} onBook={() => {}} onCancel={() => {}} onHandoffOpened={() => {}} onHandoffConfirm={() => {}} />
                  ))}
                </div>
              </details>
            )}
          </section>

          <StayPlanner j={j} />

          <section aria-labelledby="step-hist" className="step">
            <h2 id="step-hist" className="step-h"><span className="step-n" aria-hidden>3</span>History</h2>
            <EventTimeline journeyId={j.id} />
          </section>
        </div>

        <aside className="option-aside" aria-label="Trip overview">
          <TripProgress j={j} onSimulatedArrival={onSimulatedArrival} />
          <section aria-labelledby="tools-h" className="summary-card">
            <h2 id="tools-h" className="summary-title">Take it with you</h2>
            <div className="grid gap-2">
              <CalendarPanel j={j} />
              {!j.parent_journey_id && (
                <Button className="btn btn-secondary justify-center magnetic" isDisabled={ret.isPending}
                  onPress={planReturn}>
                  <ArrowsClockwise aria-hidden size={18} /> {ret.isPending ? "Starting…" : "Plan the return trip"}
                </Button>
              )}
            </div>
          </section>
        </aside>
      </div>
      {arrival && (
        <TripCompleteDialog
          j={j}
          simulated={arrival === "simulated"}
          onClose={() => setArrival(null)}
          onPlanReturn={j.parent_journey_id ? undefined : planReturn}
          returnPending={ret.isPending}
        />
      )}
      {approvalId && <ApprovalDialog approvalId={approvalId} journeyId={j.id} onClose={() => setApprovalId(null)} />}
    </section>
  );
}

/** The header photo; falls back to the illustration if the photo fails, so the header is never an empty block. */
function JourneyHeadImage({ photo }: { photo: JourneyPhoto }) {
  const [failed, setFailed] = useState(false);
  const p = failed ? ILLUSTRATION : photo;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails (D-033)
    <img key={p.src} src={p.srcSet ? p.src.replace("/500px-", "/960px-") : p.src} srcSet={p.srcSet} sizes="(min-width: 1200px) 1200px, 100vw"
      alt="" width={960} height={600} className="journey-head-img" onError={() => setFailed(true)} />
  );
}
