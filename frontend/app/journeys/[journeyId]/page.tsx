"use client";
/** Journey workspace route: the companion mirrors the journey's real status (one line per status change; never a
 * "confirmed" line before the journey is confirmed). */
import { use } from "react";
import { MascotDialogue } from "@/components/content/MascotDialogue";
import { contextFor } from "@/lib/content/selector";
import { useRahiiState } from "@/components/rahii/useRahiiState";
import { useJourney } from "@/lib/api/hooks/journeys";
import { BookingWorkspace } from "@/components/booking/BookingWorkspace";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";

export default function JourneyPage({ params }: { params: Promise<{ journeyId: string }> }) {
  const { journeyId } = use(params);
  const q = useJourney(journeyId);
  const rahii = useRahiiState({ loading: q.isLoading, error: q.isError, journeyStatus: q.data?.status });
  if (q.isLoading) return <div className="grid gap-4" aria-busy="true"><Skeleton className="h-28" /><Skeleton className="h-64" /></div>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  return (
    <BookingWorkspace
      j={q.data!}
      companion={<MascotDialogue context={contextFor({ journeyStatus: q.data!.status })} baseState={rahii} size={72} side="left" />}
    />
  );
}
