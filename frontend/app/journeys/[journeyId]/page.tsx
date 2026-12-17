"use client";
/** Journey workspace route: Rahii mirrors the journey's real status (one line per status change; never a
 * "confirmed" line before the journey is confirmed). */
import { use } from "react";
import { Rahii } from "@/components/rahii/Rahii";
import { outfitHint } from "@/components/rahii/engine/outfit";
import { journeyContext, journeyFacts, useJourneyBridge } from "@/components/rahii/bridges";
import { useJourney } from "@/lib/api/hooks/journeys";
import { BookingWorkspace } from "@/components/booking/BookingWorkspace";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";

export default function JourneyPage({ params }: { params: Promise<{ journeyId: string }> }) {
  const { journeyId } = use(params);
  const q = useJourney(journeyId);
  useJourneyBridge(q.data);
  if (q.isLoading) return <div className="grid gap-4" aria-busy="true"><Skeleton className="h-28" /><Skeleton className="h-64" /></div>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  return (
    <BookingWorkspace
      j={q.data!}
      companion={<Rahii size={72} side="left" context={journeyContext(q.data!)} contextKey={q.data!.status} facts={journeyFacts(q.data!)}
        outfitHint={outfitHint({ mode: q.data!.legs.find((l) => l.is_active && l.kind !== "stay")?.mode })} />}
    />
  );
}
