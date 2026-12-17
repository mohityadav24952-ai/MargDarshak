"use client";
/** Says, outside the collapsed activity panel, when a mode the traveller allowed produced no option at all
 * because its source returned nothing (D-031). Today this is flights whenever no live flight source is
 * configured and no cached prices exist: the routes shown are then train and bus only, and the page says why
 * instead of leaving the traveller to guess. Built only from the run's own segment progress and notes. */
import { AirplaneTilt } from "@phosphor-icons/react";
import type { RunOut } from "@/lib/api/types";

export function MissingModeNotice({ run, allowedModes }: { run: RunOut; allowedModes: string[] | null | undefined }) {
  if (allowedModes && !allowedModes.includes("FLIGHT")) return null;
  const flights = run.progress.filter((p) => p.mode === "FLIGHT");
  if (flights.length === 0 || flights.some((p) => p.count > 0 || p.state === "running")) return null;
  const notes = [...new Set(flights.flatMap((p) => p.notes))];
  const unconfigured = notes.some((n) => n.includes("no live flight source"));
  const quota = notes.some((n) => n.includes("quota"));
  return (
    <div className="callout" data-tone="warn" role="note">
      <AirplaneTilt aria-hidden size={22} />
      <div className="min-w-0">
        <p className="font-medium">No flights in these results.</p>
        <p className="text-sm text-ink-muted">
          {unconfigured
            ? `Flights were looked up for ${flights.length} ${flights.length === 1 ? "route" : "routes"}, but no live flight source is connected and there are no saved prices, so only trains and buses are compared. Nothing was invented to fill the gap.`
            : quota
              ? "Today's live flight quota is used up and there are no saved prices for these routes, so only trains and buses are compared."
              : "No flight was offered for these routes and dates by the flight sources, so only trains and buses are compared."}
        </p>
      </div>
    </div>
  );
}
