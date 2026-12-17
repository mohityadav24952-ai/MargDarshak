"use client";
/** Route detail (§8.2; cinematic stage 5, D-023): the itinerary as a rail of legs and changes, with the trip
 * summary, route map and the step into booking beside it. The primary action creates the journey workspace; it
 * is labelled for what happens next (Demo: simulated booking; Live: book each leg on the supplier's site). */
import { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "@phosphor-icons/react";
import { Button } from "react-aria-components";
import { useHandoffLink, useOption } from "@/lib/api/hooks/search";
import { useCreateJourney } from "@/lib/api/hooks/journeys";
import { HotelSection } from "@/components/hotels/HotelSection";
import type { HotelChoice } from "@/lib/api/types";
import { LegTimeline } from "@/components/option/LegTimeline";
import { LastMileList } from "@/components/option/LastMileList";
import { AlternativesPanel } from "@/components/option/AlternativesPanel";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { RiskChip } from "@/components/results/RiskChip";
import { reasonText } from "@/components/results/RouteCard";
import { RouteMap, type MapLeg } from "@/components/map/RouteMap";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { photoForPlace } from "@/lib/destinations";
import { TravelQuote } from "@/components/content/TravelQuote";
import { dayDate, duration, money, MODE_LABEL, placeName, time } from "@/lib/format";

export default function OptionPage({ params }: { params: Promise<{ searchId: string; optionId: string }> }) {
  const { searchId, optionId } = use(params);
  const q = useOption(optionId);
  const handoff = useHandoffLink(optionId);
  const [altSeq, setAltSeq] = useState<number | null>(null);
  const [hotel, setHotel] = useState<HotelChoice | null>(null);
  const create = useCreateJourney();
  const router = useRouter();
  if (q.isLoading) return <div className="grid gap-4"><Skeleton className="h-24" /><Skeleton className="h-64" /></div>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data!;
  const first = o.legs[0];
  const last = o.legs[o.legs.length - 1];
  if (!first || !last) return <ErrorState error={new Error("This option has no legs. Go back to the results and pick another route.")} />;
  const mapLegs: MapLeg[] = o.legs.map((l) => ({ from: l.from_loc, to: l.to_loc, mode: l.mode, label: l.service_name }));
  const photo = photoForPlace(last.to_city);
  const changes = o.transfers === 0 ? "Direct" : `${o.transfers} ${o.transfers === 1 ? "change" : "changes"}`;

  return (
    <section aria-labelledby="h1" className="option-page">
      <Link href={`/plan/${searchId}`} className="back-link"><ArrowLeft aria-hidden size={16} /> Back to results</Link>

      <header className={`option-head${photo ? " journey-head has-photo option-photo" : ""}`}>
        {photo && (
          <>
            {/* eslint-disable-next-line @next/next/no-img-element -- Commons photo (D-033) */}
            <img src={photo.src.replace("/500px-", "/960px-")} alt="" width={960} height={540} className="journey-head-img" fetchPriority="high" />
            <a className="journey-head-credit" href={photo.credit.source} target="_blank" rel="noopener noreferrer">Photo: {photo.credit.author}, {photo.credit.license}<span className="sr-only"> (opens in a new tab)</span></a>
          </>
        )}
        <div className="grid gap-2">
        <h1 id="h1" className="option-title">
          {placeName(first.from_city)} <span aria-hidden className="option-arrow">→</span><span className="sr-only"> to </span> {placeName(last.to_city)}
        </h1>
        <p className="option-meta">
          <span>{dayDate(o.depart_at)}</span>
          <span>{o.legs.map((l) => MODE_LABEL[l.mode] ?? l.mode).join(", then ")}</span>
          <span>{changes}</span>
          <ModeTag isDemo={o.is_demo} />
        </p>
        </div>
      </header>
      <TravelQuote context="route_selected" className="option-quote" />

      {o.contains_simulated && (
        <p className="sim-note sim-hatch">This route includes simulated demo inventory. Booking it issues no real ticket.</p>
      )}

      <div className="option-grid">
        <div className="option-main">
          <LegTimeline
            legs={o.legs}
            connections={o.connections}
            activeSeq={altSeq}
            onAlternatives={(seq) => setAltSeq((cur) => (cur === seq ? null : seq))}
            onHandoff={(seq) => handoff.mutate(seq)}
          />
          {handoff.isPending && <p aria-live="polite" className="text-sm">Getting the supplier link…</p>}
          {handoff.isError && <ErrorState error={handoff.error} />}
          {handoff.data && (
            <div aria-live="polite" className="panel-note">
              <p className="font-medium">Book leg {handoff.data.leg_seq} on the supplier&rsquo;s site</p>
              {handoff.data.note && <p className="text-ink-muted">{handoff.data.note}</p>}
              <ul className="mt-1 flex flex-wrap gap-3">
                {handoff.data.links.map((l) => (
                  <li key={l.url}><a className="underline" href={l.url} target="_blank" rel="noopener noreferrer">{l.title}<span className="sr-only"> (opens in a new tab)</span></a></li>
                ))}
              </ul>
            </div>
          )}
          {altSeq !== null && <AlternativesPanel optionId={optionId} seq={altSeq} mode={o.legs[altSeq - 1]?.mode ?? ""} />}
          <LastMileList items={o.last_mile} />
          {last.arrive_at && (
            <HotelSection
              cityId={last.to_city}
              arriveDate={new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date(last.arrive_at))}
              onChange={setHotel}
            />
          )}
        </div>

        <aside className="option-aside" aria-label="Trip summary">
          <section className="summary-card" aria-labelledby="summary-h">
            <h2 id="summary-h" className="summary-title">Trip summary</h2>
            <dl className="summary-facts">
              <div><dt>Leaves</dt><dd><span className="mono">{time(o.depart_at)}</span> {dayDate(o.depart_at)}</dd></div>
              <div><dt>Arrives</dt><dd><span className="mono">{time(o.arrive_at)}</span> {dayDate(o.arrive_at)}</dd></div>
              {o.arrive_city_centre_at && <div><dt>City centre</dt><dd>about <span className="mono">{time(o.arrive_city_centre_at)}</span></dd></div>}
              <div><dt>Total time</dt><dd>{duration(o.duration_min)}</dd></div>
              <div className="summary-total"><dt>Total fare</dt><dd className="mono">{money(o.cost)}</dd></div>
            </dl>
            <div className="flex flex-wrap gap-2">
              <ProvenanceBadge tag={{ label: o.provenance_summary }} size="md" />
              {o.connections.length > 0 && <RiskChip level={o.risk_level} />}
            </div>
            {o.reasons.length > 0 && <ul className="route-card-reasons">{o.reasons.map((r, i) => <li key={i}>{reasonText(r)}</li>)}</ul>}
            <Button
              isDisabled={create.isPending}
              onPress={() => create.mutate({ option_id: optionId, hotel }, { onSuccess: (j) => router.push(`/journeys/${j.id}`) })}
              className="btn btn-primary summary-cta"
            >
              {create.isPending ? "Creating your journey…" : o.is_demo ? "Continue to demo booking" : "Continue to booking"}
            </Button>
            <p className="summary-note">
              {o.is_demo
                ? "Demo journey: bookings go through simulated suppliers and issue no ticket."
                : "Next, you book each leg on the supplier's site (trains on IRCTC) and enter the reference here."}
              {hotel ? " Your chosen stay is included." : ""}
            </p>
            {create.isError && <ErrorState error={create.error} />}
          </section>
          <RouteMap originId={first.from_city} destinationId={last.to_city} legs={mapLegs} />
        </aside>
      </div>
    </section>
  );
}
