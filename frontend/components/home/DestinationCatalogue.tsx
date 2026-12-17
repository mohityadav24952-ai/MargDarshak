"use client";
/** The full Explore India catalogue: search by name or state, category filters, and an empty state. Cards open the
 * destination's detail page. */
import { useState } from "react";
import { MagnifyingGlass } from "@phosphor-icons/react";
import { CATEGORIES, DESTINATIONS, type DestinationCategory } from "@/lib/destinations";
import { DestinationCard } from "./DestinationCard";

export function DestinationCatalogue() {
  const [cat, setCat] = useState<DestinationCategory | null>(null);
  const [q, setQ] = useState("");
  const needle = q.trim().toLowerCase();
  const shown = DESTINATIONS.filter((d) => (!cat || d.categories.includes(cat))
    && (!needle || d.name.toLowerCase().includes(needle) || d.region.toLowerCase().includes(needle)));
  return (
    <>
      <div className="dest-tools">
        <label className="dest-search">
          <MagnifyingGlass aria-hidden size={18} />
          <span className="sr-only">Search destinations</span>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by place or state" />
        </label>
        <div className="dest-filters" role="group" aria-label="Filter destinations">
          <button type="button" className="dest-chip" aria-pressed={cat === null} onClick={() => setCat(null)}>All</button>
          {CATEGORIES.map((c) => (
            <button key={c.id} type="button" className="dest-chip" aria-pressed={cat === c.id} onClick={() => setCat(c.id)}>
              {c.label}
            </button>
          ))}
        </div>
      </div>
      <p className="dest-count" aria-live="polite">{shown.length} of {DESTINATIONS.length} destinations</p>
      {shown.length ? (
        <div className="dest-grid">
          {shown.map((d, i) => <DestinationCard key={d.slug} d={d} href={`/destinations/${d.slug}`} eager={i < 4} />)}
        </div>
      ) : (
        <div className="empty-state">
          <p className="empty-state-title">No destination matches that.</p>
          <p className="empty-state-body">Try another name or state, or clear the filters.</p>
          <button type="button" className="btn btn-secondary" onClick={() => { setQ(""); setCat(null); }}>Clear search and filters</button>
        </div>
      )}
    </>
  );
}
