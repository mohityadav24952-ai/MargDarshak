"use client";
/** My journeys (D-034): upcoming, in-progress and completed journeys from their stored times, as photo cards. A card
 * shows the destination's own photo only when the destination is one of the catalogue's covered cities. */
import Link from "next/link";
import { Tab, TabList, TabPanel, Tabs } from "react-aria-components";
import { ArrowRight, Compass, MapTrifold } from "@phosphor-icons/react";
import { useJourneys } from "@/lib/api/hooks/journeys";
import type { JourneySummary } from "@/lib/api/types";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { StatusPill } from "@/components/booking/StatusPill";
import { dayDate, time } from "@/lib/format";
import { photoForPlace, titleDestination } from "@/lib/destinations";

function JourneyCard({ j }: { j: JourneySummary }) {
  const photo = photoForPlace(titleDestination(j.title));
  return (
    <li>
      <Link href={`/journeys/${j.id}`} className="journey-card">
        <span className="journey-card-media" aria-hidden>
          {photo ? (
            // eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails (D-033)
            <img src={photo.src} alt="" width={500} height={360} loading="lazy" decoding="async"
              onError={(e) => { e.currentTarget.hidden = true; }} />
          ) : (
            <MapTrifold size={34} weight="light" />
          )}
        </span>
        <span className="journey-card-body">
          <span className="journey-row-title">{j.title}</span>
          <span className="journey-row-meta">
            {j.start_at ? <span>{dayDate(j.start_at)}, {time(j.start_at)}</span> : <span>Dates not set</span>}
            <span>{j.passengers} {j.passengers === 1 ? "traveller" : "travellers"}</span>
            {j.parent_journey_id && <span>Return trip</span>}
          </span>
          <span className="journey-card-tags">
            <ModeTag isDemo={j.is_demo} />
            <StatusPill status={j.status} kind="journey" />
          </span>
        </span>
        <span className="journey-card-go">View details <ArrowRight aria-hidden size={16} /></span>
      </Link>
    </li>
  );
}

function List({ items, empty }: { items: JourneySummary[]; empty: string }) {
  if (!items.length) return <p className="journeys-none">{empty}</p>;
  return <ul className="journey-cards">{items.map((j) => <JourneyCard key={j.id} j={j} />)}</ul>;
}

export default function JourneysPage() {
  const q = useJourneys();
  const now = Date.now();
  const list = [...(q.data ?? [])].sort((a, b) => (a.start_at ?? "").localeCompare(b.start_at ?? ""));
  const done = list.filter((j) => j.end_at && Date.parse(j.end_at) < now).reverse();
  const active = list.filter((j) => !done.includes(j) && j.start_at && Date.parse(j.start_at) <= now);
  const upcoming = list.filter((j) => !done.includes(j) && !active.includes(j));
  const first = upcoming.length ? "upcoming" : active.length ? "active" : done.length ? "done" : "upcoming";
  return (
    <section aria-labelledby="h1" className="journeys-page">
      <header className="page-head">
        <p className="page-eyebrow">Your travels</p>
        <h1 id="h1" className="page-title">My journeys</h1>
        <p className="page-sub">Every journey you started from a route, with its booking state. Demo journeys stay separate from real ones.</p>
      </header>
      {q.isLoading && <div className="grid gap-3" aria-busy="true"><Skeleton className="h-28" /><Skeleton className="h-28" /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && q.data.length === 0 && (
        <EmptyState title="No journeys yet">
          Plan a route, open it and choose “Continue to booking”. It will appear here.{" "}
          <Link className="btn btn-primary mt-3" href="/"><Compass aria-hidden size={18} /> Plan a journey</Link>
        </EmptyState>
      )}
      {q.data && q.data.length > 0 && (
        <Tabs defaultSelectedKey={first} className="journeys-tabs">
          <TabList aria-label="Journeys by time" className="seg-tabs">
            <Tab id="upcoming" className="seg-tab">Upcoming <span className="seg-count">{upcoming.length}</span></Tab>
            <Tab id="active" className="seg-tab">In progress <span className="seg-count">{active.length}</span></Tab>
            <Tab id="done" className="seg-tab">Completed <span className="seg-count">{done.length}</span></Tab>
          </TabList>
          <TabPanel id="upcoming"><List items={upcoming} empty="No upcoming journeys." /></TabPanel>
          <TabPanel id="active"><List items={active} empty="Nothing in progress right now." /></TabPanel>
          <TabPanel id="done"><List items={done} empty="No completed journeys yet." /></TabPanel>
        </Tabs>
      )}
    </section>
  );
}
