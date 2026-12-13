"use client";
/** Landing + structured search (P2). The chat toggle arrives with the Planner graph (P5). */
import { SearchForm } from "@/components/search/SearchForm";

export default function Home() {
  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <div>
        <h1 id="h1" className="text-2xl font-semibold">Plan a journey across India</h1>
        <p className="text-ink-muted">Bus, train, flight and hotel, combined. Every price and time shows where it came from.</p>
      </div>
      <SearchForm />
    </section>
  );
}
