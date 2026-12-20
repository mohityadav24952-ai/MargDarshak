"use client";
/** Plan page loading state: placeholders in the page's own layout (route header, route cards, map) and one status
 * line that walks through what the planner does. Screen readers hear one steady message; the rotating line is
 * decorative. Skeleton pulse and the route marker stop under reduced motion (global rule + .busy-glyph rules). */
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/Skeleton";

const LINES = [
  "Hold tight! We're mapping your journey…",
  "Comparing routes and travel options…",
  "Finding the right connections…",
  "Checking journey details…",
  "Putting your travel plan together…",
];
const STEP_MS = 3500;
const SLOW_MS = 15000;

function RouteGlyph() {
  return (
    <svg className="busy-glyph" viewBox="0 0 64 16" width="64" height="16" aria-hidden focusable="false">
      <line x1="6" y1="8" x2="58" y2="8" className="busy-glyph-line" />
      <circle cx="6" cy="8" r="3.5" className="busy-glyph-stop" />
      <circle cx="58" cy="8" r="3.5" className="busy-glyph-stop" />
      <circle cx="6" cy="8" r="2.5" className="busy-glyph-marker" />
    </svg>
  );
}

/** The status line on its own, so the rotation re-renders only this element. */
export function PlanLoadingStatus({ label }: { label: string }) {
  const [i, setI] = useState(0);
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const step = setInterval(() => setI((n) => (n + 1) % LINES.length), STEP_MS);
    const late = setTimeout(() => setSlow(true), SLOW_MS);
    return () => { clearInterval(step); clearTimeout(late); };
  }, []);
  return (
    <div className="plan-loading-status" role="status" aria-live="polite">
      <RouteGlyph />
      <div className="min-w-0">
        <span className="sr-only">{label}</span>
        <p key={i} className="plan-loading-line" aria-hidden>{LINES[i]}</p>
        {slow && (
          <p className="plan-loading-slow">
            Still working. Routes with many connections take longer to check; this page updates by itself.
          </p>
        )}
      </div>
    </div>
  );
}

function CardSkeleton() {
  return (
    <div className="plan-loading-card" aria-hidden>
      <div className="flex items-center justify-between gap-4">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="h-4 w-20" />
      </div>
      <div className="flex items-center gap-4">
        <Skeleton className="h-8 w-16" />
        <Skeleton className="h-px flex-1" />
        <Skeleton className="h-8 w-16" />
        <Skeleton className="ml-auto h-8 w-24" />
      </div>
      <Skeleton className="h-2 w-full" />
      <Skeleton className="h-4 w-40" />
    </div>
  );
}

/** Route cards only: used while a search runs and has no progress to show yet. */
export function PlanResultsLoading() {
  return (
    <div className="grid gap-4">
      <PlanLoadingStatus label="Searching for routes. Results appear here when ready." />
      <div className="results-list">
        <CardSkeleton />
        <CardSkeleton />
      </div>
    </div>
  );
}

/** The whole page: shown while the trip itself is loading. */
export function PlanLoading() {
  return (
    <section className="grid gap-6" aria-busy="true" aria-label="Loading your journey plan">
      <div className="plan-loading-hero" aria-hidden>
        <div className="plan-hero-inner">
          <div className="grid min-w-0 flex-1 gap-3">
            <Skeleton className="h-9 w-[min(420px,80%)]" />
            <div className="flex flex-wrap gap-3">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-4 w-20" />
              <Skeleton className="h-4 w-16" />
            </div>
          </div>
        </div>
      </div>
      <div className="plan-grid">
        <div className="grid min-w-0 gap-4">
          <PlanLoadingStatus label="Loading your journey plan." />
          <div className="results-list">
            <CardSkeleton />
            <CardSkeleton />
            <CardSkeleton />
          </div>
        </div>
        <div className="plan-aside" aria-hidden>
          <Skeleton className="h-[420px]" />
        </div>
      </div>
    </section>
  );
}
