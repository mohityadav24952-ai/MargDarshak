"use client";
import Link from "next/link";
import { ErrorState } from "@/components/ui/ErrorState";

/** Route-level error boundary: what happened, what to do, the request ID (ErrorState) and a way home. */
export default function RouteError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <section className="fallback-page" aria-labelledby="err-h">
      <h1 id="err-h" className="option-title">Something went wrong on this page</h1>
      <div className="w-full max-w-xl text-left"><ErrorState error={error} onRetry={reset} /></div>
      <Link href="/" className="btn btn-secondary">Back to planning</Link>
    </section>
  );
}
