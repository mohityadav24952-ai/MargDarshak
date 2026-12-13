"use client";
/** Landing + search (functional, P1). The full SearchForm lands in P2. */
import { useState } from "react";
import { LocationCombobox } from "@/components/search/LocationCombobox";
import type { LocationSuggestion } from "@/lib/api/hooks/locations";

export default function Home() {
  const [from, setFrom] = useState<LocationSuggestion | null>(null);
  const [to, setTo] = useState<LocationSuggestion | null>(null);
  return (
    <section aria-labelledby="h1">
      <h1 id="h1" className="text-2xl font-semibold">Plan a journey across India</h1>
      <p className="text-ink-muted">Bus, train, flight and hotel, combined. Every price and time shows where it came from.</p>
      <div className="mt-6 grid gap-4 rounded-[var(--radius-md)] border border-line bg-surface p-4 sm:grid-cols-2">
        <LocationCombobox label="From" value={from} onChange={setFrom} name="from" />
        <LocationCombobox label="To" value={to} onChange={setTo} name="to" />
      </div>
    </section>
  );
}
