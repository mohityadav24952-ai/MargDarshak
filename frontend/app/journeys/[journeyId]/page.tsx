"use client";
import { use } from "react";
import Link from "next/link";
import { useJourney } from "@/lib/api/hooks/journeys";
import { BookingWorkspace } from "@/components/booking/BookingWorkspace";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";

export default function JourneyPage({ params }: { params: Promise<{ journeyId: string }> }) {
  const { journeyId } = use(params);
  const q = useJourney(journeyId);
  return (
    <div className="grid gap-3">
      <Link href="/journeys" className="text-sm underline">All journeys</Link>
      {q.isLoading && <Skeleton className="h-64" />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && <BookingWorkspace j={q.data} />}
    </div>
  );
}
