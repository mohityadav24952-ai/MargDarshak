"use client";
import { Rahii } from "@/components/rahii/Rahii";
import { useRahiiState } from "@/components/rahii/useRahiiState";
import { use } from "react";
import Link from "next/link";
import { useJourney } from "@/lib/api/hooks/journeys";
import { BookingWorkspace } from "@/components/booking/BookingWorkspace";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";

export default function JourneyPage({ params }: { params: Promise<{ journeyId: string }> }) {
  const { journeyId } = use(params);
  const q = useJourney(journeyId);
  const rahii = useRahiiState({ loading: q.isLoading, error: q.isError, journeyStatus: q.data?.status });
  return (
    <div className="grid gap-3">
      <div className="flex items-center gap-3">
        <Rahii state={rahii} size={40} />
        <Link href="/journeys" className="text-sm underline">All journeys</Link>
      </div>
      {q.isLoading && <Skeleton className="h-64" />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && <BookingWorkspace j={q.data} />}
    </div>
  );
}
