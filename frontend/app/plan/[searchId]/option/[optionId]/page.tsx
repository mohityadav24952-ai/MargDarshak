"use client";
/** Route detail: leg timeline, connections, per-leg alternatives with filters, handoff links (§8.2). */
import { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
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
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { dayDate, duration, money, placeName, time } from "@/lib/format";

export default function OptionPage({ params }: { params: Promise<{ searchId: string; optionId: string }> }) {
  const { searchId, optionId } = use(params);
  const q = useOption(optionId);
  const handoff = useHandoffLink(optionId);
  const [altSeq, setAltSeq] = useState<number | null>(null);
  const [hotel, setHotel] = useState<HotelChoice | null>(null);
  const create = useCreateJourney();
  const router = useRouter();
  if (q.isLoading) return <Skeleton className="h-64" />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data!;
  const first = o.legs[0];
  const last = o.legs[o.legs.length - 1];
  if (!first || !last) return <ErrorState error={new Error("This option has no legs.")} />;
  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <Link href={`/plan/${searchId}`} className="text-sm underline">Back to results</Link>
      <header className="grid gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <h1 id="h1" className="text-xl font-semibold">{placeName(first.from_city)} → {placeName(last.to_city)}</h1>
          <ModeTag isDemo={o.is_demo} />
          <ProvenanceBadge tag={{ label: o.provenance_summary }} size="md" />
          {o.connections.length > 0 && <RiskChip level={o.risk_level} />}
        </div>
        <p className="mono">
          {money(o.cost)} · {duration(o.duration_min)} · leaves {dayDate(o.depart_at)} {time(o.depart_at)} · arrives {time(o.arrive_at)}
          {o.arrive_city_centre_at ? ` (city centre about ${time(o.arrive_city_centre_at)})` : ""}
        </p>
        {o.reasons.length > 0 && (
          <ul className="list-disc pl-5 text-sm text-ink-muted">{o.reasons.map((r, i) => <li key={i}>{reasonText(r)}</li>)}</ul>
        )}
        {o.contains_simulated && (
          <p className="sim-hatch rounded-[var(--radius-sm)] border border-sim p-2 text-sm text-sim">
            This route includes simulated demo inventory. Booking it in the demo issues no real ticket.
          </p>
        )}
      </header>
      <LegTimeline
        legs={o.legs}
        connections={o.connections}
        activeSeq={altSeq}
        onAlternatives={setAltSeq}
        onHandoff={(seq) => handoff.mutate(seq)}
      />
      <LastMileList items={o.last_mile} />
      {handoff.isPending && <p aria-live="polite" className="text-sm">Getting supplier link…</p>}
      {handoff.isError && <ErrorState error={handoff.error} />}
      {handoff.data && (
        <div aria-live="polite" className="rounded-[var(--radius-md)] border border-line bg-surface p-3 text-sm">
          <p className="font-medium">Book leg {handoff.data.leg_seq} on the supplier site</p>
          {handoff.data.note && <p className="text-ink-muted">{handoff.data.note}</p>}
          <ul className="mt-1 flex flex-wrap gap-3">
            {handoff.data.links.map((l) => (
              <li key={l.url}><a className="underline" href={l.url} target="_blank" rel="noopener noreferrer">{l.title}</a></li>
            ))}
          </ul>
        </div>
      )}
      {last.arrive_at && (
        <HotelSection
          cityId={last.to_city}
          arriveDate={new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date(last.arrive_at))}
          onChange={setHotel}
        />
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          isDisabled={create.isPending}
          onPress={() => create.mutate({ option_id: optionId, hotel }, { onSuccess: (j) => router.push(`/journeys/${j.id}`) })}
          className="rounded-[var(--radius-sm)] bg-teal px-4 py-2 text-surface disabled:opacity-50"
        >
          {create.isPending ? "Creating journey…" : "Book this route"}
        </Button>
        <p className="text-sm text-ink-muted">
          {o.is_demo ? "Demo journey: bookings go through simulated suppliers and issue no ticket." : "You will book each leg on the supplier's site and enter the reference."}
        </p>
      </div>
      {create.isError && <ErrorState error={create.error} />}
      {altSeq !== null && <AlternativesPanel optionId={optionId} seq={altSeq} mode={o.legs[altSeq - 1]?.mode ?? ""} />}
    </section>
  );
}
